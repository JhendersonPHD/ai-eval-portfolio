"""Offline contract tests verifying bidirectional cross-links between
case studies, the On-Site Enterprise AI Evaluation Practice Playbook,
its 6 standalone templates, the Published Linked Index (docs/INDEX.md),
engagement templates (audit/SOW/sample readout), and built HTML pages.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

REPO = Path(__file__).resolve().parent
DOCS_DIR = REPO / "docs"
DOCS_PLAYBOOK = DOCS_DIR / "onsite-enterprise-ai-eval-practice.md"
DOCS_INDEX = DOCS_DIR / "INDEX.md"
DOCS_TEMPLATES_DIR = DOCS_DIR / "templates"
CASE_STUDIES_DIR = REPO / "case-studies"
SITE_DIR = REPO / "site"
README = REPO / "README.md"

GITHUB_BLOB_PREFIX = "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/"
GITHUB_BLOB_RE = re.compile(
    r"https://github\.com/JhendersonPHD/ai-eval-portfolio/(?:blob|tree)/main/[^\s\"'<>`)\]]+"
)
GITHUB_PAGES_PREFIX = "https://jonathonhendersonphd.com/"
GITHUB_PAGES_RE = re.compile(
    r"https://jonathonhendersonphd\.com/[^\s\"'<>`)\]]*"
)

TEMPLATE_PRIMARY_STUDIES: dict[str, tuple[str, ...]] = {
    "01-day1-vpc-intake-and-otel-schema.md": (
        "case-studies/multimodal-temporal-qa-calibration.md",
        "case-studies/silent-gateway-quota-rot-and-canary-failover.md",
        "case-studies/test-suite-production-ledger-pollution-gate.md",
    ),
    "02-golden-set-curation-and-wilson-gate.md": (
        "case-studies/eval-benchmark-reproducibility.md",
        "case-studies/eval-pipeline-production.md",
        "case-studies/golden-set-construction.md",
        "case-studies/decoy-roster-identity-gate.md",
    ),
    "03-judge-calibration-and-degeneracy-gate.md": (
        "case-studies/multimodal-judge-comparison.md",
        "case-studies/judge-inter-run-consistency.md",
        "case-studies/judge-prompt-variant-comparison.md",
        "case-studies/judge-prompt-variant-matrix.md",
    ),
    "04-pareto-agentic-cua-harness-spec.md": (
        "case-studies/multi-agent-falsification-gates.md",
        "case-studies/vlm-computer-use-grounding.md",
        "case-studies/multi-provider-quota-routing.md",
        "case-studies/coordinate-ruler-perceptual-gate.md",
        "case-studies/memory-split-brain-and-fact-drift-gate.md",
        "site/case-studies/unified-kv-vulkan-inference-recovery.html",
        "site/case-studies/rdna4-moe-speculative-inference-failover.html",
        "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html",
    ),
    "05-owasp-agentic-redteam-and-release-gates.md": (
        "case-studies/lora-eval-on-domain-corpus.md",
        "case-studies/safety-eval-pipeline.md",
        "case-studies/meta-mcp-tool-discovery-firewall.md",
        "case-studies/multimodal-reference-purity-and-node-parity-gate.md",
        "case-studies/case-study-24-fishstream-ttfa-wcag.md",
        "case-studies/case-study-25-qwen4-3toad-mtp-cache-agent914.md",
        "case-studies/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md",
    ),
    "06-onsite-2week-sow-and-day10-handover.md": (
        "case-studies/eval-pipeline-production.md",
        "case-studies/meta-mcp-tool-discovery-firewall.md",
        "case-studies/multi-provider-quota-routing.md",
        "case-studies/coordinate-ruler-perceptual-gate.md",
        "case-studies/test-suite-production-ledger-pollution-gate.md",
        "case-studies/case-study-24-fishstream-ttfa-wcag.md",
        "case-studies/case-study-25-qwen4-3toad-mtp-cache-agent914.md",
        "case-studies/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md",
    ),
}

REQUIRED_PLAYBOOK_ANCHORS = (
    "part-1-intake",
    "part-2-golden-sets",
    "part-3-judge-calibration",
    "part-4-pareto-agentic-cua",
    "part-5-safety-release-gates",
    "part-6-sow-kit",
    "traceability-map",
)

REQUIRED_INDEX_ANCHORS = (
    "playbook-templates",
    "case-study-matrix",
    "template-reverse-index",
    "engagement-surfaces",
)

EXPECTED_TEMPLATES = (
    "01-day1-vpc-intake-and-otel-schema.md",
    "02-golden-set-curation-and-wilson-gate.md",
    "03-judge-calibration-and-degeneracy-gate.md",
    "04-pareto-agentic-cua-harness-spec.md",
    "05-owasp-agentic-redteam-and-release-gates.md",
    "06-onsite-2week-sow-and-day10-handover.md",
)

STUDY_TO_TEMPLATE: dict[str, str] = {
    "multimodal-temporal-qa-calibration": "01-day1-vpc-intake-and-otel-schema.md",
    "silent-gateway-quota-rot-and-canary-failover": "01-day1-vpc-intake-and-otel-schema.md",
    "test-suite-production-ledger-pollution-gate": "01-day1-vpc-intake-and-otel-schema.md",
    "eval-benchmark-reproducibility": "02-golden-set-curation-and-wilson-gate.md",
    "eval-pipeline-production": "02-golden-set-curation-and-wilson-gate.md",
    "golden-set-construction": "02-golden-set-curation-and-wilson-gate.md",
    "decoy-roster-identity-gate": "02-golden-set-curation-and-wilson-gate.md",
    "multimodal-judge-comparison": "03-judge-calibration-and-degeneracy-gate.md",
    "judge-inter-run-consistency": "03-judge-calibration-and-degeneracy-gate.md",
    "judge-prompt-variant-comparison": "03-judge-calibration-and-degeneracy-gate.md",
    "judge-prompt-variant-matrix": "03-judge-calibration-and-degeneracy-gate.md",
    "multi-agent-falsification-gates": "04-pareto-agentic-cua-harness-spec.md",
    "vlm-computer-use-grounding": "04-pareto-agentic-cua-harness-spec.md",
    "multi-provider-quota-routing": "04-pareto-agentic-cua-harness-spec.md",
    "coordinate-ruler-perceptual-gate": "04-pareto-agentic-cua-harness-spec.md",
    "memory-split-brain-and-fact-drift-gate": "04-pareto-agentic-cua-harness-spec.md",
    "lora-eval-on-domain-corpus": "05-owasp-agentic-redteam-and-release-gates.md",
    "safety-eval-pipeline": "05-owasp-agentic-redteam-and-release-gates.md",
    "meta-mcp-tool-discovery-firewall": "05-owasp-agentic-redteam-and-release-gates.md",
    "multimodal-reference-purity-and-node-parity-gate": "05-owasp-agentic-redteam-and-release-gates.md",
    "case-study-24-fishstream-ttfa-wcag": "05-owasp-agentic-redteam-and-release-gates.md",
    "case-study-25-qwen4-3toad-mtp-cache-agent914": "05-owasp-agentic-redteam-and-release-gates.md",
    "case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration": "05-owasp-agentic-redteam-and-release-gates.md",
    "case-study-27-jepa-world-model-latent-prediction-eval": "04-pareto-agentic-cua-harness-spec.md",
    "case-study-28-test-time-compute-verifier-eval": "04-pareto-agentic-cua-harness-spec.md",
    "case-study-29-jepa-vs-llm-eval-translation-matrix": "04-pareto-agentic-cua-harness-spec.md",
    "case-study-30-coding-rl-verifiable-rewards-eval": "05-owasp-agentic-redteam-and-release-gates.md",
    "case-study-31-live-3toad-moe-kv-slo": "04-pareto-agentic-cua-harness-spec.md",
    "case-study-32-otel-genai-trace-silent-zombie": "04-pareto-agentic-cua-harness-spec.md",
    "case-study-33-guardrail-injection-precision-recall": "05-owasp-agentic-redteam-and-release-gates.md",
    "case-study-34-citation-entailment-pareto": "04-pareto-agentic-cua-harness-spec.md",
    "case-study-35-adversarial-guardrail-rag-eval": "05-owasp-agentic-redteam-and-release-gates.md",
    "case-study-36-test-time-compute-memory-eval": "04-pareto-agentic-cua-harness-spec.md",
}

# Flagship site/case-studies/*.html pages whose primary standalone template is
# 05 (OWASP Agentic Red-Team & Release Gates). Kept next to STUDY_TO_TEMPLATE,
# which maps the same studies by markdown stem; the flagship HTML filenames do
# not carry the md stem, so the two cannot be joined automatically.
FLAGSHIP_TEMPLATE_05_HTML = frozenset({
    "streaming-voice-vision-taint-a11y-verification.html",
    "qwen4-3toad-mtp-cache-agent914.html",
    "realtime-multimodal-agent-chat-and-fleet-orchestration.html",
})

PLACEHOLDER_RE = re.compile(r"(?<!['\"`])\b(?:TODO|TBD|FIXME|XXX)\b(?!['\"`])")


class _IdHrefParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.hrefs: list[str] = []
        self.asset_refs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k.lower(): (v or "") for k, v in attrs}
        if ad.get("id"):
            self.ids.add(ad["id"].strip())
        if tag.lower() == "a" and ad.get("name"):
            self.ids.add(ad["name"].strip())
        if tag.lower() in ("a", "link", "area") and ad.get("href"):
            val = ad["href"].strip()
            self.hrefs.append(val)
            self.asset_refs.append(val)
        if tag.lower() in ("img", "script", "source", "video", "audio", "iframe"):
            if ad.get("src"):
                self.asset_refs.append(ad["src"].strip())
            if ad.get("poster"):
                self.asset_refs.append(ad["poster"].strip())


def _extract_markdown_anchors(md_text: str) -> set[str]:
    anchors = set(re.findall(r'<a\s+id=["\']([^"\']+)["\']', md_text, re.I))
    no_fence = re.sub(r"```.*?```", "", md_text, flags=re.S)
    for line in no_fence.splitlines():
        m = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
        if m:
            raw = re.sub(r"[`*_~]", "", m.group(1)).strip().lower()
            slug = re.sub(r"[^a-z0-9\s-]", "", raw)
            slug = re.sub(r"\s+", "-", slug).strip("-")
            if slug:
                anchors.add(slug)
    return anchors


def _extract_html_ids_and_hrefs(html_path: Path) -> tuple[set[str], list[str], list[str]]:
    parser = _IdHrefParser()
    parser.feed(html_path.read_text(encoding="utf-8", errors="replace"))
    return parser.ids, parser.hrefs, parser.asset_refs


def audit_markdown_links_and_placeholders(
    md_files: list[Path],
    *,
    repo_root: Path,
    allowed_external_builder_refs: dict[str, set[str]] | None = None,
) -> list[str]:
    """Validate local relative Markdown links, #fragments, boundary containment, and zero placeholders."""
    errors: list[str] = []
    repo_resolved = repo_root.resolve()
    md_anchor_cache: dict[Path, set[str]] = {}
    html_id_cache: dict[Path, set[str]] = {}

    def get_anchors(target: Path) -> set[str]:
        res = target.resolve()
        if res.suffix.lower() == ".md":
            if res not in md_anchor_cache:
                md_anchor_cache[res] = _extract_markdown_anchors(
                    res.read_text(encoding="utf-8", errors="replace")
                )
            return md_anchor_cache[res]
        if res.suffix.lower() in (".html", ".htm"):
            if res not in html_id_cache:
                ids, _, _ = _extract_html_ids_and_hrefs(res)
                html_id_cache[res] = ids
            return html_id_cache[res]
        return set()

    for mf in md_files:
        text = mf.read_text(encoding="utf-8", errors="replace")
        try:
            rel_src = mf.resolve().relative_to(repo_resolved).as_posix()
        except ValueError:
            rel_src = mf.name

        no_fence = re.sub(r"```.*?```", "", text, flags=re.S)
        m_ph = PLACEHOLDER_RE.search(no_fence)
        if m_ph:
            errors.append(f"{rel_src}: forbidden placeholder token {m_ph.group(0)!r}")

        for m in re.finditer(r"!?\[[^\]]*\]\(([^)]+)\)", no_fence):
            raw = m.group(1).strip().split()[0]
            if raw.startswith(("http://", "https://", "mailto:")):
                continue
            parsed = urlparse(raw)
            rel_path = unquote(parsed.path)
            frag = unquote(parsed.fragment)

            if not rel_path:
                if frag and frag not in get_anchors(mf):
                    errors.append(f"{rel_src}: broken same-file anchor #{frag}")
                continue

            target = (mf.parent / rel_path).resolve()
            if allowed_external_builder_refs and raw in allowed_external_builder_refs.get(rel_src, set()):
                continue
            try:
                target.relative_to(repo_resolved)
            except ValueError:
                errors.append(f"{rel_src}: link escapes repository root: {raw!r}")
                continue

            if not target.exists():
                errors.append(f"{rel_src}: broken local link {raw!r}")
                continue

            if frag and target.is_file() and target.suffix.lower() in (".md", ".html", ".htm"):
                if frag not in get_anchors(target):
                    errors.append(f"{rel_src}: broken fragment #{frag} in {raw!r}")

    return errors


