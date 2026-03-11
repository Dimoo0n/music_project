from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, ForeignKey, Date, Boolean, Table, Column, DateTime, func
from datetime import date, datetime, timezone
from typing import List, TYPE_CHECKING
from src.database import Model

from passlib.context import CryptContext

if TYPE_CHECKING:
    from src.models import AlbumsModel, PlaylistsModel

password_hash = CryptContext(schemes=["bcrypt"], deprecated="auto")

class GendersModel(Model):
    __tablename__ = 'genders'

    gender: Mapped[str] = mapped_column(String(50), primary_key=True)
    users: Mapped[List["UsersModel"]] = relationship(back_populates = "gender")


class CountriesModel(Model):
    __tablename__ = 'countries'

    country: Mapped[str] = mapped_column(String(100), primary_key=True)
    users: Mapped[List["UsersModel"]] = relationship(back_populates="country")


# class AlbumTypesModel(Model):
#     __tablename__ = 'album_types'
#
#     album_type: Mapped[str] = mapped_column(String(20), primary_key=True)
#     albums: Mapped[List["AlbumsModel"]] = relationship(back_populates="album_type")

class UsersModel(Model):
    __tablename__ = 'users'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    date_of_birth: Mapped[date] = mapped_column(Date)
    hashed_password: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    img_url: Mapped[str | None] = mapped_column(String(200))

    gender_name: Mapped[str | None] = mapped_column(ForeignKey('genders.gender', ondelete="SET NULL"))
    country_name: Mapped[str | None] = mapped_column(ForeignKey('countries.country', ondelete='SET NULL'))
    gender: Mapped[GendersModel | None] = relationship(back_populates='users')
    country: Mapped[CountriesModel | None] = relationship(back_populates='users')

    albums: Mapped[List["AlbumsModel"]] = relationship(back_populates='user')
    playlists: Mapped[List["PlaylistsModel"]] = relationship(back_populates='user')

    albums_users_liked: Mapped[List["AlbumsModel"]] = relationship(
        secondary='albums_users_liked',
        back_populates='liked_by'
    )
    playlists_users_liked: Mapped[List["PlaylistsModel"]] = relationship(
        secondary='playlists_users_liked',
        back_populates='liked_by'
    )

    def verify_password(self, plain_password: str) -> bool:
        return password_hash.verify(plain_password, self.hashed_password)

    @staticmethod
    def get_password_hash(password: str) -> str:
        return password_hash.hash(password)
