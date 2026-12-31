#!/usr/bin/env python3
"""port_csp_hash_cli.py — CSP hash generator + unsafe-inline drift gate (W465).

Standalone pure-stdlib CLI. Walks local HTML pages, computes the CSP
content hashes (``'sha256-<base64>'`` source expressions) for every
inline ``<script>`` / ``<style>`` block, emits a paste-ready allowlist,
and flags drift between the blocks and whatever policy is in force.
Schema: l3-portfolio/csp-hash/v1.  rc 0 clean / 1 findings / 2 input error.

WHY THIS AXIS — measured against this repo's incumbents (2026-12-28):
  scripts/port_csp_inline_cli.py (W458) gates inline JS by NONCE and
    reports 'unsafe-inline' in CSP metas, but computes zero hashes
    (no hashlib/base64 import). A page whose policy lists sha256 tokens
    is invisible to it, and stale tokens are undetectable.
  scripts/port_csp_header_directive_cli.py (W460) lints header-JSON
    policy strings (object-src, script-src-attr, frame-ancestors) but
    never reads an HTML block, so hash<->content agreement is out of
    reach by construction.
Neither can answer the two questions that actually break CSP in
production: (a) the page was edited, the 'sha256-…' token in the
deployed header no longer matches any block, so the script silently
DIES in every browser (H1/H3); (b) 'unsafe-inline' sits next to hashes
in the same directive — CSP3 ignores it, so the team ships thinking
hashes guard inline when they do not (H2).

Spec grounding:
  W3C CSP3 §6.6 hash-sources — base64 of the digest of the element's
    content, ``sha256/sha384/sha512`` prefixes; Level 3 requires the
    ALGORITHM TOKEN in source lists (``'sha256-…'``).
  W3C CSP3 §6.7.1 — a source list containing a hash-source or
    nonce-source ignores ``'unsafe-inline'`` entirely.
  MDN Content-Security-Policy/script-src — same drift law, plus
    ``'unsafe-hashes'`` needed to allowlist hashes used by event
    handlers. Verified vector: sha256+base64 of the exact text
    ``alert(1)`` = ``bhHHL3z2vDgxUt0W3dWQOrprscmda2Y5pLsLg4GF+pI=``.

Findings (move rc):
  H1 stale_hash_token      policy lists a hash token but NO block on
                           any scanned page hashes to it — the page
                           moved under the policy; the script is dead.
  H2 unsafe_inline_with_hashes  effective script-src/style-src has
                           'unsafe-inline' beside hash tokens — CSP3
                           ignores 'unsafe-inline' there; the policy
                           does not mean what it appears to mean.
  H3 unlisted_inline_block  a policy is in force (page CSP meta or
                           --policy/--policy-file) whose effective
                           list has neither the block's hash nor
                           'unsafe-inline' — browser blocks it.

Advisories (rc-neutral unless --strict):
  A1 nonce_and_hashes      blocks carry nonce attrs while the policy
                           also lists hashes (two mechanisms for one
                           purpose; pick one).
  A2 empty_inline_block    block content is only whitespace — its
                           hash guards nothing and churns on reformat.
  A3 duplicate_inline_block identical (kind, content) inlined twice
                           on one page — one token covers both; the
                           duplication itself is the smell.

Input handling (rc 2): missing --root, zero pages, unreadable page,
unusable --policy-file.  Deterministic: sorted output, no clock, no
network.  No site writes except optional --json-out/--md-out.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/csp-hash/v1"
VERSION = "1.0.0"

ALGOS = ("sha256", "sha384", "sha512")
EXEC_TYPES = {"", "text/javascript", "application/javascript",
              "application/ecmascript", "text/ecmascript", "module",
              "text/module"}
SEVERITY = {"H1": "error", "H2": "error", "H3": "error",
            "A1": "advisory", "A2": "advisory", "A3": "advisory"}
NAMES = {"H1": "stale_hash_token", "H2": "unsafe_inline_with_hashes",
         "H3": "unlisted_inline_block", "A1": "nonce_and_hashes",
         "A2": "empty_inline_block", "A3": "duplicate_inline_block"}

HASH_TOKEN_RE = re.compile(r"^'?(sha256|sha384|sha512)-([A-Za-z0-9+/]+=*)'?")


# --------------------------------------------------------------------------
# hashing
# --------------------------------------------------------------------------

def csp_hash(content: str, algo: str = "sha256") -> str:
    """CSP source-expression value: base64 of the digest of the block's
    exact bytes (what HTMLParser hands us in CDATA mode, unmodified)."""
    digest = hashlib.new(algo, content.encode("utf-8")).digest()
    return base64.b64encode(digest).decode("ascii")


def hash_token(content: str, algo: str = "sha256") -> str:
    return f"{algo}-{csp_hash(content, algo)}"


# --------------------------------------------------------------------------
# policy parsing
# --------------------------------------------------------------------------

def parse_policy(text: str) -> Dict[str, List[str]]:
    """'default-src 'self'; script-src …' -> {directive: [tokens]}.
    Lowercases directive names; tokens keep case (hash b64 is caseful)."""
    out: Dict[str, List[str]] = {}
    for chunk in text.split(";"):
        toks = chunk.split()
        if not toks:
            continue
        name = toks[0].lower().strip("'\"")
        if name:
            out.setdefault(name, []).extend(toks[1:])
    return out


def effective_tokens(policy: Dict[str, List[str]], family: str) -> List[str]:
    """script-src(-elem) / style-src(-elem), falling back to default-src."""
    for name in (f"{family}-src", f"{family}-src-elem", "default-src"):
        if name in policy:
            return policy[name]
    return []


def is_hash_token(tok: str) -> bool:
    return bool(HASH_TOKEN_RE.match(tok))


def hash_of_token(tok: str) -> str:
    m = HASH_TOKEN_RE.match(tok)
    return m.group(2) if m else tok


def load_policy_file(path: Path) -> List[str]:
    """Accepts the W460 header-JSON shape ({schema, sites:[{headers:{…}}]}),
    a bare {header-name: value} map, or plain policy text. Returns every
    Content-Security-Policy value found (or the text itself)."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    try:
        doc = json.loads(raw)
    except ValueError:
        return [raw]
    values: List[str] = []

    def grab(headers: object) -> None:
        if isinstance(headers, dict):
            for k, v in headers.items():
                if k.lower() in ("content-security-policy",
                                 "content-security-policy-report-only") \
                        and isinstance(v, str):
                    values.append(v)

    if isinstance(doc, dict) and isinstance(doc.get("sites"), list):
        for site in doc["sites"]:
            if isinstance(site, dict):
                grab(site.get("headers"))
    elif isinstance(doc, dict):
        grab(doc.get("headers", doc))
    return values


