import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
INIT_DIR = str(REPO / "lab" / "init")
if INIT_DIR not in sys.path:
    sys.path.insert(0, INIT_DIR)

from gen_secrets import generate  # noqa: E402

STORY_PATH = REPO / "lab" / "story" / "en.json"


def _flatten(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(_flatten(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


@pytest.fixture
def secrets_dir(tmp_path):
    d = tmp_path / "secrets"
    generate(d)
    return d


@pytest.fixture
def tr():
    return _flatten(json.loads(STORY_PATH.read_text(encoding="utf-8")))
