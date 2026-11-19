"""The runtime requirements files match what the services import; dev packages stay out of the images."""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# import name -> requirement name
ALIASES = {"yaml": "pyyaml"}
SERVICES = {"agent": ("lab/services/agent", "saasbot"), "tickets": ("lab/services/tickets", "boxoffice")}


def names(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if not line or line.startswith("-"):
            continue
        m = re.fullmatch(r"([A-Za-z0-9_.-]+)==([0-9][^\s;]*)", line)
        assert m, f"{path.name}: '{line}' must be pinned with =="
        out[m.group(1).lower()] = m.group(2)
    return out


def third_party_imports(pkg_dir: Path) -> set[str]:
    found = set()
    for f in pkg_dir.rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                mods = [node.module]
            for m in mods:
                top = m.split(".")[0]
                if top not in sys.stdlib_module_names and top != pkg_dir.name:
                    found.add(ALIASES.get(top, top).lower())
    return found


def test_every_runtime_import_is_pinned_and_nothing_dev_is_shipped():
    for svc, (base, pkg) in SERVICES.items():
        reqs = names(ROOT / base / "requirements.txt")
        used = third_party_imports(ROOT / base / pkg)
        missing = used - set(reqs)
        assert not missing, f"{svc} imports {sorted(missing)} that are not in its requirements.txt"
        assert not {"pytest", "pytest-asyncio", "pyyaml"} & set(reqs), f"{svc}: a test package leaked into the runtime file"


def test_dockerfiles_install_the_requirements_file_and_dev_file_includes_both():
    for svc, (base, _) in SERVICES.items():
        dockerfile = (ROOT / base / "Dockerfile").read_text(encoding="utf-8")
        assert f"COPY services/{svc}/requirements.txt" in dockerfile and "pip install --no-cache-dir -r requirements.txt" in dockerfile, svc
        assert "pip install --no-cache-dir \\\n" not in dockerfile, f"{svc}: versions are listed inline again"
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "-r lab/services/agent/requirements.txt" in dev and "-r lab/services/tickets/requirements.txt" in dev
    assert {"pytest", "pytest-asyncio", "pyyaml"} <= set(names(ROOT / "requirements-dev.txt"))
    assert "vending" not in dev.lower()


def test_shared_pins_do_not_drift_between_services():
    a, t = names(ROOT / "lab/services/agent/requirements.txt"), names(ROOT / "lab/services/tickets/requirements.txt")
    for pkg in set(a) & set(t):
        assert a[pkg] == t[pkg], f"{pkg} differs: {a[pkg]} vs {t[pkg]}"
