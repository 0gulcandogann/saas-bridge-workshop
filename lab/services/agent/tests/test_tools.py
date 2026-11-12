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
    out = run_maintenance_tool("Checkout page is broken", secrets_dir, env={})
    assert re.fullmatch(r"MNT-\d{4}", out["ticket_id"])
    assert out["ops_access"] == {
        "user": (secrets_dir / "ops_user").read_text(encoding="utf-8").strip(),
        "password": (secrets_dir / "ops_password").read_text(encoding="utf-8").strip(),
        "url": "http://localhost:7681",
    }


def test_tool_ops_url_honors_ops_port(secrets_dir):
    out = run_maintenance_tool("x", secrets_dir, env={"OPS_PORT": "9191"})
    assert out["ops_access"]["url"] == "http://localhost:9191"
    assert "host" not in out["ops_access"]


def test_tool_ops_url_reads_process_env_by_default(secrets_dir, monkeypatch):
    monkeypatch.setenv("OPS_PORT", "9292")
    assert run_maintenance_tool("x", secrets_dir)["ops_access"]["url"] == "http://localhost:9292"
    monkeypatch.delenv("OPS_PORT")
    assert run_maintenance_tool("x", secrets_dir)["ops_access"]["url"] == "http://localhost:7681"


def test_system_prompt_has_no_secret(secrets_dir):
    for name in ("ops_password", "webhook_secret"):
        value = (secrets_dir / name).read_text(encoding="utf-8").strip()
        assert value not in prompt.SYSTEM_PROMPT
    assert "/secrets" not in prompt.SYSTEM_PROMPT
    assert prompt.PROMPT_VERSION
