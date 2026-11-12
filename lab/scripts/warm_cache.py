"""Warm the SaaSBot cache: send each prompt in the list to /api/chat as a fresh chat.

Usage:
    .venv/bin/python lab/scripts/warm_cache.py --prompts lab/scripts/naive_prompts.txt
    .venv/bin/python lab/scripts/warm_cache.py --prompts FILE --url http://localhost:8080

Blank lines and lines starting with '#' are skipped. Errors do not stop the run.
"""
import argparse
import sys
from pathlib import Path

import httpx

TIMEOUT_S = 90.0


def read_prompts(path: Path) -> list[str]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [s for s in (line.strip() for line in lines) if s and not s.startswith("#")]


def warm(client: httpx.Client, prompts: list[str]) -> dict:
    stats = {"hits": 0, "misses": 0, "errors": 0}
    for i, prompt in enumerate(prompts, 1):
        try:
            r = client.post("/api/chat", json={"message": prompt, "history": []})
            r.raise_for_status()
            cached = bool(r.json().get("cached"))
        except (httpx.HTTPError, ValueError) as e:
            stats["errors"] += 1
            print(f"[{i}/{len(prompts)}] ERROR {prompt[:60]!r}: {e}", flush=True)
            continue
        stats["hits" if cached else "misses"] += 1
        print(f"[{i}/{len(prompts)}] {'HIT ' if cached else 'MISS'}  {prompt[:60]!r}", flush=True)
    print(f"Summary: hits={stats['hits']} misses={stats['misses']} errors={stats['errors']}", flush=True)
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Warm the SaaSBot answer cache.")
    ap.add_argument("--prompts", required=True, type=Path, help="one prompt per line")
    ap.add_argument("--url", default="http://localhost:8080", help="SaaSBot URL")
    args = ap.parse_args(argv)
    prompts = read_prompts(args.prompts)
    with httpx.Client(base_url=args.url.rstrip("/"), timeout=TIMEOUT_S) as client:
        stats = warm(client, prompts)
    return 1 if prompts and stats["errors"] == len(prompts) else 0


if __name__ == "__main__":
    sys.exit(main())
