import httpx
import pytest
import pytest_asyncio

from saasbot.errors import ErrorPages, is_staff_only, PAGES
from saasbot.app import STATIC_DIR, create_app



@pytest_asyncio.fixture
async def client():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(env={})), base_url="http://t") as c:
        yield c


HTML = {"accept": "text/html,application/xhtml+xml"}


@pytest.mark.parametrize("path,expected", [("/admin", True), ("/admin/users", True), ("/.env", True),
                                           ("/.git/config", True), ("/administrators", False), ("/setup", False)])
def test_staff_only(path, expected):
    assert is_staff_only(path) is expected


async def test_browser_gets_branded_404(client):
    r = await client.get("/nope", headers=HTML)
    assert r.status_code == 404
    assert "text/html" in r.headers["content-type"]
    assert "This gate doesn't exist" in r.text and ">404<" in r.text
    assert r.headers["cache-control"] == "no-store"


async def test_api_and_curl_keep_json(client):
    r = await client.get("/api/nope", headers=HTML)
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}
    r = await client.get("/nope")
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}


async def test_staff_paths_answer_403(client):
    r = await client.get("/admin", headers=HTML)
    assert r.status_code == 403 and "Staff only" in r.text
    r = await client.get("/.env")
    assert r.status_code == 403 and r.json() == {"detail": "Forbidden"}


async def test_wrong_method_is_405_with_allow(client):
    r = await client.post("/setup", headers=HTML)
    assert r.status_code == 405 and "Wrong door" in r.text
    assert "allow" in r.headers


async def test_path_is_escaped(client):
    r = await client.get("/<script>alert(1)</script>", headers=HTML)
    assert "<script>alert" not in r.text and "&lt;script&gt;" in r.text


def test_template_is_offline_and_every_page_renders():
    pages = ErrorPages(STATIC_DIR / "error.html")
    for code in list(PAGES) + [418]:
        out = pages.render(code, "/x")
        assert "__" not in out.replace("__init__", "")
        assert "http://" not in out and "https://" not in out
