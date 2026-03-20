from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Налаштування застосунку, що зчитуються з файлу .env.

    Використовує pydantic-settings для автоматичного зчитування
    змінних середовища та валідації їхніх типів.

    Attributes:
        db_url (str): URL підключення до бази даних.
            Приклад: ``sqlite+aiosqlite:///./db.sqlite3``
        db_echo (bool): Якщо ``True`` — SQLAlchemy виводить усі SQL-запити
            у консоль. За замовчуванням ``True``.
        SECRET_KEY (str): Секретний ключ для підпису JWT-токенів.
            Повинен бути довгим та унікальним рядком.
        ALGORITHM (str): Алгоритм підпису JWT. За замовчуванням ``"HS256"``.
        ACCESS_TOKEN_EXPIRE_MINUTES (int): Час життя access-токена у хвилинах.
            За замовчуванням ``30``.
    """

    model_config = SettingsConfigDict(env_file=".env")

    db_url: str
    db_echo: bool = True

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30


settings = Settings()
