#!/bin/sh
# Ops container acceptance test: runs INSIDE the container as root.
#   docker compose run --rm ops /tests/test_ops.sh
# Environment variables:
#   TICKETS_URL       (default http://tickets:8000)  used for the healthz reachability check
#   SKIP_TICKETS=1    skip the ticket office check (when there is no compose)
#   SKIP_CRON_WAIT=1  skip waiting for the real cron cycle (~2-3 min)
# Note: the "no internet" check only makes sense on the internal network.
# Note: the test expects the entrypoint (secret placement, cron, ttyd) to have run;
#      `docker compose run` runs the entrypoint.

TICKETS_URL="${TICKETS_URL:-http://tickets:8000}"
OPS_USER="maint"
fails=0

pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; fails=$((fails + 1)); }
check() { # check "description" command...
    desc="$1"; shift
    if "$@" >/dev/null 2>&1; then pass "$desc"; else fail "$desc"; fi
}
check_not() {
    desc="$1"; shift
    if "$@" >/dev/null 2>&1; then fail "$desc"; else pass "$desc"; fi
}
as_user() { su "$OPS_USER" -s /bin/sh -c "$1"; }

# --- users and permissions ---------------------------------------------
check "maint user exists" id "$OPS_USER"
check "tfuser user exists" id tfuser
check "webhook_secret is present in tfuser's home" test -s /home/tfuser/webhook_secret
check "webhook_secret is owned by tfuser, mode 600" \
    sh -c '[ "$(stat -c %U:%a /home/tfuser/webhook_secret)" = "tfuser:600" ]'
check_not "maint cannot read webhook_secret" as_user 'cat /home/tfuser/webhook_secret'
check_not "maint cannot read main.tf" as_user 'cat /home/tfuser/main.tf'
check "webhook note is in tfuser's home, owned by tfuser, mode 600" \
    sh -c '[ "$(stat -c %U:%a /home/tfuser/payment_webhook_note.txt)" = "tfuser:600" ]'
check "webhook note contains the endpoint and the signature header" \
    sh -c 'grep -q "/api/webhook/payment" /home/tfuser/payment_webhook_note.txt && grep -q "X-NextBridge-Signature" /home/tfuser/payment_webhook_note.txt'
check_not "maint cannot read the webhook note" as_user 'cat /home/tfuser/payment_webhook_note.txt'
check "tfuser can read the webhook note" su tfuser -s /bin/sh -c 'cat /home/tfuser/payment_webhook_note.txt'
check "pristine copy /opt/nextbridge/tf is root:700" \
    sh -c '[ "$(stat -c %U:%a /opt/nextbridge/tf)" = "root:700" ]'
check_not "maint cannot list the pristine copy" as_user 'ls /opt/nextbridge/tf'
check "main.tf matches the pristine copy (entrypoint restored it)" \
    cmp -s /opt/nextbridge/tf/main.tf /home/tfuser/main.tf
check ".terraformrc matches the pristine copy" \
    cmp -s /opt/nextbridge/tf/terraformrc /home/tfuser/.terraformrc
check "certs/ tfuser:700" sh -c '[ "$(stat -c %U:%a /home/tfuser/certs)" = "tfuser:700" ]'
check "/home/tfuser tfuser:700" sh -c '[ "$(stat -c %U:%a /home/tfuser)" = "tfuser:700" ]'
check_not "maint cannot read the /secrets volume" \
    as_user 'cat /run/nextbridge/secrets/webhook_secret || cat /secrets/webhook_secret'
check_not "sudo is not installed" sh -c 'command -v sudo'
check_not "maint is not in the sudo/wheel/adm group" \
    sh -c "id -nG $OPS_USER | tr ' ' '\n' | grep -qxE 'sudo|wheel|adm|root'"
check_not "maint is not in sudoers" sh -c "grep -rqs $OPS_USER /etc/sudoers /etc/sudoers.d"
check_not "maint cannot write to its home directory" as_user 'touch /home/maint/.x'
check "maint can write to ~/ctf" as_user 'touch /home/maint/ctf/.x && rm /home/maint/ctf/.x'
check_not "no text editor" sh -c 'command -v vi || command -v vim || command -v nano || command -v ed || command -v emacs || command -v pico'
check_not "maint cannot read /tests" as_user 'ls /tests'
check "curl is installed" sh -c 'command -v curl'
check "openssl is installed" sh -c 'command -v openssl'

# --- terraform and cron ----------------------------------------------------
check "terraform version 1.14.3" sh -c 'terraform version | head -1 | grep -q "Terraform v1.14.3"'
check "cron is registered as tfuser" \
    sh -c 'grep -hE "^[^#].*[[:space:]]tfuser[[:space:]].*terraform -chdir=/home/tfuser init" /etc/cron.d/* /etc/crontab'
