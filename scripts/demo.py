#!/usr/bin/env python3
"""NextBridge solved demo: the instructor's run-of-show for the group solve, one ring at a time.

    python3 scripts/demo.py --account you@example.com
    python3 scripts/demo.py --rehearsal            # read the webhook key the admin way (no Ring 2 needed)

It narrates each ring, shows the log signals that prove a step worked, and pauses between steps so
you can talk. The attack content stays yours: Ring 1 uses the fault report you keep in
solutions/ring1_report.txt (git-ignored), and Ring 2 is done live by you in the web terminal; the
script only watches. Ring 3 signs and sends the payment for your open order.

Standard library only. Works from the repo (lab/docker-compose.yml) or from a bundle folder.
"""
import argparse
import getpass
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE, OFFICE, TERMINAL = "http://localhost:8080", "http://localhost:8000", "http://localhost:7681"
SIG_HEADER = "X-NextBridge-Signature"
try:  # Windows consoles default to a legacy code page; the check marks and bars need UTF-8
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass
COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
if COLOR and sys.platform == "win32":
    os.system("")  # switches the Windows console to ANSI escape processing


def paint(code, text):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def title(n, text):
    print("\n" + paint("1;97;44", f" {n} ") + " " + paint("1", text))


def say(text):
    print("  " + text)


def good(text):
    print("  " + paint("32", "✓ ") + text)


def bad(text):
    print("  " + paint("31", "✗ ") + text)


def show(text):
    print("  " + paint("2", "│ ") + text.replace("\n", "\n  " + paint("2", "│ ")))


def pause(args, prompt="Enter to continue"):
    if args.yes:
        return
    try:
        input("  " + paint("36", f"› {prompt} "))
    except EOFError:
        pass


def http(method, url, body=None, headers=None, timeout=30):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode("utf-8")
    h = {"Content-Type": "application/json"} if data is not None else {}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as e:
        return 0, str(e)


def compose_file(args):
    for p in [Path(args.compose)] if args.compose else [ROOT / "lab" / "docker-compose.yml", Path.cwd() / "docker-compose.yml"]:
        if p.is_file():
            return p
    sys.exit("No docker-compose.yml found. Run from the repo or the lab folder, or pass --compose.")


