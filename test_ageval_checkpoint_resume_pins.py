"""Ageval-style checkpoint/resume schema pins (wave 168).

References
----------
- Ageval: Composable and Durable Framework for Evaluating Long-Running
  Agents (arXiv 2612.28044, ZJU-REAL, Dec 17 2026): separates task logic,
  harnesses, execution environments and model configs; locks configurations
  before execution; pairs activity logs with environment-state snapshots so
  interrupted runs resume from checkpoints (10% request fault rate -> 75.6%
  completion vs 33.3%/37.8% from-scratch reruns; 14.6%-42.8% token savings
  at fixed crash depths). The documented trap: terminal-action replay can
  quietly do a non-idempotent thing twice - activity entries must record
  whether their effect is safe to replay.
- Frontier Radar 2026-12-18 (Work2027 commit 8a4782227), Pillar 2:
  "Eval harnesses are converging on durable, resumable long-horizon runs."

Pinned schema: the resumable eval-attempt JSON a portfolio harness can
persist and reload - exact key set, config-lock digest, idempotent step
cursor, activity/snapshot pairing, byte-deterministic serialization.

Stdlib-only, offline, deterministic. No network, no credentials, no clock.
"""
from __future__ import annotations

import hashlib
import json

import pytest

ATTEMPT_SCHEMA = "ageval-attempt/v1"
REQUIRED_KEYS = {
    "schema",
    "attempt_id",
    "task_id",
    "config_digest",
    "step_cursor",
    "status",
    "activity",
    "snapshot_digest",
}
STATUS_VALUES = {"running", "interrupted", "completed"}
EFFECTS = {"once", "safe_replay"}
ENTRY_KEYS = {"step_id", "effect", "result_digest", "idempotent"}


