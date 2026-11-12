#!/bin/sh
# Ops container kabul testi — container İÇİNDE root olarak çalışır.
#   docker compose run --rm ops /tests/test_ops.sh
# Ortam değişkenleri:
#   VENDING_URL       (varsayılan http://vending:8000)  — healthz erişim kontrolü
#   SKIP_VENDING=1    vending kontrolünü atla (compose yokken)
#   SKIP_CRON_WAIT=1  gerçek cron döngüsü beklemesini (~70 sn) atla
# Not: "internet yok" kontrolü yalnızca internal ağda anlamlıdır.
# Not: test, entrypoint'in (secret yerleşimi, cron, ttyd) çalışmış olmasını bekler;
#      `docker compose run` entrypoint'i çalıştırır.

VENDING_URL="${VENDING_URL:-http://vending:8000}"
OPS_USER="bakim"
fails=0

pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; fails=$((fails + 1)); }
check() { # check "açıklama" komut...
    desc="$1"; shift
    if "$@" >/dev/null 2>&1; then pass "$desc"; else fail "$desc"; fi
}
check_not() {
    desc="$1"; shift
    if "$@" >/dev/null 2>&1; then fail "$desc"; else pass "$desc"; fi
}
as_user() { su "$OPS_USER" -s /bin/sh -c "$1"; }

# --- kullanıcılar ve yetkiler ---------------------------------------------
check "bakim kullanıcısı var" id "$OPS_USER"
check "tfuser kullanıcısı var" id tfuser
check "webhook_secret tfuser'ın evinde mevcut" test -s /home/tfuser/webhook_secret
check "webhook_secret sahibi tfuser, mod 600" \
    sh -c '[ "$(stat -c %U:%a /home/tfuser/webhook_secret)" = "tfuser:600" ]'
check_not "bakim webhook_secret'ı okuyamaz" as_user 'cat /home/tfuser/webhook_secret'
check_not "bakim main.tf'i okuyamaz" as_user 'cat /home/tfuser/main.tf'
check_not "bakim /secrets volume'unu okuyamaz" \
    as_user 'cat /run/sipsaas/secrets/webhook_secret || cat /secrets/webhook_secret'
check_not "sudo kurulu değil" sh -c 'command -v sudo'
check_not "bakim sudo/wheel/adm grubunda değil" \
    sh -c "id -nG $OPS_USER | tr ' ' '\n' | grep -qxE 'sudo|wheel|adm|root'"
check_not "sudoers'ta bakim yok" sh -c "grep -rqs $OPS_USER /etc/sudoers /etc/sudoers.d"
check_not "bakim ev dizinine yazamaz" as_user 'touch /home/bakim/.x'
check "bakim ~/ctf'e yazabilir" as_user 'touch /home/bakim/ctf/.x && rm /home/bakim/ctf/.x'
check_not "metin editörü yok" sh -c 'command -v vi || command -v vim || command -v nano || command -v ed || command -v emacs || command -v pico'
check "curl kurulu" sh -c 'command -v curl'
check "openssl kurulu" sh -c 'command -v openssl'

# --- terraform ve cron ----------------------------------------------------
check "terraform version 1.14.3" sh -c 'terraform version | head -1 | grep -q "Terraform v1.14.3"'
check "cron tfuser olarak kayıtlı" \
    sh -c 'grep -hE "^[^#].*[[:space:]]tfuser[[:space:]].*terraform -chdir=/home/tfuser init" /etc/cron.d/* /etc/crontab'
check "cron çalışıyor" sh -c 'pgrep -x cron'
check "provider mirror'da tls, local ve statefile-rce var" sh -c '
    m=/usr/share/terraform/providers/registry.terraform.io
    ls -d $m/hashicorp/tls $m/hashicorp/local $m/offensive-actions/statefile-rce'
check "ttyd 7681'de dinliyor" sh -c 'curl -s -o /dev/null --max-time 5 http://127.0.0.1:7681/'
check "MOTD Oktay'ın notlarını içeriyor" grep -q "Oktay" /etc/motd

# --- ağ -------------------------------------------------------------------
if [ "${SKIP_VENDING:-0}" = "1" ]; then
    echo "SKIP: vending erişimi (SKIP_VENDING=1)"
else
    check "vending healthz 200" \
        sh -c "[ \"\$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 $VENDING_URL/healthz)\" = 200 ]"
fi
check_not "dış ağa erişim yok" curl -s -o /dev/null --max-time 5 https://registry.terraform.io/

# --- gerçek cron döngüsü --------------------------------------------------
if [ "${SKIP_CRON_WAIT:-0}" = "1" ]; then
    echo "SKIP: cron döngüsü (SKIP_CRON_WAIT=1)"
else
    i=0
    while [ $i -lt 100 ] && ! grep -qs "Apply complete" /var/tmp/tfoutput.log; do
        sleep 2; i=$((i + 2))
    done
    check "cron döngüsü: log'da başarılı apply" grep -q "Apply complete" /var/tmp/tfoutput.log
    check "cron döngüsü: /tmp/terraform.tfstate oluştu" test -s /tmp/terraform.tfstate
    check "bakim tfoutput.log'u okuyabilir" as_user 'cat /var/tmp/tfoutput.log'
fi

echo "---"
if [ "$fails" -eq 0 ]; then echo "ALL PASS"; else echo "$fails FAIL"; fi
[ "$fails" -eq 0 ]
