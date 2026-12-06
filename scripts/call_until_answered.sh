#!/bin/bash
# Usage: call_until_answered.sh "<reason>" [max_attempts] [gap_seconds]
# Place a WhatsApp voice call to the owner via Hermes; redial until answered.
# Default: 6 attempts, 60 seconds apart (cap attempts to limit ban risk).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=lib_env.sh
source "$HERE/lib_env.sh"
load_tools_env

export PATH="$HOME/.local/bin:$PATH"
REASON="${1:-}"
[ -n "$REASON" ] || { echo "Lỗi: thiếu nội dung/lý do cuộc gọi"; exit 2; }
MAX="${2:-${WA_CALL_MAX_ATTEMPTS:-6}}"
GAP="${3:-${WA_CALL_GAP_SECONDS:-60}}"

for i in $(seq 1 "$MAX"); do
  ID=$(hermes whatsapp-voice call "$REASON" 2>/dev/null | python3 -c 'import json,sys;print(json.load(sys.stdin).get("id",""))' 2>/dev/null)
  if [ -z "$ID" ]; then
    echo "attempt $i: could not start call"
    sleep "$GAP"
    continue
  fi
  for t in $(seq 1 30); do
    sleep 5
    ST=$(hermes whatsapp-voice calls --limit 5 2>/dev/null | python3 -c "import json,sys;c=[x for x in json.load(sys.stdin) if x['id']=='$ID'];print((c[0]['status'] if c else '')+'|'+str(c[0].get('answered_at') if c else ''))" 2>/dev/null)
    case "$ST" in
      *"|None")
        case "$ST" in
          no_answer*|rejected*|failed*) break ;;
        esac
        ;;
      *)
        echo "attempt $i: answered ($ID)"
        exit 0
        ;;
    esac
  done
  echo "attempt $i: $ST ($ID)"
  [ "$i" -lt "$MAX" ] && sleep "$GAP"
done
echo "not answered after $MAX attempts"
exit 1
