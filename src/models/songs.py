from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Model

if TYPE_CHECKING:
    from src.models import AlbumsModel, PlaylistsModel


class SongsModel(Model):
    """ORM-модель пісні — центральна сутність системи.

    Зберігає метадані аудіотреку: назву, тривалість, посилання на файл
    та асоціацію з альбомом і виконавцем.

    Зв'язки з іншими сутностями:
        - Пісня належить одному альбому (Many-to-One → Album).
        - Пісня може бути у багатьох плейлистах (Many-to-Many → Playlist).

    Attributes:
        id (int): Унікальний ідентифікатор (PK, автоінкремент).
        name (str): Назва пісні. Максимум 100 символів.
        duration (int): Тривалість у секундах.
        listeners_count (int): Загальна кількість прослуховувань пісні.
        audio_url (str): URL до аудіофайлу у хмарному сховищі.
            Максимум 200 символів.
        created_at (datetime): Час створення запису. Заповнюється
            автоматично через ``func.now()``.
        album_id (int): FK → ``albums.id`` з ON DELETE CASCADE.
            При видаленні альбому всі його пісні видаляються.
        album (AlbumsModel): Зв'язок Many-to-One з альбомом.
            Завантажується через ``selectin``.
        playlists (list[PlaylistsModel]): Плейлисти, до яких входить пісня.
            Many-to-Many через таблицю ``playlists_songs``.
    """

    __tablename__ = "songs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    duration: Mapped[int] = mapped_column(Integer)  # seconds
    listeners_count: Mapped[int] = mapped_column(Integer)
    audio_url: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    album_id: Mapped[int] = mapped_column(ForeignKey("albums.id", ondelete="CASCADE"))
    album: Mapped["AlbumsModel"] = relationship(back_populates="songs", lazy="selectin")

    playlists: Mapped[list["PlaylistsModel"]] = relationship(
        secondary="playlists_songs", back_populates="songs"
    )

    @property
    def img_url(self) -> str | None:
        """Повертає URL обкладинки пісні, успадкований від альбому.

        Оскільки пісні не мають власної обкладинки, зображення береться
        з пов'язаного альбому. Якщо альбом не має обкладинки — повертає ``None``.

        Returns:
            str | None: URL обкладинки альбому або ``None``, якщо
                обкладинка альбому не задана.
        """
        if self.album.img_url is None:
            return None
        return self.album.img_url
