from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class SongBase(BaseModel):
    """Базова схема з полями, спільними для всіх операцій над піснями.

    Ієрархія схем:
        SongBase → SongCreate  (POST /songs)
                 → SongRead    (GET відповіді)

    Attributes:
        name (str): Назва пісні. Мінімум 1, максимум 100 символів.
        audio_url (str): URL до аудіофайлу. Максимум 200 символів.
        duration (int): Тривалість у секундах. Має бути більше 0.
            Обмеження ``gt=0`` відхиляє значення 0 та від'ємні числа.
    """

    name: Annotated[str, Field(min_length=1, max_length=100)]
    audio_url: Annotated[str, Field(max_length=200)]
    duration: Annotated[int, Field(gt=0)]  # seconds


class SongCreate(SongBase):
    """Схема для створення нової пісні (POST /songs).

    Розширює ``SongBase`` обов'язковим посиланням на альбом.
    Пісня може бути додана лише до альбому, що належить поточному користувачу.

    Attributes:
        album_id (int): Ідентифікатор альбому, до якого додається пісня.
    """

    album_id: int


class SongRead(SongBase):
    """Схема для серіалізації пісні у відповіді API.

    Розширює ``SongBase`` полями, що генеруються на стороні сервера.
    Підтримує ORM-режим через ``from_attributes=True``.

    Attributes:
        id (int): Унікальний ідентифікатор пісні.
        created_at (datetime): Дата та час додавання пісні.
        album_id (int): Ідентифікатор альбому, до якого належить пісня.
        listeners_count (int): Кількість прослуховувань пісні.
        img_url (str | None): URL обкладинки, успадкованої від альбому.
            ``None``, якщо альбом не має обкладинки.
    """

    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    album_id: int
    listeners_count: int
    img_url: str | None = None
