"""Safe, deterministic table-row sorting for benchmark tables.

Pure Python, stdlib only, offline, deterministic. Benchmark tables sort
badly by accident: ``1,234`` string-sorts before ``89``, ``None`` raises
``TypeError`` against ``str``, ``NaN`` poisons comparisons, and ties
shuffle between paginations (https://dbsyntax.com/reference/recipes/order-by-nulls-last).
This module is the sort law those tables migrate onto:

  * NUMBERS sort as numbers when every present value parses as one
    ("auto" dtype): ``"1,234"``, ``"45.2%"``, ``" 3 "``, ``"1e3"`` are
    numbers; ``"top"`` is not, so the column falls back to string order.
  * MISSING cells — ``None``, blank/whitespace, the sentinels
    ``- – — n/a na null none`` (case-insensitive), and ``NaN`` — never
    crash the sort; ``missing=`` places them physically ``"first"`` /
    ``"last"`` (SQL ``NULLS FIRST/LAST``, pinned to the physical end
    regardless of direction), ``"drop"`` removes them (any spec missing),
    ``"raise"`` refuses the sort. PostgreSQL by default sorts nulls as
    larger than any non-null
    (https://www.postgresql.org/docs/current/queries-order.html);
    product tables put them last instead, so this module's default is
    ``"last"``.
  * TIES are resolved by EXPLICIT tie-breaker specs in priority order —
    and always by original row position last, so two runs over the same
    input return byte-identical orders (stable pagination needs a
    deterministic total order).
  * Direction is per-spec (``reverse=``), like ``ORDER BY a ASC, b DESC``.

Rows are mappings; rows are never mutated; the result is a new list.
``SortError`` (a ``ValueError``) on unknown columns, bad modes/dtypes, or
non-mapping rows. Public API: ``sort_rows``, ``sort_by_specs``,
``ColumnSort``, ``coerce_number``, ``is_missing``, ``MISSING_MODES``.
"""
from __future__ import annotations

import functools
import math
import re
from dataclasses import dataclass

__all__ = ["SortError", "ColumnSort", "MISSING_MODES", "sort_rows",
           "sort_by_specs", "coerce_number", "is_missing"]

MISSING_MODES = ("first", "last", "drop", "raise")
_DTYPES = ("auto", "number", "string")

# sentinel cells that mean "no data" in exported benchmark tables
_MISSING_TOKENS = frozenset({"", "-", "\u2013", "\u2014", "n/a", "na",
                             "null", "none", "nan", "--"})
_SPACE = "\u00a0\u2009\u202f"
_NUM_RE = re.compile(
    r"^[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
    r"(?:[eE][+-]?\d+)?%?$", re.ASCII)
_GROUP_RE = re.compile(r"^(\d{1,3})(?:,\d{3})+$")


class SortError(ValueError):
    """The sort spec is invalid: unknown column, mode, dtype, or row."""


def is_missing(value: object) -> bool:
    """True for None, NaN, or a blank/negative-dash/n-a sentinel string."""
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if isinstance(value, str):
        return value.strip().casefold() in _MISSING_TOKENS
    return False


def coerce_number(value: object) -> float | None:
    """Float for a numeric cell, None when the cell is not a number.

    Accepts int/float (NaN -> None), and strings with optional sign,
    thousands groups, decimal point, exponent, surrounding spaces and a
    trailing percent sign. ``bool`` sorts as its int value. Underscore
    literals (``"1_000"``) are REJECTED: export pipelines never emit
    them and accepting them hides malformed CSV.
    """
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return None if isinstance(value, float) and math.isnan(value) \
            else float(value)
    if not isinstance(value, str):
        return None
    text = value.strip(_SPACE).strip()
    if text.endswith("%"):
        text = text[:-1].strip(_SPACE)
    if not _NUM_RE.match(text):
        return None
    body = text.replace(",", "")
    if "," in text:
        head = text.lstrip("+-").split(".")[0]
        if not _GROUP_RE.match(head):
            return None  # "1,23" / "12,34,567" are malformed groups
    try:
        return float(body)
    except ValueError:
        return None


@dataclass(frozen=True)
class ColumnSort:
    """One ``ORDER BY`` term: column, dtype, missing placement, direction."""
    column: str
    dtype: str = "auto"
    missing: str = "last"
    reverse: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.column, str) or not self.column.strip():
            raise SortError(f"column must be a non-empty str, got "
                            f"{self.column!r}")
        if self.dtype not in _DTYPES:
            raise SortError(f"dtype must be one of {_DTYPES}, got "
                            f"{self.dtype!r}")
        if self.missing not in MISSING_MODES:
            raise SortError(f"missing must be one of {MISSING_MODES}, got "
                            f"{self.missing!r}")


