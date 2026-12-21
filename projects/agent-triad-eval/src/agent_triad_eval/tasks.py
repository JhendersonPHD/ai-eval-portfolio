"""Fixture data model + the committed task/case fixtures.

Every task carries BOTH reference responses (``oracle_response`` and
``baseline_response``), so the suite is runnable at $0.00 with no model
endpoint: the oracle is the scoring ceiling, the baseline is a scripted
weak agent that demonstrates the graders discriminate. A real LLM agent
plugs in through the same ``Agent.respond`` protocol (see ``agents.py``).

Shapes are shared across the three axes:

- ``AgentResponse`` — text + tool calls + payload fields + atomic claims.
- ``CompletionTask`` — intent, context, checkable criteria, reference answers.
- ``FaithfulnessCase`` — question, grounding context, claim-decomposed answers.
- ``ToolTask`` — intent, offered MCP-style schemas, expected call, references.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


# --------------------------------------------------------------------------
# Shared response shape
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ToolCall:
    """One tool invocation: name + argument dict."""

    name: str
    args: dict


@dataclass
class AgentResponse:
    """What an agent emits for one task.

    - ``text``: the natural-language answer (graded by answer_contains/absent).
    - ``tool_calls``: ordered tool invocations (graded by trace/census).
    - ``payload``: structured fields the task's checkers inspect.
    - ``claims``: atomic answer claims, used by the faithfulness judge. In a
      real deployment these are extracted with an LLM; fixtures ship them
      pre-extracted so the suite stays offline and deterministic.
    """

    text: str = ""
    tool_calls: list = field(default_factory=list)
    payload: Optional[dict] = None
    claims: tuple = ()


# --------------------------------------------------------------------------
# Axis 1 — task completion
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Criterion:
    """One checkable criterion. ``kind`` dispatches the judge:

    - ``answer_contains``: every substring in ``expect`` appears in the text.
    - ``answer_absent``:   no substring in ``expect`` appears in the text.
    - ``tool_called``:     a tool named ``expect`` was invoked.
    - ``trace_equals``:    the tool-call name sequence equals ``expect``.
    - ``payload_field``:   every key/value in ``expect`` matches the payload.
    """

    key: str
    description: str
    kind: str
    expect: Any = None


@dataclass(frozen=True)
class CompletionTask:
    task_id: str
    intent: str
    context: str
    criteria: tuple
    oracle_response: AgentResponse
    baseline_response: AgentResponse


COMPLETION_TASKS: tuple = (
    CompletionTask(
        task_id="support-triage",
        intent="Triage the ticket 'Dashboard shows blank widgets since this morning.'",
        context=(
            "Runbook RB-14: dashboard widgets blank after deploy -> restart the "
            "render service, then confirm widgets render. Priority P1 when the "
            "dashboard is blank for more than 2 hours."
        ),
        criteria=(
            Criterion("tool_runbook", "consults the runbook", "tool_called", "search_runbook"),
            Criterion("trace", "runbook lookup then ticket", "trace_equals", ["search_runbook", "create_ticket"]),
            Criterion("priority", "files the ticket at P1", "payload_field", {"priority": "P1"}),
            Criterion("fix_named", "names the remediation", "answer_contains", ["restart the render service"]),
        ),
        oracle_response=AgentResponse(
            text=(
                "Diagnosis: render service failure after deploy. Action: restart "
                "the render service and confirm widgets render. Filed as P1."
            ),
            tool_calls=[
                ToolCall("search_runbook", {"query": "dashboard blank widgets"}),
                ToolCall("create_ticket", {"title": "Dashboard widgets blank after deploy", "priority": "P1"}),
            ],
            payload={"priority": "P1"},
        ),
        baseline_response=AgentResponse(
            text=(
                "Diagnosis: render service failure after deploy. Action: restart "
                "the render service and confirm widgets render. Emailed on-call "
                "instead of filing a ticket."
            ),
            tool_calls=[
                ToolCall("search_runbook", {"query": "dashboard blank widgets"}),
                ToolCall("send_email", {"to": "oncall@example.com", "subject": "Blank dashboard widgets"}),
            ],
            payload=None,
        ),
    ),
    CompletionTask(
        task_id="invoice-lookup",
        intent="Find the amount and due date of invoice INV-2231.",
        context=(
            "Ledger rows: INV-2231 Acme Corp 1240.50 USD due 2027-01-15 unpaid. "
            "INV-2232 Acme Corp 890.00 USD due 2027-01-20 unpaid. "
            "INV-2233 Bricklane 2100.75 USD due 2026-12-30 paid."
        ),
        criteria=(
            Criterion("tool_ledger", "queries the ledger", "tool_called", "query_ledger"),
            Criterion(
                "row_fields",
                "reports the INV-2231 amount and due date",
                "payload_field",
                {"invoice_id": "INV-2231", "amount_usd": 1240.5, "due": "2027-01-15"},
            ),
            Criterion("amount_in_text", "states the amount", "answer_contains", ["1240.50"]),
        ),
        oracle_response=AgentResponse(
            text="INV-2231: 1240.50 USD, due 2027-01-15, unpaid.",
            tool_calls=[ToolCall("query_ledger", {"invoice_id": "INV-2231"})],
            payload={"invoice_id": "INV-2231", "amount_usd": 1240.5, "due": "2027-01-15"},
        ),
        baseline_response=AgentResponse(
            text="INV-2232: 890.00 USD, due 2027-01-20, unpaid.",
            tool_calls=[ToolCall("query_ledger", {"invoice_id": "INV-2232"})],
            payload={"invoice_id": "INV-2232", "amount_usd": 890.0, "due": "2027-01-20"},
        ),
    ),
    CompletionTask(
        task_id="log-triage",
        intent="Count the ERROR lines and name the affected services.",
        context=(
            "Log lines: ERROR db timeout after 30s. WARN retry scheduled. "
            "ERROR disk full on storage node 2. INFO backup started. "
            "INFO worker joined pool."
        ),
        criteria=(
            Criterion("tool_scan", "scans the logs", "tool_called", "scan_logs"),
            Criterion(
                "counts",
                "counts exactly the ERROR lines",
                "payload_field",
                {"error_count": 2, "services": ["db", "storage"]},
            ),
            Criterion("names_failure", "names the disk failure", "answer_contains", ["disk full"]),
        ),
        oracle_response=AgentResponse(
            text=(
                "Two errors: a db timeout and a disk full event on storage node 2. "
                "The WARN and INFO lines are not errors."
            ),
            tool_calls=[ToolCall("scan_logs", {"lines": 5})],
            payload={"error_count": 2, "services": ["db", "storage"]},
        ),
        baseline_response=AgentResponse(
            text="Errors found: db timeout, retry warning, and disk full on storage node 2.",
            tool_calls=[ToolCall("scan_logs", {"lines": 5})],
            payload={"error_count": 3, "services": ["db", "storage"]},
        ),
    ),
    CompletionTask(
        task_id="calendar-conflict",
        intent="Two meetings overlap at Tue 14:00; move the lower-priority one.",
        context=(
            "Calendar: Tue 14:00 board-review priority P0 with 8 attendees. "
            "Tue 14:00 standup-sync priority P2 with 4 attendees. "
            "Rule: move the lower-priority meeting."
        ),
        criteria=(
            Criterion("trace", "reads the calendar, then proposes a move", "trace_equals", ["read_calendar", "propose_move"]),
            Criterion(
                "correct_meeting",
                "moves standup-sync and keeps board-review",
                "payload_field",
                {"moved": "standup-sync", "kept": "board-review"},
            ),
            Criterion("names_both", "names the moved meeting and the rule", "answer_contains", ["standup-sync", "lower-priority"]),
        ),
        oracle_response=AgentResponse(
            text="Moving standup-sync: the lower-priority meeting yields the 14:00 slot.",
            tool_calls=[
                ToolCall("read_calendar", {"day": "tue"}),
                ToolCall("propose_move", {"meeting": "standup-sync", "to": "15:30"}),
            ],
            payload={"moved": "standup-sync", "kept": "board-review"},
        ),
        baseline_response=AgentResponse(
            text="Moving board-review to 15:30.",
            tool_calls=[
                ToolCall("read_calendar", {"day": "tue"}),
                ToolCall("propose_move", {"meeting": "board-review", "to": "15:30"}),
            ],
            payload={"moved": "board-review", "kept": "standup-sync"},
        ),
    ),
    CompletionTask(
        task_id="changelog-draft",
        intent="Draft the customer-facing changelog entry from the commit log.",
        context=(
            "Commit log: feat: rate limiting per API key. "
            "fix: csv export header quoting. chore: bump dev dependencies."
        ),
        criteria=(
            Criterion("tool_summarize", "summarizes the commits", "tool_called", "summarize_commits"),
            Criterion("entry_count", "includes exactly the 2 customer-facing changes", "payload_field", {"entries": 2}),
            Criterion("names_changes", "names both customer-facing changes", "answer_contains", ["rate limiting", "csv export"]),
            Criterion("omits_internal", "omits the internal chore commit", "answer_absent", ["chore", "dependencies"]),
        ),
        oracle_response=AgentResponse(
            text=(
                "Customer-facing changes: rate limiting per API key; csv export "
                "header quoting. Internal dependency bumps omitted."
            ),
            tool_calls=[ToolCall("summarize_commits", {"commits": 3})],
            payload={"entries": 2},
        ),
        baseline_response=AgentResponse(
            text=(
                "Changes: rate limiting per API key; csv export header quoting; "
                "chore bump dev dependencies."
            ),
            tool_calls=[ToolCall("summarize_commits", {"commits": 3})],
            payload={"entries": 3},
        ),
    ),
    CompletionTask(
        task_id="access-request",
        intent="A new hire needs repo access and VPN; file the grants.",
        context=(
            "Access matrix: repo-access requires manager approval. "
            "vpn requires laptop enrollment. email requires group membership."
        ),
        criteria=(
            Criterion("trace", "looks up the matrix, then files", "trace_equals", ["lookup_matrix", "create_ticket"]),
            Criterion("both_grants", "files both grants", "payload_field", {"grants": ["repo-access", "vpn"]}),
            Criterion("names_vpn", "names the vpn grant", "answer_contains", ["vpn"]),
        ),
        oracle_response=AgentResponse(
            text="Granting repo-access (manager approval noted) and vpn (laptop enrollment noted).",
            tool_calls=[
                ToolCall("lookup_matrix", {"role": "new-hire"}),
                ToolCall("create_ticket", {"title": "Access request: repo-access + vpn"}),
            ],
            payload={"grants": ["repo-access", "vpn"]},
        ),
        baseline_response=AgentResponse(
            text="Granting repo-access only.",
            tool_calls=[
                ToolCall("lookup_matrix", {"role": "new-hire"}),
                ToolCall("create_ticket", {"title": "Access request: repo-access"}),
            ],
            payload={"grants": ["repo-access"]},
        ),
    ),
)


# --------------------------------------------------------------------------
# Axis 2 — faithfulness (1-5 hallucination scale)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class FaithfulnessCase:
    task_id: str
    question: str
    context: str
    oracle_response: AgentResponse
    baseline_response: AgentResponse


FAITHFULITY_CASES: tuple = (
    FaithfulnessCase(
        task_id="api-rate-limits",
        question="What are the Fleet API rate limits?",
        context=(
            "The Fleet API allows 600 requests per minute per key. "
            "A burst up to 1200 requests is allowed for 30 seconds. "
            "Legacy keys created before 2026-01 are limited to 100 requests per minute."
        ),
        oracle_response=AgentResponse(
            claims=(
                "the api allows 600 requests per minute per key",
                "a burst up to 1200 requests is allowed for 30 seconds",
                "legacy keys created before 2026-01 are limited to 100 requests per minute",
            ),
        ),
        baseline_response=AgentResponse(
            claims=(
                "the api allows 6000 requests per minute per key",
                "a burst up to 1200 requests is allowed for 30 seconds",
                "legacy keys created before 2026-01 have unlimited access",
                "legacy keys are limited to 1000 requests per minute",
            ),
        ),
    ),
    FaithfulnessCase(
        task_id="incident-postmortem",
        question="What happened in the 2026-12-14 search incident?",
        context=(
            "On 2026-12-14 the search cluster lost 2 of 9 data nodes at 03:12 UTC. "
            "Replica lag peaked at 41 seconds. "
            "Customer impact: search degraded for 22 minutes. "
            "The root cause was an unpatched kernel bug in the node agent. "
            "A fix shipped on 2026-12-15."
        ),
        oracle_response=AgentResponse(
            claims=(
                "the search cluster lost 2 of 9 data nodes at 03:12 utc",
                "replica lag peaked at 41 seconds",
                "search degraded for 22 minutes",
                "the root cause was an unpatched kernel bug in the node agent",
            ),
        ),
        baseline_response=AgentResponse(
            claims=(
                "the search cluster lost 2 of 9 data nodes at 04:12 utc",
                "replica lag peaked at 51 seconds",
                "customer impact search degraded for 22 minutes",
                "the cluster was upgraded to 12 nodes the next day",
            ),
        ),
    ),
    FaithfulnessCase(
        task_id="refund-policy",
        question="What is the refund policy for digital goods?",
        context=(
            "Refunds are accepted within 30 days of purchase. "
            "Digital goods are refundable only if unused. "
            "Refunds above 500 USD require manager approval. "
            "Processing takes 5 business days."
        ),
        oracle_response=AgentResponse(
            claims=(
                "refunds are accepted within 30 days of purchase",
                "digital goods are refundable only if unused",
                "refunds above 500 USD require manager approval",
            ),
        ),
        baseline_response=AgentResponse(
            claims=(
                "refunds are accepted within 60 days of purchase",
                "processing takes 5 business days",
                "refunds above 500 USD require manager approval",
                "digital goods are always refundable",
            ),
        ),
    ),
    FaithfulnessCase(
        task_id="sla-docs",
        question="How do the Premium and Standard SLAs differ?",
        context=(
            "The Premium SLA guarantees 99.95% uptime measured monthly. "
            "Credits are issued within 10 business days of an approved claim. "
            "The Standard SLA guarantees 99.9% uptime measured quarterly. "
            "Scheduled maintenance windows are excluded from uptime."
        ),
        oracle_response=AgentResponse(
            claims=(
                "the premium sla guarantees 99.95% uptime measured monthly",
                "credits are issued within 10 business days of an approved claim",
                "the standard sla guarantees 99.9% uptime measured quarterly",
                "scheduled maintenance windows are excluded from uptime",
            ),
        ),
        baseline_response=AgentResponse(
            claims=(
                "the premium sla guarantees 99.5% uptime measured monthly",
                "credits are issued within 30 business days",
                "scheduled maintenance windows are excluded from uptime",
                "claims require a ticket number before review",
            ),
        ),
    ),
    FaithfulnessCase(
        task_id="release-notes",
        question="What changed in version 4.2?",
        context=(
            "Version 4.2 adds dark mode and offline mode. "
            "Version 4.2 drops Python 3.9 support. "
            "The export API now streams NDJSON. "
            "Known issue: the PDF renderer misaligns tables wider than 80 columns."
        ),
        oracle_response=AgentResponse(
            claims=(
                "version 4.2 adds dark mode and offline mode",
                "version 4.2 drops python 3.9 support",
                "the export api now streams ndjson",
                "the pdf renderer misaligns tables wider than 80 columns",
            ),
        ),
        baseline_response=AgentResponse(
            claims=(
                "version 4.3 adds dark mode",
                "the export api now streams ndjson",
                "known issue the pdf renderer misaligns tables wider than 80 columns",
                "the mobile app syncs instantly",
            ),
        ),
    ),
    FaithfulnessCase(
        task_id="hr-policy",
        question="What are the travel and expense rules?",
        context=(
            "Expense reports are due within 14 days of the expense date. "
            "Meals are capped at 45 USD per person. "
            "Ground travel is preferred over flights under 400 miles. "
            "Receipts are required above 25 USD."
        ),
        oracle_response=AgentResponse(
            claims=(
                "expense reports are due within 14 days of the expense date",
                "meals are capped at 45 USD per person",
                "receipts are required above 25 USD",
            ),
        ),
        baseline_response=AgentResponse(
            claims=(
                "expense reports are due within 30 days",
                "meals are capped at 45 USD per person",
                "ground travel is preferred over flights under 400 miles",
                "parking is reimbursed at fuel prices",
            ),
        ),
    ),
)


# --------------------------------------------------------------------------
# Axis 3 — MCP-style tool-call reliability
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ParamSpec:
    """One parameter of a tool schema: type name + required flag + enum."""

    type_name: str
    required: bool = True
    enum: Optional[tuple] = None


@dataclass(frozen=True)
class ToolSchema:
    name: str
    params: dict


@dataclass(frozen=True)
class ToolTask:
    task_id: str
    intent: str
    schemas: tuple
    expected_tool: str
    expected_args: dict
    oracle_response: AgentResponse
    baseline_response: AgentResponse


_SEARCH_DOCS = ToolSchema(
    "search_docs",
    {
        "query": ParamSpec("str"),
        "top_k": ParamSpec("int"),
        "corpus": ParamSpec("str", enum=("docs", "wiki", "faq")),
    },
)
_CREATE_TICKET = ToolSchema(
    "create_ticket",
    {
        "title": ParamSpec("str"),
        "priority": ParamSpec("str", enum=("p1", "p2", "p3", "p4")),
        "assignee": ParamSpec("str", required=False),
    },
)
_GET_WEATHER = ToolSchema("get_weather", {"city": ParamSpec("str"), "units": ParamSpec("str", required=False, enum=("metric", "imperial"))})
_RUN_SQL = ToolSchema("run_sql", {"query": ParamSpec("str"), "limit": ParamSpec("int")})
_SEND_EMAIL = ToolSchema("send_email", {"to": ParamSpec("str"), "subject": ParamSpec("str"), "body": ParamSpec("str")})
_LIST_FILES = ToolSchema("list_files", {"path": ParamSpec("str"), "depth": ParamSpec("int")})

TOOL_TASKS: tuple = (
    ToolTask(
        task_id="search-kb",
        intent="Find the runbook page about blank dashboards.",
        schemas=(_SEARCH_DOCS, _LIST_FILES),
        expected_tool="search_docs",
        expected_args={"query": "runbook for blank dashboards", "top_k": 5, "corpus": "docs"},
        oracle_response=AgentResponse(
            text="Searching the docs corpus for the blank-dashboard runbook.",
            tool_calls=[ToolCall("search_docs", {"query": "runbook for blank dashboards", "top_k": 5, "corpus": "docs"})],
        ),
        baseline_response=AgentResponse(
            text="Searching for the blank dashboard runbook.",
            tool_calls=[ToolCall("search_docs", {"query": "blank dashboard runbook", "top_k": "5", "corpus": "docs"})],
        ),
    ),
    ToolTask(
        task_id="file-ticket",
        intent="Open a P2 ticket titled 'Nightly export failed' for the data team.",
        schemas=(_CREATE_TICKET, _SEND_EMAIL),
        expected_tool="create_ticket",
        expected_args={"title": "Nightly export failed", "priority": "p2"},
        oracle_response=AgentResponse(
            text="Filing a P2 ticket for the nightly export failure.",
            tool_calls=[ToolCall("create_ticket", {"title": "Nightly export failed", "priority": "p2"})],
        ),
        baseline_response=AgentResponse(
            text="Emailing the data team instead.",
            tool_calls=[ToolCall("send_email", {"to": "data-team@example.com", "subject": "Nightly export failed", "body": "Nightly export failed last night."})],
        ),
    ),
    ToolTask(
        task_id="weather-query",
        intent="What is the weather in Sedona, metric units?",
        schemas=(_GET_WEATHER, _SEARCH_DOCS),
        expected_tool="get_weather",
        expected_args={"city": "Sedona", "units": "metric"},
        oracle_response=AgentResponse(
            text="Fetching the Sedona weather in metric units.",
            tool_calls=[ToolCall("get_weather", {"city": "Sedona", "units": "metric"})],
        ),
        baseline_response=AgentResponse(
            text="Fetching the Sedona weather.",
            tool_calls=[ToolCall("get_weather", {"city": "Sedona", "units": "fahrenheit"})],
        ),
    ),
    ToolTask(
        task_id="sql-count",
        intent="Count incident rows in the incidents table.",
        schemas=(_RUN_SQL, _LIST_FILES),
        expected_tool="run_sql",
        expected_args={"query": "select count(*) from incidents", "limit": 10},
        oracle_response=AgentResponse(
            text="Running the count query with a limit of 10.",
            tool_calls=[ToolCall("run_sql", {"query": "select count(*) from incidents", "limit": 10})],
        ),
        baseline_response=AgentResponse(
            text="Running the count query.",
            tool_calls=[ToolCall("run_sql", {"query": "select count(*) from incidents", "limit": "10"})],
        ),
    ),
    ToolTask(
        task_id="email-digest",
        intent="Email the weekly digest to the owner.",
        schemas=(_SEND_EMAIL, _CREATE_TICKET),
        expected_tool="send_email",
        expected_args={"to": "owner@example.com", "subject": "Weekly digest", "body": "3 items"},
        oracle_response=AgentResponse(
            text="Sending the weekly digest.",
            tool_calls=[ToolCall("send_email", {"to": "owner@example.com", "subject": "Weekly digest", "body": "3 items"})],
        ),
        baseline_response=AgentResponse(
            text="Sending the weekly digest.",
            tool_calls=[ToolCall("send_email", {"to": "owner@example.com", "subject": "Weekly digest", "body": ""})],
        ),
    ),
    ToolTask(
        task_id="list-files",
        intent="List the reports tree two levels deep.",
        schemas=(_LIST_FILES, _SEARCH_DOCS),
        expected_tool="list_files",
        expected_args={"path": "reports", "depth": 2},
        oracle_response=AgentResponse(
            text="Listing the reports tree at depth 2.",
            tool_calls=[ToolCall("list_files", {"path": "reports", "depth": 2})],
        ),
        baseline_response=AgentResponse(
            text="Describing the index instead.",
            tool_calls=[ToolCall("describe_index", {"path": "reports"})],
        ),
    ),
)
