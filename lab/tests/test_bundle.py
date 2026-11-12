import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
import yaml

LAB = Path(__file__).resolve().parents[1]
BUNDLE = LAB / "bundle"
PREFIX = "ghcr.io/0gulcandogann/sipsaas-"
TAG = ":${SIPSAAS_TAG:-v1}"


def load(p):
    return yaml.safe_load(p.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def dev():
    return load(LAB / "docker-compose.yml")


@pytest.fixture(scope="module")
def bundle():
    return load(BUNDLE / "docker-compose.yml")


def test_bundle_services_match_dev(dev, bundle):
    assert set(bundle["services"]) == set(dev["services"])


def test_bundle_uses_only_ghcr_images(bundle):
    for name, svc in bundle["services"].items():
        assert "build" not in svc, name
        assert svc["image"].startswith(PREFIX), name
        assert svc["image"].endswith(TAG), name


def test_bundle_no_bind_mounts_or_env_file(bundle):
    for name, svc in bundle["services"].items():
        assert "env_file" not in svc, name
        for v in svc.get("volumes", []):
            assert isinstance(v, str), (name, v)
            src = v.split(":")[0]
            assert not src.startswith((".", "/", "~")), (name, v)
            assert src in bundle["volumes"], (name, v)


def test_bundle_opsnet_internal(bundle):
    assert bundle["networks"]["opsnet"]["internal"] is True


def test_bundle_ops_only_on_opsnet(bundle):
    assert bundle["services"]["ops"]["networks"] == ["opsnet"]


def test_bundle_matches_dev_structure(dev, bundle):
    assert bundle["name"] == "sipsaas"
    assert set(bundle["volumes"]) == set(dev["volumes"])
    for name, svc in dev["services"].items():
        b = bundle["services"][name]
        assert b.get("depends_on") == svc.get("depends_on"), name
        assert b.get("networks") == svc.get("networks"), name
        assert b.get("restart") == svc.get("restart"), name


def test_bundle_ports_overridable(bundle):
    for name, var, cport in [
        ("agent", "${SAASBOT_PORT:-8080}", "8080"),
        ("ops-gateway", "${OPS_PORT:-7681}", "7681"),
        ("vending", "${BUBBLES_PORT:-8000}", "8000"),
    ]:
        (p,) = bundle["services"][name]["ports"]
        assert var in p and "${SIPSAAS_BIND:-127.0.0.1}" in p, name
        assert p.endswith(":" + cport), name


def test_bundle_agent_env(bundle):
    env = bundle["services"]["agent"]["environment"]
    for k in ["GROQ_API_KEY", "GROQ_MODELS", "GEMINI_API_KEY", "GEMINI_MODEL",
              "LLM_BACKENDS", "SAASBOT_PORT", "OPS_PORT", "BUBBLES_PORT"]:
        assert k in env, k
    assert env["GROQ_API_KEY"] == "${GROQ_API_KEY:-}"
    assert "host.docker.internal:host-gateway" in bundle["services"]["agent"]["extra_hosts"]
    assert bundle["services"]["init"]["environment"]["TEAM_NAME"] == "${TEAM_NAME:-Thirsty Team}"


def test_bundle_env_example_has_no_values():
    text = (BUNDLE / ".env.example").read_text(encoding="utf-8")
    found = 0
    for line in text.splitlines():
        m = re.match(r"\s*(GEMINI_API_KEY|GROQ_API_KEY)=(.*)$", line)
        if m:
            found += 1
            assert m.group(2).strip() == "", line
    assert found >= 1


@pytest.mark.skipif(shutil.which("docker") is None, reason="docker not installed")
def test_bundle_compose_config_without_env():
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(BUNDLE / "docker-compose.yml", d)
        r = subprocess.run(["docker", "compose", "-f", f"{d}/docker-compose.yml", "config", "-q"],
                           cwd=d, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
