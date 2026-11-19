#!/bin/sh
# Build time: take ttyd's own page and add our styling, so the terminal is a window in the middle.
# Usage: make_ttyd_index.sh <css file> <output html>
set -eu
css="$1"; out="$2"
ttyd --port 7699 --interface lo cat >/dev/null 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null || true' EXIT
for _ in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS --compressed http://127.0.0.1:7699/ -o /tmp/ttyd-default.html 2>/dev/null; then break; fi
  sleep 1
done
test -s /tmp/ttyd-default.html
awk -v f="$css" 'BEGIN { while ((getline l < f) > 0) css = css l "\n" } { sub(/<\/head>/, "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><style>" css "</style></head>") } 1' \
  /tmp/ttyd-default.html > "$out"
grep -q "NextBridge maintenance terminal" "$out"
