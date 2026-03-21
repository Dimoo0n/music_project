#!/usr/bin/env bash
# =============================================================================
# backup.sh — Автоматизоване резервне копіювання
# Використання: ./docs/scripts/backup.sh [full|incremental|config|verify|pre_deploy]
# =============================================================================
set -euo pipefail

APP_DIR="/opt/music_project"
BACKUP_ROOT="/backups"
DB_PATH="$APP_DIR/db.sqlite3"
ENV_PATH="$APP_DIR/.env"
LOG_FILE="/var/log/music_backup.log"

# Ротація: скільки днів зберігати кожен тип
FULL_KEEP_DAYS=30
INCR_KEEP_DAYS=7
CONFIG_KEEP_DAYS=60
PRE_DEPLOY_KEEP_DAYS=14
LOG_KEEP_DAYS=30

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()  { echo -e "${GREEN}[$(date '+%Y-%m-%d %H:%M:%S') INFO]${NC}  $*" | tee -a "$LOG_FILE"; }
warn()  { echo -e "${YELLOW}[$(date '+%Y-%m-%d %H:%M:%S') WARN]${NC}  $*" | tee -a "$LOG_FILE"; }
error() { echo -e "${RED}[$(date '+%Y-%m-%d %H:%M:%S') ERROR]${NC} $*" | tee -a "$LOG_FILE" >&2; }

MODE="${1:-full}"

# ---------- підготовка директорій ---------------------------------------
init_dirs() {
  mkdir -p \
    "$BACKUP_ROOT/db/full" \
    "$BACKUP_ROOT/db/incremental" \
    "$BACKUP_ROOT/db/pre_deploy" \
    "$BACKUP_ROOT/config" \
    "$BACKUP_ROOT/logs"
}

# ---------- ім'я файлу --------------------------------------------------
ts()   { date +%Y%m%d_%H%M%S; }
today(){ date +%Y%m%d; }

# ---------- ПОВНА копія БД ----------------------------------------------
backup_full() {
  local OUT="$BACKUP_ROOT/db/full/music_$(ts).sqlite3"
  info "Повна копія БД → $OUT.gz"

  if [ ! -f "$DB_PATH" ]; then
    warn "SQLite файл не знайдено: $DB_PATH. Пропускаємо."
    return
  fi

  sqlite3 "$DB_PATH" ".backup $OUT"
  gzip "$OUT"

  # Хеш для верифікації
  sha256sum "${OUT}.gz" >> "$BACKUP_ROOT/db/full/checksums.sha256"
  info "Повна копія створена: $(du -sh "${OUT}.gz" | cut -f1)"

  # Ротація
  find "$BACKUP_ROOT/db/full" -name "music_*.sqlite3.gz" \
    -mtime "+$FULL_KEEP_DAYS" -delete
  info "Ротація: видалено копії старші за $FULL_KEEP_DAYS днів."
}

# ---------- ІНКРЕМЕНТАЛЬНА копія (WAL) ----------------------------------
backup_incremental() {
  local OUT="$BACKUP_ROOT/db/incremental/wal_$(ts).sqlite3-wal"
  info "Інкрементальна копія (WAL) → $OUT"

  if [ ! -f "$DB_PATH" ]; then
    warn "SQLite файл не знайдено. Пропускаємо."
    return
  fi

  # Checkpoint перед копіюванням
  sqlite3 "$DB_PATH" "PRAGMA wal_checkpoint(TRUNCATE);" &>/dev/null || true

  if [ -f "${DB_PATH}-wal" ] && [ -s "${DB_PATH}-wal" ]; then
    cp "${DB_PATH}-wal" "$OUT"
    gzip "$OUT"
    info "WAL скопійовано: $(du -sh "${OUT}.gz" | cut -f1)"
  else
    info "WAL порожній або відсутній — змін з останнього checkpoint немає."
    # Копіюємо мінімальний snapshot БД
    sqlite3 "$DB_PATH" ".backup ${OUT%.wal}"
    gzip "${OUT%.wal}"
  fi

  # Ротація
  find "$BACKUP_ROOT/db/incremental" \
    -name "wal_*" -mtime "+$INCR_KEEP_DAYS" -delete
  info "Ротація інкрементальних: видалено копії старші за $INCR_KEEP_DAYS днів."
}

# ---------- PRE-DEPLOY копія --------------------------------------------
backup_pre_deploy() {
  local OUT="$BACKUP_ROOT/db/pre_deploy/pre_deploy_$(ts).sqlite3"
  info "Pre-deploy backup → $OUT.gz"

  if [ -f "$DB_PATH" ]; then
    sqlite3 "$DB_PATH" ".backup $OUT"
    gzip "$OUT"
    sha256sum "${OUT}.gz" >> "$BACKUP_ROOT/db/pre_deploy/checksums.sha256"
    info "Pre-deploy backup: $(du -sh "${OUT}.gz" | cut -f1)"
  fi

  # Також зберегти .env
  local ENV_OUT="$BACKUP_ROOT/db/pre_deploy/env_$(ts).bak"
  cp "$ENV_PATH" "$ENV_OUT" 2>/dev/null && chmod 600 "$ENV_OUT" || true

  # Ротація
  find "$BACKUP_ROOT/db/pre_deploy" \
    -name "pre_deploy_*.sqlite3.gz" -mtime "+$PRE_DEPLOY_KEEP_DAYS" -delete
}

