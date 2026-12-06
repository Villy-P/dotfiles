#!/usr/bin/env bash
set -euo pipefail

ENDPOINT="https://pavilionlab.tailc8658b.ts.net:8473/event"

tmp=$(mktemp --suffix=.png)
trap 'rm -f "$tmp"' EXIT

region=$(slurp) || exit 0

grim -g "$region" "$tmp"

if curl -fsS --max-time 30 \
     -F "file=@$tmp" \
     "$ENDPOINT" >/dev/null; then
  notify-send "Calendar" "Screenshot sent, processing..."
else
  notify-send -u critical "Calendar" "Upload failed"
fi
