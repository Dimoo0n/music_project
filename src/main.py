from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from src.api import api_router
from src.database import create_tables, drop_all


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Контекстний менеджер життєвого циклу FastAPI-застосунку.

    Виконується при старті та завершенні застосунку. Використовується
    для ініціалізації та очищення ресурсів (БД, кешу тощо).

    При запуску:
        1. Видаляє всі таблиці (``drop_all``).
        2. Створює всі таблиці заново (``create_tables``).

    .. warning::
        Поточна реалізація скидає БД при кожному перезапуску.
        Використовувати лише в режимі розробки.

    Args:
        app (FastAPI): Екземпляр FastAPI-застосунку, переданий фреймворком
            автоматично.

    Yields:
        None: Передає керування застосунку на час його роботи.
    """
    await drop_all()
    print("Очищено")
    await create_tables()
    print("Добавлено")
    yield


app = FastAPI()  # (lifespan=lifespan)

app.include_router(api_router, prefix="/api")


if __name__ == "__main__":
    uvicorn.run("main:app", reload=True)
