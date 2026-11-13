"""Keys pasted on the /setup page. Saved next to the response cache so they survive restarts."""
import json
import os
import tempfile
from pathlib import Path

PROVIDERS = ("groq", "gemini")


class KeyStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}  # missing or corrupt: behave as if nothing was saved
        if not isinstance(data, dict):
            return {}
        return {k: v for k, v in data.items() if k in PROVIDERS and isinstance(v, str) and v}

    def get(self, provider: str) -> str:
        return self._load().get(provider, "")

    def set(self, provider: str, key: str) -> None:
        if provider not in PROVIDERS:
            raise ValueError(f"unknown provider: {provider}")
        data = self._load()
        data[provider] = key
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".keys-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.chmod(tmp, 0o600)  # the key is readable by the owner only
            os.replace(tmp, self.path)  # atomic: a crash never leaves a half-written file
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def clear(self) -> None:
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
