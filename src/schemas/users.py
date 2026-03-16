from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class GenderBase(BaseModel):
    gender: Annotated[str, Field(max_length=50)]


class CountryBase(BaseModel):
    country: Annotated[str, Field(max_length=100)]


class AlbumTypeBase(BaseModel):
    album_type: Annotated[str, Field(max_length=20)]


class UserBase(BaseModel):
    name: Annotated[str, Field(min_length=3, max_length=100)]
    email: EmailStr
    date_of_birth: date
    img_url: Annotated[str | None, Field(max_length=200)] = None
    gender_name: Annotated[str, Field(max_length=50)]
    country_name: Annotated[str, Field(max_length=100)]

    @field_validator("date_of_birth")
    @classmethod
    def check_age(cls, value: date) -> date:
        today = date.today()
        if value >= today:
            raise ValueError("Birthday cannot be in future")
        age = (today - value).days // 365
        if age < 13:
            raise ValueError("Registration allowed only greater 13 years old")
        return value


class UserUpdate(BaseModel):
    name: Annotated[str | None, Field(max_length=50)] = None
    email: Annotated[EmailStr | None, Field(max_length=200)] = None
    img_url: Annotated[str | None, Field(max_length=200)] = None

    gender_name: Annotated[str | None, Field(max_length=50)] = None
    country_name: Annotated[str | None, Field(max_length=100)] = None


class UserRead(UserBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    is_active: bool


class UserCreate(UserBase):
    password: Annotated[str, Field(min_length=8)]


class UserLogin(BaseModel):
    name: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer" # noqa: S105


class TokenData(BaseModel):
    username: str | None = None
