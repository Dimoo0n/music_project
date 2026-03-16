from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_, delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.auth import get_current_active_user
from src.database import get_db
from src.models import (
    PlaylistsModel,
    SongsModel,
    UsersModel,
    playlists_users_liked,
)
from src.schemas.albums import AlbumRead
from src.schemas.playlists import (
    PlaylistAddSong,
    PlaylistCreate,
    PlaylistRead,
    PlaylistUpdate,
    PlaylistWithSongs,
)

router = APIRouter()


@router.get("/", response_model=list[PlaylistRead])
async def get_all_playlists(
    db: AsyncSession = Depends(get_db), skip: int = 0, limit: int = 100
):
    result = await db.execute(select(PlaylistsModel).offset(skip).limit(limit))
    playlists = result.scalars().all()
    return playlists


@router.get("/{playlist_id}", response_model=PlaylistRead)
async def get_playlist_by_id(playlist_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(PlaylistsModel).where(PlaylistsModel.id == playlist_id)
    )
    playlist = result.scalar_one_or_none()
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    return playlist


@router.get("/user_playlists/{user_id}", response_model=list[AlbumRead])
async def get_playlists_by_user_id(
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PlaylistsModel).where(PlaylistsModel.user_id == current_user.id)
    )
    playlists = result.scalars().all()
    return playlists


@router.post("/create", response_model=PlaylistRead)
async def create_playlist(
    playlist_data: PlaylistCreate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    new_playlists = PlaylistsModel(
        name=playlist_data.name,
        is_public=playlist_data.is_public,
        img_url=playlist_data.img_url,
        description=playlist_data.description,
        user_id=current_user.id,
    )

    db.add(new_playlists)
    await db.commit()
    await db.refresh(new_playlists)

    return new_playlists


@router.put("/{playlist_id}", response_model=PlaylistRead)
async def update_playlist(
    playlist_id: int,
    playlist_update: PlaylistUpdate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PlaylistsModel).where(PlaylistsModel.id == playlist_id)
    )
    playlist = result.scalar_one_or_none()

    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    if playlist.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this playlist",
        )

    if playlist_update.name is not None:
        playlist.name = playlist_update.name
    if playlist_update.img_url is not None:
        playlist.img_url = playlist_update.img_url
    if playlist_update.description is not None:
        playlist.description = playlist_update.description
    if playlist_update.is_public is not None:
        playlist.is_public = playlist_update.is_public

    await db.commit()
    await db.refresh(playlist)

    return playlist


@router.post("/{playlist_id}/songs", response_model=PlaylistWithSongs)
async def add_song_to_playlist(
    playlist_id: int,
    song_data: PlaylistAddSong,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a song to playlist"""
    # Get playlist
    result = await db.execute(
        select(PlaylistsModel)
        .options(selectinload(PlaylistsModel.songs))
        .where(PlaylistsModel.id == playlist_id)
    )
    playlist = result.scalar_one_or_none()

    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    # Check if user is the playlist owner
    if playlist.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this playlist",
        )

    # Get song
    result = await db.execute(
        select(SongsModel).where(SongsModel.id == song_data.song_id)
    )
    song = result.scalar_one_or_none()

    if not song:
        raise HTTPException(status_code=404, detail="Song not found")

    # Check if song already in playlist
    if song in playlist.songs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Song already in playlist"
        )

    # Add song to playlist
    playlist.songs.append(song)
    await db.commit()
    await db.refresh(playlist)

    return playlist


@router.delete("/{playlist_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_playlist(
    playlist_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PlaylistsModel).where(PlaylistsModel.id == playlist_id)
    )
    playlist = result.scalar_one_or_none()

    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    if playlist.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this playlist",
        )

    await db.delete(playlist)
    await db.commit()

    return None


@router.delete("/{playlist_id}/songs/{song_id}", response_model=PlaylistWithSongs)
async def remove_song_from_playlist(
    playlist_id: int,
    song_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    # Get playlist
    result = await db.execute(
        select(PlaylistsModel)
        .options(selectinload(PlaylistsModel.songs))
        .where(PlaylistsModel.id == playlist_id)
    )
    playlist = result.scalar_one_or_none()

    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    # Check if user is the playlist owner
    if playlist.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this playlist",
        )

    # Get song
    result = await db.execute(select(SongsModel).where(SongsModel.id == song_id))
    song = result.scalar_one_or_none()

    if not song:
        raise HTTPException(status_code=404, detail="Song not found")

    # Remove song from playlist
    if song in playlist.songs:
        playlist.songs.remove(song)
        await db.commit()
        await db.refresh(playlist)
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Song not in playlist"
        )

    return playlist


@router.post("/liked/{playlist_id}")
async def like_playlist(
    playlist_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PlaylistsModel).where(PlaylistsModel.id == playlist_id)
    )
    playlist = result.scalar_one_or_none()

    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    if not playlist.is_public:
        raise HTTPException(status_code=403, detail="Cannot like private playlist")

    existing = await db.execute(
        select(playlists_users_liked).where(
            and_(
                playlists_users_liked.c.user_id == current_user.id,
                playlists_users_liked.c.playlist_id == playlist_id,
            )
        )
    )

    if existing.scalar_one_or_none() is None:
        await db.execute(
            insert(playlists_users_liked).values(
                user_id=current_user.id,
                playlist_id=playlist_id,
            )
        )

    await db.commit()

    return {"liked": True}


@router.delete("/liked/{playlist_id}")
async def unlike_playlist(
    playlist_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(playlists_users_liked).where(
            and_(
                playlists_users_liked.c.user_id == current_user.id,
                playlists_users_liked.c.playlist_id == playlist_id,
            )
        )
    )
    if result.scalar_one_or_none() is None:
        return {"liked": False}

    await db.execute(
        delete(playlists_users_liked).where(
            and_(
                playlists_users_liked.c.user_id == current_user.id,
                playlists_users_liked.c.playlist_id == playlist_id,
            )
        )
    )
    await db.commit()

    return {"liked": False}


@router.get("/liked/my")
async def my_liked_playlist_all(
    skip: int = 0,
    limit: int = 100,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PlaylistsModel)
        .join(UsersModel.playlists_users_liked)
        .where(UsersModel.id == current_user.id)
    )
    return result.scalars().all()
