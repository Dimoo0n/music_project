# Update Guide — Керівництво з оновлення системи

## 1. Підготовка до оновлення

### 1.1 Збір інформації

Перед будь-яким оновленням зафіксуйте поточний стан системи:

```bash
# Поточна версія коду (git commit)
git -C /opt/music_project rev-parse HEAD

# Поточна версія схеми БД
sudo -u music_app bash -c \
  "cd /opt/music_project && source .venv/bin/activate && alembic current"

# Версії залежностей
sudo -u music_app /opt/music_project/.venv/bin/pip freeze > \
  /tmp/deps_before_$(date +%Y%m%d_%H%M%S).txt

# Uptime та навантаження
uptime && free -h && df -h /opt/music_project
```

Результати надобляться для відкату.

### 1.2 Перевірка сумісності

```bash
# Переглянути changelog нового коду
git -C /opt/music_project fetch origin
git -C /opt/music_project log HEAD..origin/master --oneline

# Перевірити наявність нових міграцій Alembic
git -C /opt/music_project diff HEAD..origin/master -- alembic/versions/

# Перевірити зміни у requirements.txt
git -C /opt/music_project diff HEAD..origin/master -- requirements.txt
```

**Критерії, що вимагають повного maintenance window:**

| Ситуація | Дія |
|---|---|
| Є деструктивні міграції (`DROP COLUMN`, `DROP TABLE`) | Обов'язковий backup + повний downtime |
| Змінилась мажорна версія Python | Повне перестворення venv |
| Змінені змінні середовища (нові обов'язкові поля) | Оновити `.env` до рестарту |
| Зміни в `nginx.conf` | Перезавантажити nginx після деплою |

### 1.3 Резервне копіювання перед оновленням

> Виконайте повну резервну копію. Детальні інструкції — у [backup.md](backup.md).

```bash
# Швидкий backup БД безпосередньо перед оновленням
sudo -u music_app sqlite3 /opt/music_project/db.sqlite3 \
  ".backup /backups/pre_update_$(date +%Y%m%d_%H%M%S).sqlite3"

# Або для PostgreSQL:
sudo -u postgres pg_dump music_db \
  --format=custom \
  --file=/backups/pre_update_$(date +%Y%m%d_%H%M%S).dump

# Зберегти поточну конфігурацію
cp /opt/music_project/.env /backups/env_pre_update_$(date +%Y%m%d).bak
```

### 1.4 Планування часу простою

Застосунок побудований на FastAPI з асинхронними воркерами. Типові сценарії:

| Тип оновлення | Downtime | Стратегія |
|---|---|---|
| Зміни лише в коді (без міграцій) | ~5–10 сек (graceful restart) | Rolling restart |
| Нові міграції (additive: нові колонки, таблиці) | ~10–30 сек | Migrate → restart |
| Деструктивні міграції | 1–5 хв | Maintenance window |
| Зміна конфігурації nginx | 0 (reload) | `nginx -s reload` |

**Рекомендований час оновлень:** будні 02:00–04:00 UTC (мінімальне навантаження).

Повідомте команду у Slack/Teams за 24 години до maintenance window.

---

## 2. Процес оновлення

### 2.1 Зупинка служб 

```bash
# Graceful shutdown — Uvicorn завершить поточні запити
sudo systemctl stop music_project

# Перевірити, що процес зупинено
sudo systemctl is-active music_project   # → inactive
ss -tlnp | grep 8000                     # → порожньо
```


### 2.2 Розгортання нового коду

```bash
sudo -u music_app bash -c "
  set -euo pipefail
  cd /opt/music_project

  echo '[1/3] Отримання коду...'
  git fetch origin
  git pull --ff-only origin master

  echo '[2/3] Оновлення залежностей...'
  source .venv/bin/activate
  pip install --quiet --upgrade -r requirements.txt

  echo '[3/3] Готово. Revision:' \$(git rev-parse --short HEAD)
"
```

### 2.3 Міграція даних

```bash
# Переглянути, які міграції будуть застосовані
sudo -u music_app bash -c "
  cd /opt/music_project
  source .venv/bin/activate
  alembic upgrade head --sql    # dry-run: показати SQL без виконання
"

# Застосувати міграції
sudo -u music_app bash -c "
  cd /opt/music_project
  source .venv/bin/activate
  alembic upgrade head
  echo 'Поточна версія схеми:' && alembic current
"
```

### 2.4 Оновлення конфігурацій

Якщо у новій версії з'явились нові змінні `.env`:

```bash
# Перевірити diff конфігурації (якщо є .env.example у репо)
git -C /opt/music_project diff HEAD~1 HEAD -- .env.example

# Відредагувати .env вручну — додати нові змінні
sudo -u music_app nano /opt/music_project/.env

# Перевірити права після редагування
ls -la /opt/music_project/.env   # → -rw------- music_app music_app
```

Якщо змінилась конфігурація nginx:

```bash
sudo cp /opt/music_project/docs/configs/nginx.conf \
        /etc/nginx/sites-available/music_project

sudo nginx -t && sudo systemctl reload nginx
```

### 2.5 Запуск / graceful restart сервісу

```bash
# Якщо сервіс був зупинений (п. 2.1)
sudo systemctl start music_project

# Якщо оновлення без downtime (graceful reload)
sudo systemctl reload music_project
# або
sudo kill -HUP $(pgrep -f "uvicorn src.main:app")
```

Зачекати 5 секунд і перевірити стан:

```bash
sleep 5
sudo systemctl status music_project --no-pager
```

---

## 3. Перевірка після оновлення

### 3.1 Системні перевірки

```bash
# Статус сервісів
sudo systemctl is-active music_project nginx

# Версія коду після оновлення
git -C /opt/music_project rev-parse --short HEAD

# Версія схеми БД
sudo -u music_app bash -c \
  "cd /opt/music_project && source .venv/bin/activate && alembic current"

# Помилки у логах за останні 2 хвилини
sudo journalctl -u music_project --since "2 minutes ago" \
  | grep -E "ERROR|CRITICAL|Exception" || echo "Помилок не знайдено"
```

### 3.2 Smoke-тести

```bash
BASE="https://your-domain.com"

# 1. Health check
curl -sf "$BASE/health" && echo "OK" || echo "FAIL"

# 2. Swagger доступний
curl -sf "$BASE/docs" -o /dev/null && echo "Docs: OK" || echo "Docs: FAIL"

# 3. Авторизація
TOKEN=$(curl -s -X POST "$BASE/api/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"TestPass123!"}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('access_token','FAIL'))")

[ "$TOKEN" = "FAIL" ] && echo "Auth: FAIL" || echo "Auth: OK"

# 4. Захищений ендпоінт
curl -sf -H "Authorization: Bearer $TOKEN" "$BASE/api/users/me" \
  -o /dev/null && echo "Protected: OK" || echo "Protected: FAIL"
```

### 3.3 Чеклист після оновлення

```
[ ] git rev-parse HEAD → очікується новий commit hash
[ ] alembic current → (head)
[ ] systemctl is-active music_project → active
[ ] systemctl is-active nginx → active
[ ] curl /health → 200 OK
[ ] Авторизація працює
[ ] Захищені ендпоінти відповідають
[ ] Логи не містять ERROR/CRITICAL
[ ] Кількість воркерів uvicorn відповідає конфігурації
```

---

## 4. Процедура відкату (Rollback)

Використовуйте відкат, якщо smoke-тести провалились або є критичні помилки в логах.

### 4.1 Відкат коду

```bash
# Зупинити сервіс
sudo systemctl stop music_project

# Повернутись до попереднього коміту
sudo -u music_app bash -c "
  cd /opt/music_project
  git log --oneline -5          # переглянути доступні версії
  git checkout <PREVIOUS_HASH>  # замінити на реальний hash з п. 1.1
"

# Відновити залежності попередньої версії
sudo -u music_app bash -c "
  cd /opt/music_project
  source .venv/bin/activate
  pip install --quiet -r requirements.txt
"
```

### 4.2 Відкат міграцій (якщо були нові міграції)

```bash
# Переглянути поточний стан та доступні версії
sudo -u music_app bash -c "
  cd /opt/music_project
  source .venv/bin/activate
  alembic history --verbose | head -20
  alembic current
"

# Відкатити до попередньої версії схеми
sudo -u music_app bash -c "
  cd /opt/music_project
  source .venv/bin/activate
  alembic downgrade -1    # відкатити одну міграцію
  # або alembic downgrade <revision_id>  — до конкретної версії
"
```

### 4.3 Відновлення з резервної копії

```bash
# SQLite
sudo systemctl stop music_project
sudo -u music_app cp \
  /backups/pre_update_<TIMESTAMP>.sqlite3 \
  /opt/music_project/db.sqlite3
sudo systemctl start music_project

# PostgreSQL
sudo systemctl stop music_project
sudo -u postgres pg_restore \
  --dbname=music_db \
  --clean \
  /backups/pre_update_<TIMESTAMP>.dump
sudo systemctl start music_project
```

### 4.4 Запуск після відкату

```bash
sudo systemctl start music_project
sleep 5

# Перевірка
curl -sf http://127.0.0.1:8000/health && echo "Rollback: OK" || echo "Rollback: FAIL"
sudo journalctl -u music_project --since "1 minute ago" | grep -E "ERROR|CRITICAL"
```

### 4.5 Дерево рішень при проблемах

```
Smoke-тест провалився?
├── Так → перевірити логи: journalctl -u music_project -n 50
│   ├── Помилка міграції → alembic downgrade -1 → restart
│   ├── Помилка імпорту (Python) → git checkout <prev> → restart
│   ├── Помилка конфігурації → відновити .env → restart
│   └── Помилка БД → відновити з backup → restart
└── Ні → оновлення успішне ✓
```

---

## Швидкий rollback одною командою

```bash
# Зберегти в /opt/scripts/rollback.sh
#!/bin/bash
set -euo pipefail

PREV_HASH="${1:?Вкажіть git hash для відкату: ./rollback.sh <hash>}"
APP_DIR="/opt/music_project"

echo "==> Зупинка сервісу..."
sudo systemctl stop music_project

echo "==> Відкат коду до $PREV_HASH..."
sudo -u music_app git -C "$APP_DIR" checkout "$PREV_HASH"

echo "==> Відкат міграції..."
sudo -u music_app bash -c "
  cd $APP_DIR && source .venv/bin/activate && alembic downgrade -1
"

echo "==> Запуск сервісу..."
sudo systemctl start music_project
sleep 5

HTTP=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/health)
[ "$HTTP" = "200" ] && echo "==> Rollback успішний!" || echo "==> УВАГА: health check = $HTTP"
```