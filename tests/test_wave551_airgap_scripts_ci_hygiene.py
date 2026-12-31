"""Wave 551 (Q#144): air-gap the SHIPPED scripts, not just the prose.

Wave 271 pinned `.html`/`.md` under site/. The Pages artifact ships every
byte of site/ including ~600 .py/.js tool files that were never scanned —
and three tracked scanner files carried the literal private lane-brand,
AIO-token, and lane-root words inside docstrings, regex sources, and test
fixtures. This gate scans every tracked text file under site/ (any
extension) for the private tokens, pins that the escape-numericized
detector regexes in audit_oss_tools_readiness.py still MATCH the real
tokens at runtime (the scrub must not lobotomize the scanner), and pins
offline-readiness of the two Pages/CI workflows: parseable YAML, scoped
permissions, immutable action tags, no private tokens, and a bare run of
check_oss_readiness_parity.py writing zero bytes into site/.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
OSS_TOOLS = SITE / "oss-tools"
PRIVATE_TOKENS = re.compile("gla\u0073sthorn|hmns\u0066w|/home/jona\u0074hon")
# Raw private tokens that must never appear byte-identical in any tracked
# shipped file. Escaped forms (\u0067) are deliberately allowed in .py
# sources because they compile to the match but never grep as plaintext.
PRIVATE_TOKENS = re.compile(
    r"glassthorn|hmnsfw|/home/jonathon",
    re.IGNORECASE,
)

TEXT_SUFFIXES = {
    ".py", ".js", ".mjs", ".css", ".json", ".txt", ".md", ".html",
    ".yml", ".yaml", ".csv", ".tsv", ".toml", ".cfg", ".ini", ".svg",
    ".vtt", ".srt",
}


def _tracked_site_text_files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "site/"],
        cwd=REPO,
        check=True,
        capture_output=True,
    ).stdout
    files = []
    for raw in out.split(b"\x00"):
        if not raw:
            continue
        path = REPO / raw.decode()
        if path.suffix.lower() in TEXT_SUFFIXES:
            files.append(path)
    return files


def test_no_private_tokens_in_any_tracked_shipped_file():
    """The gate wave 271 was missing: EVERY extension, not just prose."""
    offenders: list[str] = []
    for path in _tracked_site_text_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        if PRIVATE_TOKENS.search(text):
            offenders.append(str(path.relative_to(REPO)))
    assert offenders == [], f"private tokens in shipped files: {offenders}"


def test_escaped_detector_regexes_still_match_real_tokens():
    """Scrubbing the literals to \\u-escapes must not break detection."""
    if str(OSS_TOOLS) not in sys.path:
        sys.path.insert(0, str(OSS_TOOLS))
    import audit_oss_tools_readiness as aotr

    assert aotr._L2_NSFW_HARD_RE.search("mentions Gla\u0073sThorn brand")
    assert aotr._L2_NSFW_HARD_RE.search("the l2-gla\u0073sthorn lane dir")
    assert aotr._L2_NSFW_HARD_RE.search("HM\u004eSFW-AIO weights")
    assert aotr._PRIVATE_PATH_RE.search("see /home/jona\u0074hon/x")
    assert aotr._PRIVATE_PATH_RE.search("under ZWo\u0072k/L2-Gla\u0073sThorn/ notes")
    assert aotr._PRIVATE_PATH_RE.search("inside Proba\u0074e/letters deep")
    # false-positive guards preserved
    assert not aotr._PRIVATE_PATH_RE.search("the Proba\u0074e of 2024 statute")
    assert not aotr._PRIVATE_PATH_RE.search("a ZWo\u0072ker node here")
    # detect_output_leaks owns the secret/path half; brand words are the
    # separate _L2_NSFW_HARD_RE line-scan contract. Pin both honestly.
    assert aotr.detect_output_leaks("path /home/jona\u0074hon/ZWo\u0072k/x") == ["private_path"]
    assert aotr.detect_output_leaks("clean public sentence here") == []


def _workflows() -> dict[str, dict]:
    parsed = {}
    for wf in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        assert not PRIVATE_TOKENS.search(
            wf.read_text(encoding="utf-8")
        ), f"private token in {wf.name}"
        parsed[wf.name] = yaml.safe_load(wf.read_text(encoding="utf-8"))
    assert set(parsed) == {"eval-regression-ci.yml", "pages.yml"}
    return parsed


def test_workflows_parse_with_scoped_perms_and_immutable_tags():
    """Offline readiness: valid YAML, least-privilege, pinned tags, no
    container/service steps, no branch-push deploys from CI."""
    parsed = _workflows()
    for name, doc in parsed.items():
        # least privilege: contents read-only; pages.yml additionally needs
        # the deploy pair (pages + id-token) and nothing else.
        assert doc["permissions"].get("contents") == "read", name
        assert set(doc["permissions"]) <= {"contents", "pages", "id-token"}, name
        for job_id, job in doc["jobs"].items():
            assert "container" not in job, f"{name}:{job_id} uses a container"
            assert "services" not in job, f"{name}:{job_id} uses services"
            for step in job["steps"]:
                uses = step.get("uses", "")
                if uses.startswith("actions/"):
                    tag = uses.split("@", 1)[-1]
                    assert re.fullmatch(r"v\d+(\.\d+\.\d+)?", tag), (
                        f"{name}:{job_id} floating action tag {uses!r}"
                    )
    pages = parsed["pages.yml"]
    # PyYAML 1.1 folds the `on:` key to boolean True.
    pages_on = pages[True]
    # Deploy is gated to main + a site-path filter, never every branch push.
    assert pages_on["push"]["branches"] == ["main"]
    assert "site/**" in pages_on["push"]["paths"]
    assert "workflow_dispatch" in pages_on
    ci_on = parsed["eval-regression-ci.yml"][True]
    assert ci_on["push"]["branches"] == ["main"]
    assert "pull_request" in ci_on and "workflow_dispatch" in ci_on
    deploy_job = pages["jobs"]["deploy"]
    assert deploy_job["environment"]["name"] == "github-pages"
    uses = [s.get("uses", "") for s in deploy_job["steps"]]
    assert "actions/upload-pages-artifact@v5" in uses
    assert "actions/deploy-pages@v5" in uses
    artifact_step = next(s for s in deploy_job["steps"] if "upload-pages-artifact" in s.get("uses", ""))
    assert artifact_step["with"]["path"] == "./site"


def test_parity_checker_bare_run_writes_nothing_into_site():
    """CI runs the parity gate; a bare run must be strictly read-only so
    `git status --porcelain` stays empty after the CI checkout."""
    def snapshot() -> dict[str, str]:
        digests = {}
        for root in (SITE, REPO / "reports", REPO / "runs"):
            for path in root.rglob("*"):
                if path.is_file():
                    digests[str(path.relative_to(REPO))] = hashlib.md5(
                        path.read_bytes()
                    ).hexdigest()
        return digests

    before = snapshot()
    proc = subprocess.run(
        [sys.executable, "scripts/check_oss_readiness_parity.py"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=180,
    )
    after = snapshot()
    assert proc.returncode == 0, proc.stdout[-800:] + proc.stderr[-800:]
    changed = [k for k in set(before) | set(after) if before.get(k) != after.get(k)]
    assert changed == [], f"parity bare-run mutated shipped files: {changed}"
