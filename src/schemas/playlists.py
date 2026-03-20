from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.songs import SongRead


class PlaylistBase(BaseModel):
    """Базова схема з полями, спільними для всіх операцій над плейлистами.

    Attributes:
        name (str): Назва плейлиста. Максимум 100 символів.
        is_public (bool): Видимість плейлиста. ``True`` — публічний,
            ``False`` — приватний. За замовчуванням ``True``.
        img_url (str | None): URL обкладинки плейлиста. Необов'язкове поле,
            максимум 200 символів.
        description (str | None): Опис плейлиста. Необов'язкове поле,
            максимум 200 символів.
    """

    name: Annotated[str, Field(max_length=100)]
    is_public: bool = True
    img_url: Annotated[str | None, Field(max_length=200)] = None
    description: Annotated[str | None, Field(max_length=200)] = None


class PlaylistCreate(PlaylistBase):
    """Схема для створення нового плейлиста (POST /playlists/create).

    Успадковує всі поля від ``PlaylistBase``. Власник плейлиста
    визначається автоматично з JWT-токена — явно передавати
    ``user_id`` не потрібно.
    """

    pass


class PlaylistUpdate(BaseModel):
    """Схема часткового оновлення плейлиста (PUT /playlists/{id}).

    Усі поля необов'язкові — оновлюються лише передані значення.

    Attributes:
        name (str | None): Нова назва плейлиста. Максимум 100 символів.
        is_public (bool | None): Новий статус видимості.
        img_url (str | None): Новий URL обкладинки. Максимум 200 символів.
        description (str | None): Новий опис. Максимум 200 символів.
    """

    name: Annotated[str, Field(max_length=100)] = None
    is_public: bool | None = None
    img_url: Annotated[str | None, Field(max_length=200)] = None
    description: Annotated[str | None, Field(max_length=200)] = None


class PlaylistRead(PlaylistBase):
    """Схема для серіалізації плейлиста у відповіді API.

    Розширює ``PlaylistBase`` полями, що генеруються на стороні сервера.
    Підтримує ORM-режим через ``from_attributes=True``.

    Attributes:
        id (int): Унікальний ідентифікатор плейлиста.
        created_at (datetime): Дата та час створення плейлиста.
        user_id (int): Ідентифікатор власника плейлиста.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    user_id: int


class PlaylistAddSong(BaseModel):
    """Схема для додавання пісні до плейлиста (POST /playlists/{id}/songs).

    Attributes:
        song_id (int): Ідентифікатор пісні, яку потрібно додати.
    """

    song_id: int


class PlaylistWithSongs(PlaylistRead):
    """Розширена схема плейлиста з повним списком пісень.

    Використовується у відповідях ендпоінтів додавання/видалення пісень,
    де клієнту потрібно бачити актуальний склад плейлиста.

    Attributes:
        songs (list[SongRead]): Список пісень у плейлисті.
            Порожній список ``[]``, якщо плейлист не містить пісень.
    """

    songs: list["SongRead"] = []

    model_config = ConfigDict(from_attributes=True)


class PlaylistRemoveSong(BaseModel):
    """Схема для видалення пісні з плейлиста.

    Attributes:
        song_id (int): Ідентифікатор пісні, яку потрібно видалити.
    """

    song_id: int


PlaylistWithSongs.model_rebuild()