# --------------------------------------------------------------------------
# page parsing
# --------------------------------------------------------------------------

class Block:
    __slots__ = ("page", "line", "kind", "content", "nonce", "token")

    def __init__(self, page: str, line: int, kind: str, content: str,
                 nonce: str) -> None:
        self.page = page
        self.line = line
        self.kind = kind          # script | style
        self.content = content
        self.nonce = nonce


class InlineParser(HTMLParser):
    """Collects inline script/style blocks in CDATA (browser-identical:
    the raw bytes between the tags are what the browser hashes)."""

    def __init__(self, page: str) -> None:
        super().__init__(convert_charrefs=True)
        self.page = page
        self.blocks: List[Block] = []
        self.csp_metas: List[Tuple[str, int]] = []
        self.count_src_scripts = 0
        self.count_data_scripts = 0
        self._cur: Optional[Block] = None
        self._buf: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        adict = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta" and adict.get("http-equiv", "").lower() \
                == "content-security-policy":
            if adict.get("content"):
                self.csp_metas.append((adict["content"], self.getpos()[0]))
        elif tag == "script":
            if "src" in adict:
                self.count_src_scripts += 1
                return
            if adict.get("type", "").lower() not in EXEC_TYPES:
                self.count_data_scripts += 1
                return
            self._open(tag, adict)
        elif tag == "style":
            if adict.get("type", "").lower() not in ("", "text/css"):
                return
            self._open(tag, adict)

    def _open(self, kind: str, adict: Dict[str, str]) -> None:
        self._close_open()
        self._cur = Block(self.page, self.getpos()[0], kind, "",
                          adict.get("nonce", ""))

    def handle_data(self, data: str) -> None:
        if self._cur is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._cur is not None and tag.lower() == self._cur.kind:
            self._cur.content = "".join(self._buf)
            self.blocks.append(self._cur)
            self._cur = None
            self._buf = []

    def _close_open(self) -> None:
        # unclosed block: fold what we have, same as a browser would.
        if self._cur is not None:
            self._cur.content = "".join(self._buf)
            self.blocks.append(self._cur)
            self._cur = None
            self._buf = []

    def close(self) -> None:
        super().close()
        self._close_open()