def audit_github_blob_urls(files: list[Path], *, repo_root: Path) -> tuple[int, list[str]]:
    """Verify every GitHub blob/tree main URL in `files` resolves offline inside `repo_root`."""
    repo_resolved = repo_root.resolve()
    anchor_cache: dict[Path, set[str]] = {}
    errors: list[str] = []
    checked = 0

    for fp in files:
        txt = fp.read_text(encoding="utf-8", errors="replace")
        try:
            rel_src = fp.resolve().relative_to(repo_resolved).as_posix()
        except ValueError:
            rel_src = fp.name
        for raw in GITHUB_BLOB_RE.findall(txt):
            checked += 1
            rel_raw = raw.split("/main/", 1)[1]
            parsed = urlparse(rel_raw)
            rel_path = unquote(parsed.path).rstrip("/")
            frag = unquote(parsed.fragment)
            target = (repo_resolved / rel_path).resolve()
            try:
                target.relative_to(repo_resolved)
            except ValueError:
                errors.append(f"{rel_src}: GitHub blob escapes repo root: {raw}")
                continue
            if not target.exists():
                errors.append(f"{rel_src}: missing GitHub blob target {raw}")
                continue
            if frag and target.is_file() and target.suffix.lower() in (".md", ".html", ".htm"):
                if target not in anchor_cache:
                    if target.suffix.lower() == ".md":
                        anchor_cache[target] = _extract_markdown_anchors(
                            target.read_text(encoding="utf-8", errors="replace")
                        )
                    else:
                        ids, _, _ = _extract_html_ids_and_hrefs(target)
                        anchor_cache[target] = ids
                if frag not in anchor_cache[target]:
                    errors.append(f"{rel_src}: missing GitHub blob anchor #{frag} in {raw}")

    return checked, errors


