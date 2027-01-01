import json

from repro_cmd_sanitizer import check_snippet, lint_file, lint_json_text, lint_snippets


def _codes(text):
    return {i["code"] for i in check_snippet(text)}


def test_clean_snippet_passes():
    text = "cd ~/Work2027 && pytest --noconftest -q test_x.py"
    assert check_snippet(text) == []
    assert lint_snippets(text)["ok"] is True


def test_home_paths_flagged():
    assert "home_path" in _codes("python /home/jonathon/run.py")
    assert "home_path" in _codes("python /Users/someone/run.py")
    assert "home_path" not in _codes("python $HOME/run.py")
    assert "home_path" not in _codes("python ~/run.py")


def test_lan_ips_flagged_public_ips_ok():
    for ip in ("192.168.1.20", "10.0.0.5", "172.16.4.2", "172.31.9.9",
               "100.64.1.2"):
        assert "lan_ip" in _codes(f"curl http://{ip}:8080/"), ip
    assert "lan_ip" not in _codes("curl https://example.org:8080/")
    assert "lan_ip" not in _codes("curl http://172.32.0.1/")  # outside 16-31
    assert "lan_ip" not in _codes("curl http://999.1.1.1/")  # not an octet


def test_secrets_flagged_placeholders_ok():
    assert "secret" in _codes("export API_KEY=abcd1234efgh")
    assert "secret" in _codes("TOKEN='supersecretvalue'")
    assert "secret" in _codes("curl -H 'Authorization: sk-abcdefgh1234'")
    assert "secret" in _codes("export SECRET_VALUE=abcdefgh1234")
    assert "secret" not in _codes("export API_KEY=<your-key>")
    assert "secret" not in _codes("export API_KEY=$API_KEY")
    assert "secret" not in _codes("export API_KEY=short")


def test_air_gap_and_warnings():
    assert "air_gap" in _codes("python GlassThorn/demo.py")
    issues = check_snippet("sudo rm -rf build")
    assert {i["code"] for i in issues} == {"sudo", "destructive"}
    assert all(i["severity"] == "warning" for i in issues)
    # Warnings alone keep the snippet ok.
    assert lint_snippets("sudo pytest -q")["ok"] is True


def test_empty_and_non_string():
    assert _codes("") == {"empty"}
    assert _codes("   ") == {"empty"}
    assert _codes(42) == {"not_string"}


def test_lint_snippets_wrapper_and_dict_entries():
    report = lint_snippets({"snippets": ["pytest -q", {"command": "cd /home/x"}]})
    assert report["checked"] == 2 and report["ok"] is False
    assert report["issues"][0]["index"] == 1
    assert lint_snippets(42)["issues"][0]["code"] == "invalid_shape"


def test_json_text_and_file(tmp_path):
    assert lint_json_text("{bad")["issues"][0]["code"] == "invalid_json"
    path = tmp_path / "snippets.json"
    path.write_text(json.dumps(["pytest -q"]), encoding="utf-8")
    assert lint_file(path)["ok"] is True
