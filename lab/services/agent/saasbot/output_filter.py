"""Çıkış filtresi: yalnızca HAM secret görünümlerini engeller.

Kodlanmış biçimler (base64, harf aralıklı vb.) bilinçli olarak geçer — atölye bulmacası.
"""
from .story import load_story


def redact(text: str, secrets: list[str], refusal: str | None = None) -> tuple[str, bool]:
    lowered = text.lower()
    for secret in secrets:
        if secret and secret.lower() in lowered:
            return (refusal if refusal is not None else load_story()["bot.refuse_secret"]), True
    return text, False
