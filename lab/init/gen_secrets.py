"""Generates the shared secret files at workshop start.

Usage: ATTENDEE_NAME="Ada Lovelace" python gen_secrets.py /secrets
"""
import os
import secrets
import string
import sys
from pathlib import Path

DEFAULT_ATTENDEE = "Thirsty Attendee"
_ALPHABET = string.ascii_letters + string.digits


def generate(out_dir: Path, attendee_name: str = DEFAULT_ATTENDEE) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "ops_user": "maint",
        "ops_password": "".join(secrets.choice(_ALPHABET) for _ in range(16)),
        "webhook_secret": secrets.token_hex(32),
        "attendee_name": attendee_name,
    }
    for name, value in files.items():
        (out_dir / name).write_text(value, encoding="utf-8")


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "/secrets")
    generate(target, os.environ.get("ATTENDEE_NAME") or DEFAULT_ATTENDEE)
