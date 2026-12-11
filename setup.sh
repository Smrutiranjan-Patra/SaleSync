#!/usr/bin/env bash
# One-time setup for SaleSync (macOS / Linux).
#
#   ./setup.sh               check prerequisites, configure, build and start
#   ./setup.sh --with-tests  also run the automated test suite at the end
#
# Safe to run again: an existing .env is kept and only missing pieces are fixed.

set -euo pipefail
cd "$(dirname "$0")"

RUN_TESTS=false
for arg in "$@"; do
  case "$arg" in
    --with-tests) RUN_TESTS=true ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg"; exit 1 ;;
  esac
done

# ---------- output helpers ----------
if [ -t 1 ]; then B=$'\e[1m'; G=$'\e[32m'; Y=$'\e[33m'; R=$'\e[31m'; N=$'\e[0m'; else B= G= Y= R= N=; fi
step() { echo; echo "${B}==> $*${N}"; }
ok()   { echo "  ${G}✔${N} $*"; }
warn() { echo "  ${Y}!${N} $*"; }
fail() { echo "  ${R}✘ $*${N}" >&2; echo "  See SETUP.md, section 7 (Troubleshooting)." >&2; exit 1; }
ask()  { local reply; read -r -p "  $1 [y/N] " reply || true; [[ "$reply" =~ ^[Yy]$ ]]; }

OS="$(uname -s)"

# ---------- 1. Docker ----------
step "Checking Docker"

install_docker() {
  case "$OS" in
    Darwin)
      if command -v brew >/dev/null 2>&1; then
        ask "Docker is not installed. Install Docker Desktop with Homebrew now?" || return 1
        brew install --cask docker
      else
        return 1
      fi ;;
    Linux)
      ask "Docker is not installed. Install it now with Docker's official script (needs sudo)?" || return 1
      curl -fsSL https://get.docker.com | sudo sh
      sudo usermod -aG docker "$USER" || true
      warn "You were added to the 'docker' group. If later commands say 'permission denied', log out and back in, then re-run ./setup.sh"
      ;;
    *) return 1 ;;
  esac
}

if ! command -v docker >/dev/null 2>&1; then
  install_docker || fail "Docker is required. Install it from https://docs.docker.com/get-docker/ and re-run ./setup.sh"
fi
ok "Docker installed: $(docker --version)"

# Make sure the Docker engine is running (start Docker Desktop on macOS if needed).
if ! docker info >/dev/null 2>&1; then
  if [ "$OS" = "Darwin" ]; then
    warn "Docker is not running; starting Docker Desktop…"
    open -a Docker || fail "Could not start Docker Desktop. Open it manually and re-run ./setup.sh"
  elif [ "$OS" = "Linux" ] && command -v systemctl >/dev/null 2>&1; then
    warn "Docker is not running; starting the service (may ask for sudo)…"
    sudo systemctl start docker || true
  fi
  printf "  waiting for Docker"
  for _ in $(seq 1 90); do
    docker info >/dev/null 2>&1 && break
    printf "."; sleep 2
  done
  echo
  docker info >/dev/null 2>&1 || fail "Docker is not running (or you lack permission). Start Docker and re-run ./setup.sh"
fi
ok "Docker engine is running"

if docker compose version >/dev/null 2>&1; then
  COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE=(docker-compose)
else
  fail "Docker Compose v2 is missing. Update Docker Desktop, or install the 'docker-compose-plugin' package."
fi
ok "Compose available: $("${COMPOSE[@]}" version --short 2>/dev/null || echo yes)"

command -v curl >/dev/null 2>&1 || fail "curl is required (used for health checks). Please install curl."

# ---------- 2. Configuration ----------
step "Configuring .env"

