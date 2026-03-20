from datetime import date, datetime
from typing import TYPE_CHECKING

from passlib.context import CryptContext
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Model

if TYPE_CHECKING:
    from src.models import AlbumsModel, PlaylistsModel

password_hash = CryptContext(schemes=["bcrypt"], deprecated="auto")


class GendersModel(Model):
    """ORM-модель довідника статей користувачів.

    Зберігає допустимі значення статі (наприклад, "Male", "Female", "Other").
    Використовується як зовнішній ключ у таблиці ``users``.

    Attributes:
        gender (str): Назва статі — первинний ключ. Максимум 50 символів.
        users (list[UsersModel]): Список користувачів із цією статтю.
    """

    __tablename__ = "genders"

    gender: Mapped[str] = mapped_column(String(50), primary_key=True)
    users: Mapped[list["UsersModel"]] = relationship(back_populates="gender")


class CountriesModel(Model):
    """ORM-модель довідника країн.

    Зберігає допустимі назви країн, що використовуються при реєстрації
    користувачів.

    Attributes:
        country (str): Назва країни — первинний ключ. Максимум 100 символів.
        users (list[UsersModel]): Список користувачів з цієї країни.
    """

    __tablename__ = "countries"

    country: Mapped[str] = mapped_column(String(100), primary_key=True)
    users: Mapped[list["UsersModel"]] = relationship(back_populates="country")


class UsersModel(Model):
    """ORM-модель користувача системи.

    Центральна сутність застосунку. Зберігає облікові дані, профільну
    інформацію та зв'язки з контентом (альбоми, плейлисти, вподобання).

    Attributes:
        id (int): Унікальний ідентифікатор (PK, автоінкремент).
        name (str): Ім'я користувача (логін). Максимум 50 символів.
        email (str): Унікальна електронна адреса. Максимум 200 символів.
        date_of_birth (date): Дата народження. Використовується для
            перевірки мінімального віку при реєстрації (13+ років).
        hashed_password (str): Хешований пароль (bcrypt). Максимум 300 символів.
        created_at (datetime): Дата та час реєстрації. Встановлюється
            автоматично через ``func.now()``.
        is_active (bool): Статус активності облікового запису.
            За замовчуванням ``True``.
        img_url (str | None): URL аватара користувача. Необов'язкове поле.
        gender_name (str | None): FK → ``genders.gender`` з ON DELETE SET NULL.
        country_name (str | None): FK → ``countries.country`` з ON DELETE SET NULL.
        gender (GendersModel | None): Зв'язок Many-to-One з таблицею статей.
        country (CountriesModel | None): Зв'язок Many-to-One з таблицею країн.
        albums (list[AlbumsModel]): Альбоми, створені цим користувачем.
        playlists (list[PlaylistsModel]): Плейлисти, створені цим користувачем.
        albums_users_liked (list[AlbumsModel]): Вподобані альбоми.
            Many-to-Many через таблицю ``albums_users_liked``.
        playlists_users_liked (list[PlaylistsModel]): Вподобані плейлисти.
            Many-to-Many через таблицю ``playlists_users_liked``.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    date_of_birth: Mapped[date] = mapped_column(Date)
    hashed_password: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    img_url: Mapped[str | None] = mapped_column(String(200))

    gender_name: Mapped[str | None] = mapped_column(
        ForeignKey("genders.gender", ondelete="SET NULL")
    )
    country_name: Mapped[str | None] = mapped_column(
        ForeignKey("countries.country", ondelete="SET NULL")
    )
    gender: Mapped[GendersModel | None] = relationship(back_populates="users")
    country: Mapped[CountriesModel | None] = relationship(back_populates="users")

    albums: Mapped[list["AlbumsModel"]] = relationship(back_populates="user")
    playlists: Mapped[list["PlaylistsModel"]] = relationship(back_populates="user")

    albums_users_liked: Mapped[list["AlbumsModel"]] = relationship(
        secondary="albums_users_liked", back_populates="liked_by"
    )
    playlists_users_liked: Mapped[list["PlaylistsModel"]] = relationship(
        secondary="playlists_users_liked", back_populates="liked_by"
    )

    def verify_password(self, plain_password: str) -> bool:
        """Перевіряє відповідність пароля збереженому хешу.

        Використовує алгоритм bcrypt через ``passlib.CryptContext``.

        Args:
            plain_password (str): Пароль у відкритому вигляді, наданий
                користувачем під час автентифікації.

        Returns:
            bool: ``True``, якщо пароль відповідає хешу; ``False`` — інакше.
        """
        return password_hash.verify(plain_password, self.hashed_password)

    @staticmethod
    def get_password_hash(password: str) -> str:
        """Хешує пароль алгоритмом bcrypt.

        Статичний метод — не потребує екземпляра класу. Викликається
        перед збереженням нового пароля в БД.

        Args:
            password (str): Пароль у відкритому вигляді.

        Returns:
            str: Bcrypt-хеш пароля, готовий до збереження у полі
                ``hashed_password``.
        """
        return password_hash.hash(password)