# --------------------------------------------------------------------------
# corpus audit
# --------------------------------------------------------------------------

def _finding(page: str, law: str, line: int, detail: str,
             value: str = "") -> Dict[str, object]:
    return {"page": page, "law": law, "name": NAMES[law], "line": line,
            "detail": detail, "value": value, "severity": SEVERITY[law]}


def _check_block(rel: str, text: str, ln: int, b: "Block", h: str,
                 origin: str, findings: List[Dict[str, object]],
                 h3_seen: set, algo: str) -> None:
    """H3: this policy is in force on this page and covers this block's
    family, yet lists neither the block's hash nor 'unsafe-inline'."""
    pol = parse_policy(text)
    if not effective_tokens(pol, b.kind) \
            and not effective_tokens(pol, "default"):
        return  # policy says nothing about this family
    toks = effective_tokens(pol, b.kind)
    if f"'{b.token}'" in toks or h in {hash_of_token(t) for t in toks
                                       if is_hash_token(t)}:
        return
    if "'unsafe-inline'" in toks:
        return  # H2 reports the contradiction instead
    key = (rel, b.line, ln, origin)
    if key in h3_seen:
        return
    h3_seen.add(key)
    findings.append(_finding(
        rel, "H3", b.line,
        f"{origin} policy blocks the inline {b.kind} at line {b.line}: it "
        f"hashes to {b.token!r} but the effective {b.kind}-src lists "
        f"neither that token nor 'unsafe-inline' — every browser drops it",
        value=f"'{b.token}'"))


