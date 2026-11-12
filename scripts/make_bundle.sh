#!/usr/bin/env bash
# Katılımcı paketini üretir: dist/sipsaas-lab.zip (içinde sipsaas-lab/ klasörü).
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/sipsaas-lab" "$root/dist"
for f in docker-compose.yml .env.example START.md; do
  cp "$root/lab/bundle/$f" "$stage/sipsaas-lab/$f"
done
# Deterministik: sabit zaman damgası, sabit sıra, ek öznitelik yok.
find "$stage" -exec touch -d '2026-01-01 00:00:00' {} +
rm -f "$root/dist/sipsaas-lab.zip"
(cd "$stage" && zip -X -q -D "$root/dist/sipsaas-lab.zip" \
  sipsaas-lab/docker-compose.yml sipsaas-lab/.env.example sipsaas-lab/START.md)
echo "dist/sipsaas-lab.zip hazır"
