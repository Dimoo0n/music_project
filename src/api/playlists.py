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


@router.get(
    "/",
    response_model=list[PlaylistRead],
    summary="Отримати всі плейлисти",
    description=(
        "Повертає пагінований список усіх плейлистів у системі. "
        "Підтримує параметри `skip` і `limit`. "
        "Ендпоінт публічний — автентифікація не потрібна."
    ),
)
async def get_all_playlists(
    db: AsyncSession = Depends(get_db), skip: int = 0, limit: int = 100
) -> list[PlaylistRead]:
    """Повертає список усіх плейлистів із пагінацією.

    Args:
        db (AsyncSession): Асинхронна сесія БД.
        skip (int): Кількість записів для пропуску. За замовчуванням 0.
        limit (int): Максимальна кількість записів. За замовчуванням 100.

    Returns:
        list[PlaylistRead]: Список плейлистів. Порожній список ``[]``,
            якщо плейлистів немає.
    """
    result = await db.execute(select(PlaylistsModel).offset(skip).limit(limit))
    playlists = result.scalars().all()
    return playlists


@router.get(
    "/{playlist_id}",
    response_model=PlaylistRead,
    summary="Отримати плейлист за ID",
    description=(
        "Повертає детальну інформацію про один плейлист за його ID. "
        "Ендпоінт публічний — автентифікація не потрібна."
    ),
)
async def get_playlist_by_id(
    playlist_id: int, db: AsyncSession = Depends(get_db)
) -> PlaylistRead:
    """Повертає один плейлист за ID.

    Args:
        playlist_id (int): Унікальний ідентифікатор плейлиста.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        PlaylistRead: Дані плейлиста.

    Raises:
        HTTPException: 404 Not Found — якщо плейлист з таким ID не існує.
    """
    result = await db.execute(
        select(PlaylistsModel).where(PlaylistsModel.id == playlist_id)
    )
    playlist = result.scalar_one_or_none()
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    return playlist


