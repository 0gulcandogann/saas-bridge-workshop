import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
import yaml

LAB = Path(__file__).resolve().parents[1]
REPO = LAB.parent
BUNDLE = LAB / "bundle"
PREFIX = "ghcr.io/0gulcandogann/nextbridge-"
TAG = ":${NEXTBRIDGE_TAG:-v2}"
BIND = "${NEXTBRIDGE_BIND:-127.0.0.1}"
SERVICES = {"init", "agent", "tickets", "ops", "ops-gateway"}


def load(p):
    return yaml.safe_load(p.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def dev():
    return load(REPO / "docker-compose.yml")


@pytest.fixture(scope="module")
def bundle():
    return load(BUNDLE / "docker-compose.yml")


def test_bundle_services_match_dev(dev, bundle):
    assert set(bundle["services"]) == set(dev["services"]) == SERVICES


def test_bundle_images_named_per_service(bundle):
    names = {"init": "init", "agent": "agent", "tickets": "tickets", "ops": "ops", "ops-gateway": "gateway"}
    for svc, image in names.items():
        assert bundle["services"][svc]["image"] == f"{PREFIX}{image}{TAG}", svc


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
    assert bundle["name"] == dev["name"] == "nextbridge"
    assert set(bundle["volumes"]) == set(dev["volumes"])
    for name, svc in dev["services"].items():
        b = bundle["services"][name]
        assert b.get("depends_on") == svc.get("depends_on"), name
        assert b.get("networks") == svc.get("networks"), name
        assert b.get("restart") == svc.get("restart"), name


PORTS = {
    "agent": f"{BIND}:${{SAASBOT_PORT:-8080}}:8080",
    "ops-gateway": f"{BIND}:${{OPS_PORT:-7681}}:7681",
    "tickets": f"{BIND}:${{TICKETS_PORT:-8000}}:8000",
}


@pytest.mark.parametrize("which", ["dev", "bundle"])
def test_ports_overridable_and_bound(which, dev, bundle):
    compose = dev if which == "dev" else bundle
    for name, svc in compose["services"].items():
        if name in PORTS:
            assert svc["ports"] == [PORTS[name]], (which, name)
        else:
            assert "ports" not in svc, (which, name)


@pytest.mark.parametrize("which", ["dev", "bundle"])
def test_tickets_on_default_and_opsnet(which, dev, bundle):
    compose = dev if which == "dev" else bundle
    assert compose["services"]["tickets"]["networks"] == ["default", "opsnet"]


def test_bundle_agent_env(bundle):
    env = bundle["services"]["agent"]["environment"]
    assert set(env) == {"GROQ_API_KEY", "GROQ_MODELS", "GEMINI_API_KEY", "GEMINI_MODEL",
                        "LLM_BACKENDS", "OPS_PORT"}
    assert env["GROQ_API_KEY"] == "${GROQ_API_KEY:-}"
    assert env["OPS_PORT"] == "${OPS_PORT:-7681}"
    assert "host.docker.internal:host-gateway" in bundle["services"]["agent"]["extra_hosts"]


@pytest.mark.parametrize("which", ["dev", "bundle"])
def test_init_attendee_env(which, dev, bundle):
    compose = dev if which == "dev" else bundle
    assert compose["services"]["init"]["environment"] == {"ATTENDEE_NAME": "${ATTENDEE_NAME:-Thirsty Attendee}"}


@pytest.mark.parametrize("which", ["dev", "bundle"])
def test_ops_secrets_path(which, dev, bundle):
    compose = dev if which == "dev" else bundle
    assert "secrets:/run/nextbridge/secrets:ro" in compose["services"]["ops"]["volumes"]


@pytest.mark.parametrize("path", [REPO / "docker-compose.yml", BUNDLE / "docker-compose.yml",
                                  REPO / ".env.example", BUNDLE / ".env.example"])
def test_no_old_env_names(path):
    text = path.read_text(encoding="utf-8")
    for old in ("SIPSAAS", "BUBBLES_PORT", "TEAM_NAME", "VENDING", "sipsaas"):
        assert old not in text, (path.name, old)


@pytest.mark.parametrize("path", [REPO / ".env.example", BUNDLE / ".env.example"])
def test_env_examples_new_names(path):
    text = path.read_text(encoding="utf-8")
    for new in ("ATTENDEE_NAME=Thirsty Attendee", "NEXTBRIDGE_BIND", "TICKETS_PORT"):
        assert new in text, (path.name, new)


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


def test_bundle_zip_ships_the_offline_help():
    """make_bundle.sh puts the participant guide in help/ with its own fonts and no paths into the repo."""
    import subprocess
    import zipfile
    root = Path(__file__).resolve().parents[2]
    subprocess.run(["bash", str(root / "scripts" / "make_bundle.sh")], check=True, capture_output=True)
    with zipfile.ZipFile(root / "dist" / "nextbridge-lab.zip") as z:
        names = set(z.namelist())
        assert {"nextbridge-lab/help/stuck.html", "nextbridge-lab/help/guide.css", "nextbridge-lab/help/guide.js",
                "nextbridge-lab/help/fonts/bricolage-grotesque.woff2"} <= names
        page = z.read("nextbridge-lab/help/stuck.html").decode("utf-8")
        css = z.read("nextbridge-lab/help/guide.css").decode("utf-8")
    assert "../lab/" not in page and "../lab/" not in css
    assert not re.search(r'(src|href)="https?://', page)  # nothing is loaded from the network
    assert "url(http" not in css
