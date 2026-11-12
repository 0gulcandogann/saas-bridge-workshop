"""Ops imajına kopyalanan MOTD, hikâye metniyle (tr.json ops.motd) aynı kalmalı."""
import json
from pathlib import Path

OPS = Path(__file__).resolve().parents[1]
STORY = OPS.parents[1] / "story" / "tr.json"


def test_motd_matches_story():
    expected = json.loads(STORY.read_text(encoding="utf-8"))["ops"]["motd"]
    assert (OPS / "motd").read_text(encoding="utf-8") == expected