def audit_github_pages_urls(files: list[Path], *, site_dir: Path) -> tuple[int, list[str]]:
    """Verify every published GitHub Pages URL in `files` resolves offline inside `site_dir`."""
    site_resolved = site_dir.resolve()
    id_cache: dict[Path, set[str]] = {}
    errors: list[str] = []
    checked = 0

    for fp in files:
        txt = fp.read_text(encoding="utf-8", errors="replace")
        rel_src = fp.name
        for raw in GITHUB_PAGES_RE.findall(txt):
            checked += 1
            rel_raw = raw[len(GITHUB_PAGES_PREFIX):]
            parsed = urlparse(rel_raw)
            rel_path = unquote(parsed.path).lstrip("/")
            frag = unquote(parsed.fragment)
            target = (site_resolved / (rel_path or "index.html")).resolve()
            if target.is_dir():
                target = (target / "index.html").resolve()
            try:
                target.relative_to(site_resolved)
            except ValueError:
                errors.append(f"{rel_src}: GitHub Pages URL escapes site root: {raw}")
                continue
            if not target.exists():
                errors.append(f"{rel_src}: missing GitHub Pages target {raw}")
                continue
            if frag and "=" not in frag and target.is_file() and target.suffix.lower() in (".html", ".htm"):
                if target not in id_cache:
                    ids, _, _ = _extract_html_ids_and_hrefs(target)
                    id_cache[target] = ids
                if frag not in id_cache[target]:
                    errors.append(f"{rel_src}: missing GitHub Pages anchor #{frag} in {raw}")

    return checked, errors


