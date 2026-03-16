from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.auth import create_access_token, get_current_active_user
from src.database import get_db
from src.models import UsersModel
from src.schemas.users import Token, UserCreate, UserRead, UserUpdate

router = APIRouter()


@router.get("/", response_model=list[UserRead])
async def get_users(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
):

    result = await db.execute(select(UsersModel).offset(skip).limit(limit))
    users = result.scalars().all()
    return users


@router.get("/{user_id}", response_model=UserRead)
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(UsersModel).where(UsersModel.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return user


@router.post("/register/", response_model=UserRead)
async def register_user(user_data: UserCreate, db: AsyncSession = Depends(get_db)):

    find_email_in_db = await db.execute(
        select(UsersModel).where(UsersModel.email == user_data.email)
    )
    res_email = find_email_in_db.scalar_one_or_none()

    if res_email:
        raise HTTPException(status_code=404, detail="Email already exist")

    new_user = UsersModel(
        name=user_data.name,
        email=user_data.email,
        date_of_birth=user_data.date_of_birth,
        gender_name=user_data.gender_name,
        country_name=user_data.country_name,
        hashed_password=UsersModel.get_password_hash(user_data.password),
    )

    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    return new_user


@router.post("/login", response_model=Token)
async def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(UsersModel).where(UsersModel.name == form_data.username)
    )
    user = result.scalar_one_or_none()

    if not user or not user.verify_password(form_data.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": user.name})
    return {"access_token": access_token, "token_type": "bearer"}


@router.put("/me", response_model=UserRead)
async def update_current_user(
    user_update: UserUpdate,
    current_user: UsersModel = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Update current user information"""
    if user_update.name is not None:
        current_user.name = user_update.name
    if user_update.email is not None:
        # Check if email is already taken
        result = await db.execute(
            select(UsersModel).where(
                UsersModel.email == user_update.email, UsersModel.id != current_user.id
            )
        )
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )
        current_user.email = user_update.email
    if user_update.img_url is not None:
        current_user.img_url = user_update.img_url
    if user_update.gender_name is not None:
        current_user.gender_name = user_update.gender_name
    if user_update.country_name is not None:
        current_user.country_name = user_update.country_name

    await db.commit()
    await db.refresh(current_user)

    return current_user
