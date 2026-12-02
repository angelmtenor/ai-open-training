#!/usr/bin/env bash
# Checks that this machine is ready for the course. Read-only: it installs nothing.
# Works on Ubuntu (WSL, native, VM) and macOS (bash 3.2 compatible).
#
# Usage:   ./check_env.sh          # exit code 0 when every required tool is present
set -uo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; DIM='\033[2m'; NC='\033[0m'
missing=0

ok()   { printf "  ${GREEN}✓${NC} %-16s %s\n" "$1" "$2"; }
bad()  { printf "  ${RED}✗${NC} %-16s ${DIM}%s${NC}\n" "$1" "$2"; missing=$((missing + 1)); }
opt()  { printf "  ${YELLOW}○${NC} %-16s ${DIM}%s${NC}\n" "$1" "$2"; }

# check <name> <command> <version-cmd> <hint> [optional]
check() {
  local name="$1" cmd="$2" ver="$3" hint="$4" optional="${5:-}"
  if command -v "$cmd" >/dev/null 2>&1; then
    ok "$name" "$(eval "$ver" 2>/dev/null | head -1)"
  elif [[ -n "$optional" ]]; then
    opt "$name" "optional — $hint"
  else
    bad "$name" "$hint"
  fi
}

# ── Platform ─────────────────────────────────────────────────────────────────
OS="$(uname -s)"
if [[ "$OS" == "Darwin" ]]; then
  PLATFORM="macOS $(sw_vers -productVersion)"
  MEM_GB=$(( $(sysctl -n hw.memsize) / 1024 / 1024 / 1024 ))
  DISK_GB=$(df -g "$HOME" | awk 'NR==2 {print $4}')
  SETUP_HINT="brew bundle --file=modules/00-environment/macos/Brewfile"
else
  # shellcheck disable=SC1091
  PLATFORM="$(. /etc/os-release 2>/dev/null && echo "${PRETTY_NAME:-Linux}")"
  grep -qi microsoft /proc/version 2>/dev/null && PLATFORM="$PLATFORM (WSL)"
  MEM_GB=$(( $(awk '/MemTotal/ {print $2}' /proc/meminfo) / 1024 / 1024 ))
  DISK_GB=$(df -BG "$HOME" | awk 'NR==2 {gsub("G","",$4); print $4}')
  SETUP_HINT="sudo ./setup_sudo.sh"
fi

echo
echo "AI Open Training — environment check"
echo "Platform: $PLATFORM · RAM: ${MEM_GB} GB · free disk: ${DISK_GB} GB"
[[ $MEM_GB -lt 8 ]]   && echo -e "  ${YELLOW}⚠ Less than 8 GB RAM: rungs 1–2 only. 16 GB recommended for Compose and Kubernetes.${NC}"
[[ $DISK_GB -lt 30 ]] && echo -e "  ${YELLOW}⚠ Less than 30 GB free: container images and models need space.${NC}"
if [[ "$PLATFORM" == *WSL* && "$PWD" == /mnt/* ]]; then
  echo -e "  ${YELLOW}⚠ You are under /mnt/ (the Windows disk). Clone repos in your Linux home (~/) — it is much faster.${NC}"
fi

# ── Required ─────────────────────────────────────────────────────────────────
echo; echo "Required"
check "git"            git     "git --version"                 "$SETUP_HINT"
check "make"           make    "make --version"                "$SETUP_HINT"
check "curl"           curl    "curl --version | cut -d' ' -f1-2" "$SETUP_HINT"
check "uv"             uv      "uv --version"                  "./setup_user.sh"
if command -v uv >/dev/null 2>&1; then
  PY="$(uv python find 3.14 2>/dev/null || uv python find 2>/dev/null || true)"
  if [[ -n "$PY" ]]; then ok "python (uv)" "$("$PY" --version 2>&1)"; else bad "python (uv)" "uv python install 3.14"; fi
fi
check "node"           node    "node --version"                "./setup_user.sh (installs nvm + Node LTS)"
check "docker"         docker  "docker --version"              "Linux: sudo ./install_docker.sh · macOS: see README (Colima or Docker Desktop)"
if command -v docker >/dev/null 2>&1; then
  if docker compose version >/dev/null 2>&1; then ok "docker compose" "$(docker compose version --short)"; else bad "docker compose" "install the compose plugin (install_docker.sh does it)"; fi
  if docker info >/dev/null 2>&1; then ok "docker daemon" "running, no sudo needed"
  else bad "docker daemon" "not reachable: start it (Linux: sudo service docker start · macOS: colima start) or re-login for the docker group"; fi
fi
check "claude"         claude  "claude --version"              "curl -fsSL https://claude.ai/install.sh | bash"

# ── Optional (later modules) ─────────────────────────────────────────────────
echo; echo "Optional (needed later)"
check "gh"             gh      "gh --version"                  "GitHub CLI — module 15 (CI/CD)" optional
check "ollama"         ollama  "ollama --version"              "local LLMs instead of an API key — modules 05+" optional
check "kubectl"        kubectl "kubectl version --client 2>/dev/null | head -1" "module 16 (Kubernetes)" optional
check "k3d"            k3d     "k3d version | head -1"         "module 16 (Kubernetes)" optional
if [[ -n "${ANTHROPIC_API_KEY:-}" ]]; then ok "ANTHROPIC_API_KEY" "set in this shell"
else opt "ANTHROPIC_API_KEY" "optional — or use Ollama; labs read it from their .env"; fi

echo
if [[ $missing -eq 0 ]]; then
  echo -e "${GREEN}All required tools are ready. On to module 01!${NC}"
else
  echo -e "${RED}$missing required item(s) missing.${NC} Follow the hints above, open a new terminal, and run this again."
fi
exit $missing
