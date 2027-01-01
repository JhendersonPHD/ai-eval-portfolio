from airgap_term_filter import redact, scan, scan_file


def test_clean_text_passes():
    report = scan("A public case study about RAG evaluation and metrics.")
    assert report["ok"] is True and report["total_hits"] == 0


def test_default_terms_and_patterns_with_lines():
    text = "Built in ZWork on thor.\nHosted at thor.example.ts.net 192.168.1.20"
    report = scan(text)
    assert report["ok"] is False
    by_name = {h["name"]: h for h in report["hits"]}
    assert by_name["ZWork"]["lines"] == [1]
    assert by_name["thor"]["count"] == 2
    assert by_name["private_domain"]["lines"] == [2]
    assert by_name["ipv4"]["count"] == 1


def test_word_boundary_and_case_insensitive():
    assert scan("mario-kart is a game", terms=["mario"])["ok"] is True
    assert scan("MARIO kart", terms=["mario"])["ok"] is False
    assert scan("MARIO kart", terms=["mario"], case_sensitive=True)["ok"] is True


def test_allow_exempts_term():
    assert scan("thor rocks", terms=["thor"], allow=["thor"])["ok"] is True


def test_custom_terms_and_patterns():
    report = scan("secret-token here", terms=["secret-token"], patterns=[])
    assert report["hits"][0]["name"] == "secret-token"


def test_redact_replaces_hits():
    redacted, report = redact("Built in ZWork on thor.", terms=["ZWork", "thor"],
                              patterns=[])
    assert "ZWork" not in redacted and "thor" not in redacted
    assert report["total_hits"] == 2


def test_scan_file(tmp_path):
    path = tmp_path / "draft.md"
    path.write_text("Clean draft.\n", encoding="utf-8")
    assert scan_file(path)["ok"] is True
