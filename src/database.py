from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from src.config import settings

engine = create_async_engine(settings.db_url, echo=settings.db_echo)
new_async_session_maker = async_sessionmaker(engine, expire_on_commit=False)


class Model(DeclarativeBase):
    """Базовий клас для всіх ORM-моделей проєкту.

    Усі таблиці бази даних успадковують цей клас, що дозволяє SQLAlchemy
    автоматично реєструвати їх у метаданих і керувати схемою БД.
    """


async def create_tables() -> None:
    """Створює всі таблиці в базі даних на основі зареєстрованих моделей.

    Використовує ``Model.metadata.create_all`` у рамках асинхронного
    з'єднання. Якщо таблиці вже існують — пропускає їх (``CREATE IF NOT EXISTS``).

    Returns:
        None

    Raises:
        sqlalchemy.exc.SQLAlchemyError: У разі помилки підключення до БД
            або некоректної схеми моделей.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Model.metadata.create_all)


async def drop_all() -> None:
    """Видаляє всі таблиці з бази даних.

    Використовується під час розробки для скидання схеми БД перед
    повторною ініціалізацією. Не застосовувати у продакшені.

    Returns:
        None

    Raises:
        sqlalchemy.exc.SQLAlchemyError: У разі помилки підключення до БД.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Model.metadata.drop_all)


async def get_db():
    """FastAPI-залежність для отримання асинхронної сесії бази даних.

    Відкриває нову сесію перед кожним запитом і гарантовано закриває її
    після завершення — навіть якщо виникла виняткова ситуація.

    Yields:
        AsyncSession: Активна асинхронна сесія SQLAlchemy для виконання
            запитів у межах одного HTTP-запиту.

    Raises:
        sqlalchemy.exc.SQLAlchemyError: Якщо не вдається відкрити сесію
            або з'єднання з БД недоступне.

    Example:
        Використання як FastAPI-залежність у роутері::

            @router.get("/items")
            async def get_items(db: AsyncSession = Depends(get_db)):
                result = await db.execute(select(ItemModel))
                return result.scalars().all()
    """
    async with new_async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()
