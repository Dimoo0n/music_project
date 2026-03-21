# Production Deployment Guide

## 1. Вимоги до апаратного забезпечення

### Архітектура

| Параметр | Значення |
|---|---|
| CPU архітектура | x86\_64 (amd64) або ARM64 |
| ОС | Ubuntu 22.04 LTS / Debian 12 |
| Гіпервізор | Bare-metal, KVM, VMware, AWS EC2, GCP Compute, Azure VM |

### Мінімальні вимоги (до 1 000 запитів/добу)

| Ресурс | Мінімум | Рекомендовано |
|---|---|---|
| CPU | 1 vCPU | 2 vCPU |
| RAM | 512 MB | 1 GB |
| Диск | 10 GB SSD | 20 GB SSD |
| Мережа | 10 Mbps | 100 Mbps |

### Рекомендовані вимоги (до 50 000 запитів/добу)

| Ресурс | Значення |
|---|---|
| CPU | 4 vCPU |
| RAM | 4 GB |
| Диск | 50 GB SSD (IOPS ≥ 3000) |
| Мережа | 1 Gbps |

---

## 2. Необхідне програмне забезпечення

### Системні пакети

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y \
    python3.11 \
    python3.11-venv \
    python3-pip \
    git \
    nginx \
    curl \
    ufw \
    htop \
    logrotate
```

### Версії компонентів

| Компонент | Мінімальна версія | Призначення |
|---|---|---|
| Python | 3.11 | Runtime |
| pip | 23.x | Менеджер пакетів |
| Nginx | 1.18+ | Reverse proxy / TLS termination |
| systemd | 249+ | Process manager |
| Git | 2.34+ | Клонування репозиторію |
| ufw | будь-яка | Firewall |

### Перевірка версій після встановлення

```bash
python3.11 --version   # Python 3.11.x
nginx -v               # nginx/1.18.x
git --version          # git version 2.x
systemctl --version    # systemd 249
```

---

## 3. Налаштування мережі

### Схема мережевої взаємодії

```
Internet
    │
    │  :443 (HTTPS) / :80 (HTTP → redirect)
    ▼
┌────────────────────┐
│    Nginx (reverse  │  ← TLS termination, статичні файли,
│       proxy)       │    rate limiting, заголовки безпеки
└────────┬───────────┘
         │ :8000 (localhost only, unix socket або TCP)
         ▼
┌────────────────────┐
│  Uvicorn (ASGI)    │  ← FastAPI application
│  127.0.0.1:8000    │
└────────┬───────────┘
         │
         ▼
┌────────────────────┐
│  SQLite / PostgreSQL│
└────────────────────┘
```

### Firewall (ufw)

```bash
# Дозволити лише необхідні порти
sudo ufw default deny incoming
sudo ufw default allow outgoing

sudo ufw allow 22/tcp       # SSH
sudo ufw allow 80/tcp       # HTTP
sudo ufw allow 443/tcp      # HTTPS

sudo ufw enable
sudo ufw status verbose
```

> Порт `8000` (Uvicorn) **не відкривати** назовні — він має бути доступний лише з localhost через Nginx.

### DNS

Перед розгортанням переконайтесь, що A-запис вашого домену вказує на IP сервера:

```bash
dig +short your-domain.com
# повинен повернути IP сервера
```

### TLS-сертифікат (Let's Encrypt)

```bash
sudo apt install -y certbot python3-certbot-nginx

sudo certbot --nginx -d your-domain.com -d www.your-domain.com \
    --non-interactive --agree-tos -m admin@your-domain.com

# Автооновлення:
sudo systemctl status certbot.timer
```

---

## 4. Конфігурація серверів

### 4.1 Системний користувач

Не запускайте застосунок від `root`. Створіть окремого користувача:

```bash
sudo useradd --system --shell /bin/bash --home /opt/music_project \
    --create-home music_app

sudo chown -R music_app:music_app /opt/music_project
```

### 4.2 Nginx

Створіть конфігурацію `/etc/nginx/sites-available/music_project`:

```nginx
# Redirect HTTP → HTTPS
server {
    listen 80;
    server_name your-domain.com www.your-domain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com www.your-domain.com;

    # TLS
    ssl_certificate     /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    include             /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam         /etc/letsencrypt/ssl-dhparams.pem;

    # Заголовки безпеки
    add_header X-Frame-Options           DENY;
    add_header X-Content-Type-Options    nosniff;
    add_header X-XSS-Protection          "1; mode=block";
    add_header Referrer-Policy           "strict-origin-when-cross-origin";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains";

    # Rate limiting (визначений у nginx.conf)
    limit_req zone=api burst=20 nodelay;

    # Проксі до Uvicorn
    location / {
        proxy_pass         http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header   Host              $host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_set_header   Upgrade           $http_upgrade;
        proxy_set_header   Connection        "upgrade";

        proxy_read_timeout    60s;
        proxy_connect_timeout 10s;
        proxy_send_timeout    60s;

        client_max_body_size 10M;
    }

    # Health check endpoint (без rate limit)
    location /health {
        proxy_pass http://127.0.0.1:8000/health;
        limit_req  off;
        access_log off;
    }
}
```

Додати rate limit zone у `/etc/nginx/nginx.conf` (в блок `http {}`):

```nginx
limit_req_zone $binary_remote_addr zone=api:10m rate=30r/m;
```

Активувати конфігурацію:

```bash
sudo ln -s /etc/nginx/sites-available/music_project \
           /etc/nginx/sites-enabled/music_project

