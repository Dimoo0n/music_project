from datetime import datetime, timedelta

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas.users import TokenData

from ..config import settings
from ..database import get_db
from ..models import UsersModel

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/users/login")


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Генерує підписаний JWT access-токен.

    Кодує передані дані у JWT із полем ``exp`` (час закінчення дії).
    Якщо ``expires_delta`` не вказано — використовується значення
    ``ACCESS_TOKEN_EXPIRE_MINUTES`` з налаштувань застосунку.

    Args:
        data (dict): Словник з даними для кодування у токен.
            Зазвичай містить поле ``"sub"`` з іменем користувача.
        expires_delta (timedelta | None): Бажаний час життя токена.
            Якщо ``None`` — береться з ``settings.ACCESS_TOKEN_EXPIRE_MINUTES``.

    Returns:
        str: Підписаний JWT-токен у форматі ``"xxxxx.yyyyy.zzzzz"``.
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


async def get_current_user(
    token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)
) -> UsersModel:
    """FastAPI-залежність для отримання поточного автентифікованого користувача.

    Декодує JWT-токен із заголовка ``Authorization: Bearer``,
    витягує ім'я користувача та завантажує відповідний запис із БД.

    Args:
        token (str): JWT-токен, автоматично витягнутий з заголовка запиту
            через ``OAuth2PasswordBearer``.
        db (AsyncSession): Асинхронна сесія БД, надана через ``get_db``.

    Returns:
        UsersModel: ORM-об'єкт поточного користувача з БД.

    Raises:
        HTTPException: 401 Unauthorized — якщо токен відсутній, прострочений,
            має невірний підпис або користувача з таким іменем не існує.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except JWTError as err:
        raise credentials_exception from err

    result = await db.execute(
        select(UsersModel).where(UsersModel.name == token_data.username)
    )
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception

    return user


async def get_current_active_user(
    current_user: UsersModel = Depends(get_current_user),
) -> UsersModel:
    """FastAPI-залежність для отримання активного автентифікованого користувача.

    Надбудова над ``get_current_user``, що додатково перевіряє прапорець
    ``is_active``. Використовується у всіх захищених ендпоінтах.

    Args:
        current_user (UsersModel): Поточний користувач, отриманий через
            залежність ``get_current_user``.

    Returns:
        UsersModel: ORM-об'єкт активного користувача.

    Raises:
        HTTPException: 400 Bad Request — якщо обліковий запис деактивовано
            (``is_active == False``).
    """
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user