def test_playbook_exists_with_required_anchors_and_zero_broken_links() -> None:
    assert DOCS_PLAYBOOK.is_file(), f"Missing repo-native playbook: {DOCS_PLAYBOOK}"
    txt = DOCS_PLAYBOOK.read_text(encoding="utf-8")
    anchors = _extract_markdown_anchors(txt)
    for req in REQUIRED_PLAYBOOK_ANCHORS:
        assert req in anchors, f"Playbook missing required anchor <a id={req!r}>"
    assert "INDEX.md" in txt, "Playbook missing link to docs/INDEX.md"
    for tmpl in EXPECTED_TEMPLATES:
        assert f"templates/{tmpl}" in txt, f"Playbook missing standalone template link templates/{tmpl}"
    errors = audit_markdown_links_and_placeholders([DOCS_PLAYBOOK], repo_root=REPO)
    assert errors == [], f"Playbook link/placeholder errors:\n" + "\n".join(errors)


def test_linked_index_and_six_templates_zero_broken_links() -> None:
    assert DOCS_INDEX.is_file(), f"Missing published linked index: {DOCS_INDEX}"
    index_text = DOCS_INDEX.read_text(encoding="utf-8")
    index_anchors = _extract_markdown_anchors(index_text)
    for req in REQUIRED_INDEX_ANCHORS:
        assert req in index_anchors, f"docs/INDEX.md missing required anchor <a id={req!r}>"

    template_files = sorted(DOCS_TEMPLATES_DIR.glob("*.md"))
    assert [p.name for p in template_files] == list(EXPECTED_TEMPLATES), (
        f"Expected templates {EXPECTED_TEMPLATES}, found {[p.name for p in template_files]}"
    )

    for tmpl_path in template_files:
        assert f"templates/{tmpl_path.name}" in index_text, (
            f"docs/INDEX.md missing link to templates/{tmpl_path.name}"
        )
        t_txt = tmpl_path.read_text(encoding="utf-8")
        assert "../INDEX.md" in t_txt, f"{tmpl_path.name} missing back-link to ../INDEX.md"
        assert "../onsite-enterprise-ai-eval-practice.md#" in t_txt, (
            f"{tmpl_path.name} missing back-link to master playbook section"
        )
        no_fence = re.sub(r"```.*?```", "", t_txt, flags=re.S)
        resolved_targets: set[str] = set()
        for m in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", no_fence):
            raw = m.group(1).strip().split()[0]
            if raw.startswith(("http://", "https://", "mailto:")):
                continue
            rp = unquote(urlparse(raw).path)
            if rp:
                tgt = (tmpl_path.parent / rp).resolve()
                if tgt.exists():
                    resolved_targets.add(tgt.relative_to(REPO.resolve()).as_posix())
        for expected_rel in TEMPLATE_PRIMARY_STUDIES[tmpl_path.name]:
            assert expected_rel in resolved_targets, (
                f"{tmpl_path.name} missing primary proving case-study link {expected_rel}"
            )

    for md_path in sorted(CASE_STUDIES_DIR.glob("*.md")):
        assert f"../case-studies/{md_path.name}" in index_text, (
            f"docs/INDEX.md missing CS link ../case-studies/{md_path.name}"
        )
    for hp in sorted((SITE_DIR / "case-studies").glob("*.html")):
        assert f"../site/case-studies/{hp.name}" in index_text, (
            f"docs/INDEX.md missing flagship HTML link ../site/case-studies/{hp.name}"
        )
    for surf in ("../site/audit.html", "../site/audit-sow.html", "../site/audit-sample-deliverable.html", "../site/proof-matrix.html"):
        assert surf in index_text, f"docs/INDEX.md missing surface link {surf}"

    errors = audit_markdown_links_and_placeholders([DOCS_INDEX] + template_files, repo_root=REPO)
    assert errors == [], "Linked Index / Template link or placeholder errors:\n" + "\n".join(errors)