sudo rm -f /etc/nginx/sites-enabled/default

sudo nginx -t          # перевірка синтаксису
sudo systemctl reload nginx
```

### 4.3 systemd unit — Uvicorn

Створіть `/etc/systemd/system/music_project.service`:

```ini
[Unit]
Description=Music Project — FastAPI via Uvicorn
Documentation=https://github.com/Dimoo0n/music_project
After=network.target
Wants=network-online.target

[Service]
Type=exec
User=music_app
Group=music_app
WorkingDirectory=/opt/music_project

EnvironmentFile=/opt/music_project/.env

ExecStart=/opt/music_project/.venv/bin/uvicorn src.main:app \
    --host 127.0.0.1 \
    --port 8000 \
    --workers 2 \
    --log-level warning \
    --access-log \
    --log-config /opt/music_project/logging.json

ExecReload=/bin/kill -HUP $MAINPID

Restart=on-failure
RestartSec=5s
StartLimitIntervalSec=60
StartLimitBurst=3

# Безпека
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ReadWritePaths=/opt/music_project

StandardOutput=journal
StandardError=journal
SyslogIdentifier=music_project

[Install]
WantedBy=multi-user.target
```

Увімкнути та запустити сервіс:

```bash
sudo systemctl daemon-reload
sudo systemctl enable music_project
sudo systemctl start music_project
sudo systemctl status music_project
```

### 4.4 Конфігурація логування (`logging.json`)

Створіть `/opt/music_project/logging.json`:

```json
{
  "version": 1,
  "disable_existing_loggers": false,
  "formatters": {
    "default": {
      "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
      "datefmt": "%Y-%m-%dT%H:%M:%S"
    }
  },
  "handlers": {
    "console": {
      "class": "logging.StreamHandler",
      "formatter": "default",
      "stream": "ext://sys.stdout"
    }
  },
  "root": {
    "level": "WARNING",
    "handlers": ["console"]
  },
  "loggers": {
    "uvicorn.error": { "level": "WARNING" },
    "uvicorn.access": { "level": "WARNING" }
  }
}
```

### 4.5 Logrotate

Створіть `/etc/logrotate.d/music_project`:

```
/var/log/nginx/access.log
/var/log/nginx/error.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    sharedscripts
    postrotate
        nginx -s reopen
    endscript
}
```

---

## 5. Налаштування СУБД

### 5.1 SQLite (для малих навантажень, до ~5 000 запитів/добу)

SQLite не потребує окремого серверного процесу. Переконайтесь у правильних правах:

```bash
# База даних повинна належати системному користувачу застосунку
sudo chown music_app:music_app /opt/music_project/db.sqlite3
sudo chmod 600 /opt/music_project/db.sqlite3
```

**Резервне копіювання SQLite:**

```bash
# Атомарний дамп без блокування читань
sqlite3 /opt/music_project/db.sqlite3 \
    ".backup /backups/music_$(date +%Y%m%d_%H%M%S).sqlite3"
```

Додайте до cron (`sudo crontab -u music_app -e`):

```cron
# Щоденний бекап о 03:00
0 3 * * * sqlite3 /opt/music_project/db.sqlite3 \
  ".backup /backups/music_$(date +\%Y\%m\%d).sqlite3" && \
  find /backups -name "music_*.sqlite3" -mtime +30 -delete
```


---

## 6. Розгортання коду

### 6.1 Перше розгортання

```bash
# 1. Перейти під системного користувача
sudo -u music_app bash

# 2. Клонувати репозиторій
git clone https://github.com/Dimoo0n/music_project.git /opt/music_project
cd /opt/music_project

# 3. Створити та активувати venv
python3.11 -m venv .venv
source .venv/bin/activate

# 4. Встановити залежності (без dev-пакетів)
pip install --upgrade pip
pip install -r requirements.txt

# 5. Створити .env (заповнити реальними значеннями)
cp .env.example .env        # якщо є шаблон
nano .env                   # відредагувати вручну

# 6. Застосувати міграції
alembic upgrade head

# 7. Запустити сервіс (від root)
exit
sudo systemctl start music_project
```

### 6.2 Оновлення (zero-downtime rolling update)

```bash
#!/bin/bash
# Скрипт: /opt/scripts/deploy.sh
set -euo pipefail

APP_DIR="/opt/music_project"
APP_USER="music_app"
SERVICE="music_project"

echo "==> [1/5] Отримання нового коду..."
sudo -u "$APP_USER" git -C "$APP_DIR" fetch origin
sudo -u "$APP_USER" git -C "$APP_DIR" pull --ff-only origin master

