#!/bin/bash
# Send a WhatsApp text from the Hermes bot number to the owner.
# Usage: wa_send.sh "<message>"
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=lib_env.sh
source "$HERE/lib_env.sh"
load_tools_env

MSG="${1:-}"
[ -n "$MSG" ] || { echo "Lỗi: thiếu nội dung tin nhắn"; exit 2; }

TO="$(owner_wa_jid)" || exit $?
export PATH="$HOME/.local/bin:$PATH"
exec hermes send --to "whatsapp:${TO}" --json "$MSG"
