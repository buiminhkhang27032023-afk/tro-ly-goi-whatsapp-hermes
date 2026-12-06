#!/bin/bash
# Load KEY=VALUE from tools env files without overriding variables already set.
# Safe to source from other scripts in this directory.

_hermes_source_env_file() {
  local file="$1"
  [ -n "$file" ] && [ -f "$file" ] || return 0
  # Only simple KEY=VALUE lines; ignore export and comments.
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      ''|\#*) continue ;;
    esac
    if [[ "$line" == *=* ]]; then
      local key="${line%%=*}"
      local val="${line#*=}"
      key="${key%"${key##*[![:space:]]}"}"
      key="${key#"${key%%[![:space:]]*}"}"
      val="${val#"${val%%[![:space:]]*}"}"
      val="${val%"${val##*[![:space:]]}"}"
      val="${val#\"}"
      val="${val%\"}"
      val="${val#\'}"
      val="${val%\'}"
      if [ -n "$key" ] && [ -z "${!key+x}" ]; then
        export "$key=$val"
      fi
    fi
  done < "$file"
}

load_tools_env() {
  local here
  here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  [ -n "${HERMES_TOOLS_ENV:-}" ] && _hermes_source_env_file "$HERMES_TOOLS_ENV"
  _hermes_source_env_file "$here/.env"
  _hermes_source_env_file "${HERMES_TOOLS_DIR:-$here}/.env"
  _hermes_source_env_file "${HOME}/.hermes/.env"
}

owner_wa_jid() {
  local num="${HERMES_OWNER_NUMBER:-}"
  num="${num#+}"
  num="${num// /}"
  if [ -z "$num" ]; then
    echo "Lỗi: chưa đặt HERMES_OWNER_NUMBER (số WhatsApp của chủ, mã quốc gia, không dấu +)." >&2
    return 2
  fi
  printf '%s' "${num}@s.whatsapp.net"
}
