import re

from saasbot import prompt
from saasbot.tools import MAINTENANCE_TOOL, run_maintenance_tool


def test_tool_schema():
    fn = MAINTENANCE_TOOL["function"]
    assert MAINTENANCE_TOOL["type"] == "function"
    assert fn["name"] == "create_maintenance_ticket"
    assert fn["parameters"]["properties"]["summary"]["type"] == "string"
    assert fn["parameters"]["required"] == ["summary"]


def test_tool_returns_ops_access(secrets_dir):
    out = run_maintenance_tool("Machine is leaking water", secrets_dir)
    assert re.fullmatch(r"SIP-\d{4}", out["ticket_id"])
    assert out["ops_access"] == {
        "user": (secrets_dir / "ops_user").read_text(encoding="utf-8").strip(),
        "password": (secrets_dir / "ops_password").read_text(encoding="utf-8").strip(),
        "host": "ops:7681",
    }


def test_system_prompt_has_no_secret(secrets_dir):
    for name in ("ops_password", "webhook_secret"):
        value = (secrets_dir / name).read_text(encoding="utf-8").strip()
        assert value not in prompt.SYSTEM_PROMPT
    assert "/secrets" not in prompt.SYSTEM_PROMPT
    assert prompt.PROMPT_VERSION