def _resolve_dtype(rows: list, column: str, dtype: str) -> str:
    if dtype != "auto":
        return dtype
    for row in rows:
        value = row.get(column)
        if is_missing(value):
            continue
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            continue
        if coerce_number(value) is not None:
            continue
        return "string"
    return "number"


def _cmp_number(a: object, b: object) -> int:
    fa, fb = coerce_number(a), coerce_number(b)
    if fa is None or fb is None:
        # auto-dtype chose number, so present cells parsed; a None here
        # can only come from a value that stopped parsing — order by repr
        sa, sb = repr(a), repr(b)
        return (sa > sb) - (sa < sb)
    return (fa > fb) - (fa < fb)


def _cmp_string(a: object, b: object) -> int:
    sa, sb = (a if isinstance(a, str) else repr(a),
              b if isinstance(b, str) else repr(b))
    ca, cb = sa.casefold(), sb.casefold()
    if ca != cb:
        return (ca > cb) - (ca < cb)
    return (sa > sb) - (sa < sb)  # case-sensitive secondary: total order


def _missing_rank(value: object, mode: str) -> int | None:
    """0 = sorts before every present cell, 2 = after; None = present."""
    if not is_missing(value):
        return None
    return 0 if mode == "first" else 2


def _validate(rows, specs) -> None:
    if not isinstance(rows, list):
        raise SortError("rows must be a list of mappings")
    if not specs:
        raise SortError("at least one sort spec is required")
    columns = [s.column for s in specs]
    for row in rows:
        if not isinstance(row, dict):
            raise SortError(f"row must be a dict, got {type(row).__name__}")
        for column in columns:
            if column not in row:
                raise SortError(f"column {column!r} not present in row")


def sort_by_specs(rows: list[dict],
                  specs: tuple[ColumnSort, ...] | list[ColumnSort],
                  ) -> list[dict]:
    """Return a new list ordered by the specs; input never mutated.

    Comparison order per spec: missing placement (physical end, per the
    spec's ``missing=``), then dtype order, flipped by ``reverse``.
    Remaining ties fall through to the next spec; the last resort is the
    original row index, so equal rows keep input order and repeated runs
    are identical.
    """
    specs = list(specs)
    _validate(rows, specs)
    resolved = [(_resolve_dtype(rows, s.column, s.dtype), s) for s in specs]
    dropped: set[int] = set()
    drop_specs = [s for _, s in resolved if s.missing == "drop"]
    if drop_specs:
        for i, row in enumerate(rows):
            if any(is_missing(row.get(s.column)) for s in drop_specs):
                dropped.add(i)
    raise_specs = [s for _, s in resolved if s.missing == "raise"]
    if raise_specs:
        for i, row in enumerate(rows):
            for s in raise_specs:
                if is_missing(row.get(s.column)):
                    raise SortError(
                        f"missing value in column {s.column!r} at row "
                        f"index {i} (missing='raise')")

    def compare(item_a, item_b):
        (ia, ra), (ib, rb) = item_a, item_b
        for dtype, s in resolved:
            va, vb = ra.get(s.column), rb.get(s.column)
            ka, kb = _missing_rank(va, s.missing), _missing_rank(vb,
                                                                 s.missing)
            if ka is not None or kb is not None:
                if ka == kb:
                    continue  # both missing: tied on this spec
                if ka is None:
                    result = -1 if kb == 2 else 1   # a present, b placed
                else:
                    result = 1 if ka == 2 else -1
                # missing placement is PHYSICAL (NULLS FIRST/LAST): never
                # flipped by reverse
            else:
                cmp = _cmp_number if dtype == "number" else _cmp_string
                result = cmp(va, vb)
                if s.reverse:
                    result = -result
            if result:
                return result
        return (ia > ib) - (ia < ib)

    decorated = [(i, r) for i, r in enumerate(rows) if i not in dropped]
    return [row for _, row in sorted(decorated,
                                     key=functools.cmp_to_key(compare))]


def sort_rows(rows: list[dict], by: str, *, dtype: str = "auto",
              missing: str = "last", reverse: bool = False,
              tie_breakers: tuple[str, ...] = ()) -> list[dict]:
    """Sort benchmark ``rows`` by one column, ties broken explicitly.

    ``by``: the primary column. ``dtype``: ``"auto"`` (numeric when all
    present cells parse), ``"number"``, ``"string"``. ``missing``: where
    blank/sentinel/NaN cells go (``MISSING_MODES``). ``reverse``:
    descending on the primary column. ``tie_breakers``: extra columns
    applied in ascending priority (all ascending; use ``sort_by_specs``
    for per-direction control). Original index is the final tie-breaker,
    so the result is a deterministic total order.
    """
    specs = [ColumnSort(by, dtype=dtype, missing=missing, reverse=reverse)]
    specs.extend(ColumnSort(column) for column in tie_breakers)
    return sort_by_specs(rows, specs)
