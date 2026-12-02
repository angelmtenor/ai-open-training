#!/usr/bin/env bash
# Per-user tools: uv (Python), Node.js LTS via nvm, git defaults, and Claude Code.
# Works on Ubuntu (WSL, native, VM) and macOS. Do NOT run with sudo.
#
# Usage:   ./setup_user.sh            # everything
#          ./setup_user.sh --no-claude  # skip Claude Code
# Then open a new terminal (or `source ~/.bashrc` / `source ~/.zshrc`).
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
info() { echo -e "${GREEN}▸ $*${NC}"; }
warn() { echo -e "${YELLOW}⚠ $*${NC}"; }
fail() { echo -e "${RED}✗ $*${NC}"; exit 1; }

[[ $EUID -ne 0 ]] || fail "Run as your normal user, not with sudo."
command -v curl >/dev/null || fail "curl is missing (Ubuntu: sudo ./setup_sudo.sh · macOS: brew bundle)."
command -v git  >/dev/null || fail "git is missing (Ubuntu: sudo ./setup_sudo.sh · macOS: brew bundle)."

case "${SHELL:-/bin/bash}" in
  */zsh) RC="$HOME/.zshrc" ;;
  *)     RC="$HOME/.bashrc" ;;
esac
touch "$RC"

append_once() {  # append_once "<marker>" "<line>"
  grep -qF "$1" "$RC" || { printf '\n%s\n%s\n' "$1" "$2" >> "$RC"; info "Added to $RC: $1"; }
}

# ~/.local/bin on PATH (uv and Claude Code install there)
append_once "# ai-open-training: local bin" 'export PATH="$HOME/.local/bin:$PATH"'
export PATH="$HOME/.local/bin:$PATH"

# git defaults — only set what is missing, never overwrite
git config --global init.defaultBranch main
git config --global pull.rebase false
if ! git config --global user.name >/dev/null; then
  warn "git user.name is not set. Run: git config --global user.name \"Your Name\""
fi
if ! git config --global user.email >/dev/null; then
  warn "git user.email is not set. Run: git config --global user.email \"you@example.com\""
fi

# uv — Python versions, virtual environments and packages
if command -v uv >/dev/null; then
  info "uv present ($(uv --version)); updating…"
  uv self update >/dev/null 2>&1 || true
else
  info "Installing uv…"
  curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
fi
uv python install 3.14 >/dev/null && info "Python 3.14 available through uv."

# Node.js LTS via nvm — needed by some tools (MCP servers, front-ends, commitlint)
export NVM_DIR="$HOME/.nvm"
if [[ ! -s "$NVM_DIR/nvm.sh" ]]; then
  info "Installing nvm…"
  curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash >/dev/null
fi
# shellcheck disable=SC1091
. "$NVM_DIR/nvm.sh"
nvm install --lts >/dev/null 2>&1 && nvm alias default 'lts/*' >/dev/null
info "Node $(node --version) ready."

# Claude Code — native installer (auto-updates). Docs: https://code.claude.com/docs/en/setup
if [[ "${1:-}" != "--no-claude" ]]; then
  if command -v claude >/dev/null; then
    info "Claude Code present ($(claude --version 2>/dev/null | head -1))."
  else
    info "Installing Claude Code…"
    curl -fsSL https://claude.ai/install.sh | bash >/dev/null
  fi
fi

info "User setup complete. Open a new terminal, then run ./check_env.sh"
