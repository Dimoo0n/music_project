#!/usr/bin/env bash
# =============================================================================
# start_prod.sh — Запуск застосунку у production-режимі
# Використання: sudo ./docs/scripts/start_prod.sh
# =============================================================================
set -euo pipefail

APP_DIR="/opt/music_project"
SERVICE="music_project"
LOG_LINES=20

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; }

# ---------- передумови --------------------------------------------------
check_requirements() {
  info "Перевірка передумов..."
  [ -f "$APP_DIR/.env" ]              || { error ".env не знайдено в $APP_DIR"; exit 1; }
  [ -f "$APP_DIR/.venv/bin/uvicorn" ] || { error "venv не знайдено. Виконайте: python3 -m venv $APP_DIR/.venv && pip install -r requirements.txt"; exit 1; }
  systemctl is-enabled nginx &>/dev/null || warn "Nginx не увімкнено як systemd-сервіс"
}

# ---------- nginx -------------------------------------------------------
start_nginx() {
  info "Nginx..."
  if systemctl is-active nginx &>/dev/null; then
    info "Nginx вже запущено. Перезавантаження конфігурації..."
    nginx -t && systemctl reload nginx
  else
    systemctl start nginx
    info "Nginx запущено."
  fi
}

# ---------- застосунок --------------------------------------------------
start_app() {
  info "Застосунок (Uvicorn через systemd)..."
  if systemctl is-active "$SERVICE" &>/dev/null; then
    warn "$SERVICE вже запущено. Пропускаємо."
  else
    systemctl start "$SERVICE"
    info "$SERVICE запущено."
  fi
}

# ---------- міграції ----------------------------------------------------
run_migrations() {
  info "Застосування міграцій Alembic..."
  sudo -u music_app bash -c "
    cd $APP_DIR
    source .venv/bin/activate
    alembic upgrade head
    echo 'Поточна версія схеми: '\$(alembic current)
  "
}

# ---------- health check ------------------------------------------------
health_check() {
  info "Очікування старту (5 сек)..."
  sleep 5
  local code
  code=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/health 2>/dev/null || echo "000")
  if [ "$code" = "200" ]; then
    info "Health check: ${GREEN}OK${NC} (HTTP $code)"
  else
    error "Health check провалився (HTTP $code). Логи:"
    journalctl -u "$SERVICE" -n "$LOG_LINES" --no-pager
    exit 1
  fi
}

# ---------- головний блок -----------------------------------------------
main() {
  info "=== Production Start: music_project ==="
  check_requirements
  run_migrations
  start_nginx
  start_app
  health_check
  info "=== Запуск завершено успішно ==="
  info "API:     http://127.0.0.1:8000"
  info "Docs:    https://your-domain.com/docs"
  info "Статус:  sudo systemctl status $SERVICE"
}

main "$@"
