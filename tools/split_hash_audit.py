#!/usr/bin/env python3
"""split_hash_audit.py — exact + normalized duplicate-hash audit across ANY
number of train/val/test JSONL splits. Pure stdlib, offline, no clock.

WHY THIS EXISTS NEXT TO ITS THREE LEAKAGE SIBLINGS (read before adding a
fourth). `split_leak_check.py` (192 L) compares normalized text between
exactly two-or-three named splits (--train/--dev/--test) and spends its
budget on word-3-shingle near-dup Jaccard. `split_leakage_audit_md.py`
(493 L) tiers exact/normalized/contained but walks the eval x train RECORD
PAIRS — quadratic — and only ever takes two files. `dataset_leakage_clusterer.py`
clusters ALL pairs globally by Jaccard >= threshold with no notion of split
identity at all. None of them answers, in linear time, for ANY number of
splits:

  1. "which RECORDS are byte-identical or normalization-identical across
     which PAIR of splits?"  — set intersection of sha256 digest sets,
     O(total records), not O(n_train x n_test);
  2. "does the same sample id reappear in another split with DIFFERENT
     content?" — the re-identification failure mode a content-hash audit
     structurally cannot see, because two records with the same id but
     different text never share a hash (LessLeak-Bench, arXiv:2502.06215,
     flags leakage across 83 SE benchmarks precisely via instance-id
     alignment, not only raw text);
  3. "are my eval numbers directional-contaminated?" — train-role vs
     eval-role naming (train*/fit*/finetune* vs test/dev/eval/val*/
     validation/holdout/golden) turns pair overlap into an L2 finding
     naming the actual risk: test scores inflated by training data.

Normalization law (pinned): NFKC, then casefold(), then whitespace
collapse (" ".join(s.split())). --strip-punct additionally removes all
non-word, non-space characters, matching split_leak_check.py's notion of a
content match so the two tools agree on WHICH records overlap. A record
whose text normalizes to "" is legal input but is excluded from
normalized-hash matching (every empty record would otherwise match every
other) and is reported as L5; exact-hash matching is unaffected.

Tiers are mutually exclusive per pair: an exact duplicate is also a
normalized duplicate; `normalized` counts therefore INCLUDE exact ones
(the raw digests differ only by surface form), and `exact` is reported
separately. Sample listings show the strongest tier per hash pair.

Input law per split file: one JSON object per non-blank line (a line
starting with '#' is a comment); the text field is --text-key or the
first of text|prompt|question|input|content present with a str value;
the id is --id-key or "line:<n>" when absent or empty. Violations, exit 2:
I1 a split has no records; I2 a record is not a JSON object; I3 no text
field / non-str text; I4 duplicate id WITHIN a split (L3 covers the
benign-looking case, but within-split ids MUST be unique to be
addressable — pass --allow-dup-ids to downgrade to an L3 finding);
I5 unreadable file / invalid JSON (with line number); I6 malformed
--split NAME=PATH (a NAME containing '=', a missing '=', an empty NAME);
I7 a split whose every record normalizes to empty (the audit would be
vacuous).

Findings (never fatal, always reported):
  L1 cross_split_duplicates   any pair shares >= 1 exact/normalized hash
  L2 train_eval_directional   an overlap pair has a train-role name on one
                              side and an eval-role name on the other
  L3 within_split_dup_ids     duplicate ids seen with --allow-dup-ids
  L4 id_reuse_changed_content an id present in >= 2 splits whose
                              normalized content differs (same-content
                              reuse is folded into L1 samples)
  L5 empty_normalized_records records excluded from normalized matching

Gate (exit 1): --require-disjoint fails iff any cross-split normalized
duplicate exists; --leak-threshold R fails iff the max pair leak rate
(duplicates_normalized / min(size_a, size_b)) exceeds R (default 0.0,
comparison STRICT so a clean corpus with rate exactly 0.0 passes).

Output: text summary (default), --json (schema
l3-portfolio/split-hash-audit/v1, version 1.0.0, no timestamps),
--markdown, --svg (pair overlap-rate heatmap with per-cell counts,
role-tinted row labels, WCAG-luminance-aware cell text, root <title> +
<desc> — a heatmap with no text alternative fails the audit it draws).
Exit codes: 0 clean / 1 gate / 2 input law / 3 protected archive path
(/home/jonathon/ZWork, /home/jonathon/Probate, koopa:/mnt/backup are the
fleet's historical record; reading dataset files out of them into a
public-repo audit is a boundary this repo refuses, mirroring the other
tools' rc 3).

Search grounding (live, 2026-12-31): arxiv.org/abs/2502.06215
(LessLeak-Bench, instance-level leakage across 83 benchmarks);
aclanthology.org/2022.acl-long.577 (Lee et al., dedup + benchmark
contamination); openaccess.thecvf.com CVPR2026 Adimoolam (hash-based
leakage detection in image datasets); techrxiv.org/doi/abs/10.36227/
techrxiv.177205027.77074976 (SplitGuard, train/eval overlap auditing);
dl.acm.org/doi/abs/10.1145/3774897 (review of shared-training-data
detection methods).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

SCHEMA = "l3-portfolio/split-hash-audit/v1"
VERSION = "1.0.0"
TEXT_KEYS = ("text", "prompt", "question", "input", "content")
PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
SAMPLE_CAP = 25

RC_OK, RC_GATE, RC_INPUT, RC_PROTECTED = 0, 1, 2, 3

_NORM_WS = re.compile(r"\s+")
_NON_WORD = re.compile(r"[^\w\s]", re.UNICODE)

TRAIN_ROLE = re.compile(r"^(train|training|fit|finetune|fine_tune|finetuning)([\W_].*)?$", re.I)
EVAL_ROLE = re.compile(
    r"^(test|testing|dev|develop|development|eval|evaluation|validation|val"
    r"|holdout|heldout|held_out|golden)([\W_].*)?$", re.I)


class AuditError(Exception):
    def __init__(self, code: str, msg: str):
        super().__init__(msg)
        self.code = code


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize(text: str, strip_punct: bool = False) -> str:
    """NFKC -> casefold -> whitespace collapse; --strip-punct also drops
    every non-word, non-space char (agreement with split_leak_check.py)."""
    s = unicodedata.normalize("NFKC", text).casefold()
    s = " ".join(s.split())
    if strip_punct:
        s = _NORM_WS.sub(" ", _NON_WORD.sub("", s)).strip()
    return s


def role_of(name: str) -> str:
    if TRAIN_ROLE.match(name):
        return "train"
    if EVAL_ROLE.match(name):
        return "eval"
    return "other"


def _parse_split_spec(spec: str):
    if "=" not in spec:
        raise AuditError("I6", f"--split {spec!r}: expected NAME=PATH")
    name, _, path = spec.partition("=")
    if not name:
        raise AuditError("I6", f"--split {spec!r}: empty NAME")
    if "=" in path:
        raise AuditError("I6", f"--split {spec!r}: PATH contains '='")
    return name, path


def _check_protected(path: Path) -> None:
    resolved = str(path.expanduser().resolve()) if path.exists() else str(path)
    if resolved.startswith(PROTECTED) or "koopa:/mnt/backup" in resolved:
        raise AuditError("PROTECTED", f"refusing to read inside a protected archive: {path}")


class Split:
    def __init__(self, name: str, path: Path, text_key: str | None,
                 id_key: str, strip_punct: bool, allow_dup_ids: bool):
        self.name = name
        self.path = path
        self.role = role_of(name)
        self.records = []          # list of dict: id, line, raw, exact, norm (or None)
        self._load(text_key, id_key, strip_punct, allow_dup_ids)

    def _load(self, text_key, id_key, strip_punct, allow_dup_ids):
        _check_protected(self.path)
        if not self.path.is_file():
            raise AuditError("I5", f"split {self.name!r}: no such file: {self.path}")
        try:
            raw_lines = self.path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            raise AuditError("I5", f"split {self.name!r}: unreadable: {exc}")
        seen_ids = {}
        for lineno, line in enumerate(raw_lines, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise AuditError("I5", f"split {self.name!r} line {lineno}: bad JSON: {exc.msg}")
            if not isinstance(rec, dict):
                raise AuditError("I2", f"split {self.name!r} line {lineno}: not a JSON object")
            text = None
            if text_key is not None:
                if text_key in rec:
                    text = rec[text_key]
                if not isinstance(text, str):
                    raise AuditError("I3", f"split {self.name!r} line {lineno}: "
                                           f"--text-key {text_key!r} missing or not a str")
            else:
                for k in TEXT_KEYS:
                    if isinstance(rec.get(k), str):
                        text = rec[k]
                        break
                if text is None:
                    raise AuditError("I3", f"split {self.name!r} line {lineno}: none of "
                                           f"{'|'.join(TEXT_KEYS)} present as a str field")
            rid = rec.get(id_key)
            if not isinstance(rid, str) or not rid:
                rid = f"line:{lineno}"
            if rid in seen_ids:
                if not allow_dup_ids:
                    raise AuditError("I4", f"split {self.name!r}: id {rid!r} repeated "
                                           f"(lines {seen_ids[rid]} and {lineno}); ids must be "
                                           "unique to be addressable (or pass --allow-dup-ids)")
                if not hasattr(self, "dup_id_lines"):
                    self.dup_id_lines = []
                self.dup_id_lines.append((rid, seen_ids[rid], lineno))
            else:
                seen_ids[rid] = lineno
            norm = normalize(text, strip_punct)
            self.records.append({
                "id": rid, "line": lineno, "raw": text,
                "exact": sha256_hex(text),
                "norm": sha256_hex(norm) if norm else None,
                "empty": norm == "",
            })
        if not self.records:
            raise AuditError("I1", f"split {self.name!r}: no records in {self.path}")
        if all(r["norm"] is None for r in self.records):
            raise AuditError("I7", f"split {self.name!r}: every record's text normalizes to "
                                   "empty — a normalized audit would be vacuous")


def _pair_audit(a: Split, b: Split):
    """Hash-set intersection: which records are shared, per tier."""
    a_exact = {r["exact"]: r for r in a.records}
    b_exact = {r["exact"]: r for r in b.records}
    exact_hashes = sorted(set(a_exact) & set(b_exact))
    a_norm = {}
    for r in a.records:
        if r["norm"]:
            a_norm.setdefault(r["norm"], r)
    b_norm = {}
    for r in b.records:
        if r["norm"]:
            b_norm.setdefault(r["norm"], r)
    norm_hashes = sorted(set(a_norm) & set(b_norm))
    exact_set = set(exact_hashes)
    samples = []
    for h in norm_hashes[:SAMPLE_CAP]:
        ra, rb = a_norm[h], b_norm[h]
        samples.append({
            "norm_hash": h,
            "tier": "exact" if h in exact_set else "normalized",
            "id_a": ra["id"], "line_a": ra["line"],
            "id_b": rb["id"], "line_b": rb["line"],
            "preview": ra["raw"][:60],
        })
    n_a, n_b = len(a_norm), len(b_norm)
    denom = min(n_a, n_b)
    exact_rate = (len(norm_hashes) / denom) if denom else 0.0
    return {
        "pair": f"{a.name}|{b.name}",
        "role_pair": f"{a.role}|{b.role}",
        "size_a": len(a.records),
        "size_b": len(b.records),
        "matchable_a": n_a, "matchable_b": n_b,
        "duplicates_exact": len(exact_hashes),
        "duplicates_normalized": len(norm_hashes),   # inclusive of exact
        "leak_rate": round(exact_rate, 6),
        "exact_leak_rate": exact_rate,
        "samples": samples,
        "truncated_samples": max(0, len(norm_hashes) - SAMPLE_CAP),
    }


def _id_reuse(splits):
    """ids appearing in >= 2 splits, split by content outcome."""
    where = {}
    for s in splits:
        for r in s.records:
            where.setdefault(r["id"], []).append((s.name, r))
    reuse = []
    for rid in sorted(where):
        occ = where[rid]
        if len({name for name, _ in occ}) < 2:
            continue
        norms = {r["norm"] for _, r in occ if r["norm"]}
        exacts = {r["exact"] for _, r in occ}
        kind = "same_content" if len(exacts) == 1 else (
            "same_content" if len(norms) == 1 else "changed_content")
        reuse.append({
            "id": rid,
            "splits": sorted({name for name, _ in occ}),
            "kind": kind,
        })
    return reuse


def audit(splits, leak_threshold: float, require_disjoint: bool):
    names = [s.name for s in splits]
    if len(set(names)) != len(names):
        raise AuditError("I6", f"duplicate split NAMEs: {names}")
    by_name = {s.name: s for s in splits}
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            pairs.append(_pair_audit(by_name[a], by_name[b]))
    pairs.sort(key=lambda p: p["pair"])
    reuse = _id_reuse(splits)
    changed = [u for u in reuse if u["kind"] == "changed_content"]

    findings = []
    dup_pairs = [p for p in pairs if p["duplicates_normalized"] > 0]
    if dup_pairs:
        findings.append({"code": "L1", "severity": "warn",
                        "message": f"{len(dup_pairs)} of {len(pairs)} split pairs share "
                                   f"{sum(p['duplicates_normalized'] for p in dup_pairs)} "
                                   "normalized-duplicate records"})
    directional = [p for p in dup_pairs
                   if {"train", "eval"} == set(p["role_pair"].split("|"))]
    if directional:
        findings.append({"code": "L2", "severity": "fail",
                         "message": "train-vs-eval overlap: " + ", ".join(
                             p["pair"] for p in directional) +
                                    " — reported eval scores are contaminated by training data"})
    dup_ids = []
    for s in splits:
        for rid, l1, l2 in getattr(s, "dup_id_lines", []):
            dup_ids.append({"split": s.name, "id": rid, "lines": [l1, l2]})
    if dup_ids:
        findings.append({"code": "L3", "severity": "warn",
                         "message": f"{len(dup_ids)} duplicate id{'s' if len(dup_ids) != 1 else ''}"
                                    " within a split (--allow-dup-ids was set)"})
    if changed:
        findings.append({"code": "L4", "severity": "warn",
                         "message": f"{len(changed)} ids appear in >= 2 splits with DIFFERENT "
                                    "normalized content (re-identification / silent mutation)"})
    empties = [{"split": s.name, "id": r["id"], "line": r["line"]}
               for s in splits for r in s.records if r["empty"]]
    if empties:
        findings.append({"code": "L5", "severity": "info",
                         "message": f"{len(empties)} records normalize to empty and were "
                                    "excluded from normalized matching"})

    per_split = []
    for s in splits:
        ids = [r["id"] for r in s.records]
        per_split.append({
            "name": s.name, "role": s.role, "path": str(s.path),
            "records": len(s.records),
            "unique_exact": len({r["exact"] for r in s.records}),
            "unique_normalized": len({r["norm"] for r in s.records if r["norm"]}),
            "within_exact_dups": len(s.records) - len({r["exact"] for r in s.records}),
            "within_normalized_dups": len([r for r in s.records if r["norm"]]) -
                                      len({r["norm"] for r in s.records if r["norm"]}),
            "ids_unique": len(set(ids)) == len(ids),
            "empty_normalized": sum(1 for r in s.records if r["empty"]),
        })
    max_rate = max((p["exact_leak_rate"] for p in pairs), default=0.0)
    # gate on the UNROUNDED rate: rounding 2/3 up to 0.666667 would fail a
    # threshold of exactly 2/3 (strict >), inventing a leak the data doesn't have.
    gate_fail = (require_disjoint and bool(dup_pairs)) or any(
        p["exact_leak_rate"] > leak_threshold for p in pairs)
    return {
        "schema": SCHEMA, "version": VERSION,
        "hash": "sha256", "strip_punct": None, "normalization": None,
        "splits": per_split,
        "pairs": pairs,
        "id_reuse": reuse,
        "findings": findings,
        "summary": {
            "n_splits": len(splits), "n_pairs": len(pairs),
            "n_records": sum(len(s.records) for s in splits),
            "pairs_with_duplicates": len(dup_pairs),
            "total_duplicates_normalized": sum(p["duplicates_normalized"] for p in pairs),
            "total_duplicates_exact": sum(p["duplicates_exact"] for p in pairs),
            "max_pair_leak_rate": round(max_rate, 6),
            "ids_reused_across_splits": len(reuse),
            "ids_reused_changed_content": len(changed),
        },
        "gate": {"leak_threshold": leak_threshold,
                 "require_disjoint": require_disjoint,
                 "passed": not gate_fail},
        "_dup_ids": dup_ids, "_empties": empties,
    }


# ---------------------------------------------------------------- renderers

def render_text(d: dict) -> str:
    out = [f"split hash audit — {d['summary']['n_splits']} splits, "
           f"{d['summary']['n_pairs']} pairs, {d['summary']['n_records']} records"]
    for s in d["splits"]:
        out.append(f"  {s['name']:<16} role={s['role']:<5} n={s['records']:>6} "
                   f"uniq_norm={s['unique_normalized']:>6} within_dups={s['within_normalized_dups']} "
                   f"empty={s['empty_normalized']}")
    if d["pairs"]:
        out.append("  pair                              exact  norm   leak_rate")
        for p in d["pairs"]:
            out.append(f"  {p['pair']:<34} {p['duplicates_exact']:>5}  {p['duplicates_normalized']:>5}"
                       f"  {p['leak_rate']:>8.4f}")
    if d["id_reuse"]:
        out.append(f"  ids reused across splits: {len(d['id_reuse'])} "
                   f"(changed content: {d['summary']['ids_reused_changed_content']})")
        for u in d["id_reuse"][:10]:
            out.append(f"    {u['id']} in {'+'.join(u['splits'])} [{u['kind']}]")
    for f in d["findings"]:
        out.append(f"  {f['code']} [{f['severity'].upper()}] {f['message']}")
    if not d["findings"]:
        out.append("  no findings — splits are disjoint at exact and normalized tier")
    g = d["gate"]
    out.append(f"  gate: {'PASS' if g['passed'] else 'FAIL'} "
               f"(threshold={g['leak_threshold']}, require_disjoint={g['require_disjoint']})")
    return "\n".join(out)


def _md_cell(s: str) -> str:
    # a pair name like "train|eval" embeds the separator: escape pipes or the
    # row splits into extra columns.
    return str(s).replace("|", "\\|")


def render_markdown(d: dict) -> str:
    s = d["summary"]
    out = ["# Split hash audit", "",
           f"Schema `{d['schema']}` v{d['version']} — {s['n_splits']} splits, "
           f"{s['n_pairs']} pairs, {s['n_records']} records, hash {d['hash']}.", "",
           "| split | role | records | unique normalized | within-split dups | empty |",
           "|---|---|---:|---:|---:|---:|"]
    for sp in d["splits"]:
        out.append(f"| {_md_cell(sp['name'])} | {sp['role']} | {sp['records']} | "
                   f"{sp['unique_normalized']} | {sp['within_normalized_dups']} | "
                   f"{sp['empty_normalized']} |")
    out += ["", "| pair | exact dups | normalized dups | leak rate |", "|---|---:|---:|---:|"]
    for p in d["pairs"]:
        out.append(f"| {_md_cell(p['pair'])} | {p['duplicates_exact']} | "
                   f"{p['duplicates_normalized']} | {p['leak_rate']:.4f} |")
    if d["findings"]:
        out += ["", "## Findings", ""]
        for f in d["findings"]:
            out.append(f"- **{f['code']}** [{f['severity']}] — {f['message']}")
    else:
        out += ["", "No findings: splits are disjoint at exact and normalized tier.", ""]
    samples = [p for p in d["pairs"] if p["samples"]][:3]
    if samples:
        out += ["", "## Sampled duplicate records (first pair with samples)", ""]
        p = samples[0]
        out += [f"`{p['pair']}`", "", "| tier | norm hash (12) | id in a | id in b | preview |",
                "|---|---|---|---|---|"]
        for sm in p["samples"][:10]:
            out.append(f"| {sm['tier']} | {sm['norm_hash'][:12]} | {_md_cell(sm['id_a'])} | "
                       f"{_md_cell(sm['id_b'])} | {_md_cell(sm['preview'])} |")
    g = d["gate"]
    out += ["", f"**Gate: {'PASS' if g['passed'] else 'FAIL'}** "
          f"(leak_threshold={g['leak_threshold']}, require_disjoint={g['require_disjoint']})"]
    return "\n".join(out)


def _svg_escape(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _luminance(rgb):
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255.0


def _ramp_color(t: float) -> str:
    """white -> #1b4f9c sequential scale (same model blue as the repo's charts)."""
    t = max(0.0, min(1.0, t))
    r = round(255 + (27 - 255) * t)
    g = round(255 + (79 - 255) * t)
    b = round(255 + (156 - 255) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


def render_svg(d: dict) -> str:
    names = [s["name"] for s in d["splits"]]
    cell = 74
    left = 150
    top = 90
    n = len(names)
    width = left + n * cell + 40
    height = top + n * cell + 120
    rate = {(p["pair"]): p for p in d["pairs"]}
    max_rate = max((p["leak_rate"] for p in d["pairs"]), default=0.0)
    scale = max(max_rate, 1e-9)
    sizes = {s["name"]: s["records"] for s in d["splits"]}
    cells = []
    for i, a in enumerate(names):
        for j, b in enumerate(names):
            x, y = left + j * cell, top + i * cell
            if i == j:
                cells.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" '
                             f'fill="#f2f2f2" stroke="#bbb"/>'
                             f'<text x="{x + cell/2}" y="{y + cell/2 + 4}" font-size="10" '
                             f'fill="#777" text-anchor="middle">n={sizes[a]}</text>')
                continue
            key = f"{a}|{b}" if f"{a}|{b}" in rate else f"{b}|{a}"
            p = rate[key]
            t = p["leak_rate"] / scale
            fill = _ramp_color(t)
            lum = _luminance(tuple(int(fill[k:k + 2], 16) for k in (1, 3, 5)))
            ink = "#ffffff" if lum < 0.45 else "#111111"
            label = str(p["duplicates_normalized"])
            role = p["role_pair"]
            role_mark = " ⚠" if {"train", "eval"} == set(role.split("|")) and p["duplicates_normalized"] else ""
            cells.append(
                f'<g><title>{_svg_escape(a)} vs {_svg_escape(b)}: {p["duplicates_normalized"]} '
                f'normalized duplicates ({p["duplicates_exact"]} exact), leak rate '
                f'{p["leak_rate"]:.4f}, roles {role}</title>'
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{fill}" stroke="#bbb"/>'
                f'<text x="{x + cell/2}" y="{y + cell/2 + 1}" font-size="13" fill="{ink}" '
                f'text-anchor="middle">{_svg_escape(label + role_mark)}</text></g>')
    labels = []
    for i, a in enumerate(names):
        y = top + i * cell + cell / 2 + 4
        role = next(s["role"] for s in d["splits"] if s["name"] == a)
        tint = "#1b4f9c" if role == "train" else ("#a33b20" if role == "eval" else "#444")
        labels.append(f'<text x="{left - 10}" y="{y}" font-size="12" fill="{tint}" '
                      f'text-anchor="end">{_svg_escape(a)}</text>')
        labels.append(f'<text x="{left + i * cell + cell/2}" y="{top - 10}" font-size="12" '
                      f'fill="{tint}" text-anchor="middle" '
                      f'transform="rotate(-25 {left + i * cell + cell/2} {top - 10})">'
                      f'{_svg_escape(a)}</text>')
    legend_y = top + n * cell + 34
    steps = 9
    sw = 34
    rects = "".join(
        f'<rect x="{left + k * sw}" y="{legend_y}" width="{sw}" height="14" '
        f'fill="{_ramp_color(k / (steps - 1))}"/>' for k in range(steps))
    fmin = min((p["leak_rate"] for p in d["pairs"]), default=0.0)
    title_txt = "Decision-split duplicate overlap heatmap (normalized sha256)"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Helvetica,Arial,sans-serif">',
        f'<title>{_svg_escape(title_txt)}</title>',
        f'<desc>Pairwise cross-split duplicate counts and leak rates from a '
        f'{d["hash"]} audit of {d["summary"]["n_splits"]} splits '
        f'({d["summary"]["n_records"]} records). Cells show normalized-duplicate counts '
        f'(exact duplicates are a subset); shading is leak rate from {_svg_escape(format(fmin, ".4f"))} '
        f'to {_svg_escape(format(max_rate, ".4f"))}. Train-role versus eval-role pairs with any '
        f'duplicates are marked with a warning sign.</desc>',
        f'<text x="{width/2}" y="30" font-size="16" text-anchor="middle" fill="#111">'
        f'{_svg_escape(title_txt)}</text>',
        f'<text x="{width/2}" y="50" font-size="11" text-anchor="middle" fill="#555">'
        f'split_hash_audit {d["version"]} — sha256 of normalized text, O(records) set intersections'
        f'</text>',
        *labels, *cells,
        f'<text x="{left}" y="{legend_y - 8}" font-size="11" fill="#333">'
        f'cell shade = leak rate (0 … {max_rate:.4f}); digit = normalized duplicates</text>',
        rects,
        f'<text x="{left}" y="{legend_y + 30}" font-size="10" fill="#555">'
        f'{_svg_escape(format(fmin, ".4f"))}</text>',
        f'<text x="{left + steps * sw}" y="{legend_y + 30}" font-size="10" fill="#555" '
        f'text-anchor="end">{_svg_escape(format(max_rate, ".4f"))}</text>',
        f'<text x="{width/2}" y="{height - 16}" font-size="10" text-anchor="middle" fill="#666">'
        f'search grounding: arXiv:2502.06215 LessLeak-Bench · aclanthology 2022.acl-long.577 · '
        f'techRxiv SplitGuard</text>',
        '</svg>',
    ]
    return "\n".join(parts)


