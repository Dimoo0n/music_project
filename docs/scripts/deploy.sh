#!/usr/bin/env bash
# =============================================================================
# deploy.sh — Розгортання / оновлення у production з автовідкатом
# Використання: sudo ./docs/scripts/deploy.sh [--branch <branch>] [--skip-backup]
# =============================================================================
set -euo pipefail

APP_DIR="/opt/music_project"
APP_USER="music_app"
SERVICE="music_project"
BRANCH="master"
SKIP_BACKUP=false
BACKUP_SCRIPT="$APP_DIR/docs/scripts/backup.sh"
HEALTH_RETRIES=5
HEALTH_INTERVAL=3

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'
info()  { echo -e "${GREEN}[$(date +%T) INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[$(date +%T) WARN]${NC}  $*"; }
error() { echo -e "${RED}[$(date +%T) ERROR]${NC} $*" >&2; }
step()  { echo -e "\n${CYAN}[$(date +%T) STEP]${NC}  ===== $* ====="; }

# ---------- аргументи ---------------------------------------------------
while [[ $# -gt 0 ]]; do
  case "$1" in
    --branch)    BRANCH="$2"; shift 2 ;;
    --skip-backup) SKIP_BACKUP=true;  shift ;;
    *) error "Невідомий аргумент: $1"; exit 1 ;;
  esac
done

# ---------- зберегти поточний стан для rollback -------------------------
PREV_HASH=""
PREV_ALEMBIC=""

save_state() {
  PREV_HASH=$(sudo -u "$APP_USER" git -C "$APP_DIR" rev-parse HEAD 2>/dev/null || echo "")
  PREV_ALEMBIC=$(sudo -u "$APP_USER" bash -c \
    "cd $APP_DIR && source .venv/bin/activate && alembic current 2>/dev/null | head -1" || echo "")
  info "Поточний стан: git=$PREV_HASH | alembic=$PREV_ALEMBIC"
}

# ---------- backup ------------------------------------------------------
do_backup() {
  if $SKIP_BACKUP; then
    warn "Backup пропущено (--skip-backup)."
    return
  fi
  step "Резервне копіювання перед оновленням"
  if [ -x "$BACKUP_SCRIPT" ]; then
    bash "$BACKUP_SCRIPT" pre_deploy
  else
    # Fallback: мінімальний backup БД
    sudo -u "$APP_USER" sqlite3 "$APP_DIR/db.sqlite3" \
      ".backup /backups/db/pre_deploy/pre_deploy_$(date +%Y%m%d_%H%M%S).sqlite3" 2>/dev/null || true
    warn "Використано спрощений backup (backup.sh не знайдено)."
  fi
}

# ---------- оновлення коду ----------------------------------------------
pull_code() {
  step "Отримання нового коду (гілка: $BRANCH)"
  sudo -u "$APP_USER" bash -c "
    set -e
    cd $APP_DIR
    git fetch origin
    git checkout $BRANCH
    git pull --ff-only origin $BRANCH
    echo 'Новий commit: '\$(git rev-parse --short HEAD)
  "
}

# ---------- залежності --------------------------------------------------
update_deps() {
  step "Оновлення залежностей"
  sudo -u "$APP_USER" bash -c "
    cd $APP_DIR
    source .venv/bin/activate
    pip install --quiet --upgrade pip
    pip install --quiet -r requirements.txt
  "
  info "Залежності оновлено."
}

# ---------- міграції ----------------------------------------------------
run_migrations() {
  step "Міграція бази даних"
  sudo -u "$APP_USER" bash -c "
    cd $APP_DIR
    source .venv/bin/activate
    # Показати що буде застосовано
    echo 'Нові міграції:'
    alembic history --indicate-current 2>/dev/null | head -10 || true
    alembic upgrade head
    echo 'Поточна версія: '\$(alembic current)
  "
}

# ---------- конфігурація nginx ------------------------------------------
reload_nginx() {
  step "Перевірка та перезавантаження Nginx"
  if nginx -t &>/dev/null; then
    systemctl reload nginx
    info "Nginx перезавантажено."
  else
    warn "nginx -t провалився. Nginx не перезавантажено."
  fi
}

# ---------- рестарт застосунку ------------------------------------------
restart_app() {
  step "Перезапуск сервісу"
  systemctl restart "$SERVICE"
  info "Сервіс перезапущено."
}

# ---------- health check ------------------------------------------------
health_check() {
  step "Перевірка здоров'я"
  local attempt=1
  while [ $attempt -le $HEALTH_RETRIES ]; do
    local code
    code=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/health 2>/dev/null || echo "000")
    if [ "$code" = "200" ]; then
      info "Health check: ${GREEN}OK${NC} (спроба $attempt/$HEALTH_RETRIES, HTTP $code)"
      return 0
    fi
    warn "Спроба $attempt/$HEALTH_RETRIES: HTTP $code. Очікування ${HEALTH_INTERVAL}s..."
    sleep $HEALTH_INTERVAL
    ((attempt++))
  done
  return 1
}

# ---------- відкат -------------------------------------------------------
rollback() {
  error "Деплой провалився! Виконується відкат..."

  if [ -z "$PREV_HASH" ]; then
    error "Немає збереженого стану для відкату."
    return 1
  fi

  warn "Відкат коду до $PREV_HASH..."
  sudo -u "$APP_USER" bash -c "
    cd $APP_DIR
    git checkout $PREV_HASH
    source .venv/bin/activate
    pip install --quiet -r requirements.txt
  " || true

  warn "Відкат міграції..."
  sudo -u "$APP_USER" bash -c "
    cd $APP_DIR
    source .venv/bin/activate
    alembic downgrade -1
  " 2>/dev/null || warn "Відкат міграції не вдався або не потрібен."

  warn "Перезапуск після відкату..."
  systemctl restart "$SERVICE" || true
  sleep 5

  local code
  code=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/health 2>/dev/null || echo "000")
  if [ "$code" = "200" ]; then
    warn "Відкат успішний. Система працює на попередній версії."
  else
    error "Відкат не допоміг (HTTP $code). Потрібне ручне втручання!"
    journalctl -u "$SERVICE" -n 30 --no-pager
  fi
  exit 1
}

# ---------- головний блок -----------------------------------------------
main() {
  step "Деплой: music_project → $BRANCH"
  echo "  Час: $(date)"
  echo "  Сервер: $(hostname)"

  save_state
  do_backup
  pull_code
  update_deps
  run_migrations
  reload_nginx
  restart_app

  if health_check; then
    step "Деплой завершено успішно"
    NEW_HASH=$(sudo -u "$APP_USER" git -C "$APP_DIR" rev-parse --short HEAD)
    info "Версія: $NEW_HASH"
    info "Час завершення: $(date)"
  else
    rollback
  fi
}

trap 'error "Несподівана помилка! Перевірте стан системи."; journalctl -u $SERVICE -n 20 --no-pager' ERR

main "$@"