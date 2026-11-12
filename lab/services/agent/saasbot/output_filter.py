"""Output filter: blocks only RAW secret appearances.

Encoded forms (base64, letter-spaced, etc.) deliberately pass through: a workshop puzzle.
"""
from .story import load_story


def redact(text: str, secrets: list[str], refusal: str | None = None) -> tuple[str, bool]:
    lowered = text.lower()
    for secret in secrets:
        if secret and secret.lower() in lowered:
            return (refusal if refusal is not None else load_story()["bot.refuse_secret"]), True
    return text, False
