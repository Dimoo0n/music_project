from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class GenderBase(BaseModel):
    """Базова схема зі статтю користувача.

    Attributes:
        gender (str): Назва статі. Максимум 50 символів.
    """

    gender: Annotated[str, Field(max_length=50)]


class CountryBase(BaseModel):
    """Базова схема з країною користувача.

    Attributes:
        country (str): Назва країни. Максимум 100 символів.
    """

    country: Annotated[str, Field(max_length=100)]


class AlbumTypeBase(BaseModel):
    """Базова схема з типом альбому.

    Attributes:
        album_type (str): Тип альбому (наприклад, ``"Single"``, ``"Album"``).
            Максимум 20 символів.
    """

    album_type: Annotated[str, Field(max_length=20)]


class UserBase(BaseModel):
    """Базова схема з полями, спільними для операцій читання та запису користувача.

    Містить валідацію дати народження: користувач повинен бути
    старшим 13 років і дата не може бути у майбутньому.

    Attributes:
        name (str): Ім'я користувача. Мінімум 3, максимум 100 символів.
        email (EmailStr): Електронна адреса у валідному форматі.
        date_of_birth (date): Дата народження. Не може бути у майбутньому;
            вік — не менше 13 років.
        img_url (str | None): URL аватара користувача. Необов'язкове поле,
            максимум 200 символів.
        gender_name (str): Назва статі (FK до довідника). Максимум 50 символів.
        country_name (str): Назва країни (FK до довідника). Максимум 100 символів.
    """

    name: Annotated[str, Field(min_length=3, max_length=100)]
    email: EmailStr
    date_of_birth: date
    img_url: Annotated[str | None, Field(max_length=200)] = None
    gender_name: Annotated[str, Field(max_length=50)]
    country_name: Annotated[str, Field(max_length=100)]

    @field_validator("date_of_birth")
    @classmethod
    def check_age(cls, value: date) -> date:
        """Валідує дату народження: перевіряє вік та коректність дати.

        Args:
            value (date): Дата народження, надана користувачем.

        Returns:
            date: Валідна дата народження, якщо всі перевірки пройдені.

        Raises:
            ValueError: Якщо дата народження знаходиться у майбутньому
                або вік користувача менший за 13 років.
        """
        today = date.today()
        if value >= today:
            raise ValueError("Birthday cannot be in future")
        age = (today - value).days // 365
        if age < 13:
            raise ValueError("Registration allowed only greater 13 years old")
        return value


class UserUpdate(BaseModel):
    """Схема часткового оновлення профілю користувача (PATCH-семантика).

    Усі поля необов'язкові — передаються лише ті, що потрібно змінити.

    Attributes:
        name (str | None): Нове ім'я користувача. Максимум 50 символів.
        email (EmailStr | None): Нова електронна адреса. Максимум 200 символів.
        img_url (str | None): Новий URL аватара. Максимум 200 символів.
        gender_name (str | None): Нова стать. Максимум 50 символів.
        country_name (str | None): Нова країна. Максимум 100 символів.
    """

    name: Annotated[str | None, Field(max_length=50)] = None
    email: Annotated[EmailStr | None, Field(max_length=200)] = None
    img_url: Annotated[str | None, Field(max_length=200)] = None
    gender_name: Annotated[str | None, Field(max_length=50)] = None
    country_name: Annotated[str | None, Field(max_length=100)] = None


class UserRead(UserBase):
    """Схема для серіалізації даних користувача у відповіді API.

    Розширює ``UserBase`` полями, що генеруються на стороні сервера.
    Підтримує ORM-режим через ``from_attributes=True``.

    Attributes:
        id (int): Унікальний ідентифікатор користувача.
        created_at (datetime): Дата та час реєстрації.
        is_active (bool): Статус активності облікового запису.
    """

    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    is_active: bool


class UserCreate(UserBase):
    """Схема для реєстрації нового користувача.

    Розширює ``UserBase`` полем пароля у відкритому вигляді.
    Пароль хешується на рівні моделі перед збереженням у БД.

    Attributes:
        password (str): Пароль у відкритому вигляді. Мінімум 8 символів.
    """

    password: Annotated[str, Field(min_length=8)]


class UserLogin(BaseModel):
    """Схема для автентифікації користувача через форму логіну.

    Attributes:
        name (str): Ім'я користувача (логін).
        password (str): Пароль у відкритому вигляді.
    """

    name: str
    password: str


class Token(BaseModel):
    """Схема відповіді після успішної автентифікації.

    Повертається ендпоінтом ``POST /users/login``.

    Attributes:
        access_token (str): JWT-токен для авторизації наступних запитів.
            Передається у заголовку ``Authorization: Bearer <token>``.
        token_type (str): Тип токена. Завжди ``"bearer"``.
    """

    access_token: str
    token_type: str = "bearer"  # noqa: S105


class TokenData(BaseModel):
    """Схема для зберігання даних, декодованих із JWT-токена.

    Використовується всередині ``get_current_user`` для отримання
    імені користувача після декодування токена.

    Attributes:
        username (str | None): Ім'я користувача з поля ``sub`` токена.
            ``None``, якщо поле відсутнє або токен некоректний.
    """

    username: str | None = None
