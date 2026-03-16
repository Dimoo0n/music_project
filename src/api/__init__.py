from fastapi import APIRouter

from .albums import router as albums_router
from .playlists import router as playlists_router
from .songs import router as songs_router
from .users import router as users_router

# Create main API router
api_router = APIRouter()

# Include all routers
api_router.include_router(users_router, prefix="/users", tags=["users"])
api_router.include_router(albums_router, prefix="/albums", tags=["albums"])
api_router.include_router(songs_router, prefix="/songs", tags=["songs"])
api_router.include_router(playlists_router, prefix="/playlists", tags=["playlists"])

__all__ = ['api_router']
