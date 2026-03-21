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

## Покрокова інструкція для розробника

Передбачається свіжа ОС без жодного встановленого ПЗ.


### Крок 1 — Встановлення необхідного ПЗ

Windows:

Завантажте інсталятор з python.org/downloads.

macOS:
```
bashbrew install python@3.11
```

Ubuntu / Debian:
```
bashsudo apt update && sudo apt install -y python3.11 python3.11-venv python3-pip
```

#### Git

Windows: 

Завантажте з git-scm.com і встановіть з налаштуваннями за замовчуванням.

macOS: 

brew install git

Ubuntu / Debian: 

sudo apt install -y git

### Крок 2 — Клонування репозиторію
```
bashgit clone https://github.com/Dimoo0n/music_project.git
cd music_project
```

### Крок 3 — Налаштування віртуального середовища
Ізольоване середовище гарантує, що пакети проєкту не конфліктуватимуть з іншими Python-проєктами на машині.

Linux / macOS:
```
bashpython3 -m venv .venv
source .venv/bin/activate
```

Windows (cmd):
```
cmdpython -m venv .venv
.venv\Scripts\activate.bat
```

Після активації у рядку терміналу з'явиться префікс (.venv). Усі наступні команди виконуються всередині активованого середовища.


### Крок 4 — Встановлення залежностей
```
bashpip install --upgrade pip
pip install -r requirements.txt
```

### Крок 5 — Налаштування змінних середовища

Створіть файл .env у корені проєкту:

Linux / macOS:
```
bashtouch .env
```

Windows (PowerShell):
```

powershellNew-Item .env -ItemType File
```

Відкрийте .env у будь-якому текстовому редакторі та додайте:

```
#База даних — SQLite-файл у корені проєкту
DB_URL=sqlite+aiosqlite:///./db.sqlite3

# Секретний ключ для підпису JWT-токенів
SECRET_KEY=long-random-string
```

### Крок 6 — Ініціалізація бази даних

Проєкт використовує Alembic для управління міграціями. Команда нижче застосує всі існуючі міграції та створить структуру БД:
```
bashalembic upgrade head
```

Після виконання у корені проєкту з'явиться файл db.sqlite3.

### Крок 7 — Запуск у режимі розробки
```
bashuvicorn src.main:app --reload
```

Сервер стартує за адресою: http://127.0.0.1:8000

### Крок 8 — Перевірка роботи
Після запуску відкрийте у браузері:
Ресурс

- Swagger UI (інтерактивна документація) - http://127.0.0.1:8000/docs
- ReDoc - http://127.0.0.1:8000/redoc
- OpenAPI JSON - http://127.0.0.1:8000/openapi.json

 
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