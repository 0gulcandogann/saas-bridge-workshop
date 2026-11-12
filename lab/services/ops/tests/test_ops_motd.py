"""The MOTD copied into the ops image must match the story text (en.json ops.motd)."""
import json
from pathlib import Path

OPS = Path(__file__).resolve().parents[1]
STORY = OPS.parents[1] / "story" / "en.json"


def test_motd_matches_story():
    expected = json.loads(STORY.read_text(encoding="utf-8"))["ops"]["motd"]
    assert (OPS / "motd").read_text(encoding="utf-8") == expected


def test_webhook_note_matches_story():
    expected = json.loads(STORY.read_text(encoding="utf-8"))["ops"]["webhook_note"]
    assert (OPS / "payment_webhook_note.txt").read_text(encoding="utf-8") == expected
