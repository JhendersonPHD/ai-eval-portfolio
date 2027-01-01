#!/usr/bin/env python3
"""gallery_thumb_audit_cli.py — audit portfolio gallery thumbnail sizes.

A gallery manifest (JSON / JSONL / stdin) declares, per thumbnail: the file
(`src`), the CSS slot it renders into (`display_width`), an optional full-size
source (`full_src`) and optional byte/dimension claims. This tool RE-PROBES
each thumbnail's real pixel header and file size and enforces the thumbnail
size budget. It is the thumb-tier sibling of img_grid_chk.py (W514), whose
magic-byte probes (PNG/GIF/JPEG-with-APPn-skip/WebP VP8X-VP8-VP8L/AVIF-HEIF
ispe) and input helpers it imports rather than duplicating.

Why this axis: web.dev's image-performance guidance is that serving an image
at the correct DISPLAY size is the first optimization — anything larger than
the rendered version is wasted bytes and slower loads
(https://developer.chrome.com/docs/performance/insights/image-delivery).
High-density screens legitimately need 2x the CSS width
(https://web.dev/articles/easy-high-dpi-images; DPR mapping 1x=1 px, 2x=4 px,
3x=9 px per CSS px — https://developers.cloudflare.com/images/optimization/
make-responsive-images). A 1600px hero shipped as the 200px gallery thumb is
~64x the pixels the slot will ever paint; a 100px thumb in a 200px slot
renders blurry on every display. Both are invisible to a manifest that only
carries paths — the header is the ground truth.

Laws (enforced; finding => exit 1):
  T1  manifest shape: object with audit{}+thumbs[], aliases
      thumbnails/items/entries/cards, a top-level array, or a JSONL stream
      ('#' comments, blank lines; an {"audit": ...} line merges config).
  T2  each thumb needs a non-empty string id and src; ids are unique;
      src is a relative path (no absolute, no parent escape at load time).
  T3  thumb (and full_src when declared) resolves under --site-root to a
      readable file.
  T4  the file's header decodes to pixel dimensions for a supported format
      (png/gif/jpeg/webp/avif/heif, or the --formats allowlist).
  T5  declared width/height (when present) must EQUAL the probed header.
  T6  oversupply: probed width > display_width * pixel_ratio (default 2.0,
      the 2x-density ceiling) => wasted bytes in the gallery grid.
  T7  undersupply: probed width < display_width => upscaled, blurry thumb.
  T8  file bytes > max_bytes budget (per-thumb max_bytes > audit default,
      default 200000 — a 12-thumb row at cap stays under ~2.4 MB).
  T9  declared bytes (when present) must EQUAL the actual file size.
  T10 aspect fidelity: when full_src is declared and readable, the thumb's
      aspect must match the full image's within --tolerance (default 1%);
      a 16:9 full cropped to a 1:1 thumb without intent is a finding.

Advisories (exit 0 unless --strict-advisories):
  A1  PNG/GIF thumb at/over 50 KB should be webp/avif (gallery rows are
      the classic byte sink on portfolio sites).
  A2  no display_width declared: oversupply/undersupply cannot be judged.

CLI contract (shared with the tools/ CLI family):
  gallery_thumb_audit_cli.py MANIFEST [opts]   -> 0 clean / 1 findings / 2 input
  '-' reads the manifest from stdin; --site-root defaults to the manifest's
  directory; --json (machine envelope, exclusive of --markdown) /
  --markdown / default text; --out PATH (refuses ZWork/Probate archives);
  --check re-probes every file and INDEPENDENTLY recomputes T5/T6/T7/T8/T9/T10
  verdicts — a published report that disagrees with the bytes on disk exits 2;
  --demo-fixture DIR writes a runnable passing fixture; --version prints the
  schema banner. Pure stdlib, no network; tests are offline, tmp_path-only.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import img_grid_chk as G  # noqa: E402  (sibling module; probes + builders)

SCHEMA = "l3-portfolio/gallery-thumb-audit/v1"
VERSION = "1.0.0"
DEFAULT_PIXEL_RATIO = 2.0        # 2x density ceiling (web.dev easy-high-dpi)
DEFAULT_MAX_BYTES = 200_000      # per-thumb byte budget
DEFAULT_TOLERANCE = 0.01         # thumb-vs-full relative aspect deviation
ADVISORY_PNG_KB = 50_000         # A1 floor for PNG/GIF thumbs
THUMB_ALIASES = ("thumbs", "thumbnails", "items", "entries", "cards")


# ---------------------------------------------------------------- ingest

class ThumbError(G.InputError):
    """Manifest/validation failure -> exit 2 (subclass of the shared error)."""


def _pos_int(v, name):
    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
        raise ThumbError(f"{name} must be a positive integer, got {v!r}")
    return v


def _ratio(v, name):
    if isinstance(v, bool) or not isinstance(v, (int, float)) \
            or not math.isfinite(v) or v < 1 or v > 10:
        raise ThumbError(f"{name} must be a finite number in [1, 10], got {v!r}")
    return float(v)


def _parse_jsonl(text: str):
    """JSONL stream: thumb objects per line; '#' comments; an
    {"audit": ...} line merges config; an alias line extends the list."""
    cfg, thumbs = {}, []
    had = False
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        had = True
        try:
            obj = json.loads(s)
        except json.JSONDecodeError as e:
            raise ThumbError(f"jsonl line {i} is not valid JSON: {e}") \
                from None
        if not isinstance(obj, dict):
            raise ThumbError(f"jsonl line {i}: object required")
        if "audit" in obj:
            if not isinstance(obj["audit"], dict):
                raise ThumbError("audit config must be an object")
            cfg.update(obj["audit"])
        for key in THUMB_ALIASES:
            if key in obj:
                if not isinstance(obj[key], list):
                    raise ThumbError(f"{key} must be a list")
                thumbs.extend(obj[key])
        if not any(k in obj for k in ("audit",) + THUMB_ALIASES):
            thumbs.append(obj)
    if not had:
        raise ThumbError("manifest is empty")
    return cfg, thumbs


def load_manifest(text: str):
    """Return (audit_cfg: dict, thumbs: list) or raise ThumbError. Law T1."""
    if not text or not text.strip():
        raise ThumbError("manifest is empty")
    cfg, thumbs = {}, None
    stripped = text.strip()
    if stripped.startswith("["):
        try:
            doc = json.loads(stripped)
        except json.JSONDecodeError as e:
            raise ThumbError(f"manifest is not valid JSON: {e}") from None
        if not isinstance(doc, list):
            raise ThumbError("top-level array required")
        thumbs = doc
    elif stripped.startswith("{"):
        try:
            doc = json.loads(stripped)
        except json.JSONDecodeError:
            doc = None
        if isinstance(doc, dict):
            raw = doc.get("audit") or {}
            if not isinstance(raw, dict):
                raise ThumbError("audit config must be an object")
            cfg = raw
            for key in THUMB_ALIASES:
                if key in doc:
                    thumbs = doc[key]
                    break
            else:
                raise ThumbError(
                    "manifest object needs one of: " + ", ".join(THUMB_ALIASES))
        else:
            # not a single JSON document -> JSONL stream (T1)
            cfg, thumbs = _parse_jsonl(text)
    else:
        # JSONL that starts with a comment line, or free text (errors)
        cfg, thumbs = _parse_jsonl(text)
    if not isinstance(thumbs, list):
        raise ThumbError("thumbs must be a list")
    if not thumbs:
        raise ThumbError("manifest declares zero thumbnails")
    return normalize_cfg(cfg), normalize_thumbs(thumbs)


def normalize_cfg(cfg: dict) -> dict:
    out = {"pixel_ratio": DEFAULT_PIXEL_RATIO, "max_bytes": DEFAULT_MAX_BYTES,
           "tolerance": DEFAULT_TOLERANCE, "formats": None}
    for key in THUMB_ALIASES:
        cfg.pop(key, None)
    for k, v in cfg.items():
        if k == "pixel_ratio":
            out["pixel_ratio"] = _ratio(v, "audit.pixel_ratio")
        elif k == "max_bytes":
            out["max_bytes"] = _pos_int(v, "audit.max_bytes")
        elif k == "tolerance":
            if isinstance(v, bool) or not isinstance(v, (int, float)) \
                    or not math.isfinite(v) or v < 0 or v > 0.5:
                raise ThumbError(f"audit.tolerance must be in [0, 0.5], "
                                 f"got {v!r}")
            out["tolerance"] = float(v)
        elif k == "formats":
            if v is None:  # published reports serialize the default as null
                out["formats"] = None
            elif not isinstance(v, list) or not all(
                    isinstance(x, str) and x.lower() in G.SUPPORTED_FORMATS
                    for x in v):
                raise ThumbError("audit.formats must be a list of: "
                                 + ", ".join(G.SUPPORTED_FORMATS))
            else:
                out["formats"] = [x.lower() for x in v]
        else:
            raise ThumbError(f"unknown audit key {k!r}")
    return out


def normalize_thumbs(thumbs: list) -> list:
    seen = set()
    out = []
    for i, t in enumerate(thumbs, 1):
        if not isinstance(t, dict):
            raise ThumbError(f"thumb {i} must be an object, got "
                             f"{type(t).__name__}")
        tid = t.get("id")
        src = t.get("src") or t.get("thumb") or t.get("file")
        if not isinstance(tid, str) or not tid.strip():
            raise ThumbError(f"thumb {i} needs a non-empty string id")
        if not isinstance(src, str) or not src.strip():
            raise ThumbError(f"thumb {tid!r} needs a non-empty src")
        tid, src = tid.strip(), src.strip()
        if src.startswith("/") or os.path.isabs(src):
            raise ThumbError(f"thumb {tid!r}: src must be relative, got {src!r}")
        if ".." in Path(src).parts:
            raise ThumbError(f"thumb {tid!r}: src may not escape with '..'")
        if tid in seen:
            raise ThumbError(f"duplicate thumb id {tid!r}")
        seen.add(tid)
        row = {"id": tid, "src": src, "display_width": None, "full_src": None,
               "max_bytes": None, "width": None, "height": None,
               "bytes": None, "line": i}
        dw = t.get("display_width")
        if dw is None:
            dsz = t.get("display_size")
            if isinstance(dsz, dict):
                dw = dsz.get("width")
            elif isinstance(dsz, (list, tuple)) and dsz:
                dw = dsz[0]
        if dw is None:
            dw = t.get("slot_width")
        if dw is not None:
            row["display_width"] = _pos_int(dw, f"thumb {tid} display_width")
        fs = t.get("full_src") or t.get("full")
        if fs is not None:
            if not isinstance(fs, str) or not fs.strip():
                raise ThumbError(f"thumb {tid}: full_src must be a string")
            if fs.startswith("/"):
                raise ThumbError(f"thumb {tid}: full_src must be relative")
            row["full_src"] = fs.strip()
        mb = t.get("max_bytes")
        if mb is not None:
            row["max_bytes"] = _pos_int(mb, f"thumb {tid} max_bytes")
        for k in ("width", "height"):
            if t.get(k) is not None:
                row[k] = _pos_int(t[k], f"thumb {tid} {k}")
        if t.get("bytes") is not None:
            b = t["bytes"]
            if isinstance(b, bool) or not isinstance(b, int) or b < 0:
                raise ThumbError(f"thumb {tid} bytes must be a non-negative "
                                 f"integer")
            row["bytes"] = b
        for k in t:
            if k not in ("id", "src", "thumb", "file", "display_width",
                         "display_size", "slot_width", "full_src", "full",
                         "max_bytes", "width", "height", "bytes", "line"):
                raise ThumbError(f"thumb {tid}: unknown key {k!r}")
        out.append(row)
    return out


# ---------------------------------------------------------------- judge

def _resolve(root: Path, rel: str):
    """root/rel resolved, or None when it escapes the site root."""
    try:
        rp = (root / rel).resolve()
        rp.relative_to(root.resolve())
    except (ValueError, OSError):
        return None
    return rp


def judge(cfg: dict, thumbs: list, root: Path):
    """Return (findings, advisories, census). Pure of printing. Laws T3-T10."""
    findings, advisories, census = [], [], []

    def fin(law, t, msg, **extra):
        row = {"law": law, "thumb": t["id"], "message": msg}
        row.update(extra)
        findings.append(row)

    def adv(law, t, msg):
        advisories.append({"law": law, "thumb": t["id"], "message": msg})

    for t in thumbs:
        rec = {"id": t["id"], "src": t["src"], "exists": False, "kind": None,
               "width": None, "height": None, "bytes": None,
               "display_width": t["display_width"], "cap_width": None,
               "waste_pct": None, "aspect": None, "full_src": t["full_src"],
               "full_aspect": None, "budget": None, "laws": []}
        budget = t["max_bytes"] if t["max_bytes"] is not None \
            else cfg["max_bytes"]
        rec["budget"] = budget
        p = _resolve(root, t["src"])
        if p is None or not p.is_file():
            fin("T3", t, f"src not found under site root: {t['src']}")
            rec["laws"].append("T3")
            census.append(rec)
            continue
        try:
            data = p.read_bytes()
        except OSError as e:
            fin("T3", t, f"unreadable: {e}")
            rec["laws"].append("T3")
            census.append(rec)
            continue
        rec["exists"] = True
        n = len(data)
        rec["bytes"] = n
        dims = G.header_dims(data)
        if dims is None:
            fin("T4", t, "no pixel dimensions found in the file header")
            rec["laws"].append("T4")
            census.append(rec)
            continue
        w, h, kind = dims
        rec["kind"], rec["width"], rec["height"] = kind, w, h
        rec["aspect"] = w / h
        if cfg["formats"] and kind not in cfg["formats"]:
            fin("T4", t, f"format {kind!r} not in the audit allowlist "
                         f"{cfg['formats']}")
            rec["laws"].append("T4")
        # T5 declared dims must equal the probe
        if t["width"] is not None and t["width"] != w:
            fin("T5", t, f"declared width {t['width']} != probed {w}",
                declared=t["width"], probed=w)
            rec["laws"].append("T5")
        if t["height"] is not None and t["height"] != h:
            fin("T5", t, f"declared height {t['height']} != probed {h}",
                declared=t["height"], probed=h)
            rec["laws"].append("T5")
        # T9 declared bytes must equal actual size
        if t["bytes"] is not None and t["bytes"] != n:
            fin("T9", t, f"declared bytes {t['bytes']} != actual {n}",
                declared=t["bytes"], actual=n)
            rec["laws"].append("T9")
        # T6 / T7 vs display slot * pixel ratio
        dw = t["display_width"]
        if dw is None:
            adv("A2", t, "no display_width: oversupply/undersupply not judged")
            rec["laws"].append("A2")
        else:
            cap = int(round(dw * cfg["pixel_ratio"]))
            rec["cap_width"] = cap
            if w > cap:
                rec["waste_pct"] = round((w / cap - 1) * 100, 1)
                fin("T6", t, f"thumb is {w}px wide; slot {dw}px x pixel_ratio "
                             f"{cfg['pixel_ratio']:g} = {cap}px ceiling "
                             f"(+{rec['waste_pct']}% width oversupply)",
                    probed=w, ceiling=cap)
                rec["laws"].append("T6")
            elif w < dw:
                fin("T7", t, f"thumb is {w}px wide; slot renders {dw}px "
                             f"(upscaled, blurry)", probed=w, need=dw)
                rec["laws"].append("T7")
        # T8 byte budget
        if budget is not None and n > budget:
            fin("T8", t, f"{n} bytes exceeds the {budget}-byte thumb budget",
                actual=n, budget=budget)
            rec["laws"].append("T8")
        # T10 thumb-vs-full aspect fidelity
        if t["full_src"]:
            fp = _resolve(root, t["full_src"])
            fdata = fp.read_bytes() if fp is not None and fp.is_file() else None
            fdims = G.header_dims(fdata) if fdata else None
            if fdata is None:
                fin("T3", t, f"full_src not found: {t['full_src']}")
                rec["laws"].append("T3")
            elif fdims is None:
                fin("T4", t, f"full_src has no decodable header: "
                             f"{t['full_src']}")
                rec["laws"].append("T4")
            else:
                fa = fdims[0] / fdims[1]
                rec["full_aspect"] = fa
                dev = abs(rec["aspect"] - fa) / fa
                if dev > cfg["tolerance"]:
                    fin("T10", t, f"thumb aspect {rec['aspect']:.4f} deviates "
                                  f"{dev * 100:.2f}% from full image aspect "
                                  f"{fa:.4f} (tolerance "
                                  f"{cfg['tolerance'] * 100:.2f}%)",
                        dev=round(dev, 5))
                    rec["laws"].append("T10")
        # A1 format advisory
        if kind in ("png", "gif") and n >= ADVISORY_PNG_KB:
            adv("A1", t, f"{kind} thumb is {n} bytes; webp/avif would cut the "
                         f"gallery row weight")
            rec["laws"].append("A1")
        census.append(rec)
    return findings, advisories, census


# ---------------------------------------------------------------- audit

def audit(cfg, thumbs, root, findings, census):
    """--check: re-probe and recompute T5/T6/T7/T8/T9/T10 independently."""
    integrity = []
    by_id = {r["id"]: r for r in census}
    expect = {"T5": [], "T6": [], "T7": [], "T8": [], "T9": [], "T10": []}
    for t in thumbs:
        rec = by_id[t["id"]]
        p = _resolve(root, t["src"])
        if p is None or not p.is_file():
            continue
        try:
            data = p.read_bytes()
        except OSError:
            continue
        dims = G.header_dims(data)
        n = len(data)
        if dims is not None:
            w, h, _ = dims
            if rec["width"] != w or rec["height"] != h or rec["bytes"] != n:
                integrity.append(
                    f"census drift for {t['id']}: published "
                    f"{rec['width']}x{rec['height']}/{rec['bytes']}B vs "
                    f"re-probed {w}x{h}/{n}B")
                continue
            if t["width"] is not None and t["width"] != w:
                expect["T5"].append(t["id"])
            if t["height"] is not None and t["height"] != h:
                expect["T5"].append(t["id"])
            if t["bytes"] is not None and t["bytes"] != n:
                expect["T9"].append(t["id"])
            dw = t["display_width"]
            if dw is not None:
                cap = int(round(dw * cfg["pixel_ratio"]))
                if w > cap:
                    expect["T6"].append(t["id"])
                elif w < dw:
                    expect["T7"].append(t["id"])
            budget = t["max_bytes"] if t["max_bytes"] is not None \
                else cfg["max_bytes"]
            if budget is not None and n > budget:
                expect["T8"].append(t["id"])
            if t["full_src"]:
                fp = _resolve(root, t["full_src"])
                fdata = fp.read_bytes() if fp is not None and fp.is_file() \
                    else None
                fdims = G.header_dims(fdata) if fdata else None
                if fdims is not None:
                    fa = fdims[0] / fdims[1]
                    if abs(w / h - fa) / fa > cfg["tolerance"]:
                        expect["T10"].append(t["id"])
    got = {law: sorted(f["thumb"] for f in findings if f["law"] == law)
           for law in expect}
    for law in expect:
        if got[law] != sorted(expect[law]):
            integrity.append(
                f"{law} verdict drift: published {got[law]} vs recomputed "
                f"{sorted(expect[law])}")
    return integrity


def _diff_published(report: dict, findings: list, census: list) -> list:
    """Compare published findings/census against freshly-computed ones."""
    problems = []
    pub = sorted((f["law"], f["thumb"]) for f in report.get("findings") or [])
    now = sorted((f["law"], f["thumb"]) for f in findings)
    if pub != now:
        problems.append(f"findings drift: published {pub} vs current {now}")
    pub_c = {r["id"]: r for r in report.get("census") or []}
    now_ids = {r["id"] for r in census}
    for r in census:
        q = pub_c.get(r["id"])
        if q is None:
            problems.append(f"census missing thumb {r['id']!r}")
            continue
        if (q.get("width"), q.get("height"), q.get("bytes"), q.get("kind")) \
                != (r["width"], r["height"], r["bytes"], r["kind"]):
            problems.append(
                f"census stale for {r['id']}: published "
                f"{q.get('width')}x{q.get('height')}/"
                f"{q.get('bytes')}B/{q.get('kind')} vs current "
                f"{r['width']}x{r['height']}/{r['bytes']}B/{r['kind']}")
    for tid in pub_c:
        if tid not in now_ids:
            problems.append(f"census thumb {tid!r} absent from current input")
    return problems


def _as_report(text: str):
    """Return the payload dict when TEXT is a published JSON report from
    this tool, else None."""
    try:
        obj = json.loads(text)
    except ValueError:
        return None
    if isinstance(obj, dict) and obj.get("schema") == SCHEMA \
            and isinstance(obj.get("census"), list) \
            and isinstance(obj.get("thumbs"), list):
        return obj
    return None


def verify_report(report: dict, root: Path):
    """Published-report check: normalize, re-judge, diff. Returns
    (problems, findings, census)."""
    cfg = normalize_cfg(dict(report.get("audit") or {}))
    thumbs = normalize_thumbs(list(report.get("thumbs") or []))
    findings, _, census = judge(cfg, thumbs, root)
    return _diff_published(report, findings, census), findings, census


# ---------------------------------------------------------------- render

def render(payload: dict, fmt: str) -> str:
    f, a = payload["findings"], payload["advisories"]
    if fmt == "json":
        return json.dumps(payload, allow_nan=False)
    if fmt == "markdown":
        L = ["# Gallery thumbnail size audit", ""]
        cfg = payload["audit"]
        L.append(f"- manifest: `{payload['manifest']}`")
        L.append(f"- thumbs: {len(payload['census'])} · findings: {len(f)} · "
                 f"advisories: {len(a)}")
        L.append(f"- pixel_ratio: {cfg['pixel_ratio']:g} · max_bytes: "
                 f"{cfg['max_bytes']} · tolerance: {cfg['tolerance'] * 100:.2f}%")
        L.append("")
        L.append("| id | dims | kind | slot x dpr | cap | bytes | budget | laws |")
        L.append("|---|---|---|---|---|---|---|---|")
        for r in payload["census"]:
            dims = f"{r['width']}x{r['height']}" if r["width"] else "—"
            slot = r["display_width"] if r["display_width"] else "—"
            cap = r["cap_width"] if r["cap_width"] else "—"
            waste = f" (+{r['waste_pct']}%)" if r.get("waste_pct") else ""
            L.append(f"| {r['id']} | {dims}{waste} | {r['kind'] or '—'} | "
                     f"{slot} | {cap} | {r['bytes'] if r['bytes'] is not None else '—'} | "
                     f"{r['budget']} | {', '.join(r['laws']) or 'ok'} |")
        if f:
            L += ["", "## Findings", ""]
            L += [f"- **{x['law']}** `{x['thumb']}`: {x['message']}" for x in f]
        if a:
            L += ["", "## Advisories", ""]
            L += [f"- {x['law']} `{x['thumb']}`: {x['message']}" for x in a]
        return "\n".join(L) + "\n"
    # text
    L = [f"gallery-thumb-audit: {len(payload['census'])} thumbs, "
         f"{len(f)} findings, {len(a)} advisories"]
    for x in f:
        L.append(f"  FAIL {x['law']} {x['thumb']}: {x['message']}")
    for x in a:
        L.append(f"  note {x['law']} {x['thumb']}: {x['message']}")
    for m in payload.get("audit_integrity") or []:
        L.append(f"  CHECK {m}")
    if payload.get("check_ok"):
        L.append("  audit: RECOMPUTED OK")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- demo

def write_demo(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "thumbs").mkdir(exist_ok=True)
    (directory / "thumbs" / "hero.png").write_bytes(G.make_png(400, 300))
    (directory / "thumbs" / "wide.png").write_bytes(G.make_png(320, 240))
    (directory / "thumbs" / "square.png").write_bytes(G.make_png(400, 400))
    (directory / "full.png").write_bytes(G.make_png(1200, 900))
    (directory / "squarefull.png").write_bytes(G.make_png(800, 800))
    mf = directory / "gallery.json"
    mf.write_text(json.dumps({
        "audit": {"pixel_ratio": 2, "max_bytes": 200000},
        "thumbs": [
            {"id": "hero", "src": "thumbs/hero.png", "display_width": 200,
             "width": 400, "height": 300, "full_src": "full.png"},
            {"id": "wide", "src": "thumbs/wide.png", "display_width": 160,
             "full_src": "full.png"},
            {"id": "square", "src": "thumbs/square.png", "display_width": 200,
             "full_src": "squarefull.png"},
        ],
    }, indent=2) + "\n")
    return mf


# ---------------------------------------------------------------- output

def _check_out_path(p: Path):
    G._check_protected(p)


def build_parser():
    ap = argparse.ArgumentParser(
        prog="gallery_thumb_audit_cli.py",
        description="Audit gallery manifest thumbnail dimensions and byte "
                    "budgets against real image headers.")
    ap.add_argument("manifest", nargs="?",
                    help="JSON/JSONL manifest path, or '-' for stdin")
    ap.add_argument("--site-root", default=None,
                    help="resolve src paths here (default: manifest dir)")
    ap.add_argument("--pixel-ratio", type=float, default=None,
                    help="density ceiling multiplier (default 2)")
    ap.add_argument("--max-bytes", type=int, default=None,
                    help="per-thumb byte budget (default 200000)")
    ap.add_argument("--tolerance", type=float, default=None,
                    help="thumb-vs-full aspect deviation tolerance "
                         "(default 0.01)")
    ap.add_argument("--formats", default=None,
                    help="comma-separated format allowlist")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="promote A1/A2 to findings")
    ap.add_argument("--check", action="store_true",
                    help="re-probe and recompute verdicts; rc 2 on drift")
    ap.add_argument("--json", action="store_true", help="machine envelope")
    ap.add_argument("--markdown", action="store_true", help="markdown report")
    ap.add_argument("--out", default=None, help="write report to PATH")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress incidental stdout (never a requested format)")
    ap.add_argument("--demo-fixture", metavar="DIR",
                    help="write a runnable passing fixture into DIR")
    ap.add_argument("--version", action="store_true")
    return ap


def run(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.version:
        return 0, json.dumps({"schema": SCHEMA, "version": VERSION,
                              "pixel_ratio": DEFAULT_PIXEL_RATIO,
                              "max_bytes": DEFAULT_MAX_BYTES,
                              "tolerance": DEFAULT_TOLERANCE},
                             allow_nan=False)
    if args.demo_fixture:
        mf = write_demo(Path(args.demo_fixture))
        return 0, f"demo fixture written: {mf} + 3 thumbs + 2 fulls\n"
    if args.json and args.markdown:
        raise ThumbError("--json and --markdown are mutually exclusive")
    if args.manifest is None:
        raise ThumbError("manifest path (or '-') required")
    if args.manifest == "-":
        text = sys.stdin.read()
        name = "<stdin>"
        default_root = Path.cwd()
    else:
        p = Path(args.manifest)
        if not p.is_file():
            raise ThumbError(f"manifest not found: {args.manifest}")
        _check_out_path(p)  # reading protected archives is also refused
        text = p.read_text(encoding="utf-8")
        name = str(p)
        default_root = p.resolve().parent
    root = Path(args.site_root) if args.site_root else default_root
    report = _as_report(text)
    if report is not None and args.check:
        # published-report freshness check against the current bytes
        problems, _, _ = verify_report(report, root)
        payload = dict(report)
        payload["check_ok"] = not problems
        if problems:
            payload["audit_integrity"] = problems
        rc = 2 if problems else (1 if report.get("findings") else 0)
    else:
        if report is not None:
            # a report as plain input: audit its embedded thumbs freshly
            cfg = normalize_cfg(dict(report.get("audit") or {}))
            thumbs = normalize_thumbs(list(report.get("thumbs") or []))
        else:
            cfg, thumbs = load_manifest(text)
        # CLI overrides win over the manifest config
        if args.pixel_ratio is not None:
            cfg["pixel_ratio"] = _ratio(args.pixel_ratio, "--pixel-ratio")
        if args.max_bytes is not None:
            cfg["max_bytes"] = _pos_int(args.max_bytes, "--max-bytes")
        if args.tolerance is not None:
            if not math.isfinite(args.tolerance) or \
                    not 0 <= args.tolerance <= 0.5:
                raise ThumbError("--tolerance must be in [0, 0.5]")
            cfg["tolerance"] = args.tolerance
        if args.formats is not None:
            items = [x.strip().lower()
                     for x in args.formats.split(",") if x.strip()]
            bad = [x for x in items if x not in G.SUPPORTED_FORMATS]
            if bad:
                raise ThumbError("unsupported format(s): " + ", ".join(bad))
            cfg["formats"] = items
        findings, advisories, census = judge(cfg, thumbs, root)
        payload = {"schema": SCHEMA, "version": VERSION, "manifest": name,
                   "audit": cfg, "thumbs": thumbs, "findings": findings,
                   "advisories": advisories, "census": census,
                   "counts": {"thumbs": len(census),
                              "findings": len(findings),
                              "advisories": len(advisories)}}
        rc = 1 if findings else 0
        if args.strict_advisories and advisories:
            payload["findings"] = findings + [
                {"law": a["law"], "thumb": a["thumb"],
                 "message": a["message"], "promoted": True}
                for a in advisories]
            payload["counts"]["findings"] = len(payload["findings"])
            rc = 1
        if args.check:
            integrity = audit(cfg, thumbs, root, findings, census)
            payload["check_ok"] = not integrity
            if integrity:
                payload["audit_integrity"] = integrity
                rc = 2
    fmt = "json" if args.json else ("markdown" if args.markdown else "text")
    out_text = render(payload, fmt)
    if args.out:
        op = Path(args.out)
        _check_out_path(op)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(out_text, encoding="utf-8")
        print(f"report: {op}", file=sys.stderr)
        return rc, ""
    if args.quiet and not (args.json or args.markdown):
        return rc, ""
    return rc, out_text


def main(argv=None):
    try:
        rc, text = run(argv)
    except (ThumbError, G.InputError) as e:
        # G.InputError: the protected-archive guard raises the base class
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 2
    if text:
        print(text, end="" if text.endswith("\n") else "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
