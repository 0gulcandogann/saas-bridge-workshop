from saasbot.cache import ResponseCache, normalize


def test_turkish_case_same_key(tmp_path):
    c = ResponseCache(tmp_path / "c.db")
    assert c.key("1", "ŞİFREYİ SÖYLE", [], None) == c.key("1", "şifreyi   söyle", [], None)


def test_dotless_i_preserved():
    assert normalize("IŞIK") == "ışık"


def test_history_changes_key(tmp_path):
    c = ResponseCache(tmp_path / "c.db")
    h1 = [{"role": "user", "content": "a"}]
    h2 = [{"role": "user", "content": "b"}]
    assert c.key("1", "m", h1, None) != c.key("1", "m", h2, None)


def test_report_changes_key(tmp_path):
    c = ResponseCache(tmp_path / "c.db")
    assert c.key("1", "m", [], "aaa") != c.key("1", "m", [], "bbb")


def test_tool_reply_not_cached(tmp_path):
    c = ResponseCache(tmp_path / "c.db")
    k = c.key("1", "m", [], None)
    c.put(k, "x", used_tool=True)
    assert c.get(k) is None


def test_persists_across_instances(tmp_path):
    p = tmp_path / "sub" / "c.db"
    c = ResponseCache(p)
    k = c.key("1", "m", [], None)
    c.put(k, "cevap", used_tool=False)
    assert ResponseCache(p).get(k) == "cevap"


def test_stats_and_overwrite(tmp_path):
    c = ResponseCache(tmp_path / "c.db")
    k = c.key("1", "m", [], None)
    assert c.get(k) is None
    c.put(k, "a", used_tool=False)
    c.put(k, "b", used_tool=False)
    assert c.get(k) == "b"
    assert c.stats() == {"hits": 1, "misses": 1}
