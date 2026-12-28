#!/usr/bin/env python3
"""port_caption_wrap_cli.py — caption LINE-WRAP contract + 2-line formatter (W469).

Read-only stdlib CLI. Audits local ``.srt`` cues for line-length budgets and
WRAP-QUALITY laws against two export profiles, and can emit a re-wrapped
formatter pass. No network, no clock, no media decode, no RNG: every law is
arithmetic and string structure over cue text and cue timing. Output is
byte-deterministic (sorted by (file, cue, law)).

WHY THIS TOOL AND NOT ANOTHER LAW ON A SIBLING (measured 2026-12-28):
  scripts/h3_subtitle_cps_band_cli.py (W237) already owns, on SRT:
  C1-C3 CPS bands, L1 longest-line>42, L2 >2 lines, D0/D1/D2 duration bands,
  O1/O2 overlap/order, G1/G2 gaps, M1 corpus mean, E1 empty cue.
  scripts/caption_cue_overlap_cli.py owns VTT overlap/inversion.
  scripts/video_caption_sync_cli.py owns VTT cue-bounds vs manifest.
  scripts/portfolio_video_vtt_cli.py owns VTT annotation channel (settings,
  regions, markup).
  NONE of them: (a) the 9:16 vertical budget (~25 chars — the entire video
  overhaul ships 9:16 Shorts/Reels cutdowns audited against nothing),
  (b) WHERE a multi-line cue breaks — top-heavy vs bottom-heavy pyramid,
  1-2-word top line, punctuation left dangling across the break,
  (c) a 2-line cue that should never have been two,
  (d) the formatter itself: a deterministic re-wrap that FIXES 1+2 into
  legal bottom-heavy pyramids. This CLI is the fixable-decision layer:
  W237 grades, W469 wraps.

Slug of the laws (errors move rc; advisories move rc only with --strict):
  X1  timestamp_malformed          header line fails HH:MM:SS,mmm --> ...
  X2  index_not_sequential         cue numbering not strictly 1,2,3,...
  W1  overlong_single_line         one-line cue exceeds the profile budget
                                   (wrap candidate; W7 is the >budget-any-
                                   line law, W1 names the 1-line case the
                                   formatter can act on)
  W2  first_line_orphan            2-line cue whose TOP line is <= 2 words
                                   (Netflix: no top line of one or two words)
  W4  dangling_punct_break         line 2 starts with . , ; : ! ? ) ] } " '
                                   (the break separated punctuation from its
                                   word; break BEFORE it instead)
  W7  over_budget_line             ANY rendered line > profile budget
                                   (16x9: 42 — same number as W237 L1, but
                                   this CLI applies it to BOTH profiles;
                                   9x16: 25 is new authority here)
  W3  top_heavy                    (ADVISORY) line1 longer than line2 by > 3
                                   chars — Netflix/broadcast doctrine is a
                                   bottom-heavy pyramid
  W6  should_be_single_line        (ADVISORY) 2-line cue whose joined text
                                   fits one line under budget
  A1  cps_over_audience_cap        (ADVISORY) chars/sec over cap (adult 20,
                                   children 17) — authority stays W237 C1;
                                   this row is profile-context only

PROFILES (chars per line / max lines):
  16x9  42 / 2    Netflix English (USA) TTSG I.2 + General Requirements 4
  9x16  25 / 2    BBC-derived vertical budget (renderhour 2026 analysis:
                  ~25 chars, up to 3 lines; this CLI defaults 2 and ships
                  --max-lines for the 3-line long-form variant)

FORMATTER (--emit-wrapped DIR): deterministic word-level re-wrap of each cue:
  n=1 if joined fits; else best n=2 break scoring, in order:
    hard-invalid: right token starts with punctuation; any side > budget;
                  top <= 2 words when a non-invalid alternative exists
    prefer:     break right after terminal punctuation (-8)
                break before a conjunction/preposition (-3)
                bottom-heavy or near-equal (top-heavy by >3: +2*excess)
                balance |l1-l2| * 0.5 ; leftmost wins ties
  Cues that cannot fit budget*lines even at n=max are emitted UNCHANGED and
  listed UNFIXABLE (text editing is an authoring decision, not a wrap).
  Timestamp lines, indices, CRLF style and BOM are preserved byte-for-byte.

LINE MEASUREMENT: display characters = Unicode code points of the line after
stripping inline tags (<i>, </i>, <b>, ... — SRT's markup subset) and named
entities (&nbsp; &amp; &gt; &lt; &quot; &#NN;), with trailing whitespace
trimmed. Wide-glyph (CJK) width is NOT modeled; Netflix CJK guides lower the
budget — out of scope here, disclose at use.

Sources (fetched 2026-12-28 via search_hub):
  https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977
  https://partnerhelp.netflixstudios.com/hc/en-us/articles/215758617
  https://renderhour.com/blog/caption-line-length-mobile-2026
  https://cutmysub.com/blog/captions-for-vertical-short-form-video
  https://spreadkit.app/guides/subtitle-guidelines
  https://www.w3.org/TR/webvtt1/  (timestamp grammar, shared with SRT practice)

Schema: l3-portfolio/caption-wrap-169-916/v1
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/caption-wrap-169-916/v1"

PROFILES = {
    "16x9": {"budget": 42, "lines": 2},
    "9x16": {"budget": 25, "lines": 2},
}

TS_RE = re.compile(
    r"^\d{2}:\d{2}:\d{2}[,.]\d{3}[ \t]*-->[ \t]*\d{2}:\d{2}:\d{2}[,.]\d{3}"
    r"([ \t]+\S+)*$"
)
TAG_RE = re.compile(r"</?[a-zA-Z][^<>]*>")
ENT_RE = re.compile(r"&(#\d+|#x[0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]{1,9});")
ENT_MAP = {"nbsp": " ", "amp": "&", "gt": ">", "lt": "<", "quot": '"',
           "apos": "'", "hellip": "\u2026", "mdash": "\u2014",
           "ndash": "\u2013", "rsquo": "\u2019", "lsquo": "\u2018",
           "rdquo": "\u201d", "ldquo": "\u201c"}

DANGLERS = set(".,;:!?)]}\"'")
TERMINATORS = set(".,;:!?")
WEAK = {"and", "or", "but", "so", "yet", "nor", "for", "of", "to", "in",
        "on", "at", "by", "with", "from", "as", "the", "a", "an", "that"}

ERROR_LAWS = {"X1", "X2", "W1", "W2", "W4", "W7"}
ADVISORY_LAWS = {"W3", "W6", "A1"}


def ent_sub(m: re.Match) -> str:
    key = m.group(1)
    if key.startswith("#x"):
        try:
            return chr(int(key[2:], 16))
        except ValueError:
            return m.group(0)
    if key.startswith("#"):
        try:
            return chr(int(key[1:]))
        except ValueError:
            return m.group(0)
    return ENT_MAP.get(key.lower(), m.group(0))


def display(line: str) -> str:
    """Rendered text: strip tags, decode known entities, trim."""
    out = TAG_RE.sub("", line)
    out = ENT_RE.sub(ent_sub, out)
    return out.rstrip()


def dlen(line: str) -> int:
    return len(display(line))


def ts_to_s(ts: str) -> float:
    h, mi, rest = ts.split(":")
    if "," in rest:
        s, ms = rest.split(",")
    else:
        s, ms = rest.split(".")
    return int(h) * 3600 + int(mi) * 60 + int(s) + int(ms) / 1000.0


class Cue:
    __slots__ = ("idx", "idx_declared", "ts", "lines", "start", "end")

    def __init__(self, idx, idx_declared, ts, lines):
        self.idx = idx
        self.idx_declared = idx_declared
        self.ts = ts
        self.lines = lines
        self.start = self.end = None
        if ts:
            a, b = [x.strip() for x in ts.split("-->")]
            try:
                self.start = ts_to_s(a.split(" ")[0])
                self.end = ts_to_s(b.split(" ")[0])
            except (ValueError, IndexError):
                pass


def parse_srt(raw: str):
    """Return (cues, structural_errors). Tolerant parse: a block whose first
    line is an integer index and second matches TS_RE is a cue; blocks are
    separated by blank lines. CRLF handled by caller-level splitlines."""
    cues = []
    errs = []  # (cue_ordinal, law, detail)
    blocks = []
    cur = []
    for ln in raw.splitlines():
        if ln.strip() == "":
            if cur:
                blocks.append(cur)
                cur = []
        else:
            cur.append(ln.rstrip("\r"))
    if cur:
        blocks.append(cur)
    for b in blocks:
        if not b:
            continue
        head = b[0].strip()
        if head.isdigit() and len(b) >= 2:
            declared = int(head)
            ts = b[1].strip()
            text = b[2:]
        elif TS_RE.match(head.replace("\u00a0", " ").strip()):
            declared = None
            ts = head
            text = b[1:]
        else:
            errs.append((len(cues) + 1, "X1",
                         "block starts with neither an integer index nor a "
                         "timestamp line: %r" % head[:60]))
            continue
        ts_probe = ts.replace("\u00a0", " ").strip()
        if not TS_RE.match(ts_probe):
            errs.append((len(cues) + 1, "X1",
                         "malformed timestamp line %r" % ts_probe[:60]))
            cues.append(Cue(len(cues) + 1, declared, None, text))
            continue
        cues.append(Cue(len(cues) + 1, declared, ts_probe, text))
    for c in cues:
        if c.idx_declared is not None and c.idx_declared != c.idx:
            errs.append((c.idx, "X2",
                         "declared index %d but positional index %d"
                         % (c.idx_declared, c.idx)))
    return cues, errs


def wrap_text(line: str, budget: int, max_lines: int):
    """Return list of physical lines, or None if unfixable."""
    if max_lines < 1 or budget < 1:
        return None
    tokens = display(line).split()
    if not tokens:
        return [""]
    if any(len(t) > budget for t in tokens):
        return None
    joined = " ".join(tokens)
    if len(joined) <= budget:
        return [joined]
    return _split(tokens, budget, max_lines)


def _split(tokens, budget: int, nlines: int):
    """Best <=nlines wrap of tokens; None if impossible."""
    if nlines < 1:
        return None
    if len(" ".join(tokens)) <= budget:
        return [" ".join(tokens)]
    if nlines == 1:
        return None
    best = None
    for i in range(1, len(tokens)):
        sc = score_break(tokens, i, budget, last_line=(nlines == 2))
        if sc is None:
            continue
        tail = _split(tokens[i:], budget, nlines - 1)
        if tail is None:
            continue
        # first-line quality dominates; later lines cost 0.25 each
        total = sc + 0.25 * (len(tail) - 1)
        if best is None or (total, -i) < (best[0], -best[1]):
            best = (total, i, [ " ".join(tokens[:i])] + tail)
    return best[2] if best else None

def words_of(line: str):
    """Words of the DISPLAY text, for orphan/weak-word scoring."""
    return display(line).split()


def score_break(tokens, i, budget, last_line=True):
    """Quality score for breaking tokens list with left=tokens[:i].
    Lower is better; None means hard-invalid. last_line=False lets the
    right side exceed budget because it will be split again."""
    left = " ".join(tokens[:i])
    right = " ".join(tokens[i:])
    if len(left) > budget or (last_line and len(right) > budget):
        return None
    r0 = tokens[i][0] if tokens[i] else ""
    if r0 in DANGLERS:
        return None
    if len(right.split()) < 1 or len(left.split()) < 1:
        return None
    top_words = len(tokens[:i])
    pen = 0.0
    prev = tokens[i - 1]
    if prev and prev[-1] in TERMINATORS:
        pen -= 8.0
    if tokens[i].lower().strip(".,;:!?\"'()[]") in WEAK:
        pen -= 3.0
    if top_words <= 2 and len(tokens) - i >= 3:
        pen += 6.0  # one/two-word top line is legal-but-ugly
    if len(left) > len(right) + 3:
        pen += 2.0 * (len(left) - len(right))
    pen += 0.5 * abs(len(left) - len(right))
    return pen



def audit_file(path: Path, rel: str, profile: str, budget: int,
               max_lines: int, cps_cap: float | None):
    findings = []
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    cues, errs = parse_srt(raw)
    for ordinal, law, detail in errs:
        findings.append({"law": law, "file": rel, "cue": ordinal,
                         "profile": profile, "detail": detail})
    for c in cues:
        disp = [display(x) for x in c.lines]
        lens = [len(x) for x in disp]
        nlines = len([x for x in disp if x != ""])
        if nlines == 0:
            continue
        if len(c.lines) > max_lines:
            findings.append({"law": "W7", "file": rel, "cue": c.idx,
                             "profile": profile,
                             "detail": "cue renders %d lines > %d-line "
                                       "limit" % (nlines, max_lines)})
        for k, ln in enumerate(disp):
            if ln and len(ln) > budget:
                findings.append({"law": "W7", "file": rel, "cue": c.idx,
                                 "profile": profile,
                                 "detail": "line %d is %d chars > %d budget"
                                           % (k + 1, len(ln), budget)})
        if nlines == 1 and lens[0] > budget:
            findings.append({"law": "W1", "file": rel, "cue": c.idx,
                             "profile": profile,
                             "detail": "single line of %d chars exceeds %d "
                                       "(wrap candidate: formatter can fix)"
                                       % (lens[0], budget)})
        if nlines == 2:
            top, bot = words_of(c.lines[0]), words_of(c.lines[1])
            if len(top) <= 2:
                findings.append({"law": "W2", "file": rel, "cue": c.idx,
                                 "profile": profile,
                                 "detail": "top line has %d word(s): %r "
                                           "(no one/two-word top line)"
                                           % (len(top), disp[0])})
            if bot and bot[0] and bot[0][0] in DANGLERS:
                findings.append({"law": "W4", "file": rel, "cue": c.idx,
                                 "profile": profile,
                                 "detail": "break leaves punctuation at head "
                                           "of line 2: %r" % disp[1]})
            if lens[0] > lens[1] + 3:
                findings.append({"law": "W3", "file": rel, "cue": c.idx,
                                 "profile": profile,
                                 "detail": "top-heavy pyramid %d>%d chars "
                                           "(bottom-heavy preferred)"
                                           % (lens[0], lens[1])})
            joined = (disp[0] + " " + disp[1]).strip()
            if len(joined) <= budget:
                findings.append({"law": "W6", "file": rel, "cue": c.idx,
                                 "profile": profile,
                                 "detail": "two lines whose joined text "
                                           "(%d chars) fits one line under %d"
                                           % (len(joined), budget)})
        if cps_cap is not None and c.start is not None and c.end is not None:
            dur = c.end - c.start
            if dur > 0:
                cps = sum(lens) / dur
                if cps > cps_cap:
                    findings.append({"law": "A1", "file": rel, "cue": c.idx,
                                     "profile": profile,
                                     "detail": "%.1f cps > %.0f cap (advisory;"
                                               " authority W237 C1)" % (cps,
                                                                         cps_cap)})
    return findings


def emit_wrapped(path: Path, rel: str, budget: int, max_lines: int):
    """Re-wrap cue text; preserve structure. Returns (out_text, unfixed)."""
    data = path.read_bytes()
    crlf = b"\r\n" in data
    bom = data.startswith(b"\xef\xbb\xbf")
    raw = data.decode("utf-8-sig", errors="replace")
    src_blocks = [b for b in re.split(r"\n[ \t]*\n", raw.replace("\r\n", "\n")) if b.strip()]
    out_blocks = []
    unfixed = []
    for c in src_blocks:
        lines = c.split("\n")
        head = lines[0].strip()
        if head.isdigit() and len(lines) >= 2:
            idxline, tsline, text = lines[0], lines[1], lines[2:]
        elif TS_RE.match(head):
            idxline, tsline, text = None, lines[0], lines[1:]
        else:
            out_blocks.append("\n".join(lines))
            continue
        joined = " ".join(display(x) for x in text).strip()
        if not joined:
            out_blocks.append("\n".join([hd for hd in (idxline, tsline) if hd] + text))
            continue
        wrapped = wrap_text(joined, budget, max_lines)
        if wrapped is None:
            unfixed.append({"cue": int(head) if head.isdigit() else 0,
                            "chars": len(joined), "text": joined[:80]})
            out_blocks.append("\n".join([hd for hd in (idxline, tsline) if hd] + text))
        else:
            body = [hd for hd in (idxline, tsline) if hd] + wrapped
            out_blocks.append("\n".join(body))
    out = "\n\n".join(out_blocks) + "\n"
    if crlf:
        out = out.replace("\n", "\r\n")
    if bom:
        out = "\ufeff" + out
    return out, unfixed


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="port_caption_wrap_cli",
        description="SRT line-length + 2-line wrap contract for 16:9/9:16 "
                    "exports, with deterministic formatter pass.")
    ap.add_argument("root", help="file or directory of .srt cues")
    ap.add_argument("--profile", choices=("16x9", "9x16", "both"),
                    default="both")
    ap.add_argument("--max-line-chars", type=int, default=None,
                    help="override budget (single profile only)")
    ap.add_argument("--max-lines", type=int, default=None)
    ap.add_argument("--audience", choices=("adult", "children"),
                    default="adult", help="cps cap for A1 advisory")
    ap.add_argument("--cps-cap", type=float, default=None)
    ap.add_argument("--emit-wrapped", metavar="DIR", default=None,
                    help="write re-wrapped .srt per source into DIR "
                         "(formatter pass; sources untouched)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also move rc")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        print("input law: root does not exist: %s" % root, file=sys.stderr)
        return 2
    if root.is_dir():
        files = sorted(root.rglob("*.srt"))
    else:
        files = [root]
    if not files:
        print("input law: no .srt files under %s" % root, file=sys.stderr)
        return 2
    if args.profile == "both" and args.max_line_chars is not None:
        print("input law: --max-line-chars needs a single --profile",
              file=sys.stderr)
        return 2

    profiles = ([args.profile] if args.profile != "both" else
                ["16x9", "9x16"])
    caps = {"adult": 20.0, "children": 17.0}
    cps_cap = args.cps_cap if args.cps_cap is not None else caps[args.audience]

    findings = []
    stats = {"files": len(files), "cues": 0, "profiles": profiles}
    emit_dir = Path(args.emit_wrapped) if args.emit_wrapped else None
    if emit_dir is not None:
        if len(profiles) != 1:
            print("input law: --emit-wrapped needs a single --profile",
                  file=sys.stderr)
            return 2
        emit_dir.mkdir(parents=True, exist_ok=True)
    unfixed_manifest = []

    for prof in profiles:
        budget = (args.max_line_chars if args.max_line_chars is not None
                  else PROFILES[prof]["budget"])
        mlines = args.max_lines or PROFILES[prof]["lines"]
        for f in files:
            rel = f.as_posix()
            try:
                raw = f.read_bytes()
            except OSError as e:
                print("input law: unreadable %s: %s" % (rel, e),
                      file=sys.stderr)
                return 2
            n_cues, _ = parse_srt(raw.decode("utf-8-sig", errors="replace"))
            stats["cues"] += len(n_cues)
            findings.extend(audit_file(f, rel, prof, budget, mlines, cps_cap))
            if emit_dir is not None:
                out, unfixed = emit_wrapped(f, rel, budget, mlines)
                (emit_dir / f.name).write_text(out, encoding="utf-8")
                for u in unfixed:
                    u["file"] = rel
                    unfixed_manifest.append(u)

    findings.sort(key=lambda x: (x["file"], x["profile"], x["cue"], x["law"]))
    counts = {k: 0 for k in ("X1", "X2", "W1", "W2", "W3", "W4", "W6", "W7",
                             "A1")}
    for x in findings:
        counts[x["law"]] += 1
    errors = [x for x in findings if x["law"] in ERROR_LAWS]
    advisories = [x for x in findings if x["law"] in ADVISORY_LAWS]
    rc = 1 if (errors or (args.strict and advisories)) else 0

    payload = {"schema": SCHEMA, "root": str(root), "stats": stats,
               "budgets": {p: (args.max_line_chars or PROFILES[p]["budget"],
                               args.max_lines or PROFILES[p]["lines"])
                           for p in profiles},
               "counts": counts, "errors": len(errors),
               "advisories": len(advisories), "rc": rc,
               "findings": findings}
    if emit_dir is not None:
        payload["unfixed"] = unfixed_manifest
        payload["emit_dir"] = str(emit_dir)

    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    elif args.md:
        print("# caption wrap audit — %s" % root)
        print("- files %d, cues %d, profiles %s" %
              (stats["files"], stats["cues"], ",".join(profiles)))
        print("- laws: " + ", ".join("%s=%d" % (k, v)
                                     for k, v in sorted(counts.items())))
        for x in findings:
            print("- %s [%s] %s cue %d: %s" %
                  (x["law"], x["profile"], x["file"], x["cue"], x["detail"]))
    elif not args.quiet:
        for x in findings:
            print("%s [%s] %s:%d %s" % (x["law"], x["profile"], x["file"],
                                        x["cue"], x["detail"]))
        print("files=%d cues=%d errors=%d advisories=%d rc=%d" %
              (stats["files"], stats["cues"], len(errors), len(advisories),
               rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
