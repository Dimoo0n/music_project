from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class AlbumBase(BaseModel):
    name: Annotated[str, Field(max_length=100)]
    img_url: Annotated[str | None, Field(max_length=200)] = None


class AlbumCreate(AlbumBase):
    pass


class AlbumUpdate(BaseModel):
    name: Annotated[str | None, Field(max_length=100)] = None
    img_url: Annotated[str | None, Field(max_length=200)] = None


class AlbumRead(AlbumBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    user_id: int
    album_type: str