echo "==> [2/5] Оновлення залежностей..."
sudo -u "$APP_USER" "$APP_DIR/.venv/bin/pip" install \
    --quiet --upgrade -r "$APP_DIR/requirements.txt"

echo "==> [3/5] Застосування міграцій..."
sudo -u "$APP_USER" bash -c "
    cd $APP_DIR && source .venv/bin/activate && alembic upgrade head
"

echo "==> [4/5] Перезапуск сервісу..."
sudo systemctl restart "$SERVICE"

echo "==> [5/5] Перевірка здоров'я..."
sleep 3
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/health)
if [ "$HTTP_CODE" != "200" ]; then
    echo "ПОМИЛКА: health check повернув $HTTP_CODE. Відкат..."
    sudo -u "$APP_USER" git -C "$APP_DIR" checkout HEAD~1
    sudo systemctl restart "$SERVICE"
    exit 1
fi

echo "==> Розгортання успішне. Код відповіді: $HTTP_CODE"
```

```bash
sudo chmod +x /opt/scripts/deploy.sh
sudo /opt/scripts/deploy.sh
```

### 6.3 Змінні середовища (`.env` у production)

| Змінна | Приклад | Опис |
|---|---|---|
| `DB_URL` | `postgresql+asyncpg://...` | URL бази даних |
| `SECRET_KEY` | `<64-char hex>` | JWT підписування |
| `ALLOWED_ORIGINS` | `https://your-domain.com` | CORS (якщо потрібно) |
| `LOG_LEVEL` | `warning` | Рівень логування |

Права на `.env`:

```bash
sudo chown music_app:music_app /opt/music_project/.env
sudo chmod 600 /opt/music_project/.env
```

---

## 7. Перевірка працездатності

### 7.1 Health check — сервіс запущений

```bash
# Статус systemd
sudo systemctl status music_project
# Очікується: Active: active (running)

# Перевірка порту
ss -tlnp | grep 8000
# Очікується: 127.0.0.1:8000

# HTTP відповідь напряму від Uvicorn
curl -s http://127.0.0.1:8000/health
# Очікується: {"status": "ok"} або HTTP 200
```

### 7.2 Health check — Nginx працює

```bash
sudo systemctl status nginx
# Очікується: Active: active (running)

# Перевірка через Nginx (HTTP → redirect)
curl -I http://your-domain.com
# Очікується: 301 Moved Permanently → https://

# Перевірка HTTPS
curl -I https://your-domain.com
# Очікується: HTTP/2 200

# TLS-сертифікат
echo | openssl s_client -connect your-domain.com:443 -servername your-domain.com 2>/dev/null \
    | openssl x509 -noout -dates
# Очікується: notAfter > поточна дата + 30 днів
```

### 7.3 Health check — база даних

```bash
# SQLite
sqlite3 /opt/music_project/db.sqlite3 "SELECT COUNT(*) FROM sqlite_master;"
# Очікується: ціле число (кількість таблиць)

# PostgreSQL
sudo -u postgres psql -d music_db -c "\dt"
# Очікується: список таблиць (users, songs, albums, playlists...)
```

### 7.4 Smoke-тести API

```bash
BASE="https://your-domain.com"

# Реєстрація користувача
curl -s -X POST "$BASE/api/auth/register" \
    -H "Content-Type: application/json" \
    -d '{"email":"smoke@test.com","password":"Test1234!"}' | python3 -m json.tool

# Отримання токена
TOKEN=$(curl -s -X POST "$BASE/api/auth/login" \
    -H "Content-Type: application/json" \
    -d '{"email":"smoke@test.com","password":"Test1234!"}' \
    | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Доступ до захищеного ресурсу
curl -s -H "Authorization: Bearer $TOKEN" "$BASE/api/users/me" \
    | python3 -m json.tool
# Очікується: JSON з даними користувача
```

### 7.5 Моніторинг ресурсів

```bash
# CPU та пам'ять процесу
ps aux | grep uvicorn

# Детально
top -p $(pgrep -f uvicorn | head -1)

# Розмір БД
du -sh /opt/music_project/db.sqlite3

# Логи за останні 5 хвилин
sudo journalctl -u music_project --since "5 minutes ago" -f

# Логи Nginx
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

### 7.6 Чеклист після розгортання

```
[ ] systemctl status music_project  → active (running)
[ ] systemctl status nginx          → active (running)
[ ] curl http://your-domain.com     → 301 redirect
[ ] curl https://your-domain.com    → 200 OK
[ ] curl https://your-domain.com/docs → Swagger UI доступний
[ ] /health endpoint повертає 200
[ ] Реєстрація нового користувача проходить успішно
[ ] Авторизація та отримання JWT токена — успішно
[ ] Захищений ендпоінт /users/me відповідає 200
[ ] Логи не містять ERROR / CRITICAL записів
[ ] TLS-сертифікат дійсний (notAfter > +30 днів)
[ ] Порт 8000 НЕ доступний ззовні (лише 80, 443, 22)
[ ] .env має права 600, власник music_app
[ ] Бекап БД налаштований у cron
```

---