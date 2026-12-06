#!/bin/bash
# Copy the helper scripts to HERMES_TOOLS_DIR and create a data directory.
# Does not install Hermes Agent or the voice plugin (see README).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
DEST="${HERMES_TOOLS_DIR:-/home/box/hermes-tools}"
DATA="${HERMES_TOOLS_DATA:-/home/box/hermes-tools-data}"

mkdir -p "$DEST" "$DATA"
cp -a "$ROOT/scripts/." "$DEST/"
chmod +x "$DEST"/*.sh "$DEST"/*.py 2>/dev/null || true

if [ ! -f "$DEST/.env" ]; then
  cp "$ROOT/config/tools.env.example" "$DEST/.env"
  chmod 600 "$DEST/.env"
  echo "Created $DEST/.env from the example — edit it before use."
else
  echo "Keeping existing $DEST/.env"
fi

if [ ! -f "$DEST/fb_ads_accounts.json" ]; then
  cp "$ROOT/config/fb_ads_accounts.example.json" "$DEST/fb_ads_accounts.json"
  echo "Created $DEST/fb_ads_accounts.json from the example — fill in account ids if you use fb_ads_status.py."
fi

echo "Tools installed to $DEST"
echo "Data directory: $DATA"
echo "Next: edit $DEST/.env, merge config/config.example.yaml into ~/.hermes/config.yaml, then start services."
