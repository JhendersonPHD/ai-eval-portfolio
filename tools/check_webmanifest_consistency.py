#!/usr/bin/env python3
"""check_webmanifest_consistency.py — web app manifest icon / colour / display
auditor (stdlib).

Reads one or more web app manifests (``.webmanifest`` / ``manifest.json``) and
reports the three things that silently break an installable portfolio site:
an icon set the browser cannot pick a launcher icon from, a ``theme_color``
the browser will not paint, and a ``display`` mode that disqualifies the app
from installation. Read-only, offline, deterministic, no third-party imports.

Scope is deliberately those three axes. It does not judge ``name``,
``short_name``, ``start_url``, ``screenshots``, ``orientation`` or
``prefer_related_applications``.

Input: one or more files (``--file``) or every manifest under ``--root``
(``.webmanifest``, or a ``*.json`` whose name contains ``manifest``).

Icon model
  ``sizes`` is a whitespace-separated list of ``<width>x<height>`` tokens, or
  the single token ``any`` for a scalable vector. A *required size* is
  satisfied only by an entry whose ``purpose`` is omitted or contains
  ``any``: MDN states an omitted ``purpose`` means "any purpose", and a
  ``maskable``-only icon is cropped to the platform's safe zone, so it is not
  the plain launcher icon the install criteria ask for. ``any`` is legal only
  on a vector icon (declared ``type`` of ``image/svg+xml`` or a ``.svg``
  ``src``); ``any`` on a raster is advisory ``A6``.
  ``purpose`` keywords are case-sensitive: ``any``, ``maskable``,
  ``monochrome``. Per MDN, an entry mixing an unknown keyword with valid ones
  is still used for the valid purposes (advisory ``A7``), while an entry whose
  purposes are *all* unknown is ignored entirely (finding ``I5``).

Laws (findings; exit code 2)
  I1 required_icon_size_missing — no ``any``-purpose icon at a required size
                                  (default ``192x192`` and ``512x512``).
  I2 icon_sizes_malformed       — a ``sizes`` token is neither ``WxH`` with
                                  positive integers nor ``any``, or ``sizes``
                                  is absent on a raster icon.
  I3 icon_src_missing           — an icon entry has no non-empty string
                                  ``src``.
  I4 icon_type_mismatch         — the declared ``type`` contradicts the
                                  ``src`` extension (e.g. ``image/png`` on a
                                  ``.svg``).
  I5 purpose_unrecognized_only  — every ``purpose`` keyword is unknown, so
                                  browsers ignore the entry.
  I6 icons_not_array            — ``icons`` is present but not an array of
                                  objects.
  T1 theme_color_missing        — no ``theme_color``.
  T2 theme_color_invalid        — the value is not a CSS colour this tool can
                                  read (hex, ``rgb()``/``rgba()``,
                                  ``hsl()``/``hsla()``, or a bare keyword).
  T3 theme_color_transparent    — the colour carries alpha < 1. MDN: "In most
                                  environments, ``theme_color`` cannot be
                                  transparent."
  D1 display_missing            — no ``display`` member; the default is
                                  ``browser``, which is not installable.
  D2 display_invalid            — ``display`` is not one of ``fullscreen``,
                                  ``standalone``, ``minimal-ui``,
                                  ``browser``, ``window-controls-overlay``.
  D3 display_browser            — ``display`` is explicitly ``browser``, so
                                  the app can never be installed.
  D4 display_override_invalid   — a ``display_override`` entry is not a valid
                                  display mode.

Advisories (never change the exit code)
  A1 maskable_icon_missing      — no icon declares ``maskable``, so Android
                                  adaptive launchers mask the plain icon and
                                  crop it.
  A2 any_and_maskable_combined  — one image serves both ``any`` and
                                  ``maskable``: it must satisfy the maskable
                                  safe zone, so it reads small as a launcher
                                  icon.
  A3 theme_color_named          — a bare colour keyword cannot be validated
                                  here (no full CSS named-colour table), so
                                  it is reported, not judged.
  A4 theme_color_alpha          — partial alpha; MDN recommends fully opaque.
  A5 display_override_present   — ``display_override`` is tried in order
                                  before ``display``; the fallback still has to
                                  be installable.
  A6 sizes_any_on_raster        — ``sizes: "any"`` on a non-vector icon.
  A7 purpose_keyword_unknown    — an unknown keyword alongside valid ones; the
                                  valid purposes still apply.
  A8 duplicate_icon_entry       — the same ``src``/``sizes``/``purpose`` triple
                                  is declared twice.

Exit codes: 0 = no findings, 2 = findings, 1 = usage / IO / parse error.

CLI:
    --file PATH          manifest to audit (repeatable)
    --root PATH          directory scanned recursively for manifests
    --require-size WxH   required icon size (repeatable; replaces the
                         built-in 192x192 + 512x512 pair)
    --json               print the JSON payload
    --md                 print the Markdown report
    --out PATH           also write the rendered report (``.json`` writes the
                         payload, anything else writes Markdown)
    --quiet              suppress stdout (exit code only)

Importable API: ``parse_sizes``, ``parse_purpose``, ``parse_color``,
``audit_manifest``, ``audit``, ``render_md``.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/webmanifest-consistency/v1"

DEFAULT_REQUIRED_SIZES = ("192x192", "512x512")
VALID_PURPOSES = ("any", "maskable", "monochrome")
VALID_DISPLAY = ("fullscreen", "standalone", "minimal-ui", "browser",
                 "window-controls-overlay")
INSTALLABLE_DISPLAY = ("fullscreen", "standalone", "minimal-ui",
                       "window-controls-overlay")
VECTOR_TYPES = ("image/svg+xml",)
VECTOR_EXT = (".svg", ".svgz")
# extension -> the MIME type that extension implies
EXT_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".ico": "image/x-icon",
    ".svg": "image/svg+xml",
    ".svgz": "image/svg+xml",
}

SIZE_TOKEN = re.compile(r"^(\d+)x(\d+)$")
HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
FUNC_COLOR = re.compile(r"^(rgba?|hsla?)\(([^)]*)\)$")
KEYWORD_COLOR = re.compile(r"^[a-zA-Z]+$")


# --------------------------------------------------------------- icon parsing
def parse_sizes(value):
    """Return ``(sizes, malformed)`` for a ``sizes`` member.

    ``sizes`` is a set of ``(width, height)`` integer pairs; ``"any"`` yields
    ``{"any"}``. ``malformed`` lists the tokens that are neither.
    """
    if not isinstance(value, str):
        return set(), ["<not a string>"]
    sizes, malformed = set(), []
    for token in value.split():
        if token == "any":
            sizes.add("any")
            continue
        match = SIZE_TOKEN.match(token)
        if not match or int(match.group(1)) <= 0 or int(match.group(2)) <= 0:
            malformed.append(token)
            continue
        sizes.add((int(match.group(1)), int(match.group(2))))
    return sizes, malformed


def parse_purpose(value):
    """Return ``(known, unknown)`` keyword sets for a ``purpose`` member."""
    if value is None:
        return set(), set()
    if not isinstance(value, str):
        return set(), {"<not a string>"}
    known, unknown = set(), set()
    for token in value.split():
        (known if token in VALID_PURPOSES else unknown).add(token)
    return known, unknown


def _is_vector(src, declared_type):
    if isinstance(declared_type, str) and declared_type.strip().lower() in VECTOR_TYPES:
        return True
    if isinstance(src, str) and src.split("?")[0].split("#")[0].lower().endswith(VECTOR_EXT):
        return True
    return False


# -------------------------------------------------------------- colour parsing
def parse_color(value):
    """Return ``(kind, alpha)`` for a CSS colour string.

    ``kind`` is one of ``"hex"``, ``"rgb"``, ``"hsl"``, ``"keyword"``,
    ``"invalid"``. ``alpha`` is a float in ``[0, 1]`` or ``None`` when the
    colour carries no alpha channel (or cannot be read).
    """
    if not isinstance(value, str):
        return "invalid", None
    text = value.strip()
    if not text:
        return "invalid", None
    if HEX_COLOR.match(text):
        digits = text[1:]
        if len(digits) in (3, 4):
            digits = "".join(ch * 2 for ch in digits)
        alpha = int(digits[6:8], 16) / 255 if len(digits) == 8 else 1.0
        return "hex", alpha
    match = FUNC_COLOR.match(text)
    if match:
        fn, body = match.group(1), match.group(2)
        parts = [p for p in re.split(r"[,\s/]+", body.strip()) if p]
        if len(parts) not in (3, 4):
            return "invalid", None
        alpha = 1.0
        if len(parts) == 4:
            raw = parts[3]
            try:
                alpha = float(raw[:-1]) / 100 if raw.endswith("%") else float(raw)
            except ValueError:
                return "invalid", None
            if not 0.0 <= alpha <= 1.0:
                return "invalid", None
        return ("rgb" if fn.startswith("rgb") else "hsl"), alpha
    if KEYWORD_COLOR.match(text):
        return "keyword", None
    return "invalid", None


# ------------------------------------------------------------------- auditing
def _finding(path, law, kind, detail, value=None, limit=None):
    return {"file": path, "law": law, "kind": kind, "detail": detail,
            "value": value, "limit": limit}


def _advisory(path, law, kind, detail):
    return {"file": path, "law": law, "kind": kind, "detail": detail}


def audit_manifest(data, path="manifest.webmanifest",
                   required_sizes=DEFAULT_REQUIRED_SIZES):
    """Audit one parsed manifest object. Pure function of its arguments."""
    findings, advisories = [], []
    satisfied = set()
    if not isinstance(data, dict):
        return {"file": path, "findings": [_finding(
            path, "X1", "manifest_not_object",
            "the manifest is not a JSON object, so no member can be read")],
            "advisories": [], "icons": 0, "required_sizes": list(required_sizes),
            "satisfied_sizes": []}

    # --- icons ------------------------------------------------------------
    raw_icons = data.get("icons")
    entries = []
    if raw_icons is None:
        findings.append(_finding(
            path, "I1", "required_icon_size_missing",
            "the manifest declares no icons member at all, so no required "
            "size can be satisfied"))
    elif not isinstance(raw_icons, list) or any(
            not isinstance(e, dict) for e in raw_icons):
        findings.append(_finding(
            path, "I6", "icons_not_array",
            "icons must be an array of objects (MDN: 'icons — An array of "
            "objects'), so no icon can be selected"))
    else:
        entries = raw_icons
        seen = set()
        has_maskable = False
        for index, entry in enumerate(entries):
            src = entry.get("src")
            label = f"icons[{index}]"
            if not isinstance(src, str) or not src.strip():
                findings.append(_finding(
                    path, "I3", "icon_src_missing",
                    f"{label} has no non-empty string src; src is the only "
                    f"required icon property"))
                continue
            declared_type = entry.get("type")
            if isinstance(declared_type, str) and declared_type.strip():
                ext = os.path.splitext(src.split("?")[0].split("#")[0])[1].lower()
                implied = EXT_TYPES.get(ext)
                if implied and implied != declared_type.strip().lower():
                    findings.append(_finding(
                        path, "I4", "icon_type_mismatch",
                        f"{label} declares type {declared_type!r} but {src!r} "
                        f"implies {implied!r}; browsers that trust the "
                        f"declared type will decode the wrong format"))
                    # The entry cannot be trusted to decode at all, so it is
                    # not allowed to satisfy a required size.
                    continue
            vector = _is_vector(src, declared_type)
            sizes, malformed = parse_sizes(entry.get("sizes"))
            for token in malformed:
                findings.append(_finding(
                    path, "I2", "icon_sizes_malformed",
                    f"{label} sizes token {token!r} is neither '<width>x<height>' "
                    f"with positive integers nor 'any'"))
            if "any" in sizes:
                if vector:
                    satisfied.add("any")
                else:
                    advisories.append(_advisory(
                        path, "A6", "sizes_any_on_raster",
                        f"{label} declares sizes 'any' on a raster icon; MDN "
                        f"reserves 'any' for vector formats, so list the exact "
                        f"pixel sizes instead"))
            elif not sizes and not malformed:
                findings.append(_finding(
                    path, "I2", "icon_sizes_malformed",
                    f"{label} omits sizes on a raster icon; MDN: 'If sizes is "
                    f"not specified, the selection and display of the icon may "
                    f"vary depending on the browser's implementation'"))

            known, unknown = parse_purpose(entry.get("purpose"))
            if unknown and not known:
                findings.append(_finding(
                    path, "I5", "purpose_unrecognized_only",
                    f"{label} purpose {entry.get('purpose')!r} contains no "
                    f"valid keyword ({', '.join(VALID_PURPOSES)}), so the icon "
                    f"is ignored entirely"))
                continue
            if unknown:
                advisories.append(_advisory(
                    path, "A7", "purpose_keyword_unknown",
                    f"{label} purpose {entry.get('purpose')!r} mixes unknown "
                    f"keyword(s) {sorted(unknown)} with valid ones; the valid "
                    f"purposes still apply"))
            if "maskable" in known:
                has_maskable = True
                if "any" in known:
                    advisories.append(_advisory(
                        path, "A2", "any_and_maskable_combined",
                        f"{label} serves both 'any' and 'maskable', so it must "
                        f"fit the maskable safe zone and reads small as a "
                        f"launcher icon"))
            serves_any = not known or "any" in known
            if serves_any:
                satisfied |= {s for s in sizes if s != "any"}

            key = (src, entry.get("sizes"), entry.get("purpose"))
            if key in seen:
                advisories.append(_advisory(
                    path, "A8", "duplicate_icon_entry",
                    f"{label} repeats an earlier entry with the same src, "
                    f"sizes and purpose"))
            seen.add(key)

        if not has_maskable and entries:
            advisories.append(_advisory(
                path, "A1", "maskable_icon_missing",
                "no icon declares purpose 'maskable', so Android adaptive "
                "launchers crop the plain icon to their own mask"))

        missing = []
        for required in required_sizes:
            match = SIZE_TOKEN.match(required)
            if not match:
                continue
            wanted = (int(match.group(1)), int(match.group(2)))
            if wanted not in satisfied and "any" not in satisfied:
                missing.append(required)
        if missing:
            detail = (f"no icon with purpose 'any' (or an omitted purpose) is "
                      f"declared at {', '.join(missing)}; the install criteria "
                      f"require a 192px and a 512px icon, and a maskable-only "
                      f"icon does not satisfy that")
            if raw_icons:
                findings.append(_finding(
                    path, "I1", "required_icon_size_missing", detail,
                    value=len(missing), limit=len(required_sizes)))
    satisfied_out = sorted(
        (f"{s[0]}x{s[1]}" for s in satisfied if isinstance(s, tuple)),
        key=lambda s: tuple(int(p) for p in s.split("x")))
    if "any" in satisfied:
        satisfied_out.append("any")

    # --- theme_color ------------------------------------------------------
    if "theme_color" not in data:
        findings.append(_finding(
            path, "T1", "theme_color_missing",
            "no theme_color member, so the browser paints its own default "
            "toolbar / status-bar colour"))
    else:
        kind, alpha = parse_color(data.get("theme_color"))
        if kind == "invalid":
            findings.append(_finding(
                path, "T2", "theme_color_invalid",
                f"theme_color {data.get('theme_color')!r} is not a hex colour, "
                f"rgb()/rgba(), hsl()/hsla() or a bare colour keyword"))
        elif kind == "keyword":
            advisories.append(_advisory(
                path, "A3", "theme_color_named",
                f"theme_color {data.get('theme_color')!r} is a colour keyword; "
                f"this tool carries no CSS named-colour table, so the value is "
                f"reported rather than validated"))
        elif alpha is not None and alpha < 1.0:
            findings.append(_finding(
                path, "T3", "theme_color_transparent",
                f"theme_color {data.get('theme_color')!r} has alpha {alpha:g}; "
                f"MDN: 'In most environments, theme_color cannot be "
                f"transparent'", value=alpha, limit=1.0))
            if alpha > 0.0:
                advisories.append(_advisory(
                    path, "A4", "theme_color_alpha",
                    f"theme_color {data.get('theme_color')!r} is partly "
                    f"transparent (alpha {alpha:g}); MDN recommends fully "
                    f"opaque colours 'to ensure consistent behavior across "
                    f"different platforms and browsers'"))

    # --- display ----------------------------------------------------------
    if "display" not in data:
        findings.append(_finding(
            path, "D1", "display_missing",
            "no display member; the default is 'browser', which the install "
            "criteria reject (display must be fullscreen, standalone, "
            "minimal-ui or window-controls-overlay)"))
    else:
        display = data.get("display")
        if not isinstance(display, str) or display not in VALID_DISPLAY:
            findings.append(_finding(
                path, "D2", "display_invalid",
                f"display {display!r} is not one of "
                f"{', '.join(VALID_DISPLAY)}"))
        elif display == "browser":
            findings.append(_finding(
                path, "D3", "display_browser",
                "display is 'browser', so the app keeps the full browser UI "
                "and can never satisfy the install criteria"))
    override = data.get("display_override")
    if override is not None:
        if isinstance(override, list) and override:
            for value in override:
                if not isinstance(value, str) or value not in VALID_DISPLAY:
                    findings.append(_finding(
                        path, "D4", "display_override_invalid",
                        f"display_override entry {value!r} is not a valid "
                        f"display mode"))
            advisories.append(_advisory(
                path, "A5", "display_override_present",
                "display_override is tried in order before display, so the "
                "display fallback still has to be installable"))
        else:
            findings.append(_finding(
                path, "D4", "display_override_invalid",
                f"display_override {override!r} must be a non-empty array of "
                f"display modes"))

    return {"file": path, "findings": findings, "advisories": advisories,
            "icons": len(entries), "required_sizes": list(required_sizes),
            "satisfied_sizes": satisfied_out}


def audit(paths, required_sizes=DEFAULT_REQUIRED_SIZES):
    """Audit every path. Unreadable / unparseable files become ``errors``."""
    files, findings, advisories, errors = [], [], [], []
    for path in paths:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError) as exc:
            errors.append({"file": path, "detail": str(exc)})
            continue
        result = audit_manifest(data, path, required_sizes)
        files.append({"file": path, "icons": result["icons"],
                      "satisfied_sizes": result["satisfied_sizes"],
                      "required_sizes": result["required_sizes"]})
        findings += result["findings"]
        advisories += result["advisories"]
    return {"schema": SCHEMA, "files": files, "findings": findings,
            "advisories": advisories, "errors": errors}


def render_md(payload):
    """Render the payload as a Markdown report."""
    out = [f"# Web app manifest consistency — {len(payload['files'])} file(s)",
           "",
           f"_Schema: {payload['schema']} · required icon sizes: "
           f"{', '.join(payload['files'][0]['required_sizes']) if payload['files'] else 'n/a'}_",
           "", "## Manifests", "",
           "| file | icons | any-purpose sizes |", "|---|---:|---|"]
    for entry in payload["files"]:
        sizes = ", ".join(entry["satisfied_sizes"]) or "—"
        out.append(f"| `{entry['file']}` | {entry['icons']} | {sizes} |")
    out += ["", "## Findings", ""]
    if payload["findings"]:
        out += ["| file | law | kind | detail |", "|---|---|---|---|"]
        out += [f"| `{f['file']}` | {f['law']} | {f['kind']} | "
                f"{f['detail'].replace('|', chr(92) + '|')} |"
                for f in payload["findings"]]
    else:
        out.append("_none_")
    out += ["", "## Advisories", ""]
    if payload["advisories"]:
        out += ["| file | law | kind | detail |", "|---|---|---|---|"]
        out += [f"| `{a['file']}` | {a['law']} | {a['kind']} | "
                f"{a['detail'].replace('|', chr(92) + '|')} |"
                for a in payload["advisories"]]
    else:
        out.append("_none_")
    if payload["errors"]:
        out += ["", "## Errors", ""]
        out += [f"- `{e['file']}`: {e['detail']}" for e in payload["errors"]]
    out += ["", f"_Total: {len(payload['findings'])} finding(s), "
                f"{len(payload['advisories'])} advisory(ies)._"]
    return "\n".join(out) + "\n"


def _collect(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            lower = name.lower()
            if lower.endswith(".webmanifest") or (
                    lower.endswith(".json") and "manifest" in lower):
                found.append(os.path.join(dirpath, name))
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--root")
    ap.add_argument("--require-size", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    paths = list(args.file)
    if args.root:
        if not os.path.isdir(args.root):
            print(f"error: root not a directory: {args.root}", file=sys.stderr)
            return 1
        paths += _collect(args.root)
    if not paths:
        print("error: pass --root and/or --file", file=sys.stderr)
        return 1
    for path in paths:
        if not os.path.isfile(path):
            print(f"error: not a file: {path}", file=sys.stderr)
            return 1

    required = tuple(args.require_size) or DEFAULT_REQUIRED_SIZES
    for size in required:
        if not SIZE_TOKEN.match(size):
            print(f"error: --require-size must look like 192x192: {size}",
                  file=sys.stderr)
            return 1
    payload = audit(paths, required)
    markdown = render_md(payload)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            if args.out.lower().endswith(".json"):
                json.dump(payload, handle, indent=2, sort_keys=True)
                handle.write("\n")
            else:
                handle.write(markdown)
    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        if args.md or not args.json:
            print(markdown, end="")
    if payload["errors"]:
        return 1
    return 2 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
