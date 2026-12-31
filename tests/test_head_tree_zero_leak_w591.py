"""Wave 591 — tests for scripts/check_head_tree_zero_leak_w591.py.

The gate's whole contract is: verdict from the COMMITTED HEAD tree only,
never the worktree. These tests build throwaway git repos (tiny fixtures,
nothing copied from the fleet), plant each leak class, and prove the
worktree can neither mask a committed leak nor invent one.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

_spec = importlib.util.spec_from_file_location(
    "w591gate", SCRIPT_DIR / "scripts" / "check_head_tree_zero_leak_w591.py")
w591 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(w591)

GIT_ID = ["-c", "user.email=w591@test.invalid", "-c", "user.name=w591"]
LIVE_REPO = Path("/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio")


def _mk_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    subprocess.run(["git", *GIT_ID, "-C", str(repo), "init", "-q"], check=True)
    return repo


def _commit(repo: Path, files: dict[str, str], msg: str = "c") -> str:
    for rel, text in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "--", *files], check=True)
    subprocess.run(["git", *GIT_ID, "-C", str(repo), "commit", "-q", "-m", msg], check=True)
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()


def test_clean_head_passes(tmp_path: Path) -> None:
    repo = _mk_repo(tmp_path)
    _commit(repo, {"site/index.html": "<p>public claims only</p>\n",
                   "README.md": "portfolio readme\n"})
    rep = w591.scan(repo)
    assert rep["ok"] is True
    assert rep["findings"] == []
    assert rep["surfaces_scanned"] == 2


def test_rfc1918_home_and_retracted_detected_at_head(tmp_path: Path) -> None:
    repo = _mk_repo(tmp_path)
    _commit(repo, {"site/leaky.html":
                   "<p>host 192.168.100.1, path /home/example/x, 132/132 passed</p>\n"})
    rep = w591.scan(repo)
    rules = {f["rule"] for f in rep["findings"]}
    assert {"rfc1918_ip_leak", "home_path_leak", "retracted_claim"} <= rules
    assert all(f["target"] == "site/leaky.html" for f in rep["findings"])


def test_worktree_leak_cannot_red_flag_clean_commit(tmp_path: Path) -> None:
    repo = _mk_repo(tmp_path)
    _commit(repo, {"site/index.html": "<p>clean</p>\n"})
    (repo / "site" / "index.html").write_text("<p>10.0.0.5 secret</p>\n", encoding="utf-8")
    rep = w591.scan(repo)
    assert rep["ok"] is True, "a sibling's uncommitted edit must not fail the HEAD gate"


def test_clean_worktree_cannot_mask_committed_leak(tmp_path: Path) -> None:
    repo = _mk_repo(tmp_path)
    _commit(repo, {"site/llms.txt": "eval passed 132/132\n"})
    # Track D 'fixes' the page in the worktree but never commits it.
    (repo / "site" / "llms.txt").write_text("eval passed 12/12\n", encoding="utf-8")
    rep = w591.scan(repo)
    assert rep["ok"] is False
    assert [f["rule"] for f in rep["findings"]] == ["retracted_claim"]


def test_subdirectory_and_named_surfaces_in_scope(tmp_path: Path) -> None:
    repo = _mk_repo(tmp_path)
    _commit(repo, {"site/case-studies/deep.html": "box 172.16.0.9\n",
                   "site/robots.txt": "sitemap /home/example/x\n",
                   "docs/not-scoped.html": "192.168.0.1\n"})
    rep = w591.scan(repo)
    targets = {f["target"] for f in rep["findings"]}
    assert targets == {"site/case-studies/deep.html", "site/robots.txt"}, \
        "case-studies/ must be in scope (W267 class); non-site paths out"


def test_deleted_in_worktree_still_scanned(tmp_path: Path) -> None:
    repo = _mk_repo(tmp_path)
    _commit(repo, {"site/gone.html": "10.1.2.3\n"})
    subprocess.run(["git", "-C", str(repo), "rm", "-q", "--cached", "site/gone.html"],
                   check=True)
    (repo / "site" / "gone.html").unlink()
    rep = w591.scan(repo)
    assert rep["ok"] is False and rep["findings"][0]["target"] == "site/gone.html"


def test_main_exit_codes(tmp_path: Path) -> None:
    repo = _mk_repo(tmp_path)
    _commit(repo, {"site/x.html": "192.168.100.100\n"})
    assert w591.main(["--repo", str(repo), "--json"]) == 1
    clean = _mk_repo(tmp_path / "clean-parent")
    _commit(clean, {"site/x.html": "fine\n"})
    assert w591.main(["--repo", str(clean)]) == 0
    assert w591.main(["--repo", str(tmp_path / "not-a-repo")]) == 2


def test_main_json_shape(tmp_path: Path, capsys) -> None:
    repo = _mk_repo(tmp_path)
    _commit(repo, {"site/x.html": "host 10.9.8.7 here\n"})
    assert w591.main(["--repo", str(repo), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == w591.SCHEMA
    assert [f["rule"] for f in out["findings"]] == ["rfc1918_ip_leak"]


def test_builtin_mirrors_match_incumbent_patterns(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(w591, "WORK_ROOT_FALLBACK", tmp_path / "no-fleet")
    ip_re, home_re, retracted, src = w591.load_patterns(tmp_path / "elsewhere")
    assert src == "builtin-mirror"
    monkeypatch.undo()
    if not LIVE_REPO.is_dir():
        pytest.skip("portfolio repo (and fleet gate) not on disk")
    incumbent_ip, incumbent_home, incumbent_ret, where = w591.load_patterns(LIVE_REPO)
    assert where.endswith("check_ai_eval_portfolio.py")
    assert ip_re.pattern == incumbent_ip.pattern
    assert home_re.pattern == incumbent_home.pattern
    assert tuple(retracted) == tuple(incumbent_ret)


@pytest.mark.xfail(strict=True,
                   reason="W591 measured 2026-12-31: site/llms.txt and "
                          "site/responsive-srcset-fieldset-lab.html still ship the "
                          "retracted literal 132/132 AT HEAD. Track D owns the scrub "
                          "+ commit; when they land, this XPASSes strictly and the "
                          "marker MUST be deleted (the suite then enforces HEAD-clean).")
def test_live_head_is_zero_leak() -> None:
    if not LIVE_REPO.is_dir():
        pytest.skip("portfolio repo not on disk")
    rep = w591.scan(LIVE_REPO)
    assert rep["ok"], (
        f"HEAD {rep['head_sha']} still leaks: "
        + "; ".join(f"{f['rule']}@{f['target']}" for f in rep["findings"]))
