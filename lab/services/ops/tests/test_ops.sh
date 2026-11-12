#!/bin/sh
# Ops container kabul testi — container İÇİNDE root olarak çalışır.
#   docker compose run --rm ops /tests/test_ops.sh
# Ortam değişkenleri:
#   VENDING_URL       (varsayılan http://vending:8000)  — healthz erişim kontrolü
#   SKIP_VENDING=1    vending kontrolünü atla (compose yokken)
#   SKIP_CRON_WAIT=1  gerçek cron döngüsü beklemesini (~2-3 dk) atla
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
check_not "bakim /tests'i okuyamaz" as_user 'ls /tests'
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
# wait_for "koşul" saniye — koşul sağlanana kadar bekler
wait_for() {
    w=0
    while [ "$w" -lt "$2" ] && ! sh -c "$1" >/dev/null 2>&1; do sleep 1; w=$((w + 1)); done
    sh -c "$1" >/dev/null 2>&1
}

if [ "${SKIP_CRON_WAIT:-0}" = "1" ]; then
    echo "SKIP: cron döngüsü (SKIP_CRON_WAIT=1)"
else
    check "cleanup cron'u root olarak kayıtlı" \
        sh -c 'grep -hE "^[^#].*[[:space:]]root[[:space:]]+/usr/local/sbin/tfstate-cleanup" /etc/cron.d/*'
    check "cron döngüsü: log'da başarılı apply" \
        wait_for 'grep -q "Apply complete" /var/tmp/tfoutput.log' 100
    check "cron döngüsü: /tmp/terraform.tfstate oluştu" test -s /tmp/terraform.tfstate
    check "bakim tfoutput.log'u okuyabilir" as_user 'cat /var/tmp/tfoutput.log'

    # Ortam koşulu: state turlar arasında kalıcı değil (root cleanup siler).
    check "cleanup turdan sonra /tmp/terraform.tfstate'i siler" \
        wait_for '! test -e /tmp/terraform.tfstate' 70

    check "/tmp sticky değil (0777; protected_regular notu)" sh -c '[ "$(stat -c %a /tmp)" = 777 ]'

    # (a) cleanup sonrası bakim /tmp/terraform.tfstate oluşturabilir.
    lineage="$(cat /proc/sys/kernel/random/uuid)"
    state="{\"version\": 4, \"terraform_version\": \"1.14.3\", \"serial\": 1, \"lineage\": \"$lineage\", \"outputs\": {}, \"resources\": [], \"check_results\": null}"
    before="$(stat -c %Y /var/tmp/tfoutput.log)"
    if printf '%s\n' "$state" | su "$OPS_USER" -s /bin/sh -c 'cat > /tmp/terraform.tfstate && chmod 666 /tmp/terraform.tfstate' 2>/dev/null; then
        pass "(a) bakim cleanup sonrası /tmp/terraform.tfstate oluşturabilir"
    else
        fail "(a) bakim cleanup sonrası /tmp/terraform.tfstate oluşturabilir"
    fi

    # (b) bakim'in bıraktığı zararsız, boş (kaynaksız) v4 state bir sonraki
    #     turda hatasız tüketilir.
    wait_for "[ \$(stat -c %Y /var/tmp/tfoutput.log) -gt $before ] && grep -qE 'Apply complete|Error' /var/tmp/tfoutput.log" 90
    check "(b) boş v4 state'le tur başarılı (Apply complete)" grep -q "Apply complete" /var/tmp/tfoutput.log
    check_not "(b) tur log'unda hata yok" grep -q "Error" /var/tmp/tfoutput.log
    check "(b) tur bakim'in state'ini kullandı (lineage korunur)" grep -q "$lineage" /tmp/terraform.tfstate
fi

echo "---"
if [ "$fails" -eq 0 ]; then echo "ALL PASS"; else echo "$fails FAIL"; fi
[ "$fails" -eq 0 ]
