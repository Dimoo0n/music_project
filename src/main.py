from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from src.api import api_router
from src.database import create_tables, drop_all


@asynccontextmanager
async def lifespan(app: FastAPI):
    await drop_all()
    print("Очищено")
    await create_tables()
    print("Добавлено")
    yield


app = FastAPI()  # (lifespan=lifespan)

app.include_router(api_router, prefix="/api")


if __name__ == "__main__":
    uvicorn.run("main:app", reload=True)
