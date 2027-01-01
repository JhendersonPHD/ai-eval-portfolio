"""Repro command snippet sanitizer (pure Python, stdlib only).

Published demo shell snippets must read the same on any reader's
machine: no raw home paths, no LAN/Tailscale IPs, no pasted secrets.
Use ``~`` / ``$HOME`` / ``<placeholder>`` instead.

Public API:
    check_snippet(text) -> list[issue]   (issue: code/message/severity/match)
    lint_snippets(data) -> {"ok", "checked", "issues"}
    lint_json_text(text), lint_file(path), main(argv)
"""
import json
import re
from pathlib import Path

SCHEMA = "l3-portfolio/repro-cmd-sanitizer/v1"

_HOME_RE = re.compile(r"(?:/home|/Users)/[^\s/:]+|C:\\\\Users\\\\[^\s\\]+")
_IP_RE = re.compile(r"\b(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\b")
_ASSIGN_RE = re.compile(
    r"\b(?:[A-Z_]*?(?:KEY|TOKEN|PASSWORD|PASS|SECRET|API_KEY)[A-Z_]*)\s*=\s*"
    r"['\"]?([^\s'\"]+)['\"]?", re.I)
_TOKEN_RE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|"
                       r"AKIA[A-Z0-9]{12}|xox[abcp]-[A-Za-z0-9-]+)\b")
_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)
_PLACEHOLDERS = {"<key>", "<token>", "<password>", "<secret>", "xxx",
                 "your-key", "your_key", "example", "changeme", "todo"}


def _issue(code, message, match, severity="error"):
    return {"code": code, "message": message, "match": match,
            "severity": severity}


def _is_lan(octets):
    a, b = octets[0], octets[1]
    if a == 192 and b == 168:
        return True
    if a == 10:
        return True
    if a == 172 and 16 <= b <= 31:
        return True
    if a == 100 and 64 <= b <= 127:  # CGNAT / Tailscale range
        return True
    return False


def _is_placeholder(value):
    low = value.lower().strip("'\"")
    return (low in _PLACEHOLDERS or low.startswith("<") or low.startswith("$")
            or low.startswith("your-") or low.startswith("your_")
            or set(low) <= {"x", "X", "*", "-"})


def check_snippet(text):
    """Check one shell snippet; return a list of issue dicts."""
    if not isinstance(text, str):
        return [_issue("not_string", "snippet must be a string", repr(text))]
    if not text.strip():
        return [_issue("empty", "snippet must not be empty", "")]
    issues = []
    for match in _HOME_RE.finditer(text):
        issues.append(_issue("home_path",
                             "use ~ or $HOME instead of a raw home path",
                             match.group(0)))
    for match in _IP_RE.finditer(text):
        octets = tuple(int(g) for g in match.groups())
        if all(o <= 255 for o in octets) and _is_lan(octets):
            issues.append(_issue("lan_ip",
                                 "use a host name or placeholder instead of a LAN IP",
                                 match.group(0)))
    for match in _ASSIGN_RE.finditer(text):
        value = match.group(1)
        if len(value) >= 8 and not _is_placeholder(value):
            issues.append(_issue("secret",
                                 "use a placeholder instead of a pasted secret",
                                 match.group(0)))
    for match in _TOKEN_RE.finditer(text):
        issues.append(_issue("secret", "pasted token looks like a real key",
                             match.group(0)))
    if _AIR_GAP_RE.search(text):
        issues.append(_issue("air_gap",
                             "snippet breaks the strict L3 air-gap (L2/GlassThorn)",
                             _AIR_GAP_RE.search(text).group(0)))
    if re.search(r"\bsudo\b", text):
        issues.append(_issue("sudo", "published demos should not need sudo",
                             "sudo", severity="warning"))
    if re.search(r"\brm\s+-rf\b", text):
        issues.append(_issue("destructive", "rm -rf is easy to mistype",
                             "rm -rf", severity="warning"))
    return issues


def _as_text(entry):
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        for key in ("command", "snippet", "text", "shell"):
            if isinstance(entry.get(key), str):
                return entry[key]
    return None


def lint_snippets(data):
    """Lint a snippet, a list of snippets, or a {snippets|...} wrapper."""
    if isinstance(data, dict) and not any(
            k in data for k in ("command", "snippet", "text", "shell")):
        for key in ("snippets", "commands", "examples", "entries"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if isinstance(data, str):
        entries = [data]
    elif isinstance(data, list):
        entries = data
    else:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("invalid_shape", "expected a string or list", "")]}
    issues = []
    for index, entry in enumerate(entries):
        text = _as_text(entry)
        if text is None:
            issues.append({**_issue("not_string", "entry needs a command/snippet string", repr(entry)),
                           "index": index})
            continue
        for issue in check_snippet(text):
            issues.append({**issue, "index": index})
    return {"schema": SCHEMA, "ok": not any(i["severity"] == "error" for i in issues),
            "checked": len(entries), "issues": issues}


def lint_json_text(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("invalid_json", f"invalid JSON: {exc}", "")]}
    return lint_snippets(data)


def lint_file(path):
    return lint_json_text(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Check published repro snippets.")
    parser.add_argument("paths", nargs="+", help="JSON snippet file(s)")
    args = parser.parse_args(argv)
    reports = [lint_file(p) for p in args.paths]
    for path, report in zip(args.paths, reports):
        print(f"{path}: {'OK' if report['ok'] else 'FAIL'} "
              f"({report['checked']} checked, {len(report['issues'])} issues)")
        for issue in report["issues"]:
            print(f"  [{issue['code']}] {issue['message']} ({issue['match']})")
    return 0 if all(r["ok"] for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