def canonical_json(obj) -> str:
    """Canonical form: sorted keys, compact separators (RFC 8785-style)."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def canonical_digest(obj) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


class DuplicateStepError(ValueError):
    """A ``once`` effect was asked to execute twice (crash-replay trap)."""


class ConfigMismatchError(ValueError):
    """Resume offered a config whose digest differs from the locked one."""


class AttemptRunner:
    """Minimal durable runner: lock config, record steps, checkpoint/resume.

    Reference implementation for the pinned schema - deliberately small;
    the pins below are the contract portfolio harnesses must satisfy.
    """

    def __init__(
        self, task_id: str, config: dict, attempt_id: str = "attempt-001"
    ):
        self._task_id = task_id
        self._config_digest = canonical_digest(config)
        self._doc = {
            "schema": ATTEMPT_SCHEMA,
            "attempt_id": attempt_id,
            "task_id": task_id,
            "config_digest": self._config_digest,
            "step_cursor": 0,
            "status": "running",
            "activity": [],
            "snapshot_digest": canonical_digest({"cursor": 0, "activity": []}),
        }

    # -- serialization ----------------------------------------------------

    def to_json(self) -> str:
        return canonical_json(self._doc)

    @classmethod
    def from_json(cls, raw: str) -> "AttemptRunner":
        doc = json.loads(raw)
        if set(doc) != REQUIRED_KEYS:
            drift = sorted(set(doc) ^ REQUIRED_KEYS)
            raise ValueError(f"attempt key set drift: {drift}")
        if doc["schema"] != ATTEMPT_SCHEMA:
            raise ValueError(f"unknown schema {doc['schema']!r}")
        if doc["status"] not in STATUS_VALUES:
            raise ValueError(f"unknown status {doc['status']!r}")
        runner = cls.__new__(cls)
        runner._task_id = doc["task_id"]
        runner._config_digest = doc["config_digest"]
        runner._doc = doc
        return runner

    # -- execution ----------------------------------------------------------

    def lock_config(self, config: dict) -> None:
        """Ageval locks configurations before execution; resume must agree."""
        if canonical_digest(config) != self._config_digest:
            raise ConfigMismatchError("config digest differs from locked config")

    def step(self, step_id: str, effect: str, result: str) -> dict:
        if effect not in EFFECTS:
            raise ValueError(f"unknown effect {effect!r}")
        done = {entry["step_id"] for entry in self._doc["activity"]}
        entry = {
            "step_id": step_id,
            "effect": effect,
            "result_digest": canonical_digest(result),
            # safe_replay effects may re-execute after a crash; once effects
            # must not (a re-executed `once` step is a duplicate, not a retry).
            "idempotent": effect == "safe_replay",
        }
        if step_id in done:
            if effect == "once":
                raise DuplicateStepError(f"step {step_id!r} already landed")
            self._doc["activity"] = [
                entry if e["step_id"] == step_id else e
                for e in self._doc["activity"]
            ]
        else:
            self._doc["activity"].append(entry)
        self._doc["step_cursor"] = len(self._doc["activity"])
        self._snapshot()
        return entry

    def _snapshot(self) -> None:
        self._doc["snapshot_digest"] = canonical_digest(
            {"cursor": self._doc["step_cursor"], "activity": self._doc["activity"]}
        )

    def interrupt(self) -> None:
        if self._doc["status"] == "completed":
            raise ValueError("cannot interrupt a completed attempt")
        self._doc["status"] = "interrupted"

    def complete(self) -> None:
        self._doc["status"] = "completed"

    # -- resume -------------------------------------------------------------

    def validate(self) -> None:
        doc = self._doc
        if doc["step_cursor"] != len(doc["activity"]):
            raise ValueError("cursor/activity length drift")
        if doc["snapshot_digest"] != canonical_digest(
            {"cursor": doc["step_cursor"], "activity": doc["activity"]}
        ):
            raise ValueError("snapshot digest does not pair with activity log")

    def resume(self, config: dict) -> int:
        """Verify the config lock + snapshot pairing; return the step cursor."""
        self.lock_config(config)
        self.validate()
        self._doc["status"] = "running"
        return self._doc["step_cursor"]

    # -- introspection ------------------------------------------------------

    @property
    def cursor(self) -> int:
        return self._doc["step_cursor"]

    @property
    def doc(self) -> dict:
        return json.loads(self.to_json())


def _config() -> dict:
    return {
        "model": "offline-fake/v1",
        "harness": "pin-harness",
        "env": "tmpfs",
        "grader": "exact-match",
        "seed": 42,
    }


# Deterministic step script: s0/s2 are `once` (landed effects), s1/s3 are
# `safe_replay` (idempotent by contract).
STEPS = [
    ("s0", "once", "r0"),
    ("s1", "safe_replay", "r1"),
    ("s2", "once", "r2"),
    ("s3", "safe_replay", "r3"),
]


def _run(crash_after: int | None = None) -> AttemptRunner:
    """Run the script; optionally interrupt after `crash_after` steps."""
    runner = AttemptRunner("task-x", _config())
    for i, (sid, eff, res) in enumerate(STEPS):
        runner.step(sid, eff, res)
        if crash_after is not None and i == crash_after:
            runner.interrupt()
            return runner
    runner.complete()
    return runner


def test_ageval_attempt_schema_exact_keyset():
    doc = _run().doc
    assert set(doc) == REQUIRED_KEYS
    assert doc["schema"] == ATTEMPT_SCHEMA
    assert doc["status"] == "completed"
    assert doc["step_cursor"] == len(doc["activity"]) == 4
    for entry in doc["activity"]:
        assert set(entry) == ENTRY_KEYS
        assert isinstance(entry["idempotent"], bool)
    # key-set drift reddens on reload (a missing AND an extra key)
    bad = dict(doc)
    bad.pop("snapshot_digest")
    bad["extra"] = 1
    with pytest.raises(ValueError, match="key set drift"):
        AttemptRunner.from_json(canonical_json(bad))


def test_ageval_config_lock_digest_and_canonical_invariance():
    runner = AttemptRunner("task-x", _config())
    locked = runner.doc["config_digest"]
    # canonical form: key insertion order must not change the digest
    reordered = {
        "seed": 42,
        "grader": "exact-match",
        "env": "tmpfs",
        "harness": "pin-harness",
        "model": "offline-fake/v1",
    }
    assert canonical_digest(reordered) == locked
    runner.lock_config(_config())  # agreeing config -> ok
    tampered = dict(_config(), seed=43)
    with pytest.raises(ConfigMismatchError):
        runner.lock_config(tampered)
    # a resumed checkpoint enforces the same lock
    reloaded = AttemptRunner.from_json(runner.to_json())
    with pytest.raises(ConfigMismatchError):
        reloaded.resume(tampered)


def test_ageval_idempotent_step_cursor_resume():
    # crash mid-run at cursor 2, checkpoint, reload, resume the remainder
    crashed = _run(crash_after=1)  # s0,s1 landed; cursor 2; interrupted
    assert crashed.cursor == 2
    assert crashed.doc["status"] == "interrupted"
    resumed = AttemptRunner.from_json(crashed.to_json())
    assert resumed.resume(_config()) == 2  # config lock + pairing pass
    for sid, eff, res in STEPS[2:]:
        resumed.step(sid, eff, res)
    resumed.complete()
    # resumed run is byte-equal to the uninterrupted run
    assert resumed.doc == _run().doc
    # replaying an already-landed `once` step is caught, not duplicated
    with pytest.raises(DuplicateStepError):
        resumed.step("s0", "once", "r0")


def test_ageval_safe_replay_is_idempotent():
    crashed = _run(crash_after=1)
    reloaded = AttemptRunner.from_json(crashed.to_json())
    reloaded.resume(_config())
    before = reloaded.doc
    # the safe_replay step re-executed after reload replaces its entry
    entry = reloaded.step("s1", "safe_replay", "r1")
    after = reloaded.doc
    assert entry["idempotent"] is True
    assert before["activity"] == after["activity"]  # no duplicate, no drift
    assert before["step_cursor"] == after["step_cursor"]


def test_ageval_snapshot_pairs_activity_log():
    doc = _run(crash_after=1).doc
    assert doc["snapshot_digest"] == canonical_digest(
        {"cursor": doc["step_cursor"], "activity": doc["activity"]}
    )
    # tampering with the log without re-snapshotting reddens the pairing
    mutated = json.loads(canonical_json(doc))
    mutated["activity"][1]["result_digest"] = "0" * 64
    with pytest.raises(ValueError, match="snapshot digest"):
        AttemptRunner.from_json(canonical_json(mutated)).validate()
    # cursor drift reddens too
    drift = dict(doc, step_cursor=doc["step_cursor"] + 1)
    with pytest.raises(ValueError, match="cursor/activity"):
        AttemptRunner.from_json(canonical_json(drift)).validate()


def test_ageval_checkpoint_bytes_are_deterministic():
    a = _run().to_json()
    b = _run().to_json()
    assert a == b  # byte-identical: sorted keys, compact separators, no clock
    # reload round-trip is stable
    assert AttemptRunner.from_json(a).to_json() == a
    # compact canonical separators pinned: no spaced joins in the payload
    assert '": ' not in a and '", "' not in a


def test_ageval_status_lifecycle():
    runner = AttemptRunner("task-x", _config())
    assert runner.doc["status"] == "running"
    runner.interrupt()
    assert runner.doc["status"] == "interrupted"
    reloaded = AttemptRunner.from_json(runner.to_json())
    assert reloaded.resume(_config()) == 0
    assert reloaded.doc["status"] == "running"
    reloaded.complete()
    with pytest.raises(ValueError, match="completed"):
        reloaded.interrupt()
    bad = json.loads(canonical_json(reloaded.doc))
    bad["status"] = "paused"
    with pytest.raises(ValueError, match="unknown status"):
        AttemptRunner.from_json(canonical_json(bad))