def test_all_case_studies_link_bidirectionally_with_playbook_and_engagement_templates() -> None:
    playbook_text = DOCS_PLAYBOOK.read_text(encoding="utf-8")
    index_text = DOCS_INDEX.read_text(encoding="utf-8")
    md_studies = sorted(CASE_STUDIES_DIR.glob("*.md"))
    assert len(md_studies) == 33, f"Expected 33 markdown case studies, found {len(md_studies)}"

    for md_path in md_studies:
        txt = md_path.read_text(encoding="utf-8")
        expected_tmpl = STUDY_TO_TEMPLATE[md_path.stem]
        assert f"../docs/templates/{expected_tmpl}" in txt, (
            f"{md_path.name} missing standalone template link ../docs/templates/{expected_tmpl}"
        )
        assert "../docs/INDEX.md" in txt, f"{md_path.name} missing Linked Index link ../docs/INDEX.md"
        assert "../docs/onsite-enterprise-ai-eval-practice.md#" in txt, (
            f"{md_path.name} missing On-Site Playbook section cross-link"
        )
        assert "../site/audit.html" in txt, f"{md_path.name} missing 5-Day Audit template link"
        assert "../site/audit-sow.html" in txt, f"{md_path.name} missing 1-Page SOW link"
        assert "../site/audit-sample-deliverable.html" in txt, (
            f"{md_path.name} missing Sample Day-5 Readout link"
        )
        assert "../docs/templates/06-onsite-2week-sow-and-day10-handover.md" in txt, (
            f"{md_path.name} missing 2-Week On-Site SOW template link"
        )
        assert f"../case-studies/{md_path.name}" in playbook_text, (
            f"Playbook traceability map missing back-link to {md_path.name}"
        )
        assert f"../case-studies/{md_path.name}" in index_text, (
            f"Linked Index missing back-link to {md_path.name}"
        )

    flagship_htmls = sorted((SITE_DIR / "case-studies").glob("*.html"))
    assert len(flagship_htmls) == 6, f"Expected 6 flagship HTML studies, found {len(flagship_htmls)}"
    for html_path in flagship_htmls:
        assert f"../site/case-studies/{html_path.name}" in playbook_text, (
            f"Playbook traceability map missing back-link to site/case-studies/{html_path.name}"
        )
        assert f"../site/case-studies/{html_path.name}" in index_text, (
            f"Linked Index missing back-link to site/case-studies/{html_path.name}"
        )

    for tmpl in ("../site/audit.html", "../site/audit-sow.html", "../site/audit-sample-deliverable.html", "../site/proof-matrix.html"):
        assert tmpl in playbook_text, f"Playbook missing engagement template link {tmpl}"

    # Verify consistent CS 14 (9-pool, 63/63) & CS 16 (CUA grounding 44.17%/44.2% -> 98.33%/98.3%)
    # references across README, Master Playbook, Linked Index, and Templates 04 & 06.
    stale_14_re = re.compile(r"\b(?:8[- ]pools?|56/56|56 cases|56 rows|f0edc5558d11)\b", re.I)
    for rel_path in (
        "README.md",
        "docs/onsite-enterprise-ai-eval-practice.md",
        "docs/INDEX.md",
        "docs/templates/04-pareto-agentic-cua-harness-spec.md",
        "docs/templates/06-onsite-2week-sow-and-day10-handover.md",
    ):
        txt = (REPO / rel_path).read_text(encoding="utf-8")
        assert not stale_14_re.search(txt), f"Stale CS 14 8-pool/56 reference found in {rel_path}"
        assert re.search(r"9[- ]pool", txt, re.I), f"{rel_path} missing CS 14 9-pool reference"
        assert "multi-provider-quota-routing.md" in txt, f"{rel_path} missing CS 14 link"
        assert "coordinate-ruler-perceptual-gate.md" in txt, f"{rel_path} missing CS 16 link"

    for rel_path in (
        "docs/onsite-enterprise-ai-eval-practice.md",
        "docs/INDEX.md",
        "docs/templates/04-pareto-agentic-cua-harness-spec.md",
    ):
        txt = (REPO / rel_path).read_text(encoding="utf-8")
        assert "63/63" in txt and "4e875e668ffc" in txt, f"{rel_path} missing CS 14 63/63 / 4e875e668ffc provenance"
        assert "44.17%" in txt and "98.33%" in txt and "ROI" in txt, f"{rel_path} missing CS 16 CUA grounding provenance"
        assert "7df7f5b3f382" in txt, f"{rel_path} missing CS 16 raw_sha256 7df7f5b3f382"


