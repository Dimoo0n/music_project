from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Model

if TYPE_CHECKING:
    from src.models.songs import SongsModel
    from src.models.users import UsersModel


class AlbumsModel(Model):
    """ORM-модель музичного альбому.

    Зберігає метадані альбому та керує зв'язками з піснями, власником
    і користувачами, що вподобали альбом.

    Тип альбому обчислюється динамічно через property ``album_type``
    на основі кількості пісень у ньому.

    Attributes:
        id (int): Унікальний ідентифікатор (PK, автоінкремент).
        name (str): Назва альбому. Максимум 100 символів.
        img_url (str | None): URL обкладинки альбому. Необов'язкове поле.
        created_at (datetime): Дата та час створення. Встановлюється
            автоматично через ``func.now()``.
        user_id (int): FK → ``users.id`` з ON DELETE CASCADE.
            Визначає виконавця (власника) альбому.
        user (UsersModel): Зв'язок Many-to-One з таблицею користувачів.
        songs (list[SongsModel]): Пісні в альбомі. Зв'язок One-to-Many,
            завантажується через ``selectin``. При видаленні альбому
            всі пісні видаляються каскадно.
        liked_by (list[UsersModel]): Користувачі, що вподобали альбом.
            Many-to-Many через таблицю ``albums_users_liked``.
    """

    __tablename__ = "albums"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    img_url: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user: Mapped["UsersModel"] = relationship(back_populates="albums")

    songs: Mapped[list["SongsModel"]] = relationship(
        back_populates="album", cascade="all, delete-orphan", lazy="selectin"
    )

    liked_by: Mapped[list["UsersModel"]] = relationship(
        secondary="albums_users_liked", back_populates="albums_users_liked"
    )

    @property
    def album_type(self) -> str:
        """Визначає тип альбому на основі кількості пісень.

        Обчислювана властивість — не зберігається в БД. Використовується
        у схемі ``AlbumRead`` для серіалізації відповіді API.

        Логіка класифікації:
            - 0–1 пісень → ``"Single"``
            - 2–5 пісень → ``"Mini-Album"``
            - 6+ пісень  → ``"Album"``

        Returns:
            str: Рядок із типом альбому: ``"Single"``, ``"Mini-Album"``
                або ``"Album"``.
        """
        len_songs = len(self.songs)
        if len_songs <= 1:
            return "Single"
        elif len_songs < 6:
            return "Mini-Album"
        else:
            return "Album"
