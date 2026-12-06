#!/bin/bash
# Queue WhatsApp call-backs one at a time with flock.
# Usage: call_queued.sh "<reason>" [max_attempts] [gap_seconds]
#
# HARD RULE: never wait for an in-flight call with
#   while pgrep -f call_until_answered.sh
# That pattern matches the wait loop itself and hangs forever.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=lib_env.sh
source "$HERE/lib_env.sh"
load_tools_env

LOCK="${WA_CALL_LOCK:-/tmp/wa_call.lock}"
exec flock "$LOCK" "$HERE/call_until_answered.sh" "$@"