def test_readme_and_case_studies_zero_broken_local_markdown_links() -> None:
    def _is_published_md(p: Path) -> bool:
        rel = p.relative_to(REPO).as_posix()
        if ".git" in p.parts:
            return False
        if rel.startswith(("fixtures/", "reports/", "runs/", "ops/qa/", "tools/")):
            return False
        return True

    md_files = sorted(p for p in REPO.rglob("*.md") if _is_published_md(p))
    assert len(md_files) >= 56, f"Expected >= 56 Markdown files in repo, found {len(md_files)}"
    errors = audit_markdown_links_and_placeholders(md_files, repo_root=REPO)
    assert errors == [], f"Broken Markdown links/anchors:\n" + "\n".join(errors)

    readme_txt = README.read_text(encoding="utf-8")
    assert "docs/INDEX.md" in readme_txt, "README.md missing link to docs/INDEX.md"
    for tmpl in EXPECTED_TEMPLATES:
        assert f"docs/templates/{tmpl}" in readme_txt, f"README.md missing link to docs/templates/{tmpl}"


def test_built_site_study_pages_crosslink_engagement_templates() -> None:
    top_studies = [
        p.stem for p in sorted(CASE_STUDIES_DIR.glob("*.md"))
        if not p.name.startswith(("case-study-24-", "case-study-25-", "case-study-26-", "case-study-27-", "case-study-28-", "case-study-29-", "case-study-30-", "case-study-31-", "case-study-32-", "case-study-33-", "case-study-34-", "case-study-35-", "case-study-36-"))
    ]
    assert len(top_studies) == 20

    for slug in top_studies:
        hp = SITE_DIR / f"{slug}.html"
        assert hp.is_file(), f"Missing built study page: {hp}"
        _, hrefs, _ = _extract_html_ids_and_hrefs(hp)
        expected_tmpl = STUDY_TO_TEMPLATE[slug]
        assert "audit.html" in hrefs, f"{hp.name} missing audit.html link"
        assert "audit-sow.html" in hrefs, f"{hp.name} missing audit-sow.html link"
        assert "audit-sample-deliverable.html" in hrefs, f"{hp.name} missing audit-sample-deliverable.html link"
        assert any("docs/onsite-enterprise-ai-eval-practice.md#" in h for h in hrefs), (
            f"{hp.name} missing On-Site Playbook cross-link"
        )
        assert any(f"docs/templates/{expected_tmpl}" in h for h in hrefs), (
            f"{hp.name} missing standalone template link docs/templates/{expected_tmpl}"
        )
        assert any("docs/INDEX.md" in h for h in hrefs), f"{hp.name} missing docs/INDEX.md link"
        assert any("06-onsite-2week-sow-and-day10-handover.md" in h for h in hrefs), (
            f"{hp.name} missing Template 06 2-week SOW link"
        )
        assert not any(h.startswith(("/", "../")) for h in hrefs), (
            f"{hp.name} contains non-relative subpath link"
        )

    for hp in sorted((SITE_DIR / "case-studies").glob("*.html")):
        _, hrefs, _ = _extract_html_ids_and_hrefs(hp)
        assert "../audit.html" in hrefs, f"case-studies/{hp.name} missing ../audit.html"
        assert "../audit-sow.html" in hrefs, f"case-studies/{hp.name} missing ../audit-sow.html"
        assert "../audit-sample-deliverable.html" in hrefs, f"case-studies/{hp.name} missing ../audit-sample-deliverable.html"
        assert any("docs/onsite-enterprise-ai-eval-practice.md#" in h for h in hrefs), (
            f"case-studies/{hp.name} missing On-Site Playbook cross-link"
        )
        assert any("docs/INDEX.md" in h for h in hrefs), f"case-studies/{hp.name} missing docs/INDEX.md link"
        assert any("docs/templates/06-onsite-2week-sow-and-day10-handover.md" in h for h in hrefs), (
            f"case-studies/{hp.name} missing Template 06 2-week SOW link"
        )
        # Flagship pages whose primary standalone template is 05 (mirrors
        # STUDY_TO_TEMPLATE for the case-study-24 / case-study-25 writeups).
        expected_sub_tmpl = (
            "05-owasp-agentic-redteam-and-release-gates.md"
            if hp.name in FLAGSHIP_TEMPLATE_05_HTML
            else "04-pareto-agentic-cua-harness-spec.md"
        )
        assert any(f"docs/templates/{expected_sub_tmpl}" in h for h in hrefs), (
            f"case-studies/{hp.name} missing template {expected_sub_tmpl}"
        )

    audit_hp = SITE_DIR / "audit.html"
    _, audit_hrefs, _ = _extract_html_ids_and_hrefs(audit_hp)
    assert "audit-sow.html" in audit_hrefs
    assert "audit-sample-deliverable.html" in audit_hrefs
    assert "proof-matrix.html" in audit_hrefs
    assert any("docs/onsite-enterprise-ai-eval-practice.md" in h for h in audit_hrefs)
    assert any("docs/INDEX.md" in h for h in audit_hrefs)
    for tmpl in EXPECTED_TEMPLATES:
        assert any(f"docs/templates/{tmpl}" in h for h in audit_hrefs), f"audit.html missing {tmpl}"
    for slug in top_studies:
        assert f"{slug}.html" in audit_hrefs, f"audit.html missing case study link {slug}.html"
    for hp in sorted((SITE_DIR / "case-studies").glob("*.html")):
        assert f"case-studies/{hp.name}" in audit_hrefs, f"audit.html missing flagship link case-studies/{hp.name}"

    expected_sow_studies = (
        "eval-pipeline-production.html",
        "meta-mcp-tool-discovery-firewall.html",
        "multi-provider-quota-routing.html",
        "coordinate-ruler-perceptual-gate.html",
        "test-suite-production-ledger-pollution-gate.html",
        "case-studies/streaming-voice-vision-taint-a11y-verification.html",
    )
    expected_sample_studies = (
        "eval-pipeline-production.html",
        "judge-prompt-variant-comparison.html",
        "meta-mcp-tool-discovery-firewall.html",
        "vlm-computer-use-grounding.html",
        "multi-provider-quota-routing.html",
        "coordinate-ruler-perceptual-gate.html",
        "silent-gateway-quota-rot-and-canary-failover.html",
        "test-suite-production-ledger-pollution-gate.html",
        "case-studies/streaming-voice-vision-taint-a11y-verification.html",
    )
    for page_name, req_studies in (
        ("audit-sow.html", expected_sow_studies),
        ("audit-sample-deliverable.html", expected_sample_studies),
    ):
        _, p_hrefs, _ = _extract_html_ids_and_hrefs(SITE_DIR / page_name)
        assert any("audit.html#onsite-practice" in h for h in p_hrefs), f"{page_name} missing audit.html#onsite-practice"
        assert any("docs/onsite-enterprise-ai-eval-practice.md" in h for h in p_hrefs), f"{page_name} missing Master Playbook link"
        assert any("docs/INDEX.md" in h for h in p_hrefs), f"{page_name} missing docs/INDEX.md link"
        for tmpl in EXPECTED_TEMPLATES:
            assert any(f"docs/templates/{tmpl}" in h for h in p_hrefs), f"{page_name} missing {tmpl}"
        for st_ref in req_studies:
            assert st_ref in p_hrefs, f"{page_name} missing proving study link {st_ref}"

    for page_name in ("proof-matrix.html", "agent-index.html", "recruiter-pack.html", "interview-mode.html", "architecture.html"):
        _, p_hrefs, _ = _extract_html_ids_and_hrefs(SITE_DIR / page_name)
        assert any("audit.html#onsite-practice" in h for h in p_hrefs), f"{page_name} missing audit.html#onsite-practice"
        assert any("docs/INDEX.md" in h for h in p_hrefs), f"{page_name} missing docs/INDEX.md link"
        if page_name in ("recruiter-pack.html", "interview-mode.html", "architecture.html"):
            assert any("docs/onsite-enterprise-ai-eval-practice.md" in h for h in p_hrefs), (
                f"{page_name} missing docs/onsite-enterprise-ai-eval-practice.md link"
            )
    _, arch_hrefs, _ = _extract_html_ids_and_hrefs(SITE_DIR / "architecture.html")
    assert "coordinate-ruler-perceptual-gate.html" in arch_hrefs, "architecture.html missing CS 16 CUA Ruler link"

    _, idx_hrefs, _ = _extract_html_ids_and_hrefs(SITE_DIR / "index.html")
    assert "audit.html#onsite-practice" in idx_hrefs, "index.html missing audit.html#onsite-practice CTA link"

    for feed_name in ("llms.txt", "llms-full.txt"):
        ft = (SITE_DIR / feed_name).read_text(encoding="utf-8")
        assert "docs/INDEX.md" in ft, f"{feed_name} missing docs/INDEX.md"
        assert "docs/onsite-enterprise-ai-eval-practice.md" in ft, f"{feed_name} missing playbook link"


