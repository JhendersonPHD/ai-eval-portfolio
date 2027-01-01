#!/usr/bin/env python3
"""Case-study metric grounding: every percent/score must cite an artifact.

Markdown input: prose outside frontmatter/fenced code is scanned for
percent claims (``52.5%``) and metric-keyword scores (``accuracy 0.84``,
``F1 0.91``). A claim is grounded when its sentence cites a reproducible
benchmark artifact: a ``runs|tools|data|artifacts|results/...`` path, a
``.json``/``.csv``/``.jsonl`` reference, a Markdown link, ``artifact:``,
or an ``(Author, YYYY)`` citation.

JSON input: a list, or ``{case_studies|entries|cards: [...]}``, each with
``metrics`` as a list of ``{name|metric, value, source|artifact|evidence|
path|url}`` or a ``{name: value}`` dict (grounded when the case study has a
non-empty ``artifacts``/``sources`` list). Non-numeric metric values are
skipped. ``--json`` prints rows + summary. Exit 0 all grounded, 1 any
ungrounded, 2 bad input. Stdlib only.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/case-study-metric-chk/v1"
_PERCENT = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*%")
_SCORE = re.compile(
    r"(?i)\b(accuracy|f1|auc|recall|precision|pass(?:\s+rate)?|score|ndcg|mrr|kappa|ece|brier)\b"
    r"[^.\n]{0,40}?(\d+\.\d+)(?!\s*%)")
_ARTIFACT = re.compile(
    r"(?:runs|tools|data|artifacts|results)/[\w./-]+"
    r"|\.(?:json|csv|jsonl)\b|\[[^\]]+\]\([^)]+\)|artifact\s*:|\(\s*[^,()]+,\s*(?:19|20)\d{2}\s*\)",
    re.IGNORECASE)
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_LIST_KEYS = ("case_studies", "entries", "cards")
_SOURCE_KEYS = ("source", "artifact", "evidence", "path", "url")


class InputError(ValueError):
    pass


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _prose_lines(text):
    """Yield (lineno, line) outside frontmatter and fenced code blocks."""
    in_frontmatter = text.startswith("---")
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if in_frontmatter:
            if line.strip() == "---" and lineno > 1:
                in_frontmatter = False
            continue
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield lineno, line


def _sentence_with(line, start):
    for sentence in _SENTENCE_SPLIT.split(line):
        if sentence and line.index(sentence) <= start < line.index(sentence) + len(sentence):
            return sentence
    return line


def check_markdown(text, source="<markdown>"):
    """Return claim rows for one Markdown document."""
    rows = []
    for lineno, line in _prose_lines(text):
        for match in _PERCENT.finditer(line):
            sentence = _sentence_with(line, match.start())
            artifact = _ARTIFACT.search(sentence)
            rows.append({"source": source, "line": lineno, "kind": "percent",
                         "claim": match.group(0), "value": float(match.group(1)),
                         "grounded": bool(artifact),
                         "artifact": artifact.group(0) if artifact else None})
        for match in _SCORE.finditer(line):
            sentence = _sentence_with(line, match.start())
            artifact = _ARTIFACT.search(sentence)
            rows.append({"source": source, "line": lineno, "kind": "score",
                         "claim": match.group(0), "value": float(match.group(2)),
                         "grounded": bool(artifact),
                         "artifact": artifact.group(0) if artifact else None})
    return rows


def _json_metrics(case, where):
    metrics = case.get("metrics")
    if metrics is None:
        return []
    if isinstance(metrics, dict):
        shared = next((case[k] for k in ("artifacts", "sources") if isinstance(case.get(k), list)), [])
        return [{"name": name, "value": value, "source": shared[0] if shared else None}
                for name, value in metrics.items()]
    if not isinstance(metrics, list):
        raise InputError(f"{where}: metrics must be a list or object")
    rows = []
    for n, item in enumerate(metrics, 1):
        if not isinstance(item, dict):
            raise InputError(f"{where} metrics[{n}]: object required")
        name = next((item[k] for k in ("name", "metric") if isinstance(item.get(k), str)), None)
        if not name or "value" not in item:
            raise InputError(f"{where} metrics[{n}]: non-empty name/metric and value required")
        rows.append({"name": name, "value": item["value"],
                     "source": next((item[k] for k in _SOURCE_KEYS if item.get(k)), None)})
    return rows


def check_json(data, source="<json>"):
    """Return claim rows for a JSON case-study document."""
    if isinstance(data, list):
        cases = data
    elif isinstance(data, dict):
        cases = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), None)
        if cases is None:
            raise InputError("input must be a list or an object with case_studies/entries/cards")
    else:
        raise InputError("input must be a JSON list or object")
    if not cases:
        raise InputError("no case studies")
    rows = []
    for i, case in enumerate(cases, 1):
        if not isinstance(case, dict):
            raise InputError(f"case study {i}: object required")
        for metric in _json_metrics(case, f"case study {i}"):
            if not _is_number(metric["value"]):
                continue
            rows.append({"source": source, "line": None, "kind": "percent" if metric["value"] > 1 else "score",
                         "claim": f"{metric['name']} {metric['value']}", "value": float(metric["value"]),
                         "grounded": bool(metric["source"]), "artifact": metric["source"]})
    return rows


def summarize(rows):
    return {"schema": SCHEMA, "claims": len(rows),
            "grounded": sum(1 for r in rows if r["grounded"]),
            "ungrounded": sum(1 for r in rows if not r["grounded"])}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="case-study Markdown or JSON file, or - for stdin")
    ap.add_argument("--json", action="store_true", help="print rows + summary as JSON")
    ap.add_argument("--out", help="write output to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        if args.input.endswith(".json") or text.lstrip().startswith(("[", "{")):
            rows = check_json(json.loads(text), source=args.input)
        else:
            rows = check_markdown(text, source=args.input)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"case_study_metric_chk: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"rows": rows, **summarize(rows)}, indent=2)
    else:
        lines = [f"{r['source']}:{r['line'] or '-'} {r['claim']} — "
                 f"{'grounded (' + str(r['artifact']) + ')' if r['grounded'] else 'UNGROUNDED'}"
                 for r in rows]
        summary = summarize(rows)
        lines.append(f"{summary['grounded']}/{summary['claims']} claims grounded")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="" if args.json else "")
    return 1 if summarize(rows)["ungrounded"] else 0


if __name__ == "__main__":
    sys.exit(main())