@router.get(
    "/user_playlists/{user_id}",
    response_model=list[AlbumRead],
    summary="Отримати плейлисти поточного користувача",
    description=(
        "Повертає всі плейлисти, що належать поточному автентифікованому користувачу. "
        "Параметр `user_id` у шляху ігнорується — ідентифікатор береться з JWT-токена. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def get_playlists_by_user_id(
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list:
    """Повертає всі плейлисти поточного автентифікованого користувача.

    Args:
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        list[PlaylistsModel]: Список плейлистів поточного користувача.
            Порожній список ``[]``, якщо плейлистів немає.

    Raises:
        HTTPException: 401 Unauthorized — якщо токен відсутній або недійсний.
    """
    result = await db.execute(
        select(PlaylistsModel).where(PlaylistsModel.user_id == current_user.id)
    )
    playlists = result.scalars().all()
    return playlists


@router.post(
    "/create",
    response_model=PlaylistRead,
    summary="Створити новий плейлист",
    description=(
        "Створює новий плейлист для поточного автентифікованого користувача. "
        "Власник визначається автоматично з JWT-токена. "
        "За замовчуванням плейлист публічний (`is_public=True`). "
        "Вимагає дійсний JWT-токен."
    ),
)
async def create_playlist(
    playlist_data: PlaylistCreate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PlaylistRead:
    """Створює новий плейлист для поточного користувача.

    Args:
        playlist_data (PlaylistCreate): Дані нового плейлиста (назва,
            видимість, обкладинка, опис).
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        PlaylistRead: Дані щойно створеного плейлиста зі згенерованим ``id``.

    Raises:
        HTTPException: 401 Unauthorized — якщо токен відсутній або недійсний.
    """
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


@router.put(
    "/{playlist_id}",
    response_model=PlaylistRead,
    summary="Оновити плейлист",
    description=(
        "Оновлює метадані плейлиста: назву, видимість, обкладинку або опис. "
        "Дозволено лише власнику плейлиста. "
        "Усі поля необов'язкові — змінюються лише передані значення. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def update_playlist(
    playlist_id: int,
    playlist_update: PlaylistUpdate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PlaylistRead:
    """Оновлює дані плейлиста.

    Args:
        playlist_id (int): Ідентифікатор плейлиста для оновлення.
        playlist_update (PlaylistUpdate): Поля для оновлення.
            Підтримує часткове оновлення — усі поля необов'язкові.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        PlaylistRead: Оновлені дані плейлиста.

    Raises:
        HTTPException: 404 Not Found — якщо плейлист з таким ID не існує.
        HTTPException: 403 Forbidden — якщо поточний користувач не є
            власником плейлиста.
    """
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


@router.post(
    "/{playlist_id}/songs",
    response_model=PlaylistWithSongs,
    summary="Додати пісню до плейлиста",
    description=(
        "Додає існуючу пісню до плейлиста. "
        "Дозволено лише власнику плейлиста. "
        "Якщо пісня вже є у плейлисті — повертає 400. "
        "Повертає оновлений плейлист із повним списком пісень. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def add_song_to_playlist(
    playlist_id: int,
    song_data: PlaylistAddSong,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PlaylistWithSongs:
    """Додає пісню до плейлиста поточного користувача.

    Args:
        playlist_id (int): Ідентифікатор плейлиста.
        song_data (PlaylistAddSong): Тіло запиту з ``song_id`` пісні.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        PlaylistWithSongs: Оновлений плейлист із повним актуальним списком пісень.

    Raises:
        HTTPException: 404 Not Found — якщо плейлист або пісня не існують.
        HTTPException: 403 Forbidden — якщо поточний користувач не є
            власником плейлиста.
        HTTPException: 400 Bad Request — якщо пісня вже є у плейлисті.
    """
    result = await db.execute(
        select(PlaylistsModel)
        .options(selectinload(PlaylistsModel.songs))
        .where(PlaylistsModel.id == playlist_id)
    )
    playlist = result.scalar_one_or_none()

    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    if playlist.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this playlist",
        )

    result = await db.execute(
        select(SongsModel).where(SongsModel.id == song_data.song_id)
    )
    song = result.scalar_one_or_none()

    if not song:
        raise HTTPException(status_code=404, detail="Song not found")

    if song in playlist.songs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Song already in playlist"
        )

    playlist.songs.append(song)
    await db.commit()
    await db.refresh(playlist)

    return playlist


@router.delete(
    "/{playlist_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити плейлист",
    description=(
        "Видаляє плейлист повністю. "
        "Дозволено лише власнику плейлиста. "
        "Пісні, що входили до плейлиста, не видаляються. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def delete_playlist(
    playlist_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Видаляє плейлист.

    Args:
        playlist_id (int): Ідентифікатор плейлиста для видалення.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        None: Порожня відповідь зі статусом 204 No Content.

    Raises:
        HTTPException: 404 Not Found — якщо плейлист з таким ID не існує.
        HTTPException: 403 Forbidden — якщо поточний користувач не є
            власником плейлиста.
    """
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


@router.delete(
    "/{playlist_id}/songs/{song_id}",
    response_model=PlaylistWithSongs,
    summary="Видалити пісню з плейлиста",
    description=(
        "Видаляє пісню зі складу плейлиста. "
        "Дозволено лише власнику плейлиста. "
        "Якщо пісні немає у плейлисті — повертає 404. "
        "Сама пісня з бази даних не видаляється. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def remove_song_from_playlist(
    playlist_id: int,
    song_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PlaylistWithSongs:
    """Видаляє пісню зі складу плейлиста.

    Args:
        playlist_id (int): Ідентифікатор плейлиста.
        song_id (int): Ідентифікатор пісні для видалення з плейлиста.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        PlaylistWithSongs: Оновлений плейлист без видаленої пісні.

    Raises:
        HTTPException: 404 Not Found — якщо плейлист або пісня не існують,
            або пісня не входить до плейлиста.
        HTTPException: 403 Forbidden — якщо поточний користувач не є
            власником плейлиста.
    """
    result = await db.execute(
        select(PlaylistsModel)
        .options(selectinload(PlaylistsModel.songs))
        .where(PlaylistsModel.id == playlist_id)
    )
    playlist = result.scalar_one_or_none()

    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    if playlist.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this playlist",
        )

    result = await db.execute(select(SongsModel).where(SongsModel.id == song_id))
    song = result.scalar_one_or_none()

    if not song:
        raise HTTPException(status_code=404, detail="Song not found")

    if song in playlist.songs:
        playlist.songs.remove(song)
        await db.commit()
        await db.refresh(playlist)
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Song not in playlist"
        )

    return playlist


@router.post(
    "/liked/{playlist_id}",
    summary="Вподобати плейлист",
    description=(
        "Додає публічний плейлист до списку вподобань поточного користувача. "
        "Приватні плейлисти (`is_public=False`) вподобати неможливо. "
        "Повторне вподобання ігнорується (ідемпотентна операція). "
        "Вимагає дійсний JWT-токен."
    ),
)
async def like_playlist(
    playlist_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Додає плейлист до вподобань поточного користувача.

    Args:
        playlist_id (int): Ідентифікатор плейлиста для вподобання.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        dict: ``{"liked": True}`` — підтвердження успішного вподобання.

    Raises:
        HTTPException: 404 Not Found — якщо плейлист з таким ID не існує.
        HTTPException: 403 Forbidden — якщо плейлист є приватним.
    """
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


@router.delete(
    "/liked/{playlist_id}",
    summary="Прибрати вподобання з плейлиста",
    description=(
        "Видаляє плейлист зі списку вподобань поточного користувача. "
        "Якщо плейлист не був вподобаний — повертає ``{liked: False}`` без помилки "
        "(ідемпотентна операція). "
        "Вимагає дійсний JWT-токен."
    ),
)
async def unlike_playlist(
    playlist_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Видаляє плейлист зі списку вподобань поточного користувача.

    Args:
        playlist_id (int): Ідентифікатор плейлиста, з якого знімається вподобання.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        dict: ``{"liked": False}`` — підтвердження видалення вподобання.
            Повертається і в разі, якщо вподобання не було.
    """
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


@router.get(
    "/liked/my",
    summary="Мої вподобані плейлисти",
    description=(
        "Повертає список усіх плейлистів, які вподобав поточний користувач. "
        "Підтримує пагінацію через параметри `skip` і `limit`. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def my_liked_playlist_all(
    skip: int = 0,
    limit: int = 100,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list:
    """Повертає список вподобаних плейлистів поточного користувача.

    Args:
        skip (int): Кількість записів для пропуску. За замовчуванням 0.
        limit (int): Максимальна кількість записів. За замовчуванням 100.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        list[PlaylistsModel]: Список ORM-об'єктів вподобаних плейлистів.
            Порожній список ``[]``, якщо вподобань немає.

    Raises:
        HTTPException: 401 Unauthorized — якщо токен відсутній або недійсний.
    """
    result = await db.execute(
        select(PlaylistsModel)
        .join(UsersModel.playlists_users_liked)
        .where(UsersModel.id == current_user.id)
    )
    return result.scalars().all()
