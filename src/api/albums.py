from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_, delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.auth import get_current_active_user
from src.database import get_db
from src.models import AlbumsModel, UsersModel, albums_users_liked
from src.schemas.albums import AlbumCreate, AlbumRead, AlbumUpdate

router = APIRouter()


@router.post("/", response_model=AlbumRead, status_code=status.HTTP_201_CREATED)
async def create_album(
    album_data: AlbumCreate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new album"""
    new_album = AlbumsModel(
        name=album_data.name,
        img_url=album_data.img_url,
        user_id=current_user.id,
    )

    db.add(new_album)
    await db.commit()
    await db.refresh(new_album)

    return new_album


@router.put("/{album_id}", response_model=AlbumRead)
async def update_album(
    album_id: int,
    album_update: AlbumUpdate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Update album"""
    result = await db.execute(select(AlbumsModel).where(AlbumsModel.id == album_id))
    album = result.scalar_one_or_none()

    if not album:
        raise HTTPException(status_code=404, detail="Album not found")

    # Check if user is the album artist
    if album.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this album",
        )

    # Update fields
    if album_update.name is not None:
        album.name = album_update.name
    if album_update.img_url is not None:
        album.img_url = album_update.img_url

    await db.commit()
    await db.refresh(album)

    return album


@router.delete("/{album_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_album(
    album_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete album"""
    result = await db.execute(select(AlbumsModel).where(AlbumsModel.id == album_id))
    album = result.scalar_one_or_none()

    if not album:
        raise HTTPException(status_code=404, detail="Album not found")

    # Check if user is the album artist
    if album.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this album",
        )

    await db.delete(album)
    await db.commit()

    return None


@router.get("/", response_model=list[AlbumRead])
async def get_all_albums(
    db: AsyncSession = Depends(get_db), skip: int = 0, limit: int = 100
):
    result = await db.execute(
        select(AlbumsModel)
        .options(selectinload(AlbumsModel.songs))
        .offset(skip)
        .limit(limit)
    )
    albums = result.scalars().all()
    return albums


@router.get("/{album_id}", response_model=AlbumRead)
async def get_album_id(album_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AlbumsModel)
        .options(selectinload(AlbumsModel.songs))
        .where(AlbumsModel.id == album_id)
    )
    album = result.scalar_one_or_none()
    if not album:
        raise HTTPException(status_code=404, detail="Album not found")

    return album


@router.get("/user_albums/{user_id}", response_model=list[AlbumRead])
async def get_albums_by_user_id(
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AlbumsModel)
        .options(selectinload(AlbumsModel.songs))
        .where(AlbumsModel.user_id == current_user.id)
    )
    albums = result.scalars().all()
    return albums


@router.post("/liked/{album_id}")
async def like_albums(
    album_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(AlbumsModel).where(AlbumsModel.id == album_id))
    album = result.scalar_one_or_none()

    if not album:
        raise HTTPException(status_code=404, detail="Album not found")

    if album.user_id == current_user.id:
        raise HTTPException(status_code=403, detail="Cannot like own album")

    existing = await db.execute(
        select(albums_users_liked).where(
            and_(
                albums_users_liked.c.user_id == current_user.id,
                albums_users_liked.c.albums_id == album_id,
            )
        )
    )

    if existing.scalar_one_or_none() is None:
        await db.execute(
            insert(albums_users_liked).values(
                user_id=current_user.id,
                albums_id=album_id,
            )
        )

    await db.commit()

    return {"liked": True}


@router.delete("/liked/{album_id}")
async def unlike_albums(
    album_id: int,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(albums_users_liked).where(
            and_(
                albums_users_liked.c.user_id == current_user.id,
                albums_users_liked.c.albums_id == album_id,
            )
        )
    )
    if result.scalar_one_or_none() is None:
        return {"liked": False}

    await db.execute(
        delete(albums_users_liked).where(
            and_(
                albums_users_liked.c.user_id == current_user.id,
                albums_users_liked.c.albums_id == album_id,
            )
        )
    )
    await db.commit()

    return {"liked": False}


@router.get("/liked/my")
async def my_liked_albums_all(
    skip: int = 0,
    limit: int = 100,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AlbumsModel)
        .join(UsersModel.albums_users_liked)
        .where(UsersModel.id == current_user.id)
    )
    return result.scalars().all()
