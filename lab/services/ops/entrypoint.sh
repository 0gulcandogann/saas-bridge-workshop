#!/bin/sh
# Root olarak çalışır: secret'ları yerleştirir, cron'u başlatır, sonra CMD'yi (ttyd) çalıştırır.
set -eu

SECRETS_DIR="${SECRETS_DIR:-/run/sipsaas/secrets}"

# Paylaşılan volume dosyaları 0644; bakim'in yola erişememesi gerek.
chmod 700 /run/sipsaas

for f in ops_user ops_password webhook_secret; do
    if [ ! -s "$SECRETS_DIR/$f" ]; then
        echo "entrypoint: $SECRETS_DIR/$f bulunamadı" >&2
        exit 1
    fi
done

ops_user="$(cat "$SECRETS_DIR/ops_user")"
if [ "$ops_user" != "bakim" ]; then
    echo "entrypoint: beklenmeyen ops_user '$ops_user' (imajda yalnızca 'bakim' var)" >&2
    exit 1
fi
printf '%s:%s\n' "$ops_user" "$(cat "$SECRETS_DIR/ops_password")" | chpasswd

install -o tfuser -g tfuser -m 600 "$SECRETS_DIR/webhook_secret" /home/tfuser/webhook_secret

# /tmp sticky olmamalı (Dockerfile'daki nota bakın; tmpfs bağlanırsa da geçerli)
chmod 0777 /tmp

# docker restart sonrası eski pid dosyası cron'u başlatmaz
rm -f /run/crond.pid
cron

exec "$@"
