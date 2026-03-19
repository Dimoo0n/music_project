from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class SongBase(BaseModel):
    """
    Базова схема з полями, спільними для всіх операцій над піснями.

    Ієрархія схем:
        SongBase → SongCreate  (POST /songs)
                 → SongRead    (GET відповіді)

    Attributes:
        name (str): Назва пісні. Мінімум 1, максимум 100 символів.
        audio_url (str): URL до аудіофайлу.
        duration (int): Тривалість у секундах. Має бути > 0.
            Обмеження gt=0 відхиляє значення 0 та від'ємні числа.

    """

    name: Annotated[str, Field(min_length=1, max_length=100)]
    audio_url: Annotated[str, Field(max_length=200)]
    duration: Annotated[int, Field(gt=0)]  # seconds


class SongCreate(SongBase):
    album_id: int


class SongRead(SongBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    album_id: int
    listeners_count: int
    img_url: str | None = None
