from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class AlbumBase(BaseModel):
    """Базова схема з полями, спільними для всіх операцій над альбомами.

    Attributes:
        name (str): Назва альбому. Максимум 100 символів.
        img_url (str | None): URL обкладинки альбому. Необов'язкове поле,
            максимум 200 символів.
    """

    name: Annotated[str, Field(max_length=100)]
    img_url: Annotated[str | None, Field(max_length=200)] = None


class AlbumCreate(AlbumBase):
    """Схема для створення нового альбому (POST /albums).

    Успадковує всі поля від ``AlbumBase``. Власник альбому визначається
    автоматично з JWT-токена поточного користувача — явно передавати
    ``user_id`` не потрібно.
    """

    pass


class AlbumUpdate(BaseModel):
    """Схема часткового оновлення альбому (PUT /albums/{id}).

    Усі поля необов'язкові — оновлюються лише передані значення.

    Attributes:
        name (str | None): Нова назва альбому. Максимум 100 символів.
        img_url (str | None): Новий URL обкладинки. Максимум 200 символів.
    """

    name: Annotated[str | None, Field(max_length=100)] = None
    img_url: Annotated[str | None, Field(max_length=200)] = None


class AlbumRead(AlbumBase):
    """Схема для серіалізації альбому у відповіді API.

    Розширює ``AlbumBase`` полями, що генеруються на стороні сервера.
    Підтримує ORM-режим через ``from_attributes=True``.

    Attributes:
        id (int): Унікальний ідентифікатор альбому.
        created_at (datetime): Дата та час створення альбому.
        user_id (int): Ідентифікатор власника (виконавця) альбому.
        album_type (str): Обчислений тип альбому: ``"Single"``,
            ``"Mini-Album"`` або ``"Album"``. Береться з property моделі.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    user_id: int
    album_type: str
