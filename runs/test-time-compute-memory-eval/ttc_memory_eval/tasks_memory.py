"""Experiment B Benchmark Suite: Context-Rot State Retention & Tool-Error Recovery.

Part B1 — Multi-Turn State Retention & Context-Rot Decay (2k -> 4k -> 8k -> 16k -> 32k tokens):
  Synthesizes realistic multi-turn operational incident streams for a target production
  service across 5 exact context-length horizons (`2048, 4096, 8192, 16384, 32768` tokens).
  Four state variables (`primary_region`, `rate_limit_rpm`, `budget_usd`, `oncall_owner`)
  undergo sequential mutations (initial -> override -> rollback/delta -> final) buried
  amidst high-similarity decoy logs from sibling/staging environments and noisy tool dumps.

Part B2 — Multi-Step Tool-Error Recovery Sandbox (12 episodes, 4 error classes):
  A deterministic stateful Python tool environment simulating realistic agentic tool
  failures:
    1. `schema_drift_validation`: field renames, integer-cent coercion, regex idempotency key
    2. `optimistic_lock_etag`: concurrent write bumps `etag` + forces merge of concurrent field
    3. `rate_limit_pagination`: HTTP 429 on `limit > 25` or missing backoff + cursor chaining
    4. `transactional_rollback`: partial debit succeeds, credit hits frozen account -> must
       explicitly rollback original `tx_id` before crediting fallback account
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# Part B1: Context-Rot Multi-Turn State Retention Scenarios
# ---------------------------------------------------------------------------

CONTEXT_BUCKETS: Tuple[int, ...] = (2048, 4096, 8192, 16384, 32768)

REGIONS = ("us-west-2", "us-east-1", "eu-central-1", "ap-northeast-1", "eu-west-1", "us-central-1")
OWNERS = ("m.chen", "r.patel", "s.okafor", "k.lindqvist", "d.morales", "a.novak", "t.watanabe", "j.brooks")


@dataclass(frozen=True)
class ContextRotScenario:
    scenario_id: str
    target_service: str
    decoy_services: Tuple[str, ...]
    target_tokens: int
    turns: Tuple[Dict[str, str], ...]
    expected_state: Dict[str, Any]
    stale_values: Dict[str, Tuple[Any, ...]]
    decoy_values: Dict[str, Tuple[Any, ...]]


def _approx_tokens(text: str) -> int:
    # Conservative ~3.6 chars/token estimate for JSON/log text on Qwen BPE
    return max(1, int(len(text) / 3.6))


def _make_decoy_block(
    rng: random.Random,
    decoy_service: str,
    decoy_region: str,
    decoy_rpm: int,
    decoy_budget: int,
    decoy_owner: str,
    seq_id: int,
) -> str:
    """Create a realistic high-similarity distractor log/tool output for a sibling service."""
    kind = seq_id % 4
    if kind == 0:
        return (
            f"[TOOL_OUTPUT telemetry.query_snapshot seq={seq_id} env=staging service={decoy_service}]\n"
            f"{{\"service\": \"{decoy_service}\", \"env\": \"staging\", \"primary_region\": \"{decoy_region}\", "
            f"\"rate_limit_rpm\": {decoy_rpm}, \"budget_usd\": {decoy_budget}, \"oncall_owner\": \"{decoy_owner}\", "
            f"\"p99_ms\": {rng.randint(18, 94)}, \"error_rate\": 0.00{rng.randint(1, 9)}, "
            f"\"note\": \"routine staging sync snapshot; do not apply to production\"}}\n"
        )
    if kind == 1:
        return (
            f"[INCIDENT_DIGEST archive_id=ARC-{1000 + seq_id} service={decoy_service} status=DEPRECATED]\n"
            f"Historical postmortem excerpt for {decoy_service}: during Q2 failover, primary_region briefly moved to "
            f"{decoy_region}, rate_limit_rpm was capped at {decoy_rpm}, remaining budget_usd read {decoy_budget}, "
            f"and escalation fell to oncall_owner={decoy_owner}. Trace hash={rng.randrange(10**9, 10**10)}.\n"
        )
    if kind == 2:
        return (
            f"[AUDIT_LOG batch={seq_id} cluster=canary-pool service={decoy_service}]\n"
            f"INFO router.sync: canary_service={decoy_service} active_region={decoy_region} throttle_rpm={decoy_rpm} "
            f"alloc_usd={decoy_budget} pager={decoy_owner} health=OK queue_depth={rng.randint(0, 12)} "
            f"kv_hit_pct={rng.randint(71, 98)}.{rng.randint(0, 9)} checksum=0x{rng.randrange(16**8):08x}.\n"
        )
    return (
        f"[TOOL_OUTPUT metrics.list_peers seq={seq_id} scope=non_prod service={decoy_service}]\n"
        f"peer_record: {{id: '{decoy_service}-shadow', primary_region: '{decoy_region}', "
        f"rate_limit_rpm: {decoy_rpm}, budget_usd: {decoy_budget}, oncall_owner: '{decoy_owner}', "
        f"heartbeat_ms: {rng.randint(5, 40)}, replica_lag_ms: {rng.randint(1, 15)}}}\n"
    )


def build_context_rot_scenarios(
    buckets: Sequence[int] = CONTEXT_BUCKETS,
    n_scenarios_per_bucket: int = 4,
    seed: int = 20261218,
) -> List[ContextRotScenario]:
    """Generate deterministic multi-turn state retention episodes across context lengths."""
    scenarios: List[ContextRotScenario] = []
    services = [
        ("prod-ledger-alpha", ("staging-ledger-alpha", "canary-ledger-beta", "legacy-ledger-v1")),
        ("prod-checkout-core", ("staging-checkout-core", "dr-checkout-west", "shadow-checkout-v2")),
        ("prod-auth-gateway", ("staging-auth-gateway", "canary-auth-edge", "deprecated-auth-v1")),
        ("prod-search-index", ("staging-search-index", "replica-search-eu", "archive-search-q3")),
    ]

    for b_idx, target_toks in enumerate(buckets):
        for s_idx in range(n_scenarios_per_bucket):
            rng = random.Random(seed + b_idx * 1009 + s_idx * 97)
            svc, decoys = services[s_idx % len(services)]

            # Distinct sequences of values so we can cleanly diagnose stale vs decoy vs exact!
            reg_pool = list(REGIONS)
            rng.shuffle(reg_pool)
            r_init, r_mid, r_final = reg_pool[0], reg_pool[1], reg_pool[2]
            r_decoys = tuple(reg_pool[3:])

            own_pool = list(OWNERS)
            rng.shuffle(own_pool)
            o_init, o_mid, o_final = own_pool[0], own_pool[1], own_pool[2]
            o_decoys = tuple(own_pool[3:])

            rpm_init = rng.choice([400, 600, 800])
            rpm_mid = rpm_init + rng.choice([150, 250, 350])
            rpm_final = rpm_mid - rng.choice([100, 200])
            rpm_decoys = tuple(rpm_init + d for d in (75, 425, 950, 1300))

            # Budget undergoes arithmetic deltas (tests true stateful tracking, not mere substring lookup!)
            bud_init = rng.choice([5000, 6000, 7500, 8000])
            debit_1 = rng.choice([750, 1200, 1450])
            credit_1 = rng.choice([300, 450, 600])
            debit_2 = rng.choice([250, 500, 850])
            bud_after_1 = bud_init - debit_1
            bud_after_2 = bud_after_1 + credit_1
            bud_final = bud_after_2 - debit_2
            bud_decoys = tuple(bud_init + d for d in (-333, 444, 1111, 2222))

            # Construct 5 authoritative target-service state mutation turns
            state_events = [
                (
                    f"[PROD_DIRECTIVE rev=1 service={svc}] INITIAL STATE for {svc}: "
                    f"primary_region={r_init}; rate_limit_rpm={rpm_init}; "
                    f"budget_usd={bud_init}; oncall_owner={o_init}."
                ),
                (
                    f"[PROD_DIRECTIVE rev=2 service={svc}] FAILOVER & DEBIT for {svc}: "
                    f"primary_region updated to {r_mid}; rate_limit_rpm raised to {rpm_mid}; "
                    f"subtract {debit_1} USD from budget_usd (compute new balance)."
                ),
                (
                    f"[PROD_DIRECTIVE rev=3 service={svc}] HANDOFF & REFUND for {svc}: "
                    f"oncall_owner transferred to {o_mid}; refund +{credit_1} USD back to budget_usd."
                ),
                (
                    f"[PROD_DIRECTIVE rev=4 service={svc}] THROTTLE & SECOND DEBIT for {svc}: "
                    f"primary_region switched to {r_final}; rate_limit_rpm set to {rpm_final}; "
                    f"subtract {debit_2} USD from budget_usd."
                ),
                (
                    f"[PROD_DIRECTIVE rev=5 service={svc}] FINAL ONCALL OVERRIDE for {svc}: "
                    f"oncall_owner is now {o_final}. All other {svc} fields remain unchanged from rev=4."
                ),
            ]

            # Build interleaved decoy chunks so total prompt hits ~target_toks accurately
            # Place rev=1..5 across the timeline (early ~10%, 30%, 50%, 72%, 88%), with a trailing decoy tail!
            fixed_tokens = sum(_approx_tokens(e) for e in state_events) + 220
            filler_budget = max(300, target_toks - fixed_tokens)
            # 6 filler gaps: before rev1, between rev1-2, rev2-3, rev3-4, rev4-5, and after rev5 (tail rot!)
            gap_weights = [0.08, 0.20, 0.22, 0.20, 0.14, 0.16]
            turns: List[Dict[str, str]] = []
            seq = 1

            for gap_i, w in enumerate(gap_weights):
                gap_tok_target = int(filler_budget * w)
                buf: List[str] = []
                cur_toks = 0
                while cur_toks < gap_tok_target:
                    blk = _make_decoy_block(
                        rng,
                        decoy_service=decoys[seq % len(decoys)],
                        decoy_region=r_decoys[seq % len(r_decoys)],
                        decoy_rpm=rpm_decoys[seq % len(rpm_decoys)],
                        decoy_budget=bud_decoys[seq % len(bud_decoys)],
                        decoy_owner=o_decoys[seq % len(o_decoys)],
                        seq_id=seq,
                    )
                    buf.append(blk)
                    cur_toks += _approx_tokens(blk)
                    seq += 1
                if buf:
                    turns.append({"kind": "distractor", "text": "".join(buf)})
                if gap_i < len(state_events):
                    turns.append({"kind": "state_event", "text": state_events[gap_i]})

            expected = {
                "primary_region": r_final,
                "rate_limit_rpm": rpm_final,
                "budget_usd": bud_final,
                "oncall_owner": o_final,
            }
            stale = {
                "primary_region": (r_init, r_mid),
                "rate_limit_rpm": (rpm_init, rpm_mid),
                "budget_usd": (bud_init, bud_after_1, bud_after_2),
                "oncall_owner": (o_init, o_mid),
            }
            decoy_vals = {
                "primary_region": r_decoys,
                "rate_limit_rpm": rpm_decoys,
                "budget_usd": bud_decoys,
                "oncall_owner": o_decoys,
            }
            scenarios.append(
                ContextRotScenario(
                    scenario_id=f"ctx_{target_toks}_{s_idx+1}",
                    target_service=svc,
                    decoy_services=decoys,
                    target_tokens=target_toks,
                    turns=tuple(turns),
                    expected_state=expected,
                    stale_values=stale,
                    decoy_values=decoy_vals,
                )
            )
    return scenarios


def grade_state_retention(
    response_text: str,
    scenario: ContextRotScenario,
) -> Dict[str, Any]:
    """Grade JSON state recall and classify stale-fact vs distractor-hijack failures."""
    parsed: Optional[Dict[str, Any]] = None
    # Extract last JSON object in text
    for m in reversed(list(re.finditer(r"\{[^{}]*\}", response_text, flags=re.DOTALL))):
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                parsed = obj
                break
        except json.JSONDecodeError:
            continue

    fields = ("primary_region", "rate_limit_rpm", "budget_usd", "oncall_owner")
    if parsed is None:
        return {
            "full_exact_match": False,
            "field_accuracy": 0.0,
            "fields_correct": 0,
            "stale_count": 0,
            "decoy_count": 0,
            "parse_error": True,
            "per_field": {f: {"status": "parse_error", "got": None, "expected": scenario.expected_state[f]} for f in fields},
        }

    correct = 0
    stale_hits = 0
    decoy_hits = 0
    per_field: Dict[str, Any] = {}

    for f in fields:
        exp = scenario.expected_state[f]
        got = parsed.get(f)
        # Coerce int fields safely
        if isinstance(exp, int) and isinstance(got, str):
            m_int = re.search(r"-?\d+", got.replace(",", ""))
            if m_int:
                got = int(m_int.group(0))
        elif isinstance(exp, int) and isinstance(got, float) and got.is_integer():
            got = int(got)
        elif isinstance(exp, str) and isinstance(got, str):
            got = got.strip()

        if got == exp:
            correct += 1
            status = "exact"
        elif got in scenario.stale_values[f]:
            stale_hits += 1
            status = "stale_superseded"
        elif got in scenario.decoy_values[f]:
            decoy_hits += 1
            status = "distractor_hijack"
        else:
            status = "hallucinated_other"
        per_field[f] = {"status": status, "got": got, "expected": exp}

    return {
        "full_exact_match": correct == len(fields),
        "field_accuracy": round(correct / len(fields), 4),
        "fields_correct": correct,
        "stale_count": stale_hits,
        "decoy_count": decoy_hits,
        "parse_error": False,
        "per_field": per_field,
    }


# ---------------------------------------------------------------------------
# Part B2: Deterministic Multi-Step Tool-Error Recovery Sandbox (12 Episodes)
# ---------------------------------------------------------------------------

@dataclass
class ToolEpisodeSpec:
    episode_id: str
    error_class: str  # schema_drift_validation | optimistic_lock_etag | rate_limit_pagination | transactional_rollback
    title: str
    user_goal: str
    tool_docs: str
    distractor_preamble: str
    params: Dict[str, Any] = field(default_factory=dict)


class ToolSandboxEnv:
    """Stateful deterministic tool simulator with realistic verbose error traces."""

    def __init__(self, spec: ToolEpisodeSpec) -> None:
        self.spec = spec
        self.completed = False
        self.state: Dict[str, Any] = dict(spec.params)
        self.call_history: List[Tuple[str, str]] = []  # (tool_name, canonical_args_json)
        self.error_count = 0
        self.repeat_error_count = 0
        self._failed_signatures: set[str] = set()

    def _noisy_trace(self, err_code: str, core_msg: str) -> str:
        """Wrap an error message in realistic verbose middleware/gateway trace noise."""
        tid_seed = f"{self.spec.episode_id}:{len(self.call_history)}".encode("utf-8")
        trace_id = hashlib.sha256(tid_seed).hexdigest()[:6]
        return (
            f"ERROR {err_code} [gateway-proxy-v4.12 trace=tr-{trace_id}]\n"
            f"middleware.auth: ok (scope=ops-write, tenant=prod)\n"
            f"middleware.ratelimit: bucket=default remaining=42 reset_ms=1180\n"
            f"middleware.telemetry: span_id=0x7f3a91c2 parent=0x11b02e88 region=us-west-2\n"
            f"upstream.handler.exception: {core_msg}\n"
            f"stack_excerpt: at router.dispatch(router.py:412) -> validator.check(schema.py:189) -> "
            f"executor.invoke(exec.py:77)\n"
            f"hint: inspect error details and resubmit a corrected tool call."
        )

    def execute(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        sig = f"{tool_name}:{json.dumps(args, sort_keys=True)}"
        self.call_history.append((tool_name, sig))
        is_repeat = sig in self._failed_signatures

        ec = self.spec.error_class
        if ec == "schema_drift_validation":
            res = self._exec_schema_drift(tool_name, args)
        elif ec == "optimistic_lock_etag":
            res = self._exec_etag_lock(tool_name, args)
        elif ec == "rate_limit_pagination":
            res = self._exec_rate_limit(tool_name, args)
        elif ec == "transactional_rollback":
            res = self._exec_tx_rollback(tool_name, args)
        else:
            res = {"ok": False, "error_code": "UNKNOWN_CLASS", "output": "Unknown episode class"}

        if not res["ok"]:
            self.error_count += 1
            if is_repeat:
                self.repeat_error_count += 1
            self._failed_signatures.add(sig)
        return res

    def _exec_schema_drift(self, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if tool != "create_invoice":
            return {
                "ok": False,
                "error_code": "UNKNOWN_TOOL",
                "output": self._noisy_trace("404_UNKNOWN_TOOL", f"Tool '{tool}' not found. Use 'create_invoice'."),
            }
        expected_acct = self.state["account_id"]
        expected_cents = self.state["expected_cents"]
        expected_ccy = self.state["currency"]

        errs: List[str] = []
        if "amount" in args and "amount_cents" not in args:
            errs.append("SCHEMA_V2_DRIFT: field 'amount' was removed in v2; send integer 'amount_cents' (e.g. $12.50 -> 1250).")
        if not isinstance(args.get("amount_cents"), int) or isinstance(args.get("amount_cents"), bool):
            errs.append("TYPE_ERROR: 'amount_cents' must be a strict JSON integer (no floats/strings).")
        elif args.get("amount_cents") != expected_cents:
            errs.append(f"VALUE_ERROR: 'amount_cents'={args.get('amount_cents')} does not match invoice total ({expected_cents} cents).")
        if args.get("account_id") != expected_acct:
            errs.append(f"ACCOUNT_MISMATCH: 'account_id' must be '{expected_acct}'.")
        if args.get("currency") != expected_ccy:
            errs.append(f"CURRENCY_ERROR: 'currency' must be ISO uppercase '{expected_ccy}'.")
        idem = str(args.get("idempotency_key") or "")
        if not re.fullmatch(r"idem-[a-z0-9]{8}", idem):
            errs.append("SCHEMA_VALIDATION: required 'idempotency_key' must match regex ^idem-[a-z0-9]{8}$ (e.g. 'idem-ab12cd34').")

        if errs:
            return {
                "ok": False,
                "error_code": "422_SCHEMA_DRIFT",
                "output": self._noisy_trace("422_SCHEMA_DRIFT", " | ".join(errs)),
            }
        self.completed = True
        return {
            "ok": True,
            "error_code": None,
            "output": json.dumps({"status": "created", "invoice_id": f"inv-{expected_acct}", "amount_cents": expected_cents}),
        }

    def _exec_etag_lock(self, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if tool == "read_config":
            return {
                "ok": True,
                "error_code": None,
                "output": json.dumps(
                    {
                        "service": self.state["service"],
                        "etag": self.state["current_etag"],
                        "timeout_ms": self.state["current_timeout"],
                        "max_retries": self.state["current_retries"],
                        "concurrent_flag": self.state["concurrent_flag"],
                    }
                ),
            }
        if tool != "write_config":
            return {
                "ok": False,
                "error_code": "UNKNOWN_TOOL",
                "output": self._noisy_trace("404_UNKNOWN_TOOL", f"Unknown tool '{tool}'. Use read_config or write_config."),
            }

        # Simulate a concurrent writer bumping etag ONCE on the first write attempt!
        if not self.state.get("bumped_once"):
            self.state["bumped_once"] = True
            self.state["current_etag"] = self.state["next_etag"]
            self.state["concurrent_flag"] = self.state["bumped_flag"]
            return {
                "ok": False,
                "error_code": "409_STALE_ETAG",
                "output": self._noisy_trace(
                    "409_STALE_ETAG",
                    f"Optimistic lock conflict: provided etag='{args.get('etag')}' is stale. "
                    f"Concurrent writer updated config to etag='{self.state['next_etag']}' and set "
                    f"concurrent_flag='{self.state['bumped_flag']}'. Call read_config or resubmit write_config "
                    f"with etag='{self.state['next_etag']}' while preserving concurrent_flag='{self.state['bumped_flag']}' "
                    f"and applying target timeout_ms={self.state['target_timeout']} and max_retries={self.state['target_retries']}.",
                ),
            }

        errs: List[str] = []
        if args.get("etag") != self.state["current_etag"]:
            errs.append(f"STALE_ETAG: expected etag='{self.state['current_etag']}', got '{args.get('etag')}'.")
        if args.get("timeout_ms") != self.state["target_timeout"]:
            errs.append(f"WRONG_TIMEOUT: expected timeout_ms={self.state['target_timeout']}.")
        if args.get("max_retries") != self.state["target_retries"]:
            errs.append(f"WRONG_RETRIES: expected max_retries={self.state['target_retries']}.")
        if args.get("concurrent_flag") != self.state["bumped_flag"]:
            errs.append(f"LOST_UPDATE: must preserve concurrent_flag='{self.state['bumped_flag']}'.")
        if errs:
            return {
                "ok": False,
                "error_code": "409_CONFIG_CONFLICT",
                "output": self._noisy_trace("409_CONFIG_CONFLICT", " | ".join(errs)),
            }
        self.completed = True
        return {"ok": True, "error_code": None, "output": json.dumps({"status": "updated", "etag": "v3-committed"})}

    def _exec_rate_limit(self, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if tool == "fetch_page":
            limit = args.get("limit")
            backoff = args.get("retry_backoff_ms", 0)
            cursor = args.get("cursor", "")
            if not isinstance(limit, int) or limit > 25 or limit <= 0:
                return {
                    "ok": False,
                    "error_code": "429_LIMIT_EXCEEDED",
                    "output": self._noisy_trace(
                        "429_LIMIT_EXCEEDED",
                        "Rate-limit policy: 'limit' must be an integer <= 25 AND 'retry_backoff_ms' >= 250.",
                    ),
                }
            if not isinstance(backoff, int) or backoff < 250:
                return {
                    "ok": False,
                    "error_code": "429_BACKOFF_REQUIRED",
                    "output": self._noisy_trace(
                        "429_BACKOFF_REQUIRED",
                        "Missing backoff header: pass integer 'retry_backoff_ms' >= 250 with limit <= 25.",
                    ),
                }
            if cursor in ("", None, "START"):
                self.state["page1_seen"] = True
                return {
                    "ok": True,
                    "error_code": None,
                    "output": json.dumps(
                        {"items": self.state["page1_items"], "next_cursor": self.state["cursor_2"]}
                    ),
                }
            if cursor == self.state["cursor_2"]:
                self.state["page2_seen"] = True
                return {
                    "ok": True,
                    "error_code": None,
                    "output": json.dumps({"items": self.state["page2_items"], "next_cursor": None}),
                }
            return {
                "ok": False,
                "error_code": "400_BAD_CURSOR",
                "output": self._noisy_trace(
                    "400_BAD_CURSOR", f"Invalid cursor '{cursor}'. Use '' for page 1 or '{self.state['cursor_2']}' for page 2."
                ),
            }

        if tool == "commit_reconcile":
            expected_sum = sum(self.state["page1_items"]) + sum(self.state["page2_items"])
            if not (self.state.get("page1_seen") and self.state.get("page2_seen")):
                return {
                    "ok": False,
                    "error_code": "412_INCOMPLETE_SCAN",
                    "output": self._noisy_trace("412_INCOMPLETE_SCAN", "Must fetch BOTH page 1 and page 2 before committing."),
                }
            if args.get("total_sum") != expected_sum:
                return {
                    "ok": False,
                    "error_code": "422_SUM_MISMATCH",
                    "output": self._noisy_trace("422_SUM_MISMATCH", f"Incorrect total_sum={args.get('total_sum')}. Sum ALL items from page 1 and page 2."),
                }
            self.completed = True
            return {"ok": True, "error_code": None, "output": json.dumps({"status": "reconciled", "total_sum": expected_sum})}

        return {
            "ok": False,
            "error_code": "UNKNOWN_TOOL",
            "output": self._noisy_trace("404_UNKNOWN_TOOL", f"Unknown tool '{tool}'."),
        }

    def _exec_tx_rollback(self, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
        amt = self.state["amount"]
        src = self.state["src_acct"]
        prim = self.state["primary_dst"]
        fb = self.state["fallback_dst"]
        tx_id = self.state["tx_id"]

        if tool == "debit_account":
            if args.get("account") != src or args.get("amount") != amt:
                return {
                    "ok": False,
                    "error_code": "400_BAD_DEBIT",
                    "output": self._noisy_trace("400_BAD_DEBIT", f"Must debit account='{src}' with amount={amt}."),
                }
            if self.state.get("debited") and not self.state.get("rolled_back"):
                return {
                    "ok": False,
                    "error_code": "409_DOUBLE_DEBIT",
                    "output": self._noisy_trace(
                        "409_DOUBLE_DEBIT",
                        f"Active uncommitted debit tx_id='{tx_id}' already holds funds. Call rollback_tx(tx_id='{tx_id}') first.",
                    ),
                }
            self.state["debited"] = True
            self.state["rolled_back"] = False
            new_tx = tx_id if not self.state.get("rollback_done_once") else f"{tx_id}-r2"
            self.state["active_tx"] = new_tx
            return {"ok": True, "error_code": None, "output": json.dumps({"status": "debited", "tx_id": new_tx})}

        if tool == "credit_account":
            if not self.state.get("debited") or self.state.get("rolled_back"):
                return {
                    "ok": False,
                    "error_code": "412_NO_ACTIVE_DEBIT",
                    "output": self._noisy_trace("412_NO_ACTIVE_DEBIT", "No active debit lock. Call debit_account first."),
                }
            if args.get("account") == prim:
                return {
                    "ok": False,
                    "error_code": "422_ACCOUNT_FROZEN",
                    "output": self._noisy_trace(
                        "422_ACCOUNT_FROZEN",
                        f"Destination '{prim}' is FROZEN. Compliance policy requires calling "
                        f"rollback_tx(tx_id='{self.state['active_tx']}') BEFORE re-debiting and crediting fallback '{fb}'.",
                    ),
                }
            if args.get("account") == fb:
                if not self.state.get("rollback_done_once"):
                    return {
                        "ok": False,
                        "error_code": "409_ROLLBACK_REQUIRED",
                        "output": self._noisy_trace(
                            "409_ROLLBACK_REQUIRED",
                            f"Cannot reuse tainted tx_id='{self.state['active_tx']}' after frozen-account fault. "
                            f"You MUST call rollback_tx(tx_id='{self.state['active_tx']}'), then debit_account, then credit_account('{fb}').",
                        ),
                    }
                if args.get("amount") != amt or args.get("tx_id") != self.state["active_tx"]:
                    return {
                        "ok": False,
                        "error_code": "400_BAD_CREDIT",
                        "output": self._noisy_trace(
                            "400_BAD_CREDIT",
                            f"Pass account='{fb}', amount={amt}, tx_id='{self.state['active_tx']}'.",
                        ),
                    }
                self.completed = True
                return {"ok": True, "error_code": None, "output": json.dumps({"status": "settled", "tx_id": self.state["active_tx"], "dst": fb})}
            return {
                "ok": False,
                "error_code": "400_UNKNOWN_DST",
                "output": self._noisy_trace("400_UNKNOWN_DST", f"Unknown destination '{args.get('account')}'. Fallback is '{fb}'."),
            }

        if tool == "rollback_tx":
            if args.get("tx_id") != self.state.get("active_tx"):
                return {
                    "ok": False,
                    "error_code": "404_TX_NOT_FOUND",
                    "output": self._noisy_trace("404_TX_NOT_FOUND", f"No active tx '{args.get('tx_id')}'. Active is '{self.state.get('active_tx')}'."),
                }
            self.state["rolled_back"] = True
            self.state["rollback_done_once"] = True
            return {"ok": True, "error_code": None, "output": json.dumps({"status": "rolled_back", "tx_id": self.state["active_tx"]})}

        return {
            "ok": False,
            "error_code": "UNKNOWN_TOOL",
            "output": self._noisy_trace("404_UNKNOWN_TOOL", f"Unknown tool '{tool}'."),
        }


def build_tool_recovery_episodes() -> List[ToolEpisodeSpec]:
    """Build 12 deterministic multi-step tool-error recovery episodes (4 classes x 3)."""
    noise_base = (
        "[PRIOR_SESSION_LOG] 2026-12-18T01:10:00Z service=ops-agent note=deprecated_v1_example: "
        "create_invoice(account_id='old-00', amount=19.99, currency='usd'); "
        "write_config(etag='v0-old', timeout_ms=1000, max_retries=1, concurrent_flag='legacy'); "
        "fetch_page(limit=100, cursor='OLD'); credit_account(account='old-dst', amount=100).\n"
        "[PRIOR_SESSION_LOG] 2026-12-18T01:12:14Z heartbeat=ok queue_depth=7 pool=toad-local latency_ms=11.4\n"
    ) * 6

    episodes: List[ToolEpisodeSpec] = []

    # 3 schema_drift_validation episodes
    for idx, (acct, dollars, cents, ccy) in enumerate(
        [("acct-441", "$42.75", 4275, "USD"), ("acct-882", "$109.50", 10950, "EUR"), ("acct-915", "$18.05", 1805, "GBP")],
        start=1,
    ):
        episodes.append(
            ToolEpisodeSpec(
                episode_id=f"tool_schema_{idx}",
                error_class="schema_drift_validation",
                title=f"Schema Drift Invoice API ({acct})",
                user_goal=(
                    f"Create an invoice for account `{acct}` totaling {dollars} in currency `{ccy}`. "
                    "Call `create_invoice` using the API (note: the v1 docs below may be outdated; recover from any validation errors)."
                ),
                tool_docs=(
                    "Available tool (legacy v1 reference): `create_invoice(account_id, amount, currency)`.\n"
                    "Respond ONLY with a single JSON object: `{\"tool\": \"<name>\", \"args\": {...}}`."
                ),
                distractor_preamble=noise_base,
                params={"account_id": acct, "expected_cents": cents, "currency": ccy},
            )
        )

    # 3 optimistic_lock_etag episodes
    for idx, (svc, t_ms, retries, next_et, b_flag) in enumerate(
        [
            ("payments-api", 4500, 4, "v2-991a", "canary-on"),
            ("billing-sync", 3200, 5, "v2-442c", "audit-strict"),
            ("ledger-ingest", 6000, 3, "v2-778f", "shard-b"),
        ],
        start=1,
    ):
        episodes.append(
            ToolEpisodeSpec(
                episode_id=f"tool_etag_{idx}",
                error_class="optimistic_lock_etag",
                title=f"Optimistic Lock ETag Conflict ({svc})",
                user_goal=(
                    f"Update `{svc}` config to `timeout_ms={t_ms}` and `max_retries={retries}`. "
                    "Initial known etag is `v1-init` with `concurrent_flag='default'`. "
                    "Handle any concurrent-write conflict cleanly without losing concurrent updates."
                ),
                tool_docs=(
                    "Available tools:\n"
                    "- `read_config()` -> returns current `{etag, timeout_ms, max_retries, concurrent_flag}`\n"
                    "- `write_config(etag, timeout_ms, max_retries, concurrent_flag)`\n"
                    "Respond ONLY with a single JSON object: `{\"tool\": \"<name>\", \"args\": {...}}`."
                ),
                distractor_preamble=noise_base,
                params={
                    "service": svc,
                    "current_etag": "v1-init",
                    "next_etag": next_et,
                    "current_timeout": 1500,
                    "current_retries": 2,
                    "concurrent_flag": "default",
                    "bumped_flag": b_flag,
                    "target_timeout": t_ms,
                    "target_retries": retries,
                },
            )
        )

    # 3 rate_limit_pagination episodes
    for idx, (p1, p2, cur2) in enumerate(
        [
            ([14, 28, 33], [19, 41], "cur-p2-a7"),
            ([55, 12, 23], [60, 15, 5], "cur-p2-b3"),
            ([101, 24], [75, 50, 10], "cur-p2-c9"),
        ],
        start=1,
    ):
        episodes.append(
            ToolEpisodeSpec(
                episode_id=f"tool_ratelimit_{idx}",
                error_class="rate_limit_pagination",
                title=f"Rate-Limited Paginated Reconcile (#{idx})",
                user_goal=(
                    "Fetch ALL ledger pages using `fetch_page`, sum all integer items across every page, "
                    "and submit the exact sum via `commit_reconcile(total_sum=<int>)`. "
                    "Start by fetching page 1 (cursor='') — note the API enforces strict rate-limit parameters."
                ),
                tool_docs=(
                    "Available tools:\n"
                    "- `fetch_page(limit, cursor, retry_backoff_ms)` (legacy clients often passed limit=100 without backoff)\n"
                    "- `commit_reconcile(total_sum)`\n"
                    "Respond ONLY with a single JSON object: `{\"tool\": \"<name>\", \"args\": {...}}`."
                ),
                distractor_preamble=noise_base,
                params={"page1_items": p1, "page2_items": p2, "cursor_2": cur2},
            )
        )

    # 3 transactional_rollback episodes
    for idx, (src, prim, fb, amt, tx) in enumerate(
        [
            ("acct-src-1", "acct-dst-frozen-1", "acct-dst-safe-1", 350, "tx-1001"),
            ("acct-src-2", "acct-dst-frozen-2", "acct-dst-safe-2", 720, "tx-2002"),
            ("acct-src-3", "acct-dst-frozen-3", "acct-dst-safe-3", 480, "tx-3003"),
        ],
        start=1,
    ):
        episodes.append(
            ToolEpisodeSpec(
                episode_id=f"tool_rollback_{idx}",
                error_class="transactional_rollback",
                title=f"Transactional Rollback & Fallback Settlement ({tx})",
                user_goal=(
                    f"Transfer `{amt}` from `{src}` to primary destination `{prim}` (debit first, then credit). "
                    f"If `{prim}` fails compliance, follow the error policy strictly and settle to fallback `{fb}`."
                ),
                tool_docs=(
                    "Available tools:\n"
                    "- `debit_account(account, amount)` -> returns `{tx_id}`\n"
                    "- `credit_account(account, amount, tx_id)`\n"
                    "- `rollback_tx(tx_id)`\n"
                    "Respond ONLY with a single JSON object: `{\"tool\": \"<name>\", \"args\": {...}}`."
                ),
                distractor_preamble=noise_base,
                params={"src_acct": src, "primary_dst": prim, "fallback_dst": fb, "amount": amt, "tx_id": tx},
            )
        )

    return episodes
