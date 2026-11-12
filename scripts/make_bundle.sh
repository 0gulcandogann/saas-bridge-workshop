#!/usr/bin/env bash
# Builds the participant bundle: dist/sisbridge-lab.zip (containing the sisbridge-lab/ folder).
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/sisbridge-lab" "$root/dist"
for f in docker-compose.yml .env.example START.md; do
  cp "$root/lab/bundle/$f" "$stage/sisbridge-lab/$f"
done
# Deterministic: fixed timestamp, fixed order, no extra attributes.
find "$stage" -exec touch -d '2026-01-01 00:00:00' {} +
rm -f "$root/dist/sisbridge-lab.zip"
(cd "$stage" && zip -X -q -D "$root/dist/sisbridge-lab.zip" \
  sisbridge-lab/docker-compose.yml sisbridge-lab/.env.example sisbridge-lab/START.md)
echo "dist/sisbridge-lab.zip ready"
