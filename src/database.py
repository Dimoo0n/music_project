from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base, DeclarativeBase

from src.config import settings

engine = create_async_engine(settings.db_url, echo=settings.db_echo)
new_async_session_maker = async_sessionmaker(engine, expire_on_commit=False)

class Model(DeclarativeBase):
    pass

#Base = declarative_base()

async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Model.metadata.create_all)

async def drop_all():
    async with engine.begin() as conn:
        await conn.run_sync(Model.metadata.drop_all)

async def get_db():
    async with new_async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


# async def init_db():
#     async with engine.begin() as conn:
#         await conn.run_sync(Base.metadata.create_all)