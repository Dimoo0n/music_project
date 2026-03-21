# Backup Guide — Керівництво з резервного копіювання

---

## 1. Стратегія резервного копіювання

### 1.1 Об'єкти резервного копіювання

| Об'єкт | Критичність | Розташування |
|---|---|---|
| База даних (SQLite) | Критична | `/opt/music_project/db.sqlite3`|
| Конфігурація додатка (`.env`) | Критична | `/opt/music_project/.env` |
| Конфігурація nginx | Важлива | `/etc/nginx/sites-available/music_project` |
| systemd unit-файл | Важлива | `/etc/systemd/system/music_project.service` |
| Лог-файли | Корисна | `/var/log/nginx/` + journald |


### 1.2 Типи резервних копій

| Тип | Опис | Застосування |
|---|---|---|
| **Повна (Full)** | Повний дамп БД + конфігурації | Щотижня, перед кожним оновленням |
| **Інкрементальна** | Лише зміни з часу останньої повної копії | Щодня (SQLite WAL snapshot, pg_basebackup) |

**Для даного проєкту застосовується схема:**

```
Нд  →  Повна копія  (Full)
Пн–Сб  →  Інкрементальна копія щодня о 03:00
```

### 1.3 Частота та термін зберігання

| Тип копії | Частота | Зберігати | Мінімум копій |
|---|---|---|---|
| Повна | Щонеділі 02:00 UTC | 30 днів | 4 |
| Інкрементальна | Щодня 03:00 UTC | 7 днів | 7 |
| Конфігурація | При будь-якій зміні | 60 днів | 5 |

### 1.4 Зберігання та ротація

**Структура директорій:**

```
/backups/
├── db/
│   ├── full/           ← щотижневі повні копії
│   ├── incremental/    ← щоденні інкрементальні
│   └── pre_deploy/     ← копії перед оновленням
├── config/             ← конфігураційні файли
└── logs/               ← архіви логів
```

```bash
# Створити структуру
sudo mkdir -p /backups/{db/{full,incremental,pre_deploy},config,logs}
sudo chown -R music_app:music_app /backups
sudo chmod 750 /backups
```

**Розташування резервних копій:**

- **Локально:** `/backups/` (для швидкого відновлення)
- **Offsite :** S3-сумісне сховище, NFS або SFTP на окремому сервері

```bash
# Приклад синхронізації з S3 (AWS CLI)
aws s3 sync /backups/ s3://your-bucket/music_project/backups/ \
  --delete --storage-class STANDARD_IA
```

---

## 2. Процедура резервного копіювання

### 2.1 База даних

#### SQLite — повна копія

```bash
# Атомарний backup 
sudo -u music_app sqlite3 /opt/music_project/db.sqlite3 \
  ".backup /backups/db/full/music_$(date +%Y%m%d_%H%M%S).sqlite3"

# Стиснення
gzip /backups/db/full/music_$(date +%Y%m%d)*.sqlite3
```

#### SQLite — інкрементальна копія (WAL-файл)

SQLite в WAL-режимі дозволяє скопіювати WAL-файл як інкрементальну копію:

```bash
# Переконатися що WAL-режим увімкнено
sudo -u music_app sqlite3 /opt/music_project/db.sqlite3 "PRAGMA journal_mode=WAL;"

# Checkpoint + copy WAL
sudo -u music_app sqlite3 /opt/music_project/db.sqlite3 "PRAGMA wal_checkpoint(TRUNCATE);"
cp /opt/music_project/db.sqlite3-wal \
   /backups/db/incremental/wal_$(date +%Y%m%d_%H%M%S).sqlite3-wal 2>/dev/null || true
```

### 2.2 Файли конфігурації

```bash
#!/bin/bash
# Backup усіх конфігурацій одним архівом
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
CONF_BACKUP="/backups/config/configs_${TIMESTAMP}.tar.gz"

tar -czf "$CONF_BACKUP" \
  /opt/music_project/.env \
  /etc/nginx/sites-available/music_project \
  /etc/systemd/system/music_project.service \
  /opt/music_project/logging.json \
  2>/dev/null

echo "Конфігурації збережено: $CONF_BACKUP ($(du -sh $CONF_BACKUP | cut -f1))"
```
### 2.3 Логи системи

```bash
# Архів nginx-логів за вчора
YESTERDAY=$(date -d "yesterday" +%Y%m%d)
LOG_BACKUP="/backups/logs/nginx_${YESTERDAY}.tar.gz"

tar -czf "$LOG_BACKUP" \
  /var/log/nginx/access.log.1 \
  /var/log/nginx/error.log.1 \
  2>/dev/null

# Journald — дамп логів застосунку за вчора
sudo journalctl -u music_project \
  --since "${YESTERDAY} 00:00:00" \
  --until "${YESTERDAY} 23:59:59" \
  --output=export \
  | gzip > "/backups/logs/app_${YESTERDAY}.journal.gz"
```

