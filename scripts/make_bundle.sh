#!/usr/bin/env bash
# Builds the participant bundle: dist/nextbridge-lab.zip (containing the nextbridge-lab/ folder).
# It holds the compose file, the env example, START.md and help/ (the "Stuck?" guide, offline).
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
out="$stage/nextbridge-lab"
mkdir -p "$out/help/fonts" "$root/dist"
for f in docker-compose.yml .env.example START.md; do
  cp "$root/lab/bundle/$f" "$out/$f"
done
# The participant guide, with its paths rewritten to sit next to its own fonts and icon.
static="$root/lab/services/agent/static"
cp "$static/fonts/bricolage-grotesque.woff2" "$static/fonts/jetbrains-mono.woff2" "$out/help/fonts/"
cp "$static/favicon.svg" "$out/help/favicon.svg"
cp "$root/guides/guide.js" "$out/help/guide.js"
sed 's#\.\./lab/services/agent/static/fonts/#fonts/#g' "$root/guides/guide.css" > "$out/help/guide.css"
sed -e 's#\.\./lab/services/agent/static/favicon\.svg#favicon.svg#g' \
    -e 's#<a href="index.html">NextBridge Workshop</a>#NextBridge Workshop#g' \
    "$root/guides/participant.html" > "$out/help/stuck.html"
if grep -q '\.\./lab/' "$out/help/stuck.html" "$out/help/guide.css"; then
  echo "help/ still points into the repo" >&2; exit 1
fi
# Deterministic: fixed timestamp, fixed order, no extra attributes.
find "$stage" -exec touch -t 202601010000 {} +   # works with GNU and BSD (macOS) touch
rm -f "$root/dist/nextbridge-lab.zip"
(cd "$stage" && zip -X -q -D "$root/dist/nextbridge-lab.zip" \
  nextbridge-lab/docker-compose.yml nextbridge-lab/.env.example nextbridge-lab/START.md \
  nextbridge-lab/help/stuck.html nextbridge-lab/help/guide.css nextbridge-lab/help/guide.js \
  nextbridge-lab/help/favicon.svg nextbridge-lab/help/fonts/bricolage-grotesque.woff2 \
  nextbridge-lab/help/fonts/jetbrains-mono.woff2)
echo "dist/nextbridge-lab.zip ready"
