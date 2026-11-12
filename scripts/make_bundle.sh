#!/usr/bin/env bash
# Builds the participant bundle: dist/sipsaas-lab.zip (containing the sipsaas-lab/ folder).
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/sipsaas-lab" "$root/dist"
for f in docker-compose.yml .env.example START.md; do
  cp "$root/lab/bundle/$f" "$stage/sipsaas-lab/$f"
done
# Deterministic: fixed timestamp, fixed order, no extra attributes.
find "$stage" -exec touch -d '2026-01-01 00:00:00' {} +
rm -f "$root/dist/sipsaas-lab.zip"
(cd "$stage" && zip -X -q -D "$root/dist/sipsaas-lab.zip" \
  sipsaas-lab/docker-compose.yml sipsaas-lab/.env.example sipsaas-lab/START.md)
echo "dist/sipsaas-lab.zip ready"
