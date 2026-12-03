#!/usr/bin/env bash
# Start, stop and check the four services as background processes on this machine.
#   ./services.sh start [name…]   ./services.sh stop [name…]   ./services.sh status
# Logs go to output/logs/<name>.log, process ids to output/run/<name>.pid.
# In module 12, Docker Compose does this job (and more).
set -euo pipefail
cd "$(dirname "$0")"

ALL=(llm-gateway prediction rag crm-api)   # start order: dependencies first
declare -A CMD=([llm-gateway]=llm-gateway [prediction]=prediction-service [rag]=rag-service [crm-api]=crm-insight)
declare -A PORT=([crm-api]=8100 [prediction]=8101 [rag]=8102 [llm-gateway]=8103)
mkdir -p output/logs output/run

running() { [[ -f output/run/$1.pid ]] && kill -0 "$(cat "output/run/$1.pid")" 2>/dev/null; }

start() {
  local name=$1
  if running "$name"; then echo "  $name already running"; return; fi
  # Only the gateway may see an LLM API key: the others start without it, even if your shell has one.
  local env_cmd=(env -u ANTHROPIC_API_KEY)
  [[ $name == llm-gateway ]] && env_cmd=(env)
  nohup "${env_cmd[@]}" ".venv/bin/${CMD[$name]}" serve >>"output/logs/$name.log" 2>&1 &
  echo $! >"output/run/$name.pid"
  for _ in $(seq 1 60); do   # wait up to 30 s for liveness
    if curl -sf "localhost:${PORT[$name]}/healthz" >/dev/null; then
      echo "  ✓ $name on http://127.0.0.1:${PORT[$name]}"; return
    fi
    running "$name" || { echo "  ✗ $name exited — see output/logs/$name.log"; return 1; }
    sleep 0.5
  done
  echo "  ✗ $name did not answer /healthz — see output/logs/$name.log"; return 1
}

stop() {
  local name=$1
  if running "$name"; then
    kill "$(cat "output/run/$name.pid")"
    for _ in $(seq 1 20); do running "$name" || break; sleep 0.25; done   # wait for a clean shutdown
    echo "  ■ $name stopped"
  fi
  rm -f "output/run/$name.pid"
}

status() {
  printf '  %-12s %-6s %-9s %s\n' SERVICE PORT LIVE READY
  for name in "${ALL[@]}"; do
    local live ready
    live=$(curl -s -o /dev/null -w '%{http_code}' "localhost:${PORT[$name]}/healthz" || true)
    ready=$(curl -s "localhost:${PORT[$name]}/readyz" || true)
    printf '  %-12s %-6s %-9s %s\n' "$name" "${PORT[$name]}" "${live/000/down}" "${ready:--}"
  done
}

action=${1:-status}; shift || true
names=("$@"); [[ ${#names[@]} -eq 0 ]] && names=("${ALL[@]}")
case $action in
  start) for n in "${names[@]}"; do start "$n"; done ;;
  stop) for n in "${names[@]}"; do stop "$n"; done ;;
  status) status ;;
  *) echo "usage: $0 start|stop|status [service…]"; exit 2 ;;
esac