get_env() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- || true; }
set_env() {  # set_env KEY VALUE  (portable, no sed -i differences)
  local tmp; tmp="$(mktemp)"
  if grep -qE "^$1=" .env; then
    awk -v k="$1" -v v="$2" 'BEGIN{FS=OFS="="} $1==k {print k"="v; next} {print}' .env > "$tmp"
  else
    cat .env > "$tmp"; echo "$1=$2" >> "$tmp"
  fi
  cat "$tmp" > .env; rm -f "$tmp"
}
random_secret() {
  if command -v openssl >/dev/null 2>&1; then openssl rand -hex 32
  else LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 64; fi
}

if [ ! -f .env ]; then
  cp .env.example .env
  ok "Created .env from .env.example"
else
  ok "Keeping existing .env"
fi

secret="$(get_env JWT_SECRET)"
if [ -z "$secret" ] || [[ "$secret" == replace-with* ]] || [ ${#secret} -lt 32 ]; then
  set_env JWT_SECRET "$(random_secret)"
  ok "Generated a random JWT_SECRET"
fi

# Ports: if one is taken by something else, pick the next free one.
port_in_use() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
project_running() { [ -n "$("${COMPOSE[@]}" ps -q 2>/dev/null)" ]; }

if project_running; then
  ok "Services already running; keeping configured ports"
else
  for pair in FRONTEND_PORT:3000 BACKEND_PORT:8000 MAILPIT_UI_PORT:8025 MYSQL_HOST_PORT:3307; do
    key="${pair%%:*}"; port="$(get_env "$key")"; port="${port:-${pair##*:}}"
    original="$port"
    while port_in_use "$port"; do port=$((port + 1)); done
    if [ "$port" != "$original" ]; then
      warn "Port $original ($key) is in use; using $port instead"
    fi
    set_env "$key" "$port"
  done
fi
set_env FRONTEND_URL "http://localhost:$(get_env FRONTEND_PORT)"
ok "Ports: app $(get_env FRONTEND_PORT), API $(get_env BACKEND_PORT), mail $(get_env MAILPIT_UI_PORT), MySQL $(get_env MYSQL_HOST_PORT)"

# ---------- 3. Build & start ----------
step "Building images (first run downloads ~1 GB and takes a few minutes)"
"${COMPOSE[@]}" build

step "Starting services"
"${COMPOSE[@]}" up -d

wait_for() {  # wait_for NAME URL TIMEOUT_SECONDS
  printf "  waiting for %s" "$1"
  for _ in $(seq 1 "$3"); do
    if curl -fsS -o /dev/null "$2"; then echo; ok "$1 is up"; return 0; fi
    printf "."; sleep 2
  done
  echo
  return 1
}

FRONTEND_PORT="$(get_env FRONTEND_PORT)"; BACKEND_PORT="$(get_env BACKEND_PORT)"; MAILPIT_UI_PORT="$(get_env MAILPIT_UI_PORT)"
wait_for "API" "http://localhost:$BACKEND_PORT/api/health" 120 || {
  "${COMPOSE[@]}" logs --tail=40 backend db
  fail "The API did not start. See the logs above, or run: ./app.sh logs"
}
wait_for "web app" "http://localhost:$FRONTEND_PORT/" 60 || fail "The web app did not start. Run: ./app.sh logs frontend"

# ---------- 4. Tests (optional) ----------
if $RUN_TESTS; then
  step "Running the automated tests"
  "${COMPOSE[@]}" run --rm backend pytest || fail "Some tests failed (see above)."
  ok "All tests passed"
fi

# ---------- Done ----------
cat <<EOF

${G}${B}Setup complete.${N}

  Web app        http://localhost:$FRONTEND_PORT
  API docs       http://localhost:$BACKEND_PORT/docs
  Email inbox    http://localhost:$MAILPIT_UI_PORT

  Demo logins
    Admin     admin@example.com     Admin@123
    Manager   manager@example.com   Manager@123
    Sales     sales@example.com     Sales@123

  Start / stop later with:  ./app.sh start | stop | restart | status | logs | test
  Test walkthrough & help:  SETUP.md
EOF