---

## 3. Перевірка цілісності резервних копій

### 3.1 SQLite — перевірка цілісності

```bash
# Перевірити останню копію
LATEST=$(ls -t /backups/db/full/*.sqlite3.gz 2>/dev/null | head -1)
[ -z "$LATEST" ] && echo "Копій не знайдено!" && exit 1

# Розпакувати у тимчасову директорію та перевірити
TMP=$(mktemp -d)
gunzip -c "$LATEST" > "$TMP/test.sqlite3"

RESULT=$(sqlite3 "$TMP/test.sqlite3" "PRAGMA integrity_check;" 2>&1)
if [ "$RESULT" = "ok" ]; then
  echo "INTEGRITY: OK — $LATEST"
else
  echo "INTEGRITY: FAIL — $LATEST"
  echo "$RESULT"
fi

rm -rf "$TMP"
```

### 3.2 Хеш-суми для верифікації

```bash
# При створенні копії — зберегти хеш
sha256sum /backups/db/full/music_$(date +%Y%m%d)*.sqlite3.gz \
  >> /backups/db/full/checksums.sha256

# При перевірці
sha256sum --check /backups/db/full/checksums.sha256
```

---

## 4. Автоматизація

Автоматизований скрипт резервного копіювання — [`docs/scripts/backup.sh`](scripts/backup.sh).

### Налаштування cron

```bash
sudo crontab -u music_app -e
```

Додайте:

---

## 5. Процедура відновлення

### 5.1 Повне відновлення системи

Виконується при повній втраті сервера. Загальний порядок:

```
1. Розгорнути новий сервер (див. deployment.md)
2. Відновити конфігурації (п. 5.3)
3. Відновити базу даних (п. 5.2)
4. Запустити сервіс
5. Перевірити працездатність
```

### 5.2 Відновлення бази даних

#### SQLite

```bash
sudo systemctl stop music_project

# Знайти останню валідну копію
ls -lt /backups/db/full/*.sqlite3.gz | head -5

# Відновити
sudo -u music_app bash -c "
  gunzip -c /backups/db/full/music_<TIMESTAMP>.sqlite3.gz \
    > /opt/music_project/db.sqlite3
  chmod 600 /opt/music_project/db.sqlite3
"

sudo systemctl start music_project
```

### 5.3 Відновлення конфігурацій

```bash
# Розшифрувати архів (якщо зашифровано)
openssl enc -d -aes-256-cbc -pbkdf2 \
  -in /backups/config/configs_<TIMESTAMP>.tar.gz.enc \
  -out /tmp/configs.tar.gz \
  -pass file:/root/.backup_key

# Розпакувати
tar -xzf /tmp/configs.tar.gz -C /

# Відновити права
chmod 600 /opt/music_project/.env
chown music_app:music_app /opt/music_project/.env

# Перезавантажити nginx та systemd
sudo nginx -t && sudo systemctl reload nginx
sudo systemctl daemon-reload
sudo systemctl restart music_project
```

### 5.4 Вибіркове відновлення даних

Якщо потрібно відновити лише окремі записи (наприклад, видалені користувачем):

```bash
# Відкрити копію у тимчасовий файл
TMP_DB=$(mktemp --suffix=.sqlite3)
gunzip -c /backups/db/full/music_<TIMESTAMP>.sqlite3.gz > "$TMP_DB"

# Знайти та переглянути потрібні дані
sqlite3 "$TMP_DB" "SELECT * FROM users WHERE email = 'user@example.com';"

# Перенести конкретний запис у production БД
sqlite3 "$TMP_DB" \
  "SELECT 'INSERT OR IGNORE INTO users VALUES(' || id || ',' || quote(email) || ');'
   FROM users WHERE email = 'user@example.com';" \
  | sqlite3 /opt/music_project/db.sqlite3

rm "$TMP_DB"
```

### 5.5 RTO / RPO орієнтири

| Метрика | Значення |
|---|---|
| **RPO** (Recovery Point Objective) | ≤ 24 години (щоденні копії) |
| **RTO** (Recovery Time Objective) | ≤ 1 година (повне відновлення) |
| **RTO (вибіркове)** | ≤ 15 хвилин |

Для зменшення RPO до ≤ 1 години — перейдіть на PostgreSQL з WAL archiving.