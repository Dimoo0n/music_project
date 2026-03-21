#!/usr/bin/env bash
# =============================================================================
# rollback.sh — Відкат до попередньої версії застосунку
# Використання: sudo ./docs/scripts/rollback.sh <git-hash> [--restore-db <backup-file>]
# =============================================================================
set -euo pipefail

APP_DIR="/opt/music_project"
APP_USER="music_app"
SERVICE="music_project"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'
info()  { echo -e "${GREEN}[$(date +%T) INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[$(date +%T) WARN]${NC}  $*"; }
error() { echo -e "${RED}[$(date +%T) ERROR]${NC} $*" >&2; }
step()  { echo -e "\n${CYAN}[$(date +%T) STEP]${NC}  ===== $* ====="; }

TARGET_HASH="${1:-}"
RESTORE_DB=""
DB_BACKUP_FILE=""

# ---------- аргументи ---------------------------------------------------
shift || true
while [[ $# -gt 0 ]]; do
  case "$1" in
    --restore-db) RESTORE_DB=true; DB_BACKUP_FILE="$2"; shift 2 ;;
    *) error "Невідомий аргумент: $1"; exit 1 ;;
  esac
done

# ---------- вивести доступні версії ------------------------------------
show_history() {
  echo ""
  echo "Доступні версії для відкату:"
  sudo -u "$APP_USER" git -C "$APP_DIR" log --oneline -10
  echo ""
  echo "Використання: sudo $0 <hash> [--restore-db <backup-file>]"
  echo "Приклад:      sudo $0 a1b2c3d"
  echo "З відновленням БД: sudo $0 a1b2c3d --restore-db /backups/db/full/music_20260101.sqlite3.gz"
}

if [ -z "$TARGET_HASH" ]; then
  show_history
  exit 0
fi

# ---------- підтвердження -----------------------------------------------
CURRENT_HASH=$(sudo -u "$APP_USER" git -C "$APP_DIR" rev-parse --short HEAD)
echo ""
echo -e "${RED}!!! УВАГА: ВІДКАТ СИСТЕМИ !!!${NC}"
echo "  Поточна версія:  $CURRENT_HASH"
echo "  Відкат до:       $TARGET_HASH"
[ -n "$RESTORE_DB" ] && echo "  Відновлення БД:  $DB_BACKUP_FILE"
echo ""
read -r -p "Підтвердіть відкат (введіть 'yes'): " CONFIRM
[ "$CONFIRM" != "yes" ] && { warn "Відкат скасовано."; exit 0; }

# ---------- перевірка hash ---------------------------------------------
step "Перевірка git hash"
if ! sudo -u "$APP_USER" git -C "$APP_DIR" cat-file -e "${TARGET_HASH}^{commit}" 2>/dev/null; then
  error "Hash '$TARGET_HASH' не знайдено у репозиторії."
  show_history
  exit 1
fi
info "Hash знайдено: $TARGET_HASH"

# ---------- зупинка сервісу --------------------------------------------
step "Зупинка сервісу"
systemctl stop "$SERVICE"
info "Сервіс зупинено."

# ---------- відкат коду ------------------------------------------------
step "Відкат коду"
sudo -u "$APP_USER" bash -c "
  set -e
  cd $APP_DIR
  git checkout $TARGET_HASH
  echo 'Код відкачено до: '\$(git log --oneline -1)
"

# ---------- відновлення залежностей ------------------------------------
step "Відновлення залежностей"
sudo -u "$APP_USER" bash -c "
  cd $APP_DIR
  source .venv/bin/activate
  pip install --quiet -r requirements.txt
"
info "Залежності відновлено."

# ---------- відкат міграції --------------------------------------------
step "Відкат міграцій Alembic"
CURRENT_MIGRATION=$(sudo -u "$APP_USER" bash -c \
  "cd $APP_DIR && source .venv/bin/activate && alembic current 2>/dev/null | head -1" || echo "")

if echo "$CURRENT_MIGRATION" | grep -q "(head)"; then
  sudo -u "$APP_USER" bash -c "
    cd $APP_DIR
    source .venv/bin/activate
    alembic downgrade -1
    echo 'Версія після відкату: '\$(alembic current)
  "
  info "Міграцію відкачено."
else
  warn "Поточна версія не є head, відкат міграції пропущено."
fi

# ---------- відновлення БД (за потреби) ---------------------------------
if [ -n "$RESTORE_DB" ] && [ -n "$DB_BACKUP_FILE" ]; then
  step "Відновлення бази даних з $DB_BACKUP_FILE"

  if [ ! -f "$DB_BACKUP_FILE" ]; then
    error "Файл backup не знайдено: $DB_BACKUP_FILE"
    exit 1
  fi

  # Зробити копію поточного стану БД перед перезаписом
  sudo -u "$APP_USER" cp "$APP_DIR/db.sqlite3" \
    "/backups/db/pre_rollback_$(date +%Y%m%d_%H%M%S).sqlite3" 2>/dev/null || true

  # Відновити
  if [[ "$DB_BACKUP_FILE" == *.gz ]]; then
    sudo -u "$APP_USER" bash -c \
      "gunzip -c '$DB_BACKUP_FILE' > $APP_DIR/db.sqlite3"
  else
    sudo -u "$APP_USER" cp "$DB_BACKUP_FILE" "$APP_DIR/db.sqlite3"
  fi
  sudo -u "$APP_USER" chmod 600 "$APP_DIR/db.sqlite3"
  info "БД відновлено."
fi

# ---------- запуск після відкату ----------------------------------------
step "Запуск сервісу"
systemctl start "$SERVICE"
info "Сервіс запущено."

# ---------- перевірка ---------------------------------------------------
step "Перевірка після відкату"
sleep 5

HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/health 2>/dev/null || echo "000")
CURRENT_AFTER=$(sudo -u "$APP_USER" git -C "$APP_DIR" rev-parse --short HEAD)

if [ "$HTTP_CODE" = "200" ]; then
  info "Відкат завершено успішно!"
  echo ""
  echo "  Версія:      $CURRENT_AFTER"
  echo "  Health:      HTTP $HTTP_CODE ✓"
  echo "  Час:         $(date)"
else
  error "Сервіс не відповідає після відкату (HTTP $HTTP_CODE)!"
  error "Перегляньте логи: journalctl -u $SERVICE -n 50 --no-pager"
  exit 1
fi