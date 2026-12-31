#!/usr/bin/env python3
"""js_css_weight_exports_cli.py — per-asset byte-weight ledger x unused-export join.

Wave 502 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
30s-explainer fleet and Deep-Dive islands add JS data files and CSS sheets on
top of an already 9.3 MB site/, and every re-author pass leaves behind islands
that still load but whose payload nobody reads). Schema
``l3-portfolio/js-css-weight-exports/v1``.

Read-only, stdlib-only, zero clock, no network, no browser, byte-deterministic.
The only writes are the explicit ``--md-out`` / ``--json-out`` paths.

WHY THIS IS NOT A SECOND COPY OF THE WEIGHT FAMILY (measured 2026-12-29)
-----------------------------------------------------------------------
* ``scripts/check_page_asset_weight.py`` (W249) budgets bytes PER PAGE by load
  class, but its collector is a tag sweep over HTML text — it never learns
  whether the bytes a file carries are read by anything.
* ``scripts/check_asset_budgets.py`` (W239) owns per-file RAW and DEFLATE
  ceilings over *referenced* bundles. It answers "is this file too big"; it
  never answers "is this file's exported payload used".
* ``scripts/asset_reachability_closure_cli.py`` (W481) owns the FILE-level
  closure axis: an island no entry page reaches is unreachable. The gap this
  CLI owns is one level BELOW the file: a reachable, in-budget file that
  assigns ``window.__GARBAGE__ = Object.freeze({...300 KB...})`` and whose
  name no other file or page ever mentions. Closure says loaded; weight says
  under ceiling; the payload is still dead bytes on every navigation.
* ``scripts/css_unused_selector_cli.py`` (W478) and
  ``scripts/css_unused_custom_prop_cli.py`` (W269) own CSS dead-rule axes.
  CSS here is WEIGHT LEDGER ONLY — an export law on a .css file is by
  construction never emitted.

The site is a classic-script corpus: no ``^export`` statement and no
``type="module"`` tag exists under ``site/`` (measured live 2026-12-29). The
global island convention ``window.__NAME__ = ...`` IS the export surface. ESM
syntax is still judged (``E2``) because build-tool output directories ("local
build fixtures", the task's input class) legitimately ship real modules — the
CLI must not be blind to the form the task names.

LAWS
----
ERROR
  E1 unused_window_export  a ``window.X`` / ``globalThis.X`` /
     ``window["X"]`` / ``window['X']`` ASSIGNMENT in a .js file whose name
     ``X`` appears in NO other scanned .js/.html file (token-level, whole
     corpus). The bytes ship on every navigation and nothing reads them.
  E2 unused_esm_export     an ESM export name (``export const/function/class
     D``, ``export { a as b }`` -> exported name ``b``, ``export default``)
     with no consumer import anywhere. Consumed = another file tokenizes the
     name AND has an ``import`` whose from-path resolves to the declaring
     file (relative), or whose imports exist but resolve to no local path
     (bare specifier — conservative, under-reports). ``export default`` is
     consumed by any default-import whose path resolves to the file.
  W1 asset_over_ceiling    only when ``--max-raw-kb N`` (N>0) is given: a
     scanned .js/.css file whose raw size exceeds N KiB. Off by default so
     this CLI never double-referees W239's ceilings.

ADVISORY
  A1 unused_top_level_binding  a COL-0 ``function NAME`` / ``class NAME`` /
     ``var|let|const NAME`` in a CLASSIC script (a .js with zero ESM export
     statements) never tokenized by any other scanned file. Advisory by
     construction: classic globals are also private infra (called inside
     their own file, event-wired by a computed name). Skipped as ambiguous
     when >=2 scanned .js files declare the same col-0 name (collision
     guard: sibling declarations would credit each other as consumers).

CENSUS (never a finding)
  raw / deflate-9 bytes + ratio per file; ratio>=0.70 marks
  ``low_compressibility`` — measured floor for base64 of random/compressed
  bytes is ~0.75 while ordinary JS/JSON islands deflate to 0.19-0.35, so the
  flag means "payload is already-encoded bytes; transfer pays ~raw".
  ``reclaimable_raw_bytes`` = sum of raw bytes of files carrying >=1 E1/E2
  dead export.

rc: 0 clean / 1 any ERROR (advisories too under --strict-advisories) /
2 usage or IO / 3 banned tree (nothing read). Crashes map to 2, never 1.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
import zlib
from pathlib import Path

SCHEMA = "l3-portfolio/js-css-weight-exports/v1"

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", "__pycache__",
             ".venv", "venv"}
BANNED_MARKERS = ("ZWork", "Probate")

ASSET_EXTS = {".js", ".css"}
CONSUMER_EXTS = {".js", ".html"}

TOKEN_RE = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")

# window.X = / globalThis.X = (assignment only; `==`/`===` guarded by (?!=))
WINDOW_ASSIGN_RE = re.compile(
    r"\b(?:window|globalThis)\s*\.\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*=(?!=)")
WINDOW_BRACKET_ASSIGN_RE = re.compile(
    r"\b(?:window|globalThis)\s*\[\s*['\"]([A-Za-z_$][A-Za-z0-9_$]*)['\"]"
    r"\s*\]\s*=(?!=)")

ESM_DECL_RE = re.compile(
    r"^export\s+(?:async\s+)?(?:const|let|var|function|class)\s+"
    r"([A-Za-z_$][A-Za-z0-9_$]*)", re.M)
ESM_BRACE_RE = re.compile(r"^export\s*\{([^}]*)\}", re.M)
ESM_DEFAULT_RE = re.compile(r"^export\s+default\b", re.M)
ESM_ANY_RE = re.compile(r"^export\s+", re.M)

TOP_COL0_RE = re.compile(
    r"^(?:var|let|const|function|class)\s+([A-Za-z_$][A-Za-z0-9_$]*)", re.M)

IMPORT_FROM_RE = re.compile(
    r"import\b[^;]*?from\s*['\"]([^'\"]+)['\"]", re.S)
DEFAULT_IMPORT_RE = re.compile(
    r"import\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*(?:,|\bfrom\b)")

MAX_SNIPPET = 88


def _snippet(text: str, pos: int) -> str:
    line_start = text.rfind("\n", 0, pos) + 1
    line_end = text.find("\n", pos)
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end].strip()
    if len(line) > MAX_SNIPPET:
        line = line[:MAX_SNIPPET] + "…"
    return line


def _lineno(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def rel_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def discover(root: Path) -> tuple[list[Path], list[Path]]:
    """(assets, consumers) — assets = .js/.css ledger files; consumers =
    .js/.html scanned for name usage. Directories named in SKIP_DIRS prune."""
    assets: list[Path] = []
    consumers: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        ext = p.suffix.lower()
        if ext in ASSET_EXTS:
            assets.append(p)
        if ext in CONSUMER_EXTS:
            consumers.append(p)
    return assets, consumers


def load_texts(paths: list[Path], root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in paths:
        try:
            out[rel_posix(p, root)] = p.read_text(encoding="utf-8",
                                                  errors="replace")
        except OSError:
            # unreadable file: excluded from ledger, never guessed as 0-byte
            continue
    return out


def token_index(texts: dict[str, str]) -> dict[str, set[str]]:
    return {key: set(TOKEN_RE.findall(text)) for key, text in texts.items()}


def js_exports(text: str) -> tuple[list[tuple[str, int, str]],
                                   list[tuple[str, int, str]],
                                   list[tuple[str, int, str]]]:
    """Return (window_exports, esm_exports, top_level_decls).
    ``export default`` reports name "*default*"; ``export { a as b }``
    reports the EXPORTED name b."""
    win: list[tuple[str, int, str]] = []
    seen: set[str] = set()
    for rx in (WINDOW_ASSIGN_RE, WINDOW_BRACKET_ASSIGN_RE):
        for m in rx.finditer(text):
            name = m.group(1)
            if name not in seen:
                seen.add(name)
                win.append((name, _lineno(text, m.start()),
                            _snippet(text, m.start())))
    esm: list[tuple[str, int, str]] = []
    eseen: set[str] = set()
    for m in ESM_DECL_RE.finditer(text):
        name = m.group(1)
        if name not in eseen:
            eseen.add(name)
            esm.append((name, _lineno(text, m.start()),
                        _snippet(text, m.start())))
    for m in ESM_BRACE_RE.finditer(text):
        for raw in m.group(1).split(","):
            spec = raw.strip()
            if not spec:
                continue
            toks = spec.split()
            if len(toks) == 3 and toks[1] == "as":
                exported = toks[2]          # `a as b` -> exported name b
            elif len(toks) == 1:
                exported = toks[0]          # `a` -> exported name a
            else:
                continue                    # `default as x`: ambiguous
            if exported == "default":
                exported = "*default*"
            if not re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*|\*default\*",
                                exported):
                continue
            if exported not in eseen:
                eseen.add(exported)
                esm.append((exported, _lineno(text, m.start()),
                            _snippet(text, m.start())))
    dm = ESM_DEFAULT_RE.search(text)
    if dm and "*default*" not in eseen:
        eseen.add("*default*")
        esm.append(("*default*", _lineno(text, dm.start()),
                    _snippet(text, dm.start())))
    top: list[tuple[str, int, str]] = []
    tseen: set[str] = set()
    for m in TOP_COL0_RE.finditer(text):
        name = m.group(1)
        if name not in tseen:
            tseen.add(name)
            top.append((name, _lineno(text, m.start()),
                        _snippet(text, m.start())))
    return win, esm, top


def import_edges(texts: dict[str, str]) -> dict[str, list[str]]:
    """file -> candidate local paths it imports. Relative specifiers are
    normalized against the importer's directory; an extensionless specifier
    additionally credits `<spec>.js` (bundler resolution). Bare specifiers
    produce no edge (they still credit via the conservative same-name rule
    in esm_consumed)."""
    edges: dict[str, list[str]] = {}
    for key, text in texts.items():
        out: list[str] = []
        for m in IMPORT_FROM_RE.finditer(text):
            spec = m.group(1)
            if spec.startswith("."):
                norm = posixpath.normpath(
                    posixpath.join(posixpath.dirname(key), spec))
                out.append(norm)
                if not posixpath.splitext(norm)[1]:
                    out.append(norm + ".js")
        edges[key] = out
    return edges


def esm_consumed(name: str, declaring: str, texts: dict[str, str],
                 tokens: dict[str, set[str]],
                 edges: dict[str, list[str]]) -> bool:
    for key, toks in tokens.items():
        if key == declaring:
            continue
        if "import" not in texts[key]:
            continue
        rel = edges.get(key, [])
        if name == "*default*":
            for m in DEFAULT_IMPORT_RE.finditer(texts[key]):
                if m.group(1) in ("from", "assert", "with"):
                    continue
                if declaring in rel:
                    return True
            continue
        if name not in toks:
            continue
        if declaring in rel:
            return True
        if not rel:
            # file has imports but none resolve to a local path (bare or
            # off-root specifiers): conservative same-name credit
            return True
        # rel non-empty but declares elsewhere -> this name not from here
    return False


def weight_row(key: str, path: Path, text: str) -> dict:
    raw = path.stat().st_size
    deflate = len(zlib.compress(text.encode("utf-8", errors="replace"), 9))
    ratio = round(deflate / raw, 4) if raw else 0.0
    return {
        "file": key,
        "kind": "css" if path.suffix.lower() == ".css" else "js",
        "raw_bytes": raw,
        "deflate_bytes": deflate,
        "deflate_ratio": ratio,
        "low_compressibility": bool(raw >= 4096 and ratio >= 0.70),
        "lines": text.count("\n") + 1,
    }


def build_report(root: Path, max_raw_kb: int) -> dict:
    assets, consumers = discover(root)
    asset_texts = load_texts(assets, root)
    consumer_texts = load_texts(consumers, root)
    texts = consumer_texts  # .js assets are consumers too; .css never is
    tokens = token_index(texts)
    edges = import_edges(texts)

    findings: list[dict] = []
    advisories: list[dict] = []
    ledger: list[dict] = []

    # collision guard: names declared col-0 in >=2 classic scripts
    decl_count: dict[str, int] = {}
    for key, text in texts.items():
        if not key.endswith(".js") or ESM_ANY_RE.search(text):
            continue
        for name, _l, _s in js_exports(text)[2]:
            decl_count[name] = decl_count.get(name, 0) + 1
    ambiguous = {n for n, c in decl_count.items() if c >= 2}

    dead_files: set[str] = set()

    for p in sorted(assets):
        key = rel_posix(p, root)
        text = asset_texts.get(key)
        if text is None:
            continue
        row = weight_row(key, p, text)
        ledger.append(row)
        if max_raw_kb > 0 and row["raw_bytes"] > max_raw_kb * 1024:
            findings.append({
                "law": "W1", "severity": "ERROR", "file": key, "line": 1,
                "name": None,
                "detail": (f"raw {row['raw_bytes']} bytes exceeds "
                           f"--max-raw-kb {max_raw_kb}"),
                "snippet": "",
            })
        if row["kind"] == "css":
            continue  # CSS is weight-ledger only; no export laws by design
        win, esm, top = js_exports(text)
        for name, line, snip in win:
            hits = [k for k, toks in tokens.items()
                    if k != key and name in toks]
            if not hits:
                internal = len(re.findall(r"\b" + re.escape(name) + r"\b",
                                          text))
                dead_files.add(key)
                findings.append({
                    "law": "E1", "severity": "ERROR", "file": key,
                    "line": line, "name": name,
                    "detail": (f"window export {name!r} tokenized by no "
                               f"other .js/.html file; file raw_bytes="
                               f"{row['raw_bytes']}; same-file refs={internal}"),
                    "snippet": snip,
                })
        for name, line, snip in esm:
            if not esm_consumed(name, key, texts, tokens, edges):
                dead_files.add(key)
                findings.append({
                    "law": "E2", "severity": "ERROR", "file": key,
                    "line": line,
                    "name": None if name == "*default*" else name,
                    "detail": "ESM export has no consumer import in corpus",
                    "snippet": snip,
                })
        if not esm:
            for name, line, snip in top:
                if name in ambiguous:
                    continue
                hits = [k for k, toks in tokens.items()
                        if k != key and name in toks]
                if not hits:
                    advisories.append({
                        "law": "A1", "severity": "ADVISORY", "file": key,
                        "line": line, "name": name,
                        "detail": ("col-0 classic-script binding never "
                                   "referenced outside its file "
                                   "(internal infra or dead global)"),
                        "snippet": snip,
                    })

    ledger.sort(key=lambda r: (-r["raw_bytes"], r["file"]))
    findings.sort(key=lambda f: (f["file"], f["line"], f["law"],
                                 str(f["name"])))
    advisories.sort(key=lambda f: (f["file"], f["line"], str(f["name"])))

    total_raw = sum(r["raw_bytes"] for r in ledger)
    total_deflate = sum(r["deflate_bytes"] for r in ledger)
    reclaimable = sum(r["raw_bytes"] for r in ledger
                      if r["file"] in dead_files)

    return {
        "schema": SCHEMA,
        "root": root.name,
        "census": {
            "js_assets": sum(1 for r in ledger if r["kind"] == "js"),
            "css_assets": sum(1 for r in ledger if r["kind"] == "css"),
            "consumer_files": len(consumer_texts),
            "total_raw_bytes": total_raw,
            "total_deflate_bytes": total_deflate,
            "site_deflate_ratio": (round(total_deflate / total_raw, 4)
                                   if total_raw else 0.0),
            "reclaimable_raw_bytes": reclaimable,
            "dead_export_files": len(dead_files),
            "low_compressibility_files": sum(
                1 for r in ledger if r["low_compressibility"]),
            "ambiguous_shared_names": len(ambiguous),
        },
        "top_by_raw": [r["file"] for r in ledger[:25]],
        "ledger": ledger,
        "findings": findings,
        "advisories": advisories,
    }


def render_md(rep: dict) -> str:
    c = rep["census"]
    L: list[str] = []
    L.append("# JS/CSS asset byte-weight & unused-export report")
    L.append("")
    L.append(f"schema: `{rep['schema']}` · root: `{rep['root']}`")
    L.append("")
    L.append(f"- assets: {c['js_assets']} .js + {c['css_assets']} .css; "
             f"consumers scanned: {c['consumer_files']}")
    L.append(f"- bytes: {c['total_raw_bytes']} raw / "
             f"{c['total_deflate_bytes']} deflate-9 "
             f"(ratio {c['site_deflate_ratio']})")
    L.append(f"- reclaimable (files with >=1 dead export): "
             f"{c['reclaimable_raw_bytes']} raw bytes across "
             f"{c['dead_export_files']} files")
    L.append(f"- low-compressibility files: "
             f"{c['low_compressibility_files']} · ambiguous shared names: "
             f"{c['ambiguous_shared_names']}")
    L.append("")
    L.append(f"## ERROR findings ({len(rep['findings'])})")
    L.append("")
    if rep["findings"]:
        L.append("| law | file | line | name | detail |")
        L.append("|---|---|---|---|---|")
        for f in rep["findings"]:
            nm = f["name"] if f["name"] is not None else "(default)"
            L.append(f"| {f['law']} | `{f['file']}` | {f['line']} | "
                     f"`{nm}` | {f['detail']} |")
    else:
        L.append("none")
    L.append("")
    L.append(f"## Advisories ({len(rep['advisories'])})")
    L.append("")
    if rep["advisories"]:
        L.append("| law | file | line | name |")
        L.append("|---|---|---|---|")
        for f in rep["advisories"]:
            L.append(f"| {f['law']} | `{f['file']}` | {f['line']} | "
                     f"`{f['name']}` |")
    else:
        L.append("none")
    L.append("")
    L.append("## Heaviest assets (top 25 by raw bytes)")
    L.append("")
    L.append("| file | kind | raw | deflate | ratio | dead-export carrier |")
    L.append("|---|---|---|---|---|---|")
    dead = {f["file"] for f in rep["findings"] if f["law"] in ("E1", "E2")}
    by_file = {r["file"]: r for r in rep["ledger"]}
    for key in rep["top_by_raw"]:
        r = by_file[key]
        L.append(f"| `{key}` | {r['kind']} | {r['raw_bytes']} | "
                 f"{r['deflate_bytes']} | {r['deflate_ratio']} | "
                 f"{'YES' if key in dead else '-'} |")
    L.append("")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="per-asset byte-weight ledger x unused-export join")
    ap.add_argument("--root", required=True,
                    help="build/site directory to audit (read-only)")
    ap.add_argument("--max-raw-kb", type=int, default=0,
                    help="W1 ceiling in KiB; 0 (default) disables W1")
    ap.add_argument("--md-out", help="write Markdown report here")
    ap.add_argument("--json-out", help="write JSON report here")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also affect rc")
    args = ap.parse_args(argv)

    if args.max_raw_kb < 0:
        print("error: --max-raw-kb must be >= 0", file=sys.stderr)
        return 2

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: --root {root} is not a directory", file=sys.stderr)
        return 2
    for marker in BANNED_MARKERS:
        if marker in root.parts:
            print(f"error: refusing banned tree {marker}", file=sys.stderr)
            return 3
    for out in (args.md_out, args.json_out):
        if out:
            op = Path(out).resolve()
            if op == root or root in op.parents:
                print("error: output path inside --root", file=sys.stderr)
                return 2

    rep = build_report(root, args.max_raw_kb)
    if rep["census"]["js_assets"] == 0 and rep["census"]["css_assets"] == 0:
        print("error: no .js/.css files under root", file=sys.stderr)
        return 2

    md = render_md(rep)
    js = json.dumps(rep, indent=1, sort_keys=False) + "\n"
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(js, encoding="utf-8")
    if not args.md_out and not args.json_out:
        print(md)

    errors = len(rep["findings"])
    advs = len(rep["advisories"])
    if errors:
        return 1
    if args.strict_advisories and advs:
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # crashes are usage-class, never silent-clean
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