# ---------- КОНФІГУРАЦІЯ ------------------------------------------------
backup_config() {
  local OUT="$BACKUP_ROOT/config/configs_$(ts).tar.gz"
  info "Backup конфігурацій → $OUT"

  tar -czf "$OUT" \
    "$APP_DIR/.env" \
    /etc/nginx/sites-available/music_project \
    /etc/systemd/system/music_project.service \
    "$APP_DIR/logging.json" \
    2>/dev/null || true

  chmod 600 "$OUT"
  sha256sum "$OUT" >> "$BACKUP_ROOT/config/checksums.sha256"
  info "Конфігурації збережено: $(du -sh "$OUT" | cut -f1)"

  # Ротація
  find "$BACKUP_ROOT/config" \
    -name "configs_*.tar.gz" -mtime "+$CONFIG_KEEP_DAYS" -delete
}

# ---------- ЛОГИ --------------------------------------------------------
backup_logs() {
  local YESTERDAY
  YESTERDAY=$(date -d "yesterday" +%Y%m%d 2>/dev/null || date -v-1d +%Y%m%d)
  local OUT="$BACKUP_ROOT/logs/nginx_${YESTERDAY}.tar.gz"
  info "Backup логів → $OUT"

  tar -czf "$OUT" \
    /var/log/nginx/access.log.1 \
    /var/log/nginx/error.log.1 \
    2>/dev/null || true

  # journald
  journalctl -u music_project \
    --since "${YESTERDAY} 00:00:00" \
    --until "${YESTERDAY} 23:59:59" \
    --output=export 2>/dev/null \
    | gzip > "$BACKUP_ROOT/logs/app_${YESTERDAY}.journal.gz" || true

  # Ротація
  find "$BACKUP_ROOT/logs" -mtime "+$LOG_KEEP_DAYS" -delete
  info "Логи збережено."
}

# ---------- ВЕРИФІКАЦІЯ -------------------------------------------------
verify_backups() {
  info "Перевірка цілісності резервних копій..."
  local errors=0

  # Перевірити останній full backup
  local latest_full
  latest_full=$(ls -t "$BACKUP_ROOT/db/full/"*.sqlite3.gz 2>/dev/null | head -1 || echo "")

  if [ -z "$latest_full" ]; then
    error "Повна копія не знайдена!"
    ((errors++))
  else
    local tmp
    tmp=$(mktemp)
    gunzip -c "$latest_full" > "$tmp"
    local result
    result=$(sqlite3 "$tmp" "PRAGMA integrity_check;" 2>&1 || echo "ERROR")
    rm -f "$tmp"

    if [ "$result" = "ok" ]; then
      info "Full backup OK: $(basename "$latest_full")"
    else
      error "Full backup пошкоджено: $(basename "$latest_full")"
      ((errors++))
    fi
  fi

  # Перевірити хеш-суми
  if [ -f "$BACKUP_ROOT/db/full/checksums.sha256" ]; then
    local invalid
    invalid=$(sha256sum --check "$BACKUP_ROOT/db/full/checksums.sha256" 2>/dev/null \
      | grep "FAILED" || echo "")
    if [ -n "$invalid" ]; then
      error "Хеш-суми не співпадають:"
      echo "$invalid"
      ((errors++))
    else
      info "Хеш-суми повних копій: OK"
    fi
  fi

  if [ "$errors" -eq 0 ]; then
    info "Верифікація завершена: всі копії валідні."
  else
    error "Верифікація завершена: знайдено $errors помилок!"
    exit 1
  fi
}

# ---------- головний блок -----------------------------------------------
main() {
  init_dirs
  info "=== Backup ($MODE) розпочато ==="

  case "$MODE" in
    full)        backup_full; backup_config; backup_logs ;;
    incremental) backup_incremental ;;
    config)      backup_config ;;
    pre_deploy)  backup_pre_deploy ;;
    verify)      verify_backups ;;
    logs)        backup_logs ;;
    all)         backup_full; backup_config; backup_logs; verify_backups ;;
    *)
      echo "Використання: $0 [full|incremental|config|pre_deploy|verify|logs|all]"
      echo ""
      echo "  full        — повна копія БД + конфігурацій + логів (щонеділі)"
      echo "  incremental — WAL-snapshot БД (щодня пн–сб)"
      echo "  config      — лише конфігурація"
      echo "  pre_deploy  — копія перед оновленням"
      echo "  verify      — перевірка цілісності копій"
      echo "  logs        — архів логів"
      echo "  all         — все вищезазначене"
      exit 1
      ;;
  esac

  info "=== Backup ($MODE) завершено ==="
}

main
