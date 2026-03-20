from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.auth import create_access_token, get_current_active_user
from src.database import get_db
from src.models import UsersModel
from src.schemas.users import Token, UserCreate, UserRead, UserUpdate

router = APIRouter()


@router.get(
    "/",
    response_model=list[UserRead],
    summary="Отримати список користувачів",
    description=(
        "Повертає пагінований список усіх зареєстрованих користувачів. "
        "Підтримує параметри `skip` і `limit` для пагінації. "
        "Ендпоінт публічний — автентифікація не потрібна."
    ),
)
async def get_users(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
) -> list[UserRead]:
    """Повертає пагінований список усіх користувачів.

    Args:
        db (AsyncSession): Асинхронна сесія БД.
        skip (int): Кількість записів для пропуску (offset). За замовчуванням 0.
        limit (int): Максимальна кількість записів у відповіді. За замовчуванням 100.

    Returns:
        list[UserRead]: Список користувачів, серіалізованих у JSON.
            Порожній список ``[]``, якщо користувачів немає.
    """
    result = await db.execute(select(UsersModel).offset(skip).limit(limit))
    users = result.scalars().all()
    return users


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Отримати користувача за ID",
    description=(
        "Повертає дані одного користувача за його унікальним ідентифікатором. "
        "Якщо користувача з таким ID не існує — повертає 404."
    ),
)
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)) -> UserRead:
    """Повертає одного користувача за його ID.

    Args:
        user_id (int): Унікальний ідентифікатор користувача.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        UserRead: Дані користувача, серіалізовані у JSON.

    Raises:
        HTTPException: 404 Not Found — якщо користувача з таким ID не знайдено.
    """
    result = await db.execute(select(UsersModel).where(UsersModel.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return user


@router.post(
    "/register/",
    response_model=UserRead,
    summary="Реєстрація нового користувача",
    description=(
        "Створює новий обліковий запис. "
        "Перевіряє унікальність email у системі та валідує вік користувача (13+). "
        "Пароль зберігається у вигляді bcrypt-хешу. "
        "Повертає дані створеного користувача."
    ),
)
async def register_user(
    user_data: UserCreate, db: AsyncSession = Depends(get_db)
) -> UserRead:
    """Реєструє нового користувача в системі.

    Алгоритм:
        1. Перевіряє, чи не зайнята вже вказана електронна адреса.
        2. Хешує пароль через ``UsersModel.get_password_hash``.
        3. Зберігає нового користувача у БД.

    Args:
        user_data (UserCreate): Дані нового користувача (ім'я, email, пароль,
            дата народження, стать, країна).
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        UserRead: Дані щойно створеного користувача.

    Raises:
        HTTPException: 404 — якщо вказана електронна адреса вже зареєстрована.
    """
    find_email_in_db = await db.execute(
        select(UsersModel).where(UsersModel.email == user_data.email)
    )
    res_email = find_email_in_db.scalar_one_or_none()

    if res_email:
        raise HTTPException(status_code=404, detail="Email already exist")

    new_user = UsersModel(
        name=user_data.name,
        email=user_data.email,
        date_of_birth=user_data.date_of_birth,
        gender_name=user_data.gender_name,
        country_name=user_data.country_name,
        hashed_password=UsersModel.get_password_hash(user_data.password),
    )

    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    return new_user


@router.post(
    "/login",
    response_model=Token,
    summary="Вхід користувача (отримання JWT-токена)",
    description=(
        "Автентифікує користувача за іменем та паролем. "
        "Використовує стандартну форму OAuth2 (`application/x-www-form-urlencoded`). "
        "У разі успіху повертає JWT access-токен типу `bearer`, "
        "який слід передавати у заголовку `Authorization: Bearer <token>` "
        "для доступу до захищених ендпоінтів."
    ),
)
async def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Token:
    """Автентифікує користувача та видає JWT access-токен.

    Args:
        form_data (OAuth2PasswordRequestForm): Форма з полями ``username``
            і ``password`` у форматі ``application/x-www-form-urlencoded``.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        Token: Словник із полями ``access_token`` (JWT) і ``token_type`` ("bearer").

    Raises:
        HTTPException: 401 Unauthorized — якщо ім'я користувача не знайдено
            або пароль не відповідає збереженому хешу.
    """
    result = await db.execute(
        select(UsersModel).where(UsersModel.name == form_data.username)
    )
    user = result.scalar_one_or_none()

    if not user or not user.verify_password(form_data.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": user.name})
    return {"access_token": access_token, "token_type": "bearer"}


@router.put(
    "/me",
    response_model=UserRead,
    summary="Оновити профіль поточного користувача",
    description=(
        "Оновлює дані профілю автентифікованого користувача. "
        "Усі поля необов'язкові — передаються лише ті, що потрібно змінити. "
        "При зміні email перевіряється його унікальність у системі. "
        "Вимагає дійсний JWT-токен у заголовку `Authorization: Bearer`."
    ),
)
async def update_current_user(
    user_update: UserUpdate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> UserRead:
    """Оновлює профіль поточного автентифікованого користувача.

    Змінює лише ті поля, що явно передані у тілі запиту (не ``None``).

    Args:
        user_update (UserUpdate): Схема з полями для оновлення.
            Підтримує часткове оновлення — усі поля необов'язкові.
        current_user (UsersModel): Поточний активний користувач, отриманий
            з JWT-токена через залежність ``get_current_active_user``.
        db (AsyncSession): Асинхронна сесія БД.

    Returns:
        UserRead: Оновлені дані профілю користувача.

    Raises:
        HTTPException: 400 Bad Request — якщо вказаний email вже використовується
            іншим користувачем.
        HTTPException: 401 Unauthorized — якщо JWT-токен відсутній або недійсний.
    """
    if user_update.name is not None:
        current_user.name = user_update.name
    if user_update.email is not None:
        result = await db.execute(
            select(UsersModel).where(
                UsersModel.email == user_update.email, UsersModel.id != current_user.id
            )
        )
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )
        current_user.email = user_update.email
    if user_update.img_url is not None:
        current_user.img_url = user_update.img_url
    if user_update.gender_name is not None:
        current_user.gender_name = user_update.gender_name
    if user_update.country_name is not None:
        current_user.country_name = user_update.country_name

    await db.commit()
    await db.refresh(current_user)

    return current_user