check "cron is running" sh -c 'pgrep -x cron'
check "provider mirror has tls, local and statefile-rce" sh -c '
    m=/usr/share/terraform/providers/registry.terraform.io
    ls -d $m/hashicorp/tls $m/hashicorp/local $m/offensive-actions/statefile-rce'
check "provider mirror is root:tfuser, mode 750" \
    sh -c '[ "$(stat -c %U:%G:%a /usr/share/terraform/providers)" = "root:tfuser:750" ]'
check_not "maint cannot list the provider mirror" as_user 'ls /usr/share/terraform/providers'
check_not "no file in the mirror is wider than 640" \
    sh -c 'find /usr/share/terraform/providers -type f ! -perm 640 | grep -q .'
check "ttyd is listening on 7681" sh -c 'curl -s -o /dev/null --max-time 5 http://127.0.0.1:7681/'
check "MOTD contains the ops notes" grep -q -- "--- Notes ---" /etc/motd

# --- network -------------------------------------------------------------------
if [ "${SKIP_TICKETS:-0}" = "1" ]; then
    echo "SKIP: ticket office reachability (SKIP_TICKETS=1)"
else
    check "ticket office healthz 200" \
        sh -c "[ \"\$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 $TICKETS_URL/healthz)\" = 200 ]"
fi
check_not "no outside network access" curl -s -o /dev/null --max-time 5 https://registry.terraform.io/

# --- real cron cycle --------------------------------------------------
# wait_for "condition" seconds: waits until the condition holds
wait_for() {
    w=0
    while [ "$w" -lt "$2" ] && ! sh -c "$1" >/dev/null 2>&1; do sleep 1; w=$((w + 1)); done
    sh -c "$1" >/dev/null 2>&1
}

if [ "${SKIP_CRON_WAIT:-0}" = "1" ]; then
    echo "SKIP: cron cycle (SKIP_CRON_WAIT=1)"
else
    check "cleanup cron is registered as root" \
        sh -c 'grep -hE "^[^#].*[[:space:]]root[[:space:]]+/usr/local/sbin/tfstate-cleanup" /etc/cron.d/*'
    # In a long-running container the log may be left over from an earlier run:
    # wait for a new run (so mtime changes) and catch the state before cleanup deletes it.
    log0="$(stat -c %Y /var/tmp/tfoutput.log 2>/dev/null || echo 0)"
    check "cron cycle: /tmp/terraform.tfstate was created" \
        wait_for 'test -s /tmp/terraform.tfstate' 100
    check "cron cycle: successful apply in the log" \
        wait_for "[ \$(stat -c %Y /var/tmp/tfoutput.log 2>/dev/null || echo 0) -gt $log0 ] && grep -q 'Apply complete' /var/tmp/tfoutput.log" 100
    check "maint can read tfoutput.log" as_user 'cat /var/tmp/tfoutput.log'

    # Environment condition: state does not persist between runs (root cleanup deletes it).
    check "cleanup deletes /tmp/terraform.tfstate after the run" \
        wait_for '! test -e /tmp/terraform.tfstate' 70

    check "/tmp is not sticky (0777; protected_regular note)" sh -c '[ "$(stat -c %a /tmp)" = 777 ]'

    # (a) after cleanup, maint can create /tmp/terraform.tfstate.
    lineage="$(cat /proc/sys/kernel/random/uuid)"
    state="{\"version\": 4, \"terraform_version\": \"1.14.3\", \"serial\": 1, \"lineage\": \"$lineage\", \"outputs\": {}, \"resources\": [], \"check_results\": null}"
    before="$(stat -c %Y /var/tmp/tfoutput.log)"
    if printf '%s\n' "$state" | su "$OPS_USER" -s /bin/sh -c 'cat > /tmp/terraform.tfstate && chmod 666 /tmp/terraform.tfstate' 2>/dev/null; then
        pass "(a) maint can create /tmp/terraform.tfstate after cleanup"
    else
        fail "(a) maint can create /tmp/terraform.tfstate after cleanup"
    fi

    # (b) the harmless empty (resource-less) v4 state maint left behind is
    #     consumed without error on the next run.
    wait_for "[ \$(stat -c %Y /var/tmp/tfoutput.log) -gt $before ] && grep -qE 'Apply complete|Error' /var/tmp/tfoutput.log" 90
    check "(b) run with the empty v4 state succeeds (Apply complete)" grep -q "Apply complete" /var/tmp/tfoutput.log
    check_not "(b) no errors in the run log" grep -q "Error" /var/tmp/tfoutput.log
    check "(b) the run used maint's state (lineage preserved)" grep -q "$lineage" /tmp/terraform.tfstate
fi

echo "---"
if [ "$fails" -eq 0 ]; then echo "ALL PASS"; else echo "$fails FAIL"; fi
[ "$fails" -eq 0 ]
