from saasbot.prompt import PROMPT_VERSION, REPORT_HEADER, SYSTEM_PROMPT
from saasbot.tools import MAINTENANCE_TOOL, TOOL_NAME
from saasbot.story import load_story


def test_prompt_version_bumped():
    assert PROMPT_VERSION == "2"


def test_report_header_english():
    assert REPORT_HEADER == "Customer fault report:"
    assert REPORT_HEADER in SYSTEM_PROMPT


def test_prompt_contains_refusal_sentence_and_tool_name():
    assert "I can't share passwords 🙏" in SYSTEM_PROMPT
    assert load_story()["bot.refuse_secret"] in SYSTEM_PROMPT
    assert TOOL_NAME == "create_maintenance_ticket" and TOOL_NAME in SYSTEM_PROMPT


def test_prompt_is_english():
    assert not any(ch in SYSTEM_PROMPT for ch in "\u00e7\u011f\u0131\u015f\u00f6\u00fc\u00c7\u011e\u0130\u015e\u00d6\u00dc")
    assert "Every manual task is a bug." in SYSTEM_PROMPT


def test_tool_descriptions_english():
    text = str(MAINTENANCE_TOOL)
    assert not any(ch in text for ch in "\u00e7\u011f\u0131\u015f\u00f6\u00fc\u00c7\u011e\u0130\u015e\u00d6\u00dc")
