"""
test_gen_run_log_units.py — Unit tests for the /kb-generate run-log recorder.

`_meta/scripts/gen-run-log.py` writes ONE append-only record per /kb-generate run:
    start → open a record (date + start time + mode + KB HEAD) at Bước S
    end   → close it (end time + duration + tokens + cost + verdict) at Bước CP

Invariants under test:
  - `start` opens exactly one `gen-run.current.json`; a second `start` refuses
    (an already-open record must be `end`-ed first) and never clobbers it.
  - `end` finalises: reads the open record, computes duration, appends one JSON
    line to `gen-runs.jsonl`, and removes the current file.
  - tokens/cost are OPTIONAL and default to null — the script must never invent
    them (they only come from Claude Code's `/cost`).
  - `end` without an open record still writes a minimal end-only record.
  - `log --json` reads the tail; a corrupt jsonl line is skipped, not fatal.

The module-level state paths (STATE_DIR / RUNS_LOG / CURRENT) are monkeypatched
onto a tmp dir so tests never touch the real `_meta/state/`.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import pytest

from conftest import load_script

gen_run_log = load_script("gen-run-log")


@pytest.fixture
def state(tmp_path, monkeypatch):
    """Redirect the recorder's state files into an isolated tmp dir."""
    state_dir = tmp_path / "state"
    state_dir.mkdir()
    runs = state_dir / "gen-runs.jsonl"
    current = state_dir / "gen-run.current.json"
    monkeypatch.setattr(gen_run_log, "STATE_DIR", state_dir)
    monkeypatch.setattr(gen_run_log, "RUNS_LOG", runs)
    monkeypatch.setattr(gen_run_log, "CURRENT", current)
    return argparse.Namespace(dir=state_dir, runs=runs, current=current)


def _start(mode="INIT", note=None):
    return argparse.Namespace(mode=mode, note=note)


def _end(mode=None, tokens=None, cost=None, verdict=None, note=None):
    return argparse.Namespace(mode=mode, tokens=tokens, cost=cost, verdict=verdict, note=note)


# ── _fmt_duration (pure) ──────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, "0s"),
        (5, "5s"),
        (65, "1m 5s"),
        (600, "10m 0s"),
        (3600, "1h 0m"),
        (3725, "1h 2m"),
    ],
)
def test_fmt_duration(seconds, expected):
    assert gen_run_log._fmt_duration(seconds) == expected


# ── start ─────────────────────────────────────────────────────────────────────

def test_start_opens_current_record(state):
    rc = gen_run_log.cmd_start(_start(mode="SYNC", note="hi"))
    assert rc == 0
    assert state.current.exists()
    rec = json.loads(state.current.read_text(encoding="utf-8"))
    assert rec["mode"] == "SYNC"
    assert rec["note"] == "hi"
    assert rec["started_at"].endswith("Z")
    assert "run_id" in rec and "date" in rec
    # start alone must NOT append to the runs log.
    assert not state.runs.exists()


def test_second_start_refuses_and_preserves_record(state):
    assert gen_run_log.cmd_start(_start(mode="INIT")) == 0
    first = state.current.read_text(encoding="utf-8")
    rc = gen_run_log.cmd_start(_start(mode="RESUME"))
    assert rc == 3, "an already-open record must block a second start"
    # Original record untouched (not clobbered by the refused second start).
    assert state.current.read_text(encoding="utf-8") == first


# ── end ───────────────────────────────────────────────────────────────────────

def test_end_finalises_appends_and_clears_current(state):
    gen_run_log.cmd_start(_start(mode="INIT"))
    rc = gen_run_log.cmd_end(_end(tokens=1_250_000, cost=18.75, verdict="KB READY"))
    assert rc == 0
    # current consumed, one line appended.
    assert not state.current.exists()
    lines = state.runs.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["tokens"] == 1_250_000
    assert rec["cost_usd"] == 18.75
    assert rec["audit_verdict"] == "KB READY"
    assert rec["ended_at"].endswith("Z")
    assert rec["duration_seconds"] is not None


def test_tokens_and_cost_null_when_omitted(state):
    gen_run_log.cmd_start(_start(mode="INIT"))
    gen_run_log.cmd_end(_end())  # no --tokens / --cost / --verdict
    rec = json.loads(state.runs.read_text(encoding="utf-8").splitlines()[0])
    assert rec["tokens"] is None
    assert rec["cost_usd"] is None
    assert rec["audit_verdict"] is None


def test_end_computes_duration_from_start(state, monkeypatch):
    # Fixed clock so the delta is deterministic: start 65s before end.
    start_dt = datetime(2026, 7, 11, 12, 0, 0, tzinfo=timezone.utc)
    end_dt = datetime(2026, 7, 11, 12, 1, 5, tzinfo=timezone.utc)
    monkeypatch.setattr(gen_run_log, "_now", lambda: start_dt)
    gen_run_log.cmd_start(_start(mode="INIT"))
    monkeypatch.setattr(gen_run_log, "_now", lambda: end_dt)
    gen_run_log.cmd_end(_end())
    rec = json.loads(state.runs.read_text(encoding="utf-8").splitlines()[0])
    assert rec["duration_seconds"] == 65
    assert rec["duration_human"] == "1m 5s"


def test_end_without_open_record_writes_minimal(state):
    # No prior start (session changed / forgot start): still records the end.
    rc = gen_run_log.cmd_end(_end(mode="SYNC"))
    assert rc == 0
    rec = json.loads(state.runs.read_text(encoding="utf-8").splitlines()[0])
    assert rec["mode"] == "SYNC"
    assert rec["started_at"] is None
    assert rec["duration_seconds"] is None
    assert rec["ended_at"].endswith("Z")


def test_end_override_mode_wins(state):
    gen_run_log.cmd_start(_start(mode="INIT"))
    gen_run_log.cmd_end(_end(mode="RESUME"))
    rec = json.loads(state.runs.read_text(encoding="utf-8").splitlines()[0])
    assert rec["mode"] == "RESUME"


def test_two_runs_append_two_lines(state):
    gen_run_log.cmd_start(_start(mode="INIT"))
    gen_run_log.cmd_end(_end(verdict="A"))
    gen_run_log.cmd_start(_start(mode="SYNC"))
    gen_run_log.cmd_end(_end(verdict="B"))
    lines = state.runs.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["audit_verdict"] == "A"
    assert json.loads(lines[1])["audit_verdict"] == "B"


# ── log / _read_runs ──────────────────────────────────────────────────────────

def test_read_runs_skips_corrupt_lines(state):
    state.runs.write_text(
        '{"run_id": "a", "mode": "INIT"}\n'
        "not-json-garbage\n"
        '{"run_id": "b", "mode": "SYNC"}\n',
        encoding="utf-8",
    )
    runs = gen_run_log._read_runs()
    assert [r["run_id"] for r in runs] == ["a", "b"]


def test_log_json_emits_tail(state, capsys):
    for i in range(3):
        gen_run_log.cmd_start(_start(mode="INIT"))
        gen_run_log.cmd_end(_end(verdict=f"v{i}"))
    capsys.readouterr()  # flush start/end chatter so only the log JSON remains
    rc = gen_run_log.cmd_log(argparse.Namespace(json=True, limit=2))
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert [r["audit_verdict"] for r in out] == ["v1", "v2"]


def test_log_empty_is_graceful(state, capsys):
    rc = gen_run_log.cmd_log(argparse.Namespace(json=False, limit=10))
    assert rc == 0
    assert "chưa có" in capsys.readouterr().out
