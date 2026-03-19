from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.auth import get_current_active_user
from src.database import get_db
from src.models import AlbumsModel, SongsModel, UsersModel
from src.schemas.songs import SongCreate, SongRead

router = APIRouter()


@router.post("/", response_model=SongRead, status_code=status.HTTP_201_CREATED)
async def create_song(
    song_data: SongCreate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new song"""
    # Verify album exists and belongs to user if album_id is provided
    if song_data.album_id is not None:
        result = await db.execute(
            select(AlbumsModel).where(AlbumsModel.id == song_data.album_id)
        )
        album = result.scalar_one_or_none()

        if not album:
            raise HTTPException(status_code=404, detail="Album not found")

        if album.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Album does not belong to you",
            )

    new_song = SongsModel(
        name=song_data.name,
        audio_url=song_data.audio_url,
        album_id=song_data.album_id,
        duration=song_data.duration,
        listeners_count=0,
    )

    db.add(new_song)
    await db.commit()
    await db.refresh(new_song)

    return new_song


@router.get("/", response_model=list[SongRead])
async def get_songs(skip: int = 0, limit: int = 20, db: AsyncSession = Depends(get_db)):
    """Get list of songs"""
    query = select(SongsModel)

    query = (
        query.options(selectinload(SongsModel.album))
        .offset(skip)
        .limit(limit)
        .order_by(SongsModel.created_at.desc())
    )
    result = await db.execute(query)
    songs = result.scalars().all()

    return songs


@router.get("/{song_id}",
            response_model=SongRead,
            summary="Отримати пісню за ID",
            description=(
                    "Повертає детальну інформацію про одну пісню за її унікальним ID. "
                    "Включає URL обкладинки, успадкований від альбому. "
                    "Ендпоінт публічний — автентифікація не потрібна."
            ),
)
async def get_song(song_id: int, db: AsyncSession = Depends(get_db)) -> SongRead:
    """
    Повертає одну пісню за її ID.

    Args:
        db (AsyncSession): Async-сесія БД.
        song_id (int): Унікальний ID пісні.

    Returns:
        SongRead: Дані пісні, включаючи ``img_url`` від пов'язаного альбому.

    Raises:
        HTTPException: 404, якщо пісню з таким ID не знайдено.
    """
    result = await db.execute(
        select(SongsModel)
        .options(selectinload(SongsModel.album))
        .where(SongsModel.id == song_id)
    )
    song = result.scalar_one_or_none()

    if not song:
        raise HTTPException(status_code=404, detail="Song not found")

    return song


@router.delete("/{song_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_song(
    song_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete song"""
    result = await db.execute(select(SongsModel).where(SongsModel.id == song_id))
    song = result.scalar_one_or_none()

    if not song:
        raise HTTPException(status_code=404, detail="Song not found")
    """Логіку помінять шоб альбом делитало"""
    # Check if user is the song artist
    if song.album.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this song",
        )

    await db.delete(song)
    await db.commit()

    return None


"""Для поля прослушивания, шоб сортировать дальше"""
# @router.post("/{song_id}/play", response_model=SongRead)
# async def play_song(song_id: int, db: AsyncSession = Depends(get_db)):
#     """Increment song play count"""
#     result = await db.execute(select(SongsModel).where(SongsModel.id == song_id))
#     song = result.scalar_one_or_none()
#
#     if not song:
#         raise HTTPException(status_code=404, detail="Song not found")
#
#     song.plays_count += 1
#     await db.commit()
#     await db.refresh(song)
#
#     return song

#
# @router.get("/artist/{artist_id}", response_model=List[SongRead])
# async def get_artist_songs(
#         artist_id: int,
#         skip: int = 0,
#         limit: int = 20,
#         db: AsyncSession = Depends(get_db)
# ):
#     """Get songs by artist"""
#     result = await db.execute(
#         select(SongsModel)
#         .where(SongsModel.artist_id == artist_id)
#         .offset(skip)
#         .limit(limit)
#         .order_by(SongsModel.created_at.desc())
#     )
#     songs = result.scalars().all()
#
#     return songs
#
#
# @router.get("/popular/", response_model=List[SongResponse])
# async def get_popular_songs(
#         limit: int = 20,
#         db: AsyncSession = Depends(get_db)
# ):
#     """Get popular songs ordered by play count"""
#     result = await db.execute(
#         select(Song)
#         .order_by(Song.plays_count.desc())
#         .limit(limit)
#     )
#     songs = result.scalars().all()
#
#     return songs
