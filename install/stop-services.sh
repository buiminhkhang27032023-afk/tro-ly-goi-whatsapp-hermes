#!/bin/bash
# Stop the Hermes gateway and WhatsApp voice sidecar tmux sessions.
set -u
# When restarting the gateway, also stop the Baileys WhatsApp messaging bridge.
if tmux has-session -t hgw 2>/dev/null; then
  tmux kill-session -t hgw
  echo "killed tmux session hgw"
else
  echo "tmux session hgw not running"
fi
if tmux has-session -t wvserve 2>/dev/null; then
  tmux kill-session -t wvserve
  echo "killed tmux session wvserve"
else
  echo "tmux session wvserve not running"
fi
pkill -f whatsapp-bridge/bridge.js 2>/dev/null && echo "stopped whatsapp-bridge/bridge.js" || true
