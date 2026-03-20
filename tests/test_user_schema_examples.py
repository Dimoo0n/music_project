from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from src.schemas.users import UserCreate


def test_user_create_valid_example():
    """валідна реєстрація користувача."""
    user = UserCreate(
        name="music_fan",
        email="music_fan@example.com",
        date_of_birth=date.today() - timedelta(days=365 * 20),
        img_url="https://example.com/avatar.png",
        gender_name="Male",
        country_name="Ukraine",
        password="strong-password",
    )

    assert user.name == "music_fan"
    assert user.password == "strong-password"


def test_user_create_future_birthdate_is_rejected():
    """дата народження у майбутньому блокує реєстрацію."""
    with pytest.raises(ValidationError):
        UserCreate(
            name="future_user",
            email="future@example.com",
            date_of_birth=date.today() + timedelta(days=1),
            img_url=None,
            gender_name="Female",
            country_name="Ukraine",
            password="strong-password",
        )


def test_user_create_too_young_is_rejected():
    """вік користувача менше 13 років блокує реєстрацію."""
    with pytest.raises(ValidationError):
        UserCreate(
            name="young_user",
            email="young@example.com",
            date_of_birth=date.today() - timedelta(days=365 * 10),
            img_url=None,
            gender_name="Female",
            country_name="Ukraine",
            password="strong-password",
        )
