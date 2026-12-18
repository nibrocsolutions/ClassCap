#!/usr/bin/env bash
# Build and start ClassCap, then print the Pi and LAN addresses.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8096}"
export PORT

docker compose up -d --build

lan_ip=""
if command -v hostname >/dev/null 2>&1; then
  lan_ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
fi
if [[ -z "${lan_ip}" ]] && command -v ip >/dev/null 2>&1; then
  lan_ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") { print $(i + 1); exit }}')"
fi

echo
echo "ClassCap is starting."
echo "On this Pi:      http://127.0.0.1:${PORT}/"
if [[ -n "${lan_ip}" ]]; then
  echo "On your network: http://${lan_ip}:${PORT}/"
else
  echo "On your network: http://<this-pi-lan-ip>:${PORT}/"
fi
echo
echo "Logs: docker compose logs -f"