# ---------------------------------------------------------------- main

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="split_hash_audit.py",
        description="Exact + normalized duplicate-hash audit across any number of "
                    "train/val/test JSONL splits, with cross-split id re-identification.")
    ap.add_argument("--split", action="append", default=[], metavar="NAME=PATH",
                    help="repeatable; at least two required")
    ap.add_argument("--text-key", default=None,
                    help=f"field holding sample text (default: first of {'|'.join(TEXT_KEYS)})")
    ap.add_argument("--id-key", default="id")
    ap.add_argument("--strip-punct", action="store_true",
                    help="normalization also removes punctuation (agrees with split_leak_check.py)")
    ap.add_argument("--allow-dup-ids", action="store_true",
                    help="downgrade within-split duplicate ids from law I4 to finding L3")
    ap.add_argument("--leak-threshold", type=float, default=0.0, metavar="R",
                    help="gate fails if max pair leak rate exceeds R (strict >; default 0.0)")
    ap.add_argument("--require-disjoint", action="store_true",
                    help="gate fails if ANY cross-split normalized duplicate exists")
    ap.add_argument("--json", action="store_true", help="emit the v1 JSON envelope")
    ap.add_argument("--markdown", action="store_true", help="emit a Markdown audit sheet")
    ap.add_argument("--svg", metavar="PATH", default=None, help="write the heatmap SVG")
    ap.add_argument("--quiet", action="store_true", help="suppress the text summary")
    ap.add_argument("--version", action="version", version=f"{SCHEMA} {VERSION}")
    args = ap.parse_args(argv)

    if len(args.split) < 2:
        print("error: at least two --split NAME=PATH are required", file=sys.stderr)
        return RC_INPUT
    try:
        splits = []
        for spec in args.split:
            name, path = _parse_split_spec(spec)
            splits.append(Split(name, Path(path), args.text_key, args.id_key,
                                args.strip_punct, args.allow_dup_ids))
        d = audit(splits, args.leak_threshold, args.require_disjoint)
    except AuditError as exc:
        if exc.code == "PROTECTED":
            print(f"error: {exc}", file=sys.stderr)
            return RC_PROTECTED
        print(f"error [{exc.code}]: {exc}", file=sys.stderr)
        return RC_INPUT
    d["strip_punct"] = bool(args.strip_punct)
    d["normalization"] = ("nfkc+casefold+whitespace-collapse"
                          + ("+strip-punct" if args.strip_punct else ""))
    dup_ids = d.pop("_dup_ids")
    empties = d.pop("_empties")
    if dup_ids:
        next(f for f in d["findings"] if f["code"] == "L3")["details"] = dup_ids[:SAMPLE_CAP]
    if empties:
        next(f for f in d["findings"] if f["code"] == "L5")["details"] = empties[:SAMPLE_CAP]

    if args.json:
        print(json.dumps(d, indent=2, ensure_ascii=False))
    elif args.markdown:
        print(render_markdown(d))
    elif not args.quiet:
        print(render_text(d))
    if args.svg:
        out = Path(args.svg)
        if str(out.resolve()).startswith(PROTECTED):
            print(f"error: refusing to write inside a protected archive: {out}", file=sys.stderr)
            return RC_PROTECTED
        out.write_text(render_svg(d), encoding="utf-8")
        if not args.quiet and not (args.json or args.markdown):
            print(f"svg written: {out}")
    return RC_OK if d["gate"]["passed"] else RC_GATE


if __name__ == "__main__":
    raise SystemExit(main())