def audit_pages(pages: List[Tuple[str, InlineParser]],
                global_policies: List[str],
                algo: str) -> Tuple[List[Dict[str, object]],
                                    List[Dict[str, object]],
                                    Dict[str, object],
                                    List[Dict[str, object]]]:
    """pages: (rel, parsed). global_policies: --policy strings.
    Returns (findings, advisories, census, per-page emitted allowlist)."""
    findings: List[Dict[str, object]] = []
    advisories: List[Dict[str, object]] = []
    blocks = [b for _, p in pages for b in p.blocks]
    for b in blocks:
        b.token = hash_token(b.content, algo)

    used_b64 = {csp_hash(b.content, algo) for b in blocks}
    emitted: List[Dict[str, object]] = []
    n_policy_pages = 0
    n_unsafe = 0
    n_hash_tokens = 0

    distinct_hash_tokens: set = set()
    h2_seen: set = set()
    h3_seen: set = set()
    for rel, p in sorted(pages, key=lambda x: x[0]):
        pblocks = sorted(p.blocks, key=lambda b: (b.line, b.kind))
        page_hashes_b64 = {csp_hash(b.content, algo) for b in p.blocks}
        policy_present = bool(global_policies) or bool(p.csp_metas)
        if policy_present:
            n_policy_pages += 1

        page_emitted = {"page": rel, "blocks": [],
                        "script_src": [], "style_src": []}
        seen_content: Dict[Tuple[str, str], int] = {}
        nonced = False
        for b in pblocks:
            h = csp_hash(b.content, algo)
            page_emitted["blocks"].append(
                {"line": b.line, "kind": b.kind, "token": f"'{b.token}'"})
            target = page_emitted["script_src" if b.kind == "script"
                                  else "style_src"]
            if f"'{b.token}'" not in target:
                target.append(f"'{b.token}'")
            if b.nonce:
                nonced = True
            key = (b.kind, b.content)
            if key in seen_content:
                advisories.append(_finding(
                    rel, "A3", b.line,
                    f"inline {b.kind} at line {b.line} is identical to the "
                    f"block at line {seen_content[key]} — one token covers "
                    f"both; the duplication is dead weight",
                    value=f"'{b.token}'"))
            else:
                seen_content[key] = b.line
            if not b.content.strip():
                advisories.append(_finding(
                    rel, "A2", b.line,
                    f"inline {b.kind} at line {b.line} holds only whitespace "
                    f"— hashing it guards nothing and churns on reformat"))
                continue
            if not policy_present:
                continue
            # every policy in force must allow the block (browsers enforce
            # all of them; a <meta> never overrides a header)
            for text in global_policies:
                _check_block(rel, text, 0, b, h, "deployed", findings,
                             h3_seen, algo)
            for text, ln in p.csp_metas:
                _check_block(rel, text, ln, b, h, "page", findings,
                             h3_seen, algo)

        # page-scoped laws from the page's OWN meta policy
        for text, ln in p.csp_metas:
            pol = parse_policy(text)
            for fam in ("script", "style"):
                toks = effective_tokens(pol, fam)
                hashes = [t for t in toks if is_hash_token(t)]
                distinct_hash_tokens.update(hashes)
                if "'unsafe-inline'" in toks and hashes:
                    key2 = (rel, fam)
                    if key2 not in h2_seen:
                        h2_seen.add(key2)
                        n_unsafe += 1
                        findings.append(_finding(
                            rel, "H2", ln,
                            f"meta {fam}-src lists {len(hashes)} hash "
                            f"token(s) AND 'unsafe-inline' — CSP3 §6.7.1 "
                            f"ignores 'unsafe-inline' when a hash source "
                            f"is present: the hashes are the real policy "
                            f"and the flag is a lie",
                            value=f"{fam}-src"))
                for t in hashes:
                    if hash_of_token(t) not in page_hashes_b64:
                        findings.append(_finding(
                            rel, "H1", ln,
                            f"meta policy token {t!r} matches NO inline "
                            f"{fam} block on this page — the content moved "
                            f"under the policy; what it named is blocked "
                            f"everywhere",
                            value=f"'{t}'"))
        if nonced and any(is_hash_token(t)
                          for text, _ in p.csp_metas
                          for fam in ("script", "style")
                          for t in effective_tokens(parse_policy(text),
                                                    fam)):
            advisories.append(_finding(
                rel, "A1", 0,
                "this page nonces inline blocks while its meta policy also "
                "lists hash tokens — two mechanisms for one purpose; pick "
                "one or reviewers cannot tell which is load-bearing"))
        emitted.append(page_emitted)

    # corpus-scoped laws from the deployed (--policy / --policy-file) set
    if global_policies:
        gp: Dict[str, List[str]] = {}
        for text in global_policies:
            for k, v in parse_policy(text).items():
                gp.setdefault(k, []).extend(v)
        for fam in ("script", "style"):
            toks = effective_tokens(gp, fam)
            hashes = [t for t in toks if is_hash_token(t)]
            distinct_hash_tokens.update(hashes)
            if "'unsafe-inline'" in toks and hashes \
                    and ("*", fam) not in h2_seen:
                h2_seen.add(("*", fam))
                n_unsafe += 1
                findings.append(_finding(
                    "*", "H2", 0,
                    f"deployed {fam}-src lists {len(hashes)} hash token(s) "
                    f"AND 'unsafe-inline' — CSP3 §6.7.1 ignores "
                    f"'unsafe-inline' when a hash source is present: the "
                    f"hashes are the real policy and the flag is a lie",
                    value=f"{fam}-src"))
            for t in hashes:
                if hash_of_token(t) not in used_b64:
                    findings.append(_finding(
                        "*", "H1", 0,
                        f"deployed policy token {t!r} matches NO inline "
                        f"{fam} block in the corpus — the content moved "
                        f"under the policy; what it named is blocked "
                        f"everywhere",
                        value=f"'{t}'"))
    n_hash_tokens = len(distinct_hash_tokens)

    findings.sort(key=lambda f: (f["law"], f["page"], f["line"], f["value"]))
    advisories.sort(key=lambda f: (f["law"], f["page"], f["line"], f["value"]))
    census = {
        "pages_scanned": len(pages),
        "inline_blocks": len(blocks),
        "inline_scripts": sum(1 for b in blocks if b.kind == "script"),
        "inline_styles": sum(1 for b in blocks if b.kind == "style"),
        "external_script_tags": sum(p.count_src_scripts for _, p in pages),
        "data_script_tags": sum(p.count_data_scripts for _, p in pages),
        "pages_with_csp_meta": sum(1 for _, p in pages if p.csp_metas),
        "policy_source_pages": n_policy_pages,
        "hash_tokens_in_policy": n_hash_tokens,
        "unsafe_inline_with_hashes": n_unsafe,
    }
    return findings, advisories, census, emitted