def test_all_github_blob_urls_and_html_relative_links_resolve_offline() -> None:
    html_files = sorted(p for p in SITE_DIR.rglob("*.html") if p.name != "page.html")
    assert len(html_files) >= 54, f"Expected >= 54 HTML pages in site/, got {len(html_files)}"

    # 1. Verify every relative HTML asset/link and #fragment across all 41 pages
    page_ids: dict[str, set[str]] = {}
    page_refs: dict[str, list[str]] = {}
    for hp in html_files:
        rel = hp.relative_to(SITE_DIR).as_posix()
        ids, _, refs = _extract_html_ids_and_hrefs(hp)
        page_ids[rel] = ids
        page_refs[rel] = refs

    html_errors: list[str] = []
    for rel, refs in page_refs.items():
        base_dir = (SITE_DIR / rel).parent
        for raw in refs:
            if not raw or raw.startswith(("http://", "https://", "mailto:", "tel:", "javascript:", "data:", "blob:")):
                continue
            parsed = urlparse(raw)
            rel_path = unquote(parsed.path)
            frag = unquote(parsed.fragment)
            if not rel_path:
                if frag and frag not in page_ids[rel]:
                    html_errors.append(f"{rel}: broken local anchor #{frag}")
                continue
            target = (SITE_DIR / rel_path.lstrip("/")).resolve() if rel_path.startswith("/") else (base_dir / rel_path).resolve()
            if target.is_dir():
                if (target / "index.html").exists():
                    target = target / "index.html"
                elif (target / "README.md").exists():
                    target = target / "README.md"
            if not target.exists():
                html_errors.append(f"{rel}: broken relative target {raw!r}")
                continue
            if frag and target.suffix == ".html":
                trel = target.relative_to(SITE_DIR.resolve()).as_posix()
                if trel in page_ids and frag not in page_ids[trel]:
                    html_errors.append(f"{rel}: broken cross-page anchor {raw!r}")
    assert html_errors == [], "Broken HTML relative links/anchors:\n" + "\n".join(html_errors[:20])

    # 2. Verify every GitHub blob/tree URL and GitHub Pages URL across published MD + HTML + llms*.txt
    md_files = sorted(
        p for p in REPO.rglob("*.md")
        if ".git" not in p.parts
        and not p.relative_to(REPO).as_posix().startswith(("fixtures/", "reports/", "runs/", "ops/qa/", "tools/"))
    )
    url_scan_files = html_files + [SITE_DIR / "llms.txt", SITE_DIR / "llms-full.txt"] + md_files
    checked_blobs, blob_errors = audit_github_blob_urls(url_scan_files, repo_root=REPO)
    assert checked_blobs >= 200, f"Expected >= 200 GitHub blob/tree URLs, checked {checked_blobs}"
    assert blob_errors == [], "Broken GitHub blob/tree URLs/anchors:\n" + "\n".join(blob_errors[:20])

    checked_pages, pages_errors = audit_github_pages_urls(url_scan_files, site_dir=SITE_DIR)
    assert checked_pages >= 400, f"Expected >= 400 GitHub Pages URLs, checked {checked_pages}"
    assert pages_errors == [], "Broken GitHub Pages URLs/anchors:\n" + "\n".join(pages_errors[:20])


