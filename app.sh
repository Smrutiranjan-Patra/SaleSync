#!/usr/bin/env bash
# Start, stop and inspect the SaleSync services (macOS / Linux).
# Run ./setup.sh once first.

set -euo pipefail
cd "$(dirname "$0")"

usage() {
  cat <<EOF
Usage: ./app.sh <command> [service]

  start            Start all services (database, mail, API, web app)
  stop             Stop all services (data is kept)
  restart          Stop, then start
  status           Show services, their health and the URLs
  logs [service]   Follow logs (services: frontend, backend, db, mailpit)
  test             Run the automated backend tests
  rebuild          Rebuild images after code changes, then start
  reset            Stop and DELETE all data, then start fresh with demo data

Full guide: SETUP.md
EOF
}

if [ -t 1 ]; then B=$'\e[1m'; G=$'\e[32m'; R=$'\e[31m'; N=$'\e[0m'; else B= G= R= N=; fi
fail() { echo "${R}✘ $*${N}" >&2; exit 1; }

case "${1:-}" in -h|--help|help|"") usage; exit 0 ;; esac

[ -f .env ] || fail "No .env found. Run ./setup.sh first."
command -v docker >/dev/null 2>&1 || fail "Docker is not installed. Run ./setup.sh first."
docker info >/dev/null 2>&1 || fail "Docker is not running. Start Docker Desktop (or 'sudo systemctl start docker') and try again."
if docker compose version >/dev/null 2>&1; then COMPOSE=(docker compose); else COMPOSE=(docker-compose); fi

env_val() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- || true; }
FRONTEND_PORT="$(env_val FRONTEND_PORT)"; FRONTEND_PORT="${FRONTEND_PORT:-3000}"
BACKEND_PORT="$(env_val BACKEND_PORT)"; BACKEND_PORT="${BACKEND_PORT:-8000}"
MAILPIT_UI_PORT="$(env_val MAILPIT_UI_PORT)"; MAILPIT_UI_PORT="${MAILPIT_UI_PORT:-8025}"

urls() {
  cat <<EOF

  Web app        http://localhost:$FRONTEND_PORT
  API docs       http://localhost:$BACKEND_PORT/docs
  Email inbox    http://localhost:$MAILPIT_UI_PORT
EOF
}

wait_ready() {
  printf "Waiting for the application"
  for _ in $(seq 1 90); do
    if curl -fsS -o /dev/null "http://localhost:$BACKEND_PORT/api/health" 2>/dev/null \
       && curl -fsS -o /dev/null "http://localhost:$FRONTEND_PORT/" 2>/dev/null; then
      echo; echo "${G}${B}Application is running.${N}"; urls; return 0
    fi
    printf "."; sleep 2
  done
  echo
  fail "Services did not become ready. Check: ./app.sh logs"
}

start() { "${COMPOSE[@]}" up -d && wait_ready; }

case "${1:-}" in
  start)   start ;;
  stop)    "${COMPOSE[@]}" stop && echo "${G}Stopped.${N} Data is kept; run ./app.sh start to resume." ;;
  restart) "${COMPOSE[@]}" stop && start ;;
  status)  "${COMPOSE[@]}" ps; urls ;;
  logs)    shift; "${COMPOSE[@]}" logs -f --tail=100 "$@" ;;
  test)    "${COMPOSE[@]}" run --rm backend pytest ;;
  rebuild) "${COMPOSE[@]}" up -d --build && wait_ready ;;
  reset)
    read -r -p "This deletes ALL orders, products and users and reloads demo data. Continue? [y/N] " reply
    [[ "$reply" =~ ^[Yy]$ ]] || { echo "Cancelled."; exit 0; }
    "${COMPOSE[@]}" down -v && start ;;
  -h|--help|help|"") usage ;;
  *) usage; fail "Unknown command: $1" ;;
esac
