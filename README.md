# Інформаційна система керування аудіоконтентом користувачів

Інформаційна система для прослуховування музики.

## Можливості
- Аутентифікація та робота з користувачами.
- CRUD для пісень, альбомів і плейлистів.
- Валідація вхідних/вихідних даних через схеми.

## Структура проєкту
- `src/main.py` — основний застосунок і підключення роутів.
- `src/api/` — роутери (users, auth, songs, albums, playlists).
- `src/models/` — SQLAlchemy моделі.
- `src/schemas/` — Pydantic схеми.
- `src/database.py` — база даних і сесії.
- `src/config.py` — конфігурація.

## Встановлення

1. Потрібно спочатку створити і активувати віртуальне середовище.
2. Далі встановити залежності:
```console
$ pip install -r requirements.txt
```
3. Створити папку .env і додати свої значення(або ж скопіювати ці) 
```console
# Database
DB_URL=sqlite+aiosqlite:///./db.sqlite3

# Auth
SECRET_KEY=long-random-string
```
## Git Hooks
 
Pre-commit хуки автоматично запускають лінтер перед кожним `git commit`.

### Що відбувається при git commit
 
```
$ git commit -m "Add feature"
 
ruff....................................................................Passed
ruff-format.............................................................Passed
trailing whitespace.....................................................Passed
end of files............................................................Passed
 
[master abc1234] Add feature
```
 
Якщо лінтер знаходить помилки — коміт блокується:
 
```
ruff....................................................................Failed
- exit code: 1
 
src/api/songs.py:21:5: F841 Local variable `flag` assigned but never used
 
Fix errors and try again.
```

### GitHub Actions
 
Файл `.github/workflows/code-quality.yml` автоматично запускає перевірку при:
- Push у гілку `master
- Відкритті Pull Request

## Обов'язкова структура docstring

Кожен docstring повинен містити:

- Однорядковий опис (перший рядок)

- Секцію `Args:` з описом кожного параметра

- Секцію `Returns:` з описом типу та змісту повернення

- Секцію `Raises:` якщо функція генерує винятки

### docstring для FastAPI ендпоінтів

Кожен маршрут FastAPI додатково потребує:

- `summary` — короткий заголовок для Swagger UI

- `description` — повний опис поведінки

## Ліцензія
MIT — див. файл `LICENSE`.