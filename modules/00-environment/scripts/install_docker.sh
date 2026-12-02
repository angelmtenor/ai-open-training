#!/usr/bin/env bash
# Docker Engine + Compose + Buildx from Docker's official apt repository (Ubuntu, incl. WSL).
# Follows https://docs.docker.com/engine/install/ubuntu/
#
# Usage:   sudo ./install_docker.sh
# Then log out and back in (or run `newgrp docker`) so your user can run docker without sudo.
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
info() { echo -e "${GREEN}▸ $*${NC}"; }
warn() { echo -e "${YELLOW}⚠ $*${NC}"; }
fail() { echo -e "${RED}✗ $*${NC}"; exit 1; }

[[ $EUID -eq 0 ]] || fail "Run with sudo: sudo $0"
TARGET_USER="${SUDO_USER:-}"

if command -v docker >/dev/null && docker compose version >/dev/null 2>&1; then
  info "Docker and Compose are already installed: $(docker --version)"
else
  info "Removing conflicting distro packages (if any)…"
  for pkg in docker.io docker-doc docker-compose docker-compose-v2 podman-docker containerd runc; do
    apt-get remove -y "$pkg" >/dev/null 2>&1 || true
  done

  info "Adding Docker's apt repository…"
  apt-get update -y
  apt-get install -y ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  # shellcheck disable=SC1091
  CODENAME="$(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")"
  cat > /etc/apt/sources.list.d/docker.sources <<SRC
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${CODENAME}
Components: stable
Signed-By: /etc/apt/keyrings/docker.asc
SRC

  info "Installing Docker Engine, CLI, Buildx and Compose…"
  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

if [[ -n "$TARGET_USER" && "$TARGET_USER" != "root" ]]; then
  usermod -aG docker "$TARGET_USER"
  info "Added '$TARGET_USER' to the docker group."
fi

if command -v systemctl >/dev/null && systemctl is-system-running >/dev/null 2>&1; then
  systemctl enable --now docker >/dev/null
else
  warn "systemd is not running. On WSL, enable it in /etc/wsl.conf ([boot] systemd=true) and run 'wsl --shutdown'."
  service docker start || true
fi

docker run --rm hello-world >/dev/null && info "Docker works (hello-world ran)."
warn "Log out and back in (WSL: close the terminal, or run 'newgrp docker') to use docker without sudo."
