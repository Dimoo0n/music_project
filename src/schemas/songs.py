from datetime import date, datetime
from typing import Optional, Annotated
from pydantic import BaseModel, Field, ConfigDict


class SongBase(BaseModel):
    name: Annotated[str, Field(max_length=100)]
    audio_url: Annotated[str, Field(max_length=200)]
    duration: int # seconds


class SongCreate(SongBase):
    album_id: int


class SongRead(SongBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    album_id: int
    listeners_count: int
    img_url: str | None = None