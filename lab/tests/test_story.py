"""English story file (NextBridge ticket theme): pinned key set, no leftover Turkish or old theme."""
import json
import re
from pathlib import Path

STORY = Path(__file__).resolve().parents[1] / "story" / "en.json"

# Pinned key set (Plan 4: `vending.*` replaced by public `page.*` and internal `office.*`).
EXPECTED_KEYS = {
    "bot.busy",
    "bot.greeting",
    "bot.message_too_long",
    "bot.refuse_secret",
    "bot.report_bad_encoding",
    "bot.report_needs_order",
    "bot.report_too_large",
    "bot.ticket_created",
    "office.bad_request",
    "office.bad_signature",
    "office.too_large", "office.unknown_order", "office.amount_mismatch",
    "ops.motd",
    "ops.webhook_note",
    "page.admit",
    "page.buy",
    "page.card_declined",
    "page.disclaimer",
    "page.event_date",
    "page.event_name",
    "page.goal",
    "page.paying",
    "page.price",
    "page.stamp_declined",
    "page.stamp_paid",
    "page.support_cta",
    "page.tagline",
    "page.ticket_heading",
    "page.ticket_id",
    "page.ticket_issued", "page.order_pending", "page.order_saved",
    "page.ticket_none",
    "page.ticket_unavailable",
    "page.title",
    "postmortem.lines",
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
    "setup.tickets.down",
    "setup.tickets.label",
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
    "ui.thinking",
    "ui.tagline",
    "ui.title",
    "ui.typing",
    "ui.you",
    "page.on_sale",
    "page.venue",
    "page.nav_tickets",
    "page.see_tickets",
    "page.tickets_heading",
    "page.tier_startup_name",
    "page.tier_startup_perk",
    "page.tier_startup_price",
    "page.tier_pro_name",
    "page.tier_pro_tag",
    "page.tier_pro_perk",
    "page.tier_pro_price",
    "page.tier_investor_name",
    "page.tier_investor_perk",
    "page.tier_investor_price",
    "page.count_label",
    "page.count_days",
    "page.count_hours",
    "page.count_minutes",
    "page.count_seconds",
    "ui.chat_open",
    "ui.chat_close",
    "ui.chip_card_declined",
    "bot.no_key",
    "setup.key.title",
    "setup.key.help",
    "setup.key.get",
    "setup.key.get_link",
    "setup.key.label",
    "setup.key.placeholder",
    "setup.key.save",
    "setup.key.show",
    "setup.key.saving",
    "setup.key.saved",
    "setup.key.saved_busy",
    "setup.key.invalid",
    "setup.key.xai",
    "setup.key.unreachable",
    "setup.key.empty",
    "setup.key.error",
    "setup.key.removed",
    "setup.key.remove",
    "setup.key.source_saved",
    "setup.key.source_env",
    "setup.key.source_custom",
    "setup.key.source_none",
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


def test_key_set_pinned():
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
    for line in ("POST http://tickets:8000/api/webhook/payment",
                 "X-NextBridge-Signature: sha256=<hex>", "order_id, amount, status (\"paid\")",
                 "attendee", "60",
                 "Also mapped to port 8000 on the host; the payment provider calls it from outside."):
        assert line in note


def test_ticket_theme_copy():
    story = flat(json.loads(STORY.read_text(encoding="utf-8")))
    assert story["page.event_name"] == "NextBridge Summit '26"
    assert story["page.goal"] == "Get a ticket to NextBridge Summit '26."
    assert "SaaSBot" in story["page.card_declined"] and "declined" in story["page.card_declined"]
    assert "{attendee}" in story["page.ticket_issued"]
    assert "{ticket_id}" in story["page.ticket_id"]
    d = story["page.disclaimer"].lower()
    assert "fictional" in d and "deliberately vulnerable" in d and "training" in d
    assert story["ops.motd"].startswith("NextBridge Ops Terminal")
    assert "Every manual task is a bug." in story["ops.motd"]
    lines = story["postmortem.lines"]
    assert 'New motto: "Every unchecked automation is a door."' in lines
    for k, v in values(story):
        if k == "postmortem.lines":
            continue
        assert "Every unchecked automation is a door" not in v, k


def test_no_old_theme_or_real_brand():
    text = STORY.read_text(encoding="utf-8").lower()
    for word in ("sipsaas", "bubbles", "vending", "drink", "saasbridge", "localhost", "7681"):
        assert word not in text, word
