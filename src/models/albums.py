from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Model

if TYPE_CHECKING:
    from src.models.songs import SongsModel
    from src.models.users import UsersModel


class AlbumsModel(Model):
    __tablename__ = 'albums'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    img_url: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id",
                                                    ondelete="CASCADE"))
    user: Mapped["UsersModel"] = relationship(back_populates="albums")

    songs: Mapped[list["SongsModel"]] = relationship(back_populates="album",
                                                     cascade="all, delete-orphan",
                                                     lazy="selectin")

    liked_by: Mapped[list["UsersModel"]] = relationship(
        secondary="albums_users_liked",
        back_populates="albums_users_liked")

    @property
    def album_type(self) -> str:
        len_songs = len(self.songs)
        if len_songs <= 1:
            return "Single"
        elif len_songs < 6:
            return "Mini-Album"
        else:
            return "Album"


