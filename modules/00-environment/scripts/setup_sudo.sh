#!/usr/bin/env bash
# System packages for an Ubuntu 26.04 dev machine (WSL, native or VM).
#
# Usage:   sudo ./setup_sudo.sh [--gpu]
#   --gpu  also install the NVIDIA driver, CUDA toolkit and nvtop (native/VM only; reboot after).
#
# Safe to re-run: apt skips what is already installed.
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
info() { echo -e "${GREEN}▸ $*${NC}"; }
warn() { echo -e "${YELLOW}⚠ $*${NC}"; }
fail() { echo -e "${RED}✗ $*${NC}"; exit 1; }

[[ $EUID -eq 0 ]] || fail "Run with sudo: sudo $0 $*"
grep -qi ubuntu /etc/os-release || warn "This script targets Ubuntu; other distros may need changes."

export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a

curl -fsS --max-time 10 https://archive.ubuntu.com >/dev/null 2>&1 \
  || curl -fsS --max-time 10 https://pypi.org >/dev/null 2>&1 \
  || fail "No internet connection (or a proxy blocks it)."

PACKAGES=(
  git make curl wget ca-certificates gnupg unzip jq
  build-essential pkg-config
  python3 python3-venv python3-pip pipx
  htop tree nano xclip openssh-client
)

info "Updating package lists and upgrading the system…"
apt-get update -y
apt-get full-upgrade -y

info "Installing base packages…"
apt-get install -y --no-install-recommends "${PACKAGES[@]}"
apt-get autoremove -y

if [[ "${1:-}" == "--gpu" ]]; then
  if grep -qi microsoft /proc/version; then
    warn "WSL detected: install the NVIDIA driver on Windows, not here. Skipping GPU driver."
  else
    info "Installing NVIDIA driver and CUDA toolkit…"
    apt-get install -y ubuntu-drivers-common nvidia-cuda-toolkit nvtop
    ubuntu-drivers install || warn "ubuntu-drivers could not pick a driver; install one manually."
    warn "Reboot to load the NVIDIA driver."
  fi
fi

for cmd in git make curl python3; do
  command -v "$cmd" >/dev/null || fail "$cmd is missing after install."
done
info "System setup complete. Next: sudo ./install_docker.sh, then ./setup_user.sh"
