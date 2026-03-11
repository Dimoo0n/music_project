from datetime import datetime, timezone
from typing import List, TYPE_CHECKING

from sqlalchemy import String, ForeignKey, DateTime, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database import Model

if TYPE_CHECKING:
    from src.models import PlaylistsModel, AlbumsModel


class SongsModel(Model):
    __tablename__ = 'songs'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    duration: Mapped[int] = mapped_column(Integer)# seconds
    listeners_count: Mapped[int] = mapped_column(Integer)
    audio_url: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())


    album_id: Mapped[int] = mapped_column(ForeignKey("albums.id", ondelete="CASCADE"))
    album: Mapped["AlbumsModel"] = relationship(back_populates="songs", lazy="selectin")

    playlists: Mapped[List["PlaylistsModel"]] = relationship(
        secondary="playlists_songs",
        back_populates="songs")

    @property
    def img_url(self) -> str | None:
        if self.album.img_url is None:
            return None
        return self.album.img_url
