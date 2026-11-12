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

# tfuser'ın evini her açılışta bozulmamış kopyadan yeniden kur (Halka 2'de
# bozulan main.tf, .terraformrc, certs/, .terraform/, kullanıcı crontab'ı vb.).
# Böylece `docker compose restart ops` bir sıfırlama düğmesidir.
PRISTINE=/opt/sipsaas/tf
TFHOME=/home/tfuser
pkill -u tfuser 2>/dev/null || true
find "$TFHOME" -mindepth 1 -delete
chown tfuser:tfuser "$TFHOME"
chmod 700 "$TFHOME"
for f in .bashrc .profile .bash_logout; do
    install -o tfuser -g tfuser -m 644 "/etc/skel/$f" "$TFHOME/$f"
done
install -o tfuser -g tfuser -m 600 "$PRISTINE/main.tf" "$TFHOME/main.tf"
install -o tfuser -g tfuser -m 600 "$PRISTINE/terraformrc" "$TFHOME/.terraformrc"
install -d -o tfuser -g tfuser -m 700 "$TFHOME/certs"
install -o tfuser -g tfuser -m 600 "$SECRETS_DIR/webhook_secret" "$TFHOME/webhook_secret"
install -o tfuser -g tfuser -m 600 "$PRISTINE/odeme_webhook_notu.txt" "$TFHOME/odeme_webhook_notu.txt"
rm -f /var/spool/cron/crontabs/tfuser
rm -f /tmp/terraform.tfstate /tmp/terraform.tfstate.backup /tmp/.terraform.tfstate.lock.info

# /tmp sticky olmamalı (Dockerfile'daki nota bakın; tmpfs bağlanırsa da geçerli)
chmod 0777 /tmp

# docker restart sonrası eski pid dosyası cron'u başlatmaz
rm -f /run/crond.pid
cron

exec "$@"
