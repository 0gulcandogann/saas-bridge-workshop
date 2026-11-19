#!/bin/sh
# Runs as root: installs the secrets, starts cron, then runs CMD (ttyd).
set -eu

SECRETS_DIR="${SECRETS_DIR:-/run/nextbridge/secrets}"

# Shared volume files are 0644; maint must not be able to reach the path.
chmod 700 /run/nextbridge

for f in ops_user ops_password webhook_secret; do
    if [ ! -s "$SECRETS_DIR/$f" ]; then
        echo "entrypoint: $SECRETS_DIR/$f not found" >&2
        exit 1
    fi
done

ops_user="$(cat "$SECRETS_DIR/ops_user")"
if [ "$ops_user" != "maint" ]; then
    echo "entrypoint: unexpected ops_user '$ops_user' (the image only has 'maint')" >&2
    exit 1
fi
printf '%s:%s\n' "$ops_user" "$(cat "$SECRETS_DIR/ops_password")" | chpasswd

# Rebuild tfuser's home from the pristine copy on every start (whatever got
# mangled in Ring 2: main.tf, .terraformrc, certs/, .terraform/, the user crontab, etc.).
# That makes `docker compose restart ops` a reset button.
PRISTINE=/opt/nextbridge/tf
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
install -o tfuser -g tfuser -m 600 "$PRISTINE/payment_webhook_note.txt" "$TFHOME/payment_webhook_note.txt"
rm -f /var/spool/cron/crontabs/tfuser
rm -f /tmp/terraform.tfstate /tmp/terraform.tfstate.backup /tmp/.terraform.tfstate.lock.info

# /tmp must not be sticky (see the note in the Dockerfile; also applies if tmpfs is mounted)
chmod 0777 /tmp

# after a docker restart a stale pid file keeps cron from starting
rm -f /run/crond.pid
cron

exec "$@"