def test_crosslink_checker_non_vacuous_mutants(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    cs = tmp_path / "case-studies"
    site = tmp_path / "site"
    docs.mkdir()
    cs.mkdir()
    site.mkdir()
    (site / "index.html").write_text('<!DOCTYPE html><html><body><h1 id="ok">Ok</h1></body></html>', encoding="utf-8")
    target = docs / "playbook.md"
    target.write_text('<a id="valid-anchor"></a>\n## Valid Anchor\nClean text.\n', encoding="utf-8")

    bad_study = cs / "bad.md"
    bad_study.write_text(
        "\n".join([
            "[missing file](../docs/nope.md)",
            "[bad anchor](../docs/playbook.md#missing-anchor)",
            "[escape](../../outside.md)",
            "Placeholder token: XXX",
        ]),
        encoding="utf-8",
    )

    errors = audit_markdown_links_and_placeholders([bad_study, target], repo_root=tmp_path)
    joined = "\n".join(errors)
    assert "broken local link" in joined
    assert "broken fragment #missing-anchor" in joined
    assert "escapes repository root" in joined
    assert "forbidden placeholder token" in joined

    bad_html = tmp_path / "bad.html"
    bad_html.write_text(
        '<a href="https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/nope.md">x</a>'
        '<a href="https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/playbook.md#missing-anchor">y</a>'
        '<a href="https://jonathonhendersonphd.com/missing-page.html">z</a>'
        '<a href="https://jonathonhendersonphd.com/index.html#nope">w</a>',
        encoding="utf-8",
    )
    checked, blob_errs = audit_github_blob_urls([bad_html], repo_root=tmp_path)
    assert checked == 2
    blob_joined = "\n".join(blob_errs)
    assert "missing GitHub blob target" in blob_joined
    assert "missing GitHub blob anchor #missing-anchor" in blob_joined

    p_checked, p_errs = audit_github_pages_urls([bad_html], site_dir=site)
    assert p_checked == 2
    p_joined = "\n".join(p_errs)
    assert "missing GitHub Pages target" in p_joined
    assert "missing GitHub Pages anchor #nope" in p_joined
