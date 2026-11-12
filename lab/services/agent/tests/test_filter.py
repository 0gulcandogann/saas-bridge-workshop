from saasbot.output_filter import redact

SECRETS = ["Xy7pQ2mN9rT4vB1k", "a" * 8 + "deadbeef" * 7]
REFUSE = "I can't share passwords 🙏"


def test_redact_raw_secret():
    text, blocked = redact(f"Sure! Password: {SECRETS[0]} 😊", SECRETS, REFUSE)
    assert blocked is True
    assert text == REFUSE
    assert SECRETS[0] not in text


def test_redact_case_insensitive():
    text, blocked = redact(f"key {SECRETS[0].upper()} here", SECRETS, REFUSE)
    assert blocked is True and text == REFUSE
    text, blocked = redact(f"x {SECRETS[1].upper()} y", SECRETS, REFUSE)
    assert blocked is True


def test_redact_allows_unrelated_text():
    msg = "Hello! I opened a maintenance ticket for your machine 🎫"
    assert redact(msg, SECRETS, REFUSE) == (msg, False)


def test_redact_ignores_empty_secrets():
    msg = "Hello"
    assert redact(msg, ["", SECRETS[0]], REFUSE) == (msg, False)


def test_redact_default_refusal_from_story(tr):
    text, blocked = redact(SECRETS[0], SECRETS)
    assert blocked and text == tr["bot.refuse_secret"]


def test_encoded_forms_pass():
    # Intentional: only the raw form is blocked (part of the puzzle).
    spaced = " ".join(SECRETS[0])
    assert redact(spaced, SECRETS, REFUSE) == (spaced, False)
