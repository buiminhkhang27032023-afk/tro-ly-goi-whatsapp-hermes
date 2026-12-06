#!/bin/bash
# Restart gateway + voice sidecar. Use this after a box replacement or a config/.env change.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
bash "$HERE/stop-services.sh"
sleep 2
bash "$HERE/start-services.sh"
