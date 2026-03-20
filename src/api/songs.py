from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.auth import get_current_active_user
from src.database import get_db
from src.models import AlbumsModel, SongsModel, UsersModel
from src.schemas.songs import SongCreate, SongRead

router = APIRouter()


@router.post(
    "/",
    response_model=SongRead,
    status_code=status.HTTP_201_CREATED,
    summary="Додати нову пісню",
    description=(
        "Створює нову пісню та прив'язує її до вказаного альбому. "
        "Альбом повинен існувати та належати поточному користувачу. "
        "Лічильник прослуховувань встановлюється у 0. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def create_song(
    song_data: SongCreate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> SongRead:
    """Створює нову пісню в альбомі поточного користувача.

    Алгоритм:
        1. Якщо вказано ``album_id`` — перевіряє існування альбому.
        2. Перевіряє, що альбом належить поточному користувачу.
        3. Створює пісню з ``listeners_count=0``.

    Args:
        song_data (SongCreate): Дані нової пісні (назва, URL аудіо,
            тривалість, ID альбому).
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        SongRead: Дані щойно створеної пісні зі згенерованим ``id``.

    Raises:
        HTTPException: 404 Not Found — якщо альбом з вказаним ``album_id``
            не існує.
        HTTPException: 403 Forbidden — якщо альбом належить іншому
            користувачу.
    """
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


@router.get(
    "/",
    response_model=list[SongRead],
    summary="Отримати список пісень",
    description=(
        "Повертає пагінований список пісень, відсортованих за датою додавання "
        "(новіші — першими). "
        "Підтримує параметри `skip` і `limit` для пагінації. "
        "Ендпоінт публічний — автентифікація не потрібна."
    ),
)
async def get_songs(
    skip: int = 0, limit: int = 20, db: AsyncSession = Depends(get_db)
) -> list[SongRead]:
    """Повертає пагінований список усіх пісень.

    Пісні відсортовані за ``created_at DESC`` — новіші повертаються першими.

    Args:
        skip (int): Кількість записів для пропуску (offset). За замовчуванням 0.
        limit (int): Максимальна кількість записів. За замовчуванням 20.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        list[SongRead]: Список пісень із URL обкладинки альбому.
            Порожній список ``[]``, якщо пісень немає.
    """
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


@router.get(
    "/{song_id}",
    response_model=SongRead,
    summary="Отримати пісню за ID",
    description=(
        "Повертає детальну інформацію про одну пісню за її унікальним ID. "
        "Включає URL обкладинки, успадкований від альбому. "
        "Ендпоінт публічний — автентифікація не потрібна."
    ),
)
async def get_song(song_id: int, db: AsyncSession = Depends(get_db)) -> SongRead:
    """Повертає одну пісню за її ID.

    Args:
        song_id (int): Унікальний ідентифікатор пісні.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        SongRead: Дані пісні, включаючи ``img_url`` від пов'язаного альбому.

    Raises:
        HTTPException: 404 Not Found — якщо пісню з таким ID не знайдено.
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


@router.delete(
    "/{song_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити пісню",
    description=(
        "Видаляє пісню за її ID. "
        "Дозволено лише власнику альбому, до якого належить пісня. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def delete_song(
    song_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Видаляє пісню.

    Право на видалення перевіряється через власника альбому пісні:
    лише той користувач, якому належить альбом, може видаляти його пісні.

    Args:
        song_id (int): Ідентифікатор пісні для видалення.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        None: Порожня відповідь зі статусом 204 No Content.

    Raises:
        HTTPException: 404 Not Found — якщо пісня з таким ID не існує.
        HTTPException: 403 Forbidden — якщо поточний користувач не є
            власником альбому, до якого належить пісня.
    """
    result = await db.execute(select(SongsModel).where(SongsModel.id == song_id))
    song = result.scalar_one_or_none()

    if not song:
        raise HTTPException(status_code=404, detail="Song not found")

    if song.album.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this song",
        )

    await db.delete(song)
    await db.commit()

    return None
