from datetime import datetime, timezone
from typing import List, TYPE_CHECKING

from sqlalchemy import String, Boolean, DateTime, ForeignKey, Column, Table, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Model

if TYPE_CHECKING:
    from src.models import UsersModel, SongsModel


class PlaylistsModel(Model):
    __tablename__ = 'playlists'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    img_url: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(String(200))

    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    user: Mapped["UsersModel"] = relationship(back_populates='playlists')

    songs: Mapped[List["SongsModel"]] = relationship(
        secondary='playlists_songs',
        back_populates='playlists'
    )
    liked_by: Mapped[List["UsersModel"]] = relationship(
        secondary="playlists_users_liked",
        back_populates="playlists_users_liked")

playlists_songs = Table(
    "playlists_songs",
    Model.metadata,
    Column("playlist_id", ForeignKey("playlists.id"), primary_key=True),
    Column("song_id", ForeignKey("songs.id"), primary_key=True),
)