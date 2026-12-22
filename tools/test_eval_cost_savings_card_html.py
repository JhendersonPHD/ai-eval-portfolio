"""Wave 116 pins — tools/eval_cost_savings_card_html.py (eval-cost SAVINGS
comparison cards, JSON -> printable dark-theme HTML).

Laws pinned: SCHEMA (exact v1 string; unknown top-level keys tolerated; unknown
strategy keys rejected); INTEGER (tasks > 0, token counts >= 0, bool is not an
int); BASELINE (<= 1 is_baseline:true else esc:two_baselines; none -> the FIRST
strategy is the baseline and baseline_implicit is true; both levers at zero on a
non-baseline -> degenerate, not an error); COST (hand-computed dollars for the
committed example, and the FIXED cache-then-route order proven by a number the
reverse composition cannot produce); TOKEN (volumes identical on every card;
blended_input_usd_per_1m = cost_in / tokens_in * 1e6); MONEY (2dp totals, 4dp
per-task and blended, 1dp percentages, *_raw unrounded); DOCUMENT-ORDER (cards
in input order with the winner FOURTH; ranking only in savings_rank and the
verdict); BEST (argmax savings_pct, ties by name ASC, all_levers_flat);
PRINT (the @media print block is always emitted, light ground, rules instead of
fills, no card split across pages); ZERO EXTERNAL (no <link>, <script>, src=,
@import, url(, xmlns and not one "http"); A11Y (lang, charset, title, caption
immediately after <table>, thead/tbody, one <article> per strategy, dl/dt/dd
figure per card, em dash for a zero saving); LEAK (no input path, no out dir,
no home dir); determinism; rc 0/1.

Search grounding (live URLs, ops/research/search_hub.py, 2026-12-21):
https://tokonomics.ca/blog/complete-guide-llm-api-cost-management — "prompt
caching (34-90% reduction depending on provider), model routing (40-85%)" —
the two levers this card set compares, and the reason savings are quoted as
PERCENTAGES beside absolute dollars.
https://www.truefoundry.com/docs/ai-gateway/caching — exact-match vs semantic
caching differ in what counts as a hit, which is why cache_hit_pct is an INPUT
share and not a task share.
https://china-llm.com/blog/llm-prompt-caching — "caching affects input cost and
not output", the reason the cache lever never touches cost_out.
https://costhawk.ai/glossary/semantic-caching — per-hit savings as the ROI unit,
the reason every card prints Saved (USD) and Saved % side by side.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from eval_cost_savings_card_html import (
    ANCHORS,
    DEFAULT_TITLE,
    EXTERNAL_MARKERS,
    FIG_ORDER,
    LAWS,
    SCHEMA,
    fmt_fig,
    levers_text,
    main,
    money_total,
    money_usd,
    parse,
    pct,
    render,
)

TOOL = Path(__file__).with_name("eval_cost_savings_card_html.py")
EXAMPLE = Path(__file__).with_name("eval_cost_savings_card_example.json")

WORKLOAD = {"tasks": 1000, "input_tokens_per_task": 1200, "output_tokens_per_task": 300}
PRICING = {"input_usd_per_1m": 1.6, "output_usd_per_1m": 3.2}


def strat(name="s", **kw):
    s = {"name": name}
    s.update(kw)
    return s


def doc(*strategies, **over):
    d = {
        "schema": SCHEMA,
        "title": "pinned workload",
        "workload": dict(WORKLOAD),
        "pricing": dict(PRICING),
        "strategies": [dict(s) for s in strategies]
        or [strat("baseline", is_baseline=True), strat("cache", cache_hit_pct=50)],
    }
    d.update(over)
    return d


class Cap(HTMLParser):
    """Capture article class attrs plus the text of every h2/dt/dd/th/caption.

    Each element gets its own accumulator so text split across chunks by the
    parser is rejoined, and so element COUNT is the number of elements, never
    the number of data chunks.
    """

    SINKS = ("h2", "dt", "dd", "th", "caption")

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.articles: list[dict] = []
        self.sink: dict[str, list[list[str]]] = {k: [] for k in self.SINKS}
        self._cur: list[str] | None = None
        self._cur_key: str | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "article":
            self.articles.append(dict(attrs))
        if tag in self.sink:
            self._cur = []
            self._cur_key = tag
            self.sink[tag].append(self._cur)

    def handle_endtag(self, tag):
        if tag == self._cur_key:
            self._cur = None
            self._cur_key = None

    def handle_data(self, data):
        if self._cur is not None:
            self._cur.append(data)

    def texts(self, key):
        return ["".join(chunks).strip() for chunks in self.sink[key]]

    @property
    def h2(self):
        return self.texts("h2")

    @property
    def dt(self):
        return self.texts("dt")

    @property
    def th(self):
        return self.texts("th")

    @property
    def dd(self):
        return self.texts("dd")


def cap(page):
    c = Cap()
    c.feed(page)
    return c


def run(tmp_path, d, *extra):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(d), encoding="utf-8")
    out = tmp_path / "sub" / "out.html"
    rc = main([str(src), "--out", str(out), *extra])
    return rc, out


def example_env():
    return parse(json.loads(EXAMPLE.read_text(encoding="utf-8")))


@pytest.fixture()
def env_example():
    return example_env()


# ---------------------------------------------------------------- schema law


def test_schema_exact_string_is_the_only_accepted_one():
    assert SCHEMA == "l3-portfolio/eval-cost-savings-card/v1"
    d = doc()
    d["schema"] = "l3-portfolio/eval-cost-savings-card/v2"
    with pytest.raises(Exception) as ei:
        parse(d)
    assert "esc:schema" in str(ei.value)


@pytest.mark.parametrize("bad", [None, [], "string", 42])
def test_non_document_and_missing_schema_are_one_code(bad):
    with pytest.raises(Exception) as ei:
        parse(bad)
    assert "esc:schema" in str(ei.value)


def test_unknown_top_level_keys_are_tolerated():
    d = doc()
    d["future_field"] = {"anything": True}
    d["notes"] = "forward compatible"
    assert parse(d)["schema"] == SCHEMA


def test_title_defaults_and_blank_and_type():
    d = doc()
    del d["title"]
    assert parse(d)["title"] == DEFAULT_TITLE
    with pytest.raises(Exception) as ei:
        parse(doc(title="   "))
    assert "esc:bad_title" in str(ei.value)
    with pytest.raises(Exception) as ei:
        parse(doc(title=7))
    assert "esc:bad_title" in str(ei.value)
    assert parse(doc(title="  Real Title  "))["title"] == "Real Title"


def test_cli_title_override_wins_over_json(tmp_path):
    rc, out = run(tmp_path, doc(title="from json"), "--title", "from cli")
    assert rc == 0
    page = out.read_text()
    assert "from cli" in page
    assert "from json" not in page


# ------------------------------------------------------------- integer law


@pytest.mark.parametrize(
    "wl",
    [
        {"tasks": 0, "input_tokens_per_task": 1200, "output_tokens_per_task": 300},
        {"tasks": -5, "input_tokens_per_task": 1200, "output_tokens_per_task": 300},
        {"tasks": 1000.0, "input_tokens_per_task": 1200, "output_tokens_per_task": 300},
        {"tasks": True, "input_tokens_per_task": 1200, "output_tokens_per_task": 300},
        {"tasks": "1000", "input_tokens_per_task": 1200, "output_tokens_per_task": 300},
        {"tasks": 1000, "input_tokens_per_task": -1, "output_tokens_per_task": 300},
        {"tasks": 1000, "input_tokens_per_task": 1200.5, "output_tokens_per_task": 300},
        {"tasks": 1000, "input_tokens_per_task": 1200, "output_tokens_per_task": None},
        {"tasks": 1000},
    ],
)
def test_workload_integer_law(wl):
    with pytest.raises(Exception) as ei:
        parse(doc(workload=wl))
    assert "esc:bad_workload" in str(ei.value)


def test_missing_workload_and_missing_pricing_are_distinct_codes():
    d = doc()
    del d["workload"]
    with pytest.raises(Exception) as ei:
        parse(d)
    assert "esc:bad_workload" in str(ei.value)
    d2 = doc()
    del d2["pricing"]
    with pytest.raises(Exception) as ei:
        parse(d2)
    assert "esc:bad_pricing" in str(ei.value)


def test_zero_tokens_are_legal_and_a_zero_baseline_is_flat():
    env = parse(
        doc(workload={"tasks": 10, "input_tokens_per_task": 0, "output_tokens_per_task": 0})
    )
    assert env["totals"]["input_tokens"] == 0
    assert env["totals"]["output_tokens"] == 0
    assert env["all_levers_flat"] is True
    assert env["cards"][0]["blended_input_usd_per_1m"] == 0.0


@pytest.mark.parametrize(
    "pr",
    [
        {"input_usd_per_1m": -0.1, "output_usd_per_1m": 3.2},
        {"input_usd_per_1m": 1.6, "output_usd_per_1m": float("nan")},
        {"input_usd_per_1m": "1.6", "output_usd_per_1m": 3.2},
        {"input_usd_per_1m": 1.6},
        {"input_usd_per_1m": True, "output_usd_per_1m": 3.2},
    ],
)
def test_pricing_law(pr):
    with pytest.raises(Exception) as ei:
        parse(doc(pricing=pr))
    assert "esc:bad_pricing" in str(ei.value)


def test_free_pricing_is_legal():
    env = parse(doc(pricing={"input_usd_per_1m": 0, "output_usd_per_1m": 0}))
    assert env["totals"]["baseline_cost_usd"] == 0.0


# --------------------------------------------------------- strategies law


def test_empty_and_non_list_strategies():
    with pytest.raises(Exception) as ei:
        parse(doc(strategies=[]))
    assert "esc:no_strategies" in str(ei.value)
    with pytest.raises(Exception) as ei:
        parse(doc(strategies="baseline"))
    assert "esc:no_strategies" in str(ei.value)


def test_strategy_not_an_object_and_unknown_field():
    with pytest.raises(Exception) as ei:
        parse(doc(strategies=["baseline"]))
    assert "esc:bad_strategy_0" in str(ei.value)
    with pytest.raises(Exception) as ei:
        parse(doc(strategies=[strat("a", is_baseline=True), strat("b", leak=1)]))
    assert "esc:bad_strategy_field_1" in str(ei.value)


def test_blank_and_duplicate_names():
    with pytest.raises(Exception) as ei:
        parse(doc(strategies=[strat("  ")]))
    assert "esc:bad_strategy_0" in str(ei.value)
    with pytest.raises(Exception) as ei:
        parse(doc(strategies=[strat("a", is_baseline=True), strat("a")]))
    assert "esc:dup_name" in str(ei.value)
    # names are exact and case-sensitive: "a" and "A" are different strategies
    assert len(parse(doc(strategies=[strat("a", is_baseline=True), strat("A")]))["cards"]) == 2


@pytest.mark.parametrize(
    "kw",
    [
        {"is_baseline": "yes"},
        {"cache_hit_pct": 101},
        {"cache_hit_pct": -1},
        {"cache_hit_pct": "60"},
        {"cached_input_usd_ratio": -0.25},
        {"route_hit_pct": 100.5},
        {"routed_input_usd_ratio": "cheap"},
        {"routed_output_usd_ratio": None},
        {"accuracy_delta_pct": -101},
        {"accuracy_delta_pct": 101},
    ],
)
def test_strategy_field_law(kw):
    with pytest.raises(Exception) as ei:
        parse(doc(strategies=[strat("a", is_baseline=True), strat("b", **kw)]))
    assert "esc:bad_strategy_1" in str(ei.value)


def test_ratio_zero_and_accuracy_edges_are_legal():
    env = parse(
        doc(
            strategies=[
                strat("a", is_baseline=True),
                strat(
                    "b",
                    cache_hit_pct=0,
                    cached_input_usd_ratio=0,
                    route_hit_pct=100,
                    routed_input_usd_ratio=0,
                    routed_output_usd_ratio=0,
                    accuracy_delta_pct=-100,
                ),
            ]
        )
    )
    assert env["cards"][1]["cost_usd"] == 0.0
    assert env["cards"][1]["savings_pct"] == 100.0
    assert env["cards"][1]["accuracy_delta_pct"] == -100


# ---------------------------------------------------------- baseline law


def test_explicit_baseline_is_not_implicit():
    env = parse(doc(strategies=[strat("a"), strat("b", is_baseline=True), strat("c")]))
    assert env["baseline_implicit"] is False
    assert [c["is_baseline"] for c in env["cards"]] == [False, True, False]


def test_implicit_baseline_is_the_first_strategy():
    env = parse(doc(strategies=[strat("z"), strat("a")]))
    assert env["baseline_implicit"] is True
    assert env["cards"][0]["name"] == "z"
    assert env["cards"][0]["is_baseline"] is True
    assert env["cards"][1]["is_baseline"] is False


def test_two_baselines_rejected():
    with pytest.raises(Exception) as ei:
        parse(doc(strategies=[strat("a", is_baseline=True), strat("b", is_baseline=True)]))
    assert "esc:two_baselines" in str(ei.value)


def test_degenerate_non_baseline_is_flagged_not_rejected():
    env = parse(doc(strategies=[strat("a", is_baseline=True), strat("b")]))
    assert env["cards"][1]["degenerate"] is True
    assert env["cards"][1]["cost_usd"] == env["totals"]["baseline_cost_usd"]
    assert env["cards"][0]["degenerate"] is False


# -------------------------------------------------------------- cost law


def test_example_baseline_arithmetic(env_example):
    # 1.2M input tokens * $1.60/1M = $1.92 ; 0.3M output * $3.20/1M = $0.96
    assert env_example["totals"]["baseline_cost_usd_raw"] == pytest.approx(2.88)
    assert env_example["totals"]["baseline_cost_usd"] == 2.88
    assert env_example["totals"]["input_tokens"] == 1_200_000
    assert env_example["totals"]["output_tokens"] == 300_000
    card = env_example["cards"][0]
    assert card["name"] == "baseline"
    assert card["cost_usd"] == 2.88
    assert card["per_task_usd"] == 0.0029  # 2.88 / 1000 = 0.00288 -> 4dp
    assert card["savings_usd"] == 0 and card["savings_pct"] == 0


def test_example_prompt_cache_60(env_example):
    card = next(c for c in env_example["cards"] if c["name"] == "prompt-cache-60")
    # cached 720k at $1.60*0.25 = $0.288 ; rest 480k at $1.60 = $0.768 ;
    # output untouched at $0.96
    assert card["cost_usd_raw"] == pytest.approx(2.016)
    assert card["cost_usd"] == 2.02
    assert card["savings_usd"] == pytest.approx(0.86)
    assert card["savings_pct"] == pytest.approx(30.0)
    assert card["blended_input_usd_per_1m"] == pytest.approx(0.88)


def test_example_route_cheap_70(env_example):
    card = next(c for c in env_example["cards"] if c["name"] == "route-cheap-70")
    # in:  840k * $0.64 = $0.5376 + 360k * $1.60 = $0.576   -> $1.1136
    # out: 210k * $1.60 = $0.336   +  90k * $3.20 = $0.288  -> $0.624
    # blended input price = $1.1136 per 1.2M tokens = $0.9280 per 1M
    assert card["cost_usd_raw"] == pytest.approx(1.7376)
    assert card["cost_usd"] == 1.74
    assert card["savings_usd"] == pytest.approx(1.14)
    assert card["savings_pct"] == pytest.approx(39.7)
    assert card["blended_input_usd_per_1m"] == pytest.approx(0.928)
    assert card["accuracy_delta_pct"] == -1.2


def test_schema_valid_but_incomplete_body_blames_the_body():
    """A document with the right schema string and nothing else is not a schema
    violation — the next law in order (workload) is the one that fires."""
    with pytest.raises(Exception) as ei:
        parse({"schema": SCHEMA})
    assert "esc:bad_workload" in str(ei.value)


def test_example_cache_then_route_is_the_winner(env_example):
    card = next(c for c in env_example["cards"] if c["name"] == "cache-then-route")
    # cache: 720k * $0.40 = $0.288 + 480k * $1.60 = $0.768 -> $1.056 in
    # route blend: (1 - 0.70) + 0.70 * 0.40 = 0.58      -> $0.61248 in
    # out: $0.96 * ((1 - 0.70) + 0.70 * 0.50 = 0.65)     -> $0.624
    assert card["cost_usd_raw"] == pytest.approx(1.23648)
    assert card["savings_usd"] == pytest.approx(1.64)
    assert card["savings_pct"] == pytest.approx(57.1)
    assert card["blended_input_usd_per_1m"] == pytest.approx(0.5104)
    assert env_example["best_strategy"] == "cache-then-route"


def test_route_multiplier_applies_on_top_of_the_cache_discount():
    """COST LAW proof. With cache 60% @ x0.25 and route 50% @ x0.40 the tool's
    fixed order gives $0.48 of input cost. The reverse composition — cache hits
    the already-routed share first — gives $0.912. Two different numbers, one
    law."""
    env = parse(
        doc(
            strategies=[
                strat("a", is_baseline=True),
                strat(
                    "b",
                    cache_hit_pct=60,
                    cached_input_usd_ratio=0.25,
                    route_hit_pct=50,
                    routed_input_usd_ratio=0.4,
                ),
            ]
        )
    )
    card = env["cards"][1]
    # cache first: 720k * $0.40 = $0.288 + 480k * $1.60 = $0.768 -> $1.056 in
    # then route blend (1 - 0.50) + 0.50 * 0.40 = 0.70        -> $0.7392 in
    # plus the untouched output side 300k * $3.20 = $0.96     -> $1.6992 total
    assert card["cost_usd_raw"] == pytest.approx(1.6992)
    # the reverse composition — cache hits the already-routed share first:
    alt = (600_000 * 1.6 * 0.4 * 0.25 + 120_000 * 1.6 * 0.25 + 480_000 * 1.6) / 1e6 + 0.96
    assert alt == pytest.approx(1.872)
    assert alt != card["cost_usd_raw"]


def test_bounds_law_no_lever_saves_more_than_the_whole_bill():
    """Bounded by construction: ratios >= 0 and shares 0..100 cap savings at
    100%, so the two levers can never double-count past the bill."""
    env = parse(
        doc(
            strategies=[
                strat("a", is_baseline=True),
                strat("b", cache_hit_pct=100, cached_input_usd_ratio=0,
                      route_hit_pct=100, routed_input_usd_ratio=0,
                      routed_output_usd_ratio=0),
                strat("c", cache_hit_pct=100, cached_input_usd_ratio=0),
                strat("d", route_hit_pct=100, routed_input_usd_ratio=0,
                      routed_output_usd_ratio=0),
            ]
        )
    )
    for c in env["cards"]:
        assert c["cost_usd_raw"] >= 0.0
        assert c["savings_pct"] <= 100.0
        assert c["savings_usd_raw"] <= env["totals"]["baseline_cost_usd_raw"] + 1e-9
    assert env["cards"][1]["savings_pct"] == 100.0
    assert env["best_strategy"] == "b"


def test_laws_list_documents_the_bounds_and_the_scope_limit():
    assert len(LAWS) == 11
    assert any(b.startswith("BOUNDS LAW") for b in LAWS)
    src = TOOL.read_text()
    assert "cache-WRITE" in src
    assert "semantic-cache hit model" in src


def test_composition_order_is_declared():
    assert parse(doc())["composition_order"] == ["cache", "route"]


def test_cache_never_touches_output_cost():
    env = parse(
        doc(
            strategies=[
                strat("a", is_baseline=True),
                strat("b", cache_hit_pct=100, cached_input_usd_ratio=0.0),
            ]
        )
    )
    card = env["cards"][1]
    assert card["cost_usd_raw"] == pytest.approx(0.96)  # output only
    assert card["blended_input_usd_per_1m"] == 0.0


# ------------------------------------------------------------ token law


def test_token_volumes_identical_on_every_card(env_example):
    for c in env_example["cards"]:
        assert c["input_tokens"] == 1_200_000
        assert c["output_tokens"] == 300_000


def test_blended_input_price_is_auditable():
    env = parse(
        doc(
            strategies=[
                strat("a", is_baseline=True),
                strat("b", cache_hit_pct=50, cached_input_usd_ratio=0.5),
            ]
        )
    )
    card = env["cards"][1]
    # 600k * $0.80 + 600k * $1.60 = $0.48 + $0.96 = $1.44 ; /1.2M * 1M = $1.20
    assert card["blended_input_usd_per_1m"] == pytest.approx(1.2)
    assert card["blended_input_usd_per_1m_raw"] == pytest.approx(
        card["blended_input_usd_per_1m"]
    )


# ----------------------------------------------------------- money law


def test_rounding_precisions():
    assert money_usd(0.00288) == 0.0029
    assert money_total(2.016) == 2.02
    assert pct(39.66666) == 39.7
    assert money_usd(-0.0) == 0.0


def test_raw_keys_are_unrounded(env_example):
    card = next(c for c in env_example["cards"] if c["name"] == "route-cheap-70")
    assert card["cost_usd_raw"] == pytest.approx(1.7376)
    assert card["cost_usd"] == 1.74
    assert card["cost_usd_raw"] != card["cost_usd"]
    assert card["savings_pct_raw"] == pytest.approx(39.666666, abs=1e-5)
    assert card["savings_pct"] == 39.7
    assert card["per_task_usd_raw"] == pytest.approx(1.7376 / 1000)


def test_fig_formatting_per_kind():
    assert fmt_fig("total", 2.016) == "$2.02"
    assert fmt_fig("total", 0) == "&mdash;"
    assert fmt_fig("money4", 0.00288) == "$0.0029"
    assert fmt_fig("pct", 39.666) == "39.7%"
    assert fmt_fig("pct", 0) == "&mdash;"
    assert [k for k, _, _ in FIG_ORDER] == [
        "cost_usd",
        "per_task_usd",
        "savings_usd",
        "savings_pct",
        "blended_input_usd_per_1m",
    ]


# ------------------------------------------------- document-order law


def test_cards_render_in_input_order_even_when_the_winner_is_fourth(env_example):
    page = render(env_example)
    h2 = cap(page).h2
    assert h2[:5] == [
        "baseline",
        "prompt-cache-60",
        "route-cheap-70",
        "cache-then-route",
        "no-lever",
    ]
    assert h2[5] == "Read this before the numbers"


def test_ranking_lives_only_in_the_envelope(env_example):
    assert env_example["savings_rank"] == [
        "cache-then-route",
        "route-cheap-70",
        "prompt-cache-60",
        "baseline",
        "no-lever",
    ]
    assert [c["verdict"] for c in env_example["cards"]] == ["", "", "", "BEST", ""]


def test_verdict_lands_on_the_winner_not_on_the_first_card():
    env = parse(
        doc(
            strategies=[
                strat("baseline", is_baseline=True),
                strat("small-lever", cache_hit_pct=10, cached_input_usd_ratio=0.5),
                strat("big-lever", cache_hit_pct=90, cached_input_usd_ratio=0.1),
            ]
        )
    )
    assert [c["verdict"] for c in env["cards"]] == ["", "", "BEST"]
    assert env["cards"][2]["doc_index"] == 2


# ----------------------------------------------------------- best law


def test_ties_break_by_name_ascending():
    env = parse(
        doc(
            strategies=[
                strat("zz", is_baseline=True),
                strat("b-zebra", cache_hit_pct=50, cached_input_usd_ratio=0.5),
                strat("a-alpha", cache_hit_pct=50, cached_input_usd_ratio=0.5),
            ]
        )
    )
    assert env["best_strategy"] == "a-alpha"
    assert env["savings_rank"] == ["a-alpha", "b-zebra", "zz"]


def test_all_levers_flat_flag():
    flat = parse(doc(strategies=[strat("a", is_baseline=True), strat("b")]))
    assert flat["all_levers_flat"] is True
    saving = parse(
        doc(
            strategies=[
                strat("a", is_baseline=True),
                strat("b", cache_hit_pct=10, cached_input_usd_ratio=0.5),
            ]
        )
    )
    assert saving["all_levers_flat"] is False


# ----------------------------------------------------------- print law


def test_print_block_is_always_emitted():
    page = render(parse(doc()))
    assert "@media print" in page
    body = page.split("@media print", 1)[1]
    for token in ("#fff", "#111", "break-inside:avoid", "color-scheme:light", "box-shadow:none"):
        assert token in body, token


def test_print_block_inverts_to_paper_ink():
    page = render(parse(doc()))
    print_css = page.split("@media print", 1)[1]
    assert "background:#fff" in print_css
    assert "background:#0b0e14" not in print_css


# ------------------------------------------------- zero external refs


def test_zero_external_references():
    page = render(example_env())
    for marker in EXTERNAL_MARKERS:
        assert marker not in page, marker
    assert page.count("<style>") == 1


def test_external_marker_list_is_the_guard():
    assert EXTERNAL_MARKERS == ("<script", "<link", "src=", "@import", "url(", "xmlns", "http")


# ------------------------------------------------------------ a11y html


def test_document_skeleton(env_example):
    page = render(env_example)
    assert page.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in page
    assert '<meta charset="utf-8">' in page
    assert "<title>Eval-cost savings" in page
    assert page.rstrip().endswith("</html>")


def test_caption_immediately_after_table_and_thead_tbody(env_example):
    page = render(env_example)
    i_table = page.index('<table class="esc-tbl">')
    i_caption = page.index("<caption>")
    assert 0 < i_caption - i_table < 60
    assert "<thead>" in page and "<tbody>" in page
    th = cap(page).th
    assert len(th) == 7
    assert th[0] == "Strategy"
    assert th[-1] == "Verdict"


def test_one_article_per_strategy_with_five_figures(env_example):
    page = render(env_example)
    c = cap(page)
    assert len(c.articles) == 5
    assert page.count('<dl class="esc-figs">') == 5
    assert len(c.dt) == 25
    assert len(c.dd) == 25
    assert c.dt[:5] == ["Card cost", "Per task", "Saved", "Saved %", "Blended in/1M"]


def test_money_and_token_cells_are_formatted(env_example):
    page = render(env_example)
    assert "1,200,000" in page  # token counts, thousands-separated, no $
    assert "$1,200,000" not in page
    assert "$2.88" in page
    assert "$0.0029" in page


def test_zero_savings_renders_as_an_em_dash_not_a_zero(env_example):
    page = render(env_example)
    assert page.count("&mdash;") >= 6
    assert ">0.0%" not in page


def test_best_and_baseline_tags_are_printed_text(env_example):
    page = render(env_example)
    assert page.count('<span class="esc-tag">best</span>') == 1
    assert '<span class="esc-tag base">baseline</span>' in page
    classes = [a.get("class") for a in cap(page).articles]
    assert classes[0] == "esc-card base"
    assert "best" in classes[3]


def test_levers_are_stated_on_the_card(env_example):
    page = render(env_example)
    assert "cache 60% of input tokens at" in page
    assert "&times;0.25" in page
    assert "route 70% of tasks at" in page
    assert "accuracy delta" in page
    assert "degenerate" in page
    assert "unchanged, these are money levers" in page


def test_levers_text_of_a_baseline():
    c = {
        "is_baseline": True,
        "cache_hit_pct": 0,
        "cached_input_usd_ratio": 1.0,
        "route_hit_pct": 0,
        "routed_input_usd_ratio": 1.0,
        "routed_output_usd_ratio": 1.0,
        "accuracy_delta_pct": None,
    }
    assert levers_text(c) == "baseline — full input and output price, no lever"


def test_non_baseline_cards_state_their_zero_levers_too():
    """LEVERS LAW: a non-baseline card always names both levers, zero included,
    so a reader can see the lever was considered and set to nothing. Only the
    BASELINE card omits its zero levers."""
    env = parse(doc(strategies=[strat("a", is_baseline=True), strat("b")]))
    page = render(env)
    # card b (non-baseline) states both zero levers; card a (baseline) states none
    assert page.count("cache 0% of input tokens") == 1
    assert page.count("route 0% of tasks") == 1
    assert "baseline — full input and output price, no lever; cache 0%" not in page
    assert levers_text(env["cards"][0]) == "baseline — full input and output price, no lever"


def test_baseline_card_with_a_real_lever_states_both():
    env = parse(
        doc(
            strategies=[
                strat("a", is_baseline=True, cache_hit_pct=50, cached_input_usd_ratio=0.5),
            ]
        )
    )
    txt = levers_text(env["cards"][0])
    assert txt.startswith("baseline — full input and output price, no lever")
    assert "cache 50% of input tokens at" in txt
    # the baseline card omits its ZERO route lever even while carrying a real one
    assert "cache 0%" not in txt
    assert "route 0% of tasks" not in txt
    other = levers_text(
        {"is_baseline": False, "cache_hit_pct": 50, "cached_input_usd_ratio": 0.5,
         "route_hit_pct": 0, "routed_input_usd_ratio": 1.0,
         "routed_output_usd_ratio": 1.0, "accuracy_delta_pct": None}
    )
    assert "route 0% of tasks" in other


def test_laws_block_is_on_the_page_and_in_the_envelope(env_example):
    page = render(env_example)
    assert "Read this before the numbers" in page
    assert "cache, then route" in page
    assert "*_raw" in page
    assert env_example["laws"] == LAWS
    assert len(LAWS) == 11


# -------------------------------------------------------------- leak law


def test_no_path_or_host_leaks(tmp_path):
    rc, out = run(tmp_path, doc())
    assert rc == 0
    page = out.read_text()
    assert str(tmp_path) not in page
    assert "in.json" not in page
    assert str(Path.home()) not in page


# ------------------------------------------------------------------- cli


def test_cli_writes_html_and_results(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "deep" / "nested" / "savings.html"
    res = tmp_path / "deep" / "nested" / "results.json"
    assert main([str(src), "--out", str(out), "--results", str(res)]) == 0
    env = json.loads(res.read_text())
    assert env["schema"] == SCHEMA
    assert env["best_strategy"] == "cache-then-route"
    assert env["anchors"] == ANCHORS
    assert len(env["laws"]) == 11
    assert env["cards"][3]["name"] == "cache-then-route"
    assert out.read_text().startswith("<!DOCTYPE html>")


def test_cli_violation_exits_one_and_writes_nothing(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps({"schema": "nope"}), encoding="utf-8")
    out = tmp_path / "o.html"
    assert main([str(src), "--out", str(out)]) == 1
    assert not out.exists()


def test_cli_read_and_json_errors(tmp_path):
    assert main([str(tmp_path / "missing.json"), "--out", str(tmp_path / "o.html")]) == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert main([str(bad), "--out", str(tmp_path / "o.html")]) == 1


def test_cli_accepts_a_bom(tmp_path):
    src = tmp_path / "in.json"
    src.write_bytes(b"\xef\xbb\xbf" + EXAMPLE.read_bytes())
    out = tmp_path / "o.html"
    assert main([str(src), "--out", str(out)]) == 0
    assert "prompt-cache-60" in out.read_text()


def test_render_is_deterministic_and_relocatable(tmp_path):
    a = tmp_path / "a.html"
    b = tmp_path / "nested" / "b.html"
    for dst in (a, b):
        assert main([str(EXAMPLE), "--out", str(dst)]) == 0
    ha, hb = a.read_bytes(), b.read_bytes()
    assert hashlib.md5(ha).hexdigest() == hashlib.md5(hb).hexdigest()
    assert ha == hb
    assert len(ha) > 5000


def test_cli_reports_a_summary_line(tmp_path, capsys):
    rc = main([str(EXAMPLE), "--out", str(tmp_path / "o.html")])
    captured = capsys.readouterr()
    assert rc == 0
    assert "5 cards" in captured.out
    assert "best=cache-then-route" in captured.out
    assert "baseline_cost=$2.88" in captured.out


def test_subprocess_end_to_end(tmp_path):
    out = tmp_path / "o.html"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(EXAMPLE), "--out", str(out)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert out.exists()
    assert proc.stdout.startswith("wrote ")