# --------------------------------------------------------------------------
# runner
# --------------------------------------------------------------------------


def discover(root: Path, extra_pages: Sequence[str]) -> List[Path]:
    if extra_pages:
        out = []
        for rel in extra_pages:
            p = (root / rel).resolve()
            if root.resolve() not in p.parents and p != root.resolve():
                raise SystemExit(f"csp-hash: --page escapes root: {rel}")
            out.append(p)
        return sorted(out)
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def run(root: Path, extra: Sequence[str]) -> Tuple[Dict[str, object],
                                                   Optional[str]]:
    ap = argparse.ArgumentParser(prog="port_csp_hash_cli", description=__doc__
                                 .splitlines()[0])
    ap.add_argument("--root", type=Path, default=root)
    ap.add_argument("--page", action="append", dest="pages")
    ap.add_argument("--policy", action="append", default=[],
                    help="policy string to judge against (repeatable)")
    ap.add_argument("--policy-file", type=Path,
                    help="W460 header-JSON, bare header map, or text")
    ap.add_argument("--algo", choices=ALGOS, default="sha256")
    ap.add_argument("--strict", action="store_true",
                    help="advisories move rc too")
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--md-out", type=Path)
    args = ap.parse_args(list(extra))

    if not args.root.exists():
        return {}, f"csp-hash: root missing: {args.root}"
    if args.policy_file is not None:
        if not args.policy_file.exists():
            return {}, f"csp-hash: policy file missing: {args.policy_file}"
        try:
            args.policy = list(args.policy) + load_policy_file(
                args.policy_file)
        except OSError as exc:
            return {}, f"csp-hash: policy file unreadable: {exc}"

    try:
        files = discover(args.root, args.pages or [])
    except SystemExit as exc:
        return {}, str(exc)
    if not files:
        return {}, f"csp-hash: no pages under {args.root}"

    pages: List[Tuple[str, InlineParser]] = []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return {}, f"csp-hash: unreadable {f}: {exc}"
        rel = f.relative_to(args.root).as_posix() if f.is_relative_to(
            args.root) else f.name
        p = InlineParser(rel)
        p.feed(text)
        p.close()
        pages.append((rel, p))

    findings, advisories, census, emitted = audit_pages(
        pages, args.policy, args.algo)
    result: Dict[str, object] = {
        "schema": SCHEMA, "version": VERSION, "root": str(args.root),
        "algo": args.algo,
        "policy_strings": len(args.policy),
        "findings": findings, "advisories": advisories,
        "census": census, "pages": emitted,
        "exit": 2,
    }
    result["exit"] = 1 if findings or (args.strict and advisories) else 0

    if args.json_out:
        args.json_out.write_text(json.dumps(result, indent=2,
                                            ensure_ascii=False) + "\n",
                                 encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(render_md(result), encoding="utf-8")
    return result, None


def render_md(result: Dict[str, object]) -> str:
    c = result["census"]
    lines = [
        "# W465 — CSP hash generator + unsafe-inline drift audit",
        "",
        f"CLI: `scripts/port_csp_hash_cli.py` · schema `{result['schema']}` "
        f"· root `{result['root']}` · algo `{result['algo']}`",
        "",
        "## Census",
        "",
        f"- pages scanned: **{c['pages_scanned']}**",
        f"- inline script blocks: **{c['inline_scripts']}** · inline style "
        f"blocks: **{c['inline_styles']}**",
        f"- external `<script src>` tags: {c['external_script_tags']} · "
        f"data blocks (json/template, not hashable): "
        f"{c['data_script_tags']}",
        f"- pages with a CSP `<meta>`: {c['pages_with_csp_meta']} · "
        f"policy strings in force: {result['policy_strings']}",
        f"- hash tokens found in policies: {c['hash_tokens_in_policy']} · "
        f"directives mixing 'unsafe-inline' with hashes: "
        f"{c['unsafe_inline_with_hashes']}",
        "",
        "## Findings",
        "",
    ]
    fs = result["findings"]
    ad = result["advisories"]
    if not fs:
        lines.append("No H1/H2/H3 findings: every inline block is either "
                     "hash-covered or the page set ships no CSP to drift "
                     "against.")
    else:
        for f in fs:  # type: ignore[union-attr]
            lines.append(f"- **{f['law']} {f['name']}** · `{f['page']}`"
                         f"{':' + str(f['line']) if f['line'] else ''} — "
                         f"{f['detail']}")
    lines.append("")
    if ad:
        lines.append("## Advisories")
        lines.append("")
        for a in ad:  # type: ignore[union-attr]
            lines.append(f"- **{a['law']} {a['name']}** · `{a['page']}` — "
                         f"{a['detail']}")
        lines.append("")
    lines.append("## Paste-ready allowlist (first 10 pages)")
    lines.append("")
    for pg in result["pages"][:10]:  # type: ignore[index]
        if not pg["blocks"]:
            continue
        lines.append(f"`{pg['page']}`")
        if pg["script_src"]:
            lines.append(f"- script-src {' '.join(pg['script_src'])}")
        if pg["style_src"]:
            lines.append(f"- style-src {' '.join(pg['style_src'])}")
    lines += [
        "",
        "## Law",
        "",
        "H1 stale_hash_token, H2 unsafe_inline_with_hashes, "
        "H3 unlisted_inline_block; A1 nonce_and_hashes, "
        "A2 empty_inline_block, A3 duplicate_inline_block. Hashes are "
        "base64(SHA-256 of the block's exact bytes), matching the "
        "verified MDN/devtools vector for `alert(1)`. CSP3 §6.7.1: a "
        "source list containing a hash/nonce source ignores "
        "'unsafe-inline' — that is what H2 catches. W458 (nonce gate) "
        "and W460 (header-directive lint) compute no hashes, so neither "
        "can see H1–H3.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    # run() owns the one argparse surface; main only forwards + exits.
    result, err = run(Path("site"),
                      list(sys.argv[1:] if argv is None else argv))
    if err:
        print(err, file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(str(result["exit"]))


if __name__ == "__main__":
    raise SystemExit(main())
