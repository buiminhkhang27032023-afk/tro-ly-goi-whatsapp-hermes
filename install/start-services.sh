#!/bin/bash
# Start Hermes gateway (tmux hgw) and WhatsApp voice sidecar (tmux wvserve).
# This box has no systemd; both processes must be restarted after a box replacement.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../scripts/lib_env.sh
source "$HERE/../scripts/lib_env.sh"
load_tools_env

export PATH="$HOME/.local/bin:$PATH"
LOGDIR="${HERMES_VOICE_LOG_DIR:-/workspace/hermes-voice}"
mkdir -p "$LOGDIR"
RUST_LOG_LEVEL="${RUST_LOG:-info}"

if ! command -v hermes >/dev/null 2>&1; then
  echo "Lỗi: chưa thấy lệnh hermes trên PATH." >&2
  exit 1
fi
if ! command -v tmux >/dev/null 2>&1; then
  echo "Lỗi: cần tmux để chạy gateway và sidecar." >&2
  exit 1
fi

if tmux has-session -t hgw 2>/dev/null; then
  echo "tmux session hgw already running"
else
  tmux new-session -d -s hgw "bash -lc 'export PATH=\$HOME/.local/bin:\$PATH; hermes gateway run 2>&1 | tee -a \"$LOGDIR/gateway.log\"'"
  echo "started tmux session hgw (hermes gateway run)"
fi

if tmux has-session -t wvserve 2>/dev/null; then
  echo "tmux session wvserve already running"
else
  tmux new-session -d -s wvserve "bash -lc 'export PATH=\$HOME/.local/bin:\$PATH; export RUST_LOG=$RUST_LOG_LEVEL; hermes whatsapp-voice serve 2>&1 | tee -a \"$LOGDIR/serve.log\"'"
  echo "started tmux session wvserve (RUST_LOG=$RUST_LOG_LEVEL hermes whatsapp-voice serve)"
fi

tmux ls
