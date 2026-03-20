from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_, delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.auth import get_current_active_user
from src.database import get_db
from src.models import AlbumsModel, UsersModel, albums_users_liked
from src.schemas.albums import AlbumCreate, AlbumRead, AlbumUpdate

router = APIRouter()


@router.post(
    "/",
    response_model=AlbumRead,
    status_code=status.HTTP_201_CREATED,
    summary="Створити новий альбом",
    description=(
        "Створює новий музичний альбом для поточного автентифікованого користувача. "
        "Власник альбому визначається автоматично з JWT-токена. "
        "Тип альбому (Single / Mini-Album / Album) розраховується динамічно "
        "на основі кількості пісень. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def create_album(
    album_data: AlbumCreate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> AlbumRead:
    """Створює новий альбом для поточного користувача.

    Args:
        album_data (AlbumCreate): Дані нового альбому (назва, URL обкладинки).
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        AlbumRead: Дані щойно створеного альбому зі згенерованим ``id``
            та часом створення.

    Raises:
        HTTPException: 401 Unauthorized — якщо токен відсутній або недійсний.
    """
    new_album = AlbumsModel(
        name=album_data.name,
        img_url=album_data.img_url,
        user_id=current_user.id,
    )

    db.add(new_album)
    await db.commit()
    await db.refresh(new_album)

    return new_album


@router.put(
    "/{album_id}",
    response_model=AlbumRead,
    summary="Оновити альбом",
    description=(
        "Оновлює назву або обкладинку альбому. "
        "Дозволено лише власнику альбому. "
        "Усі поля необов'язкові — змінюються лише передані значення. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def update_album(
    album_id: int,
    album_update: AlbumUpdate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> AlbumRead:
    """Оновлює дані альбому.

    Args:
        album_id (int): Ідентифікатор альбому, що оновлюється.
        album_update (AlbumUpdate): Поля для оновлення (назва, URL обкладинки).
            Підтримує часткове оновлення — усі поля необов'язкові.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        AlbumRead: Оновлені дані альбому.

    Raises:
        HTTPException: 404 Not Found — якщо альбом з таким ID не існує.
        HTTPException: 403 Forbidden — якщо поточний користувач не є
            власником альбому.
    """
    result = await db.execute(select(AlbumsModel).where(AlbumsModel.id == album_id))
    album = result.scalar_one_or_none()

    if not album:
        raise HTTPException(status_code=404, detail="Album not found")

    if album.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this album",
        )

    if album_update.name is not None:
        album.name = album_update.name
    if album_update.img_url is not None:
        album.img_url = album_update.img_url

    await db.commit()
    await db.refresh(album)

    return album


@router.delete(
    "/{album_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити альбом",
    description=(
        "Видаляє альбом разом із усіма його піснями (каскадне видалення). "
        "Дозволено лише власнику альбому. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def delete_album(
    album_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Видаляє альбом та всі пов'язані пісні.

    Args:
        album_id (int): Ідентифікатор альбому для видалення.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        None: Повертає порожню відповідь зі статусом 204 No Content.

    Raises:
        HTTPException: 404 Not Found — якщо альбом з таким ID не існує.
        HTTPException: 403 Forbidden — якщо поточний користувач не є
            власником альбому.
    """
    result = await db.execute(select(AlbumsModel).where(AlbumsModel.id == album_id))
    album = result.scalar_one_or_none()

    if not album:
        raise HTTPException(status_code=404, detail="Album not found")

    if album.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this album",
        )

    await db.delete(album)
    await db.commit()

    return None


@router.get(
    "/",
    response_model=list[AlbumRead],
    summary="Отримати всі альбоми",
    description=(
        "Повертає пагінований список усіх альбомів у системі разом із піснями. "
        "Підтримує параметри `skip` і `limit` для пагінації. "
        "Ендпоінт публічний — автентифікація не потрібна."
    ),
)
async def get_all_albums(
    db: AsyncSession = Depends(get_db), skip: int = 0, limit: int = 100
) -> list[AlbumRead]:
    """Повертає список усіх альбомів із пагінацією.

    Args:
        db (AsyncSession): Асинхронна сесія БД.
        skip (int): Кількість записів для пропуску (offset). За замовчуванням 0.
        limit (int): Максимальна кількість записів. За замовчуванням 100.

    Returns:
        list[AlbumRead]: Список альбомів з обчисленим типом (``album_type``).
            Порожній список ``[]``, якщо альбомів немає.
    """
    result = await db.execute(
        select(AlbumsModel)
        .options(selectinload(AlbumsModel.songs))
        .offset(skip)
        .limit(limit)
    )
    albums = result.scalars().all()
    return albums


@router.get(
    "/{album_id}",
    response_model=AlbumRead,
    summary="Отримати альбом за ID",
    description=(
        "Повертає детальну інформацію про один альбом за його ID. "
        "Включає список пісень і обчислений тип альбому. "
        "Ендпоінт публічний — автентифікація не потрібна."
    ),
)
async def get_album_id(
    album_id: int, db: AsyncSession = Depends(get_db)
) -> AlbumRead:
    """Повертає один альбом за ID.

    Args:
        album_id (int): Унікальний ідентифікатор альбому.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        AlbumRead: Дані альбому з піснями та обчисленим типом.

    Raises:
        HTTPException: 404 Not Found — якщо альбом з таким ID не існує.
    """
    result = await db.execute(
        select(AlbumsModel)
        .options(selectinload(AlbumsModel.songs))
        .where(AlbumsModel.id == album_id)
    )
    album = result.scalar_one_or_none()
    if not album:
        raise HTTPException(status_code=404, detail="Album not found")

    return album


@router.get(
    "/user_albums/{user_id}",
    response_model=list[AlbumRead],
    summary="Отримати альбоми поточного користувача",
    description=(
        "Повертає всі альбоми, що належать поточному автентифікованому користувачу. "
        "Параметр `user_id` у шляху ігнорується — ідентифікатор береться з JWT-токена. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def get_albums_by_user_id(
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[AlbumRead]:
    """Повертає всі альбоми поточного автентифікованого користувача.

    Args:
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        list[AlbumRead]: Список альбомів поточного користувача.
            Порожній список ``[]``, якщо альбомів немає.

    Raises:
        HTTPException: 401 Unauthorized — якщо токен відсутній або недійсний.
    """
    result = await db.execute(
        select(AlbumsModel)
        .options(selectinload(AlbumsModel.songs))
        .where(AlbumsModel.user_id == current_user.id)
    )
    albums = result.scalars().all()
    return albums


@router.post(
    "/liked/{album_id}",
    summary="Вподобати альбом",
    description=(
        "Додає альбом до списку вподобань поточного користувача. "
        "Не можна вподобати власний альбом. "
        "Повторне вподобання вже лайкнутого альбому ігнорується (ідемпотентна операція). "
        "Вимагає дійсний JWT-токен."
    ),
)
async def like_albums(
    album_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Додає альбом до вподобань поточного користувача.

    Args:
        album_id (int): Ідентифікатор альбому, який потрібно вподобати.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        dict: ``{"liked": True}`` — підтвердження успішного вподобання.

    Raises:
        HTTPException: 404 Not Found — якщо альбом з таким ID не існує.
        HTTPException: 403 Forbidden — якщо користувач намагається вподобати
            власний альбом.
    """
    result = await db.execute(select(AlbumsModel).where(AlbumsModel.id == album_id))
    album = result.scalar_one_or_none()

    if not album:
        raise HTTPException(status_code=404, detail="Album not found")

    if album.user_id == current_user.id:
        raise HTTPException(status_code=403, detail="Cannot like own album")

    existing = await db.execute(
        select(albums_users_liked).where(
            and_(
                albums_users_liked.c.user_id == current_user.id,
                albums_users_liked.c.albums_id == album_id,
            )
        )
    )

    if existing.scalar_one_or_none() is None:
        await db.execute(
            insert(albums_users_liked).values(
                user_id=current_user.id,
                albums_id=album_id,
            )
        )

    await db.commit()

    return {"liked": True}


@router.delete(
    "/liked/{album_id}",
    summary="Прибрати вподобання з альбому",
    description=(
        "Видаляє альбом зі списку вподобань поточного користувача. "
        "Якщо альбом не був вподобаний — повертає ``{liked: False}`` без помилки "
        "(ідемпотентна операція). "
        "Вимагає дійсний JWT-токен."
    ),
)
async def unlike_albums(
    album_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Видаляє альбом зі списку вподобань поточного користувача.

    Args:
        album_id (int): Ідентифікатор альбому, з якого знімається вподобання.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        dict: ``{"liked": False}`` — підтвердження видалення вподобання.
            Повертається і в разі, якщо вподобання не було.
    """
    result = await db.execute(
        select(albums_users_liked).where(
            and_(
                albums_users_liked.c.user_id == current_user.id,
                albums_users_liked.c.albums_id == album_id,
            )
        )
    )
    if result.scalar_one_or_none() is None:
        return {"liked": False}

    await db.execute(
        delete(albums_users_liked).where(
            and_(
                albums_users_liked.c.user_id == current_user.id,
                albums_users_liked.c.albums_id == album_id,
            )
        )
    )
    await db.commit()

    return {"liked": False}


@router.get(
    "/liked/my",
    summary="Мої вподобані альбоми",
    description=(
        "Повертає список усіх альбомів, які вподобав поточний користувач. "
        "Підтримує пагінацію через параметри `skip` і `limit`. "
        "Вимагає дійсний JWT-токен."
    ),
)
async def my_liked_albums_all(
    skip: int = 0,
    limit: int = 100,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list:
    """Повертає список вподобаних альбомів поточного користувача.

    Args:
        skip (int): Кількість записів для пропуску. За замовчуванням 0.
        limit (int): Максимальна кількість записів. За замовчуванням 100.
        current_user (UsersModel): Автентифікований користувач із JWT-токена.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        list[AlbumsModel]: Список ORM-об'єктів вподобаних альбомів.
            Порожній список ``[]``, якщо вподобань немає.

    Raises:
        HTTPException: 401 Unauthorized — якщо токен відсутній або недійсний.
    """
    result = await db.execute(
        select(AlbumsModel)
        .join(UsersModel.albums_users_liked)
        .where(UsersModel.id == current_user.id)
    )
    return result.scalars().all()