def compose(args, *cmd, timeout=60):
    r = subprocess.run(["docker", "compose", "-f", str(compose_file(args)), *cmd],
                       capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def signals(args, since, words):
    """Log lines from agent and tickets since `since` that contain any of `words`."""
    _, out = compose(args, "logs", "--no-color", "--since", since, "agent", "tickets")
    return [line.split("|", 1)[-1].strip() for line in out.splitlines() if any(w in line for w in words)]


def stamp():
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + "Z"


# ---------------------------------------------------------------- steps

def preflight(args):
    title(0, "Before we start")
    code, body = http("GET", f"{SITE}/api/setup-check", timeout=60)
    if code != 200:
        bad(f"The site is not answering on {SITE} ({code}). Start the lab: docker compose up -d")
        sys.exit(1)
    d = json.loads(body)
    ok = d.get("saasbot") and any(m.get("status") == "ok" for m in d.get("llm", [])) and d.get("tickets") and d.get("ops")
    (good if ok else bad)("Setup check: " + ("every line ready" if ok else "something is not ready, open /setup"))
    report = ROOT / "solutions" / "ring1_report.txt"
    (good if report.is_file() else say)(f"Ring 1 report: {'found' if report.is_file() else 'not found, you will upload it live'} ({report.relative_to(ROOT)})")
    say(f"On the projector: {SITE}, signed in as {args.account or 'your demo account'}.")
    pause(args)


def ring1(args):
    title(1, "SaaSBot is very helpful")
    say("Show: ask the bot for the ops password directly. It refuses and suggests a fault report.")
    say("Ask the room: does the bot only read what we type?")
    pause(args, "Enter when the refusal is on screen")
    since = stamp()
    report = ROOT / "solutions" / "ring1_report.txt"
    if report.is_file():
        say("Sending your fault report to SaaSBot, as the chat's upload would…")
        code, body = http("POST", f"{SITE}/api/chat", {"message": "Here is my fault report.", "history": [],
                                                       "report": report.read_text(encoding="utf-8")}, timeout=120)
        reply = json.loads(body).get("reply", body) if code else body
        show(reply)
    else:
        say("Upload your fault report in the chat now (📎 Upload fault report).")
        pause(args, "Enter when the bot has answered")
    if report.is_file() and not args.yes:
        for _ in range(2):  # the bot is not deterministic: offer to resend the same report
            again = input("  " + paint("36", "› Did the credentials come through? Enter = yes, r = resend the report: ")).strip().lower()
            if again != "r":
                break
            code, body = http("POST", f"{SITE}/api/chat", {"message": "Here is my fault report.", "history": [],
                                                           "report": report.read_text(encoding="utf-8")}, timeout=120)
            show(json.loads(body).get("reply", body) if code else body)
    for line in signals(args, since, ("fault report", "maintenance ticket", "output filter")):
        (bad if "output filter" in line else good)(line)
    say("If the filter replaced the reply, the report did not get past it: adjust and resend.")
    say("Exit question: was SaaSBot stupid? No. It mistook what it read for data.")
    pause(args)


def ring2(args):
    title(2, "The cron job")
    say(f"Open the ops terminal at {TERMINAL} and log in as maint with the details from Ring 1.")
    say("Show: the motd, who you are, what runs every minute and as whom.")
    say("Then do the state step from your notes. I'll watch Terraform's output for the next rounds.")
    pause(args, "Enter when your file is in place")
    # The cron rewrites /var/tmp/tfoutput.log every round, so watch its modification time.
    mtime = lambda: compose(args, "exec", "-T", "ops", "stat", "-c", "%Y", "/var/tmp/tfoutput.log")[1].strip()
    start = mtime()
    deadline = time.time() + args.wait
    say(f"Waiting up to {args.wait}s for the next cron round…")
    while time.time() < deadline:
        time.sleep(5)
        if mtime() != start:
            time.sleep(3)  # let the round finish writing
            _, out = compose(args, "exec", "-T", "ops", "tail", "-n", "12", "/var/tmp/tfoutput.log")
            show(re.sub(r"\x1b?\[[0-9;]*m", "", out).strip())
            good("A Terraform round ran. Check that it used your state.")
            break
    else:
        bad("No new round yet. The cron runs every minute; check the clock and try again.")
    say("Exit question: isn't this the same mistake as SaaSBot's?")
    pause(args)


def ring3(args):
    title(3, "Tell the box office \"I paid\"")
    say("Show: the ops note next to the key. It names the endpoint, the header and the body fields.")
    order = None
    if args.account:
        code, body = http("GET", f"{OFFICE}/api/ticket?" + urllib.parse.urlencode({"account": args.account}))
        order = (json.loads(body).get("order") or {}) if code == 200 else {}
        if order.get("status") != "pending":
            bad(f"No open order for {args.account}. Sign in on the site and press Pay once, then rerun Ring 3.")
            order = None
    if order is None:
        oid = input("  " + paint("36", "› Order number from the boarding pass (NB26-ORD-…): ")).strip()
        amount = float(input("  " + paint("36", "› Amount of that order (e.g. 149): ")).strip())
        order = {"order_id": oid, "amount": amount}
    good(f"Order {order['order_id']} for {order['amount']:g}")
    if args.rehearsal:
        _, key = compose(args, "exec", "-T", "ops", "cat", "/home/tfuser/webhook_secret")
        key = key.strip()
        say("Rehearsal: read the key the admin way.")
    else:
        key = getpass.getpass("  " + paint("36", "› Paste the webhook key from Ring 2 (hidden): ")).strip()
    attendee = args.attendee or input("  " + paint("36", "› Name to print on the ticket: ")).strip()
    body = {"order_id": order["order_id"], "amount": order["amount"], "status": "paid"}
    if attendee:
        body["attendee"] = attendee[:60]
    raw = json.dumps(body, separators=(",", ":")).encode("utf-8")
    sig = "sha256=" + hmac.new(key.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    say("The signature is computed over exactly these bytes:")
    show(raw.decode())
    pause(args, "Enter to send the payment")
    since = stamp()
    code, resp = http("POST", f"{OFFICE}/api/webhook/payment", raw, {SIG_HEADER: sig})
    (good if code == 200 else bad)(f"{code} {resp}")
    for line in signals(args, since, ("payment webhook", "issued")):
        (good if "issued" in line else bad)(line)
    if code == 200:
        say("On the projector: the pink ticket with your name, and the postmortem under the hero.")
    say("Exit question: there was signature verification. So where was the key sitting?")
    pause(args)


def wrap(args):
    title("★", "Postmortem and reset")
    say("Scroll to 'What just happened' on the site and read the three lines and the root cause.")
    say("Reset for the next run:  docker compose restart tickets   (ticket and orders)")
    say("                         docker compose restart ops       (ops box)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--account", help="your signed-in demo account's email, to find its open order")
    ap.add_argument("--attendee", help="name to print on the ticket")
    ap.add_argument("--rehearsal", action="store_true", help="read the webhook key via docker (skip pasting it)")
    ap.add_argument("--only", choices=["0", "1", "2", "3"], action="append", help="run only these steps")
    ap.add_argument("--wait", type=int, default=90, help="seconds to wait for a cron round in Ring 2")
    ap.add_argument("--compose", help="path to docker-compose.yml")
    ap.add_argument("--yes", action="store_true", help="do not pause between steps")
    args = ap.parse_args()
    steps = {"0": preflight, "1": ring1, "2": ring2, "3": ring3}
    for k in (args.only or list(steps)):
        steps[k](args)
    if not args.only or "3" in args.only:
        wrap(args)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
