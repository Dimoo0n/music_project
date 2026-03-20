from datetime import date, timedelta

from src.models.users import UsersModel


def test_password_hash_and_verify_example():
    """хешування пароля та перевірка відповідності."""
    raw_password = "strong-password"
    hashed = UsersModel.get_password_hash(raw_password)

    user = UsersModel(
        name="test_user",
        email="test@example.com",
        date_of_birth=date.today() - timedelta(days=365 * 20),
        hashed_password=hashed,
        img_url=None,
        gender_name=None,
        country_name=None,
    )

    assert user.verify_password(raw_password) is True
    assert user.verify_password("wrong-password") is False
