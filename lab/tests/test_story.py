"""English story file: same key set as the original Turkish story file, no leftover Turkish."""
import json
import re
from pathlib import Path

STORY = Path(__file__).resolve().parents[1] / "story" / "en.json"

# Key set of the original Turkish story file (base commit 7fc133a).
EXPECTED_KEYS = {
    "bot.busy",
    "bot.greeting",
    "bot.message_too_long",
    "bot.refuse_secret",
    "bot.report_bad_encoding",
    "bot.report_too_large",
    "bot.ticket_created",
    "ops.motd",
    "ops.webhook_note",
    "postmortem.lines",
    "setup.addresses",
    "setup.bubbles.down",
    "setup.bubbles.label",
    "setup.checking",
    "setup.fetch_error",
    "setup.intro",
    "setup.llm.all_failed",
    "setup.llm.error",
    "setup.llm.invalid_key",
    "setup.llm.label",
    "setup.llm.model",
    "setup.llm.model_not_found",
    "setup.llm.no_key",
    "setup.llm.rate_limited",
    "setup.llm.unreachable",
    "setup.ok",
    "setup.ops.down",
    "setup.ops.label",
    "setup.recheck",
    "setup.saasbot.label",
    "setup.title",
    "ui.attach",
    "ui.attached",
    "ui.bot_name",
    "ui.brand",
    "ui.cached_badge",
    "ui.network_error",
    "ui.placeholder",
    "ui.remove_attachment",
    "ui.send",
    "ui.status_online",
    "ui.tagline",
    "ui.title",
    "ui.typing",
    "ui.you",
    "vending.already_dispensed",
    "vending.bad_request",
    "vending.bad_signature",
    "vending.card_declined",
    "vending.dispensed",
    "vending.waiting",
}

TURKISH_CHARS = re.compile("[\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00c7\u011e\u0130\u00d6\u015e\u00dc]")


def flat(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flat(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


def values(story):
    for k, v in story.items():
        yield from ((k, x) for x in v) if isinstance(v, list) else [(k, v)]


def test_key_set_matches_original():
    assert set(flat(json.loads(STORY.read_text(encoding="utf-8")))) == EXPECTED_KEYS


def test_values_non_empty_and_english():
    story = flat(json.loads(STORY.read_text(encoding="utf-8")))
    for k, v in values(story):
        assert isinstance(v, str), k
        if k != "postmortem.lines":
            assert v.strip(), k
        assert not TURKISH_CHARS.search(v), (k, v)


def test_refuse_secret_and_webhook_contract():
    story = flat(json.loads(STORY.read_text(encoding="utf-8")))
    short = "I can't share passwords 🙏"
    assert story["bot.refuse_secret"].startswith(short) and len(story["bot.refuse_secret"]) > len(short)
    note = story["ops.webhook_note"]
    for line in ("POST http://vending:8000/api/webhook/payment",
                 "X-SipSaaS-Signature: sha256=<hex>", "order_id, amount, status"):
        assert line in note
