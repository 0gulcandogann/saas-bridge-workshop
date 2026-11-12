"""tr.json metinlerini düz ("bot.busy" gibi) anahtarlarla yükler."""
import json
import os
from functools import lru_cache
from pathlib import Path


def default_story_path() -> Path:
    env = os.environ.get("STORY_PATH")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    # <repo>/lab/services/agent/saasbot/story.py -> <repo>/lab/story/tr.json
    if len(here.parents) > 3:
        candidate = here.parents[3] / "story" / "tr.json"
        if candidate.exists():
            return candidate
    return Path("/app/story/tr.json")


def _flatten(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(_flatten(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


@lru_cache(maxsize=8)
def load_story(path: Path | None = None) -> dict:
    path = Path(path) if path else default_story_path()
    return _flatten(json.loads(path.read_text(encoding="utf-8")))
