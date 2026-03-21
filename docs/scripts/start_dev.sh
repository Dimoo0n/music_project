#!/usr/bin/env bash
# =============================================================================
# start_dev.sh — Запуск застосунку у dev-режимі (з hot reload)
# Використання: ./docs/scripts/start_dev.sh
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
LOG_LEVEL="${LOG_LEVEL:-info}"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'
info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; }
step()  { echo -e "${CYAN}[STEP]${NC}  $*"; }

# ---------- перевірки ---------------------------------------------------
check_env() {
  step "Перевірка середовища..."

  # Python
  if ! command -v python3 &>/dev/null; then
    error "Python3 не знайдено. Встановіть Python 3.11+."
    exit 1
  fi
  PYTHON_VER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
  info "Python: $PYTHON_VER"

  # venv
  if [ ! -f "$APP_DIR/.venv/bin/activate" ]; then
    warn "venv не знайдено. Створення..."
    python3 -m venv "$APP_DIR/.venv"
    info "venv створено."
  fi

  # .env
  if [ ! -f "$APP_DIR/.env" ]; then
    warn ".env не знайдено. Копіювання з .env.example..."
    if [ -f "$APP_DIR/.env.example" ]; then
      cp "$APP_DIR/.env.example" "$APP_DIR/.env"
      warn "Відредагуйте $APP_DIR/.env перед використанням у production!"
    else
      cat > "$APP_DIR/.env" << 'EOF'
# Автоматично згенеровано start_dev.sh
DB_URL=sqlite+aiosqlite:///./db.sqlite3
SECRET_KEY=dev-secret-key-change-in-production
EOF
      warn "Створено .env з dev-значеннями."
    fi
  fi
}

# ---------- залежності --------------------------------------------------
install_deps() {
  step "Перевірка залежностей..."
  source "$APP_DIR/.venv/bin/activate"

  # Перевірити чи змінився requirements.txt
  REQS_HASH_FILE="$APP_DIR/.venv/.reqs_hash"
  CURRENT_HASH=$(sha256sum "$APP_DIR/requirements.txt" | cut -d' ' -f1)
  CACHED_HASH=$(cat "$REQS_HASH_FILE" 2>/dev/null || echo "")

  if [ "$CURRENT_HASH" != "$CACHED_HASH" ]; then
    info "requirements.txt змінився. Встановлення залежностей..."
    pip install --quiet --upgrade pip
    pip install --quiet -r "$APP_DIR/requirements.txt"
    echo "$CURRENT_HASH" > "$REQS_HASH_FILE"
    info "Залежності встановлено."
  else
    info "Залежності актуальні."
  fi
}

# ---------- міграції ----------------------------------------------------
run_migrations() {
  step "Застосування міграцій..."
  cd "$APP_DIR"
  source .venv/bin/activate
  alembic upgrade head
  info "Міграції застосовано. Версія: $(alembic current 2>/dev/null | head -1)"
}

# ---------- pre-commit (опціонально) ------------------------------------
setup_precommit() {
  if command -v pre-commit &>/dev/null && [ -f "$APP_DIR/.pre-commit-config.yaml" ]; then
    step "Перевірка pre-commit хуків..."
    cd "$APP_DIR" && pre-commit install --quiet 2>/dev/null || true
  fi
}

# ---------- запуск -------------------------------------------------------
start_server() {
  step "Запуск dev-сервера..."
  echo ""
  echo -e "  ${GREEN}●${NC} Застосунок:  http://$HOST:$PORT"
  echo -e "  ${GREEN}●${NC} Swagger UI:  http://$HOST:$PORT/docs"
  echo -e "  ${GREEN}●${NC} ReDoc:       http://$HOST:$PORT/redoc"
  echo -e "  ${YELLOW}●${NC} Hot reload:  увімкнено"
  echo -e "  ${YELLOW}●${NC} Log level:   $LOG_LEVEL"
  echo ""
  echo "  Зупинка: Ctrl+C"
  echo ""

  cd "$APP_DIR"
  source .venv/bin/activate
  exec uvicorn src.main:app \
    --host "$HOST" \
    --port "$PORT" \
    --reload \
    --reload-dir src \
    --log-level "$LOG_LEVEL"
}

# ---------- головний блок -----------------------------------------------
main() {
  echo -e "${CYAN}=== Dev Start: music_project ===${NC}"
  check_env
  install_deps
  run_migrations
  setup_precommit
  start_server
}

main "$@"
