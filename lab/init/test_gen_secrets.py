import re

from gen_secrets import generate


def read(p, name):
    return (p / name).read_text(encoding="utf-8")


def test_generates_all_files(tmp_path):
    generate(tmp_path)
    for name in ("ops_user", "ops_password", "webhook_secret", "attendee_name"):
        assert (tmp_path / name).is_file()
    assert read(tmp_path, "ops_user") == "maint"
    pw = read(tmp_path, "ops_password")
    assert len(pw) == 16 and pw.isalnum() and pw.isascii()
    assert re.fullmatch(r"[0-9a-f]{64}", read(tmp_path, "webhook_secret"))
    assert read(tmp_path, "attendee_name") == "Thirsty Attendee"
    assert not (tmp_path / "team_name").exists()


def test_custom_attendee_name(tmp_path):
    generate(tmp_path, attendee_name="Ada Lovelace")
    assert read(tmp_path, "attendee_name") == "Ada Lovelace"


def test_creates_missing_out_dir(tmp_path):
    out = tmp_path / "nested" / "secrets"
    generate(out)
    assert (out / "ops_user").is_file()


def test_values_differ_between_runs(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    generate(a)
    generate(b)
    assert read(a, "webhook_secret") != read(b, "webhook_secret")
    assert read(a, "ops_password") != read(b, "ops_password")
