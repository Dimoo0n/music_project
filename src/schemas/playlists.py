from datetime import date, datetime
from typing import Optional, List, Annotated
from pydantic import BaseModel, Field, ConfigDict

from src.schemas.songs import SongRead


class PlaylistBase(BaseModel):
    name: Annotated[str, Field(max_length=100)]
    is_public: bool = True
    img_url: Annotated[str | None, Field(max_length=200)] = None
    description: Annotated[str | None, Field(max_length=200)] = None


class PlaylistCreate(PlaylistBase):
    pass


class PlaylistUpdate(BaseModel):
    name: Annotated[str,Field(max_length=100)] = None
    is_public: bool | None = None
    img_url: Annotated[str | None, Field(max_length=200)] = None
    description: Annotated[str | None, Field(max_length=200)] = None


class PlaylistRead(PlaylistBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    user_id: int


class PlaylistAddSong(BaseModel):
    song_id: int


class PlaylistWithSongs(PlaylistRead):
    songs: List['SongRead'] = []

    model_config = ConfigDict(from_attributes=True)


class PlaylistRemoveSong(BaseModel):
    song_id: int

PlaylistWithSongs.model_rebuild()