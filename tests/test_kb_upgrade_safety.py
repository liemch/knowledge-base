"""
test_kb_upgrade_safety.py — Regression rules for the `kb-upgrade` agent's safety guards.

`kb-upgrade` is the only agent that runs destructive git (`git reset --hard`,
`git clean -fd`). Since the Skill↔Agent orchestrator refactor, the destructive
operations and their guards live in `agents/kb-upgrade.md` (the isolated-context
orchestrator) — `.claude/skills/kb-upgrade/SKILL.md` is now a thin stub that only
dispatches `Agent(kb-upgrade)` and relays its `STATUS:` protocol, so it no longer
contains any of the safety-contract text these tests protect. These tests assert
the safety invariants documented in `agents/kb-upgrade.md` are present, so a
future edit cannot silently remove them:

  1. A `--dry-run` mode is documented.
  2. A mandatory BACKUP-TAG procedure exists (annotated `backup-pre-upgrade`
     tag + stash of uncommitted work + recovery instructions).
  3. A STOP-CONFIRM gate is documented.
  4. EVERY destructive op (`git reset --hard`, `git clean -fd`) is preceded —
     in document order — by both a backup-tag step and a STOP-CONFIRM gate.

The greps are semantic (substring / regex), NOT line-number based, so the test
survives reformatting of the skill doc.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import REPO_ROOT

# Safety-critical content lives in the isolated-context orchestrator agent, not
# the thin skill stub that dispatches it (see module docstring).
SKILL = REPO_ROOT / "agents" / "kb-upgrade.md"

# Destructive commands we require to be guarded.
DESTRUCTIVE = [
    re.compile(r"git\s+reset\s+--hard"),
    re.compile(r"git\s+clean\s+-fd"),
]

# Markers that prove a guard is present in the surrounding text.
# A backup-tag step is proven by the canonical assignment `BACKUP_TAG="backup-pre-upgrade-..."`
# (followed by `git tag -a "$BACKUP_TAG"` in the same block).
BACKUP_TAG_MARKER = re.compile(r'BACKUP_TAG="?backup-pre-upgrade')
# A `git tag -a ... backup-pre-upgrade` literal also counts (defensive).
BACKUP_TAG_ANNOTATED = re.compile(r"git\s+tag\s+-a")
CONFIRM_MARKER = re.compile(r"STOP[\s—-]*CONFIRM", re.IGNORECASE)


@pytest.fixture(scope="module")
def text() -> str:
    assert SKILL.exists(), f"skill file missing: {SKILL}"
    return SKILL.read_text(encoding="utf-8")


def test_skill_file_exists(text):
    assert len(text) > 0


def test_dry_run_documented(text):
    """A documented --dry-run mode must exist."""
    assert "--dry-run" in text, "kb-upgrade must document a --dry-run mode"
    # And it must promise to NOT execute (print-only semantics).
    assert re.search(r"WOULD RUN", text), \
        "--dry-run must show it prints (WOULD RUN) destructive ops without executing"


def test_backup_tag_section_exists(text):
    """A mandatory backup-tag procedure (annotated tag + stash + recovery) must exist."""
    assert BACKUP_TAG_MARKER.search(text), \
        "must define a `BACKUP_TAG=backup-pre-upgrade-...` step before destructive ops"
    assert BACKUP_TAG_ANNOTATED.search(text), \
        "backup procedure must use an annotated tag (`git tag -a`)"
    assert re.search(r"git\s+stash\s+push", text), \
        "backup procedure must stash uncommitted (incl. untracked) work"
    assert re.search(r"RECOVERY", text), \
        "backup procedure must print explicit RECOVERY instructions"


def test_confirm_gate_section_exists(text):
    """An explicit STOP-CONFIRM gate must be documented."""
    assert CONFIRM_MARKER.search(text), "a STOP-CONFIRM gate must be documented"
    # The gate must include a clean-or-backed-up working-tree precondition.
    assert re.search(r"working tree", text, re.IGNORECASE), \
        "confirm gate must check the working tree is clean or backed up"


def _positions(pattern: re.Pattern, text: str) -> list[int]:
    return [m.start() for m in pattern.finditer(text)]


def _line_at(text: str, pos: int) -> str:
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    return text[start:(end if end != -1 else len(text))]


def _fenced_spans(text: str) -> list[tuple[int, int]]:
    """
    Byte spans of fenced ``` code blocks (where real shell commands live).

    Toggles open/close on each line that *starts* with a ``` fence, tracking
    byte offsets — robust to language tags (```bash) and to blank/odd content.
    """
    spans = []
    open_at = None
    offset = 0
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("```"):
            if open_at is None:
                open_at = offset
            else:
                spans.append((open_at, offset + len(line)))
                open_at = None
        offset += len(line)
    return spans


def _real_destructive_positions(destructive: re.Pattern, text: str) -> list[int]:
    """
    Positions of *actual command invocations* of a destructive op — i.e. those
    inside a fenced ```code block. Descriptive prose mentions (the SAFETY
    CONTRACT's own documentation of the guards, the invariant note, dry-run
    "WOULD RUN" examples) live in inline-code in prose, NOT in fences, so they
    are excluded. This keeps the check on commands the agent would actually run.
    """
    spans = _fenced_spans(text)
    out = []
    for m in destructive.finditer(text):
        if any(lo <= m.start() <= hi for lo, hi in spans):
            out.append(m.start())
    return out


@pytest.mark.parametrize("destructive", DESTRUCTIVE, ids=lambda p: p.pattern)
def test_every_destructive_op_is_guarded(text, destructive):
    """
    Every occurrence of a destructive command must be preceded (in document
    order) by BOTH a backup-tag step and a STOP-CONFIRM gate.

    We treat the whole document order: each destructive position must have at
    least one backup-tag marker and one confirm marker appearing before it.
    The first backup-tag/confirm appear in the top-level SAFETY CONTRACT, so
    any destructive op below it is covered; this also forces the contract to
    stay ABOVE the operational steps.
    """
    destr_positions = _real_destructive_positions(destructive, text)
    if not destr_positions:
        pytest.skip(f"no occurrences of {destructive.pattern} in skill")

    backup_positions = _positions(BACKUP_TAG_MARKER, text)
    confirm_positions = _positions(CONFIRM_MARKER, text)

    assert backup_positions, "no backup-tag marker found anywhere"
    assert confirm_positions, "no STOP-CONFIRM marker found anywhere"

    for pos in destr_positions:
        snippet = text[max(0, pos - 60):pos + 40].replace("\n", " ")
        assert any(b < pos for b in backup_positions), (
            f"destructive op `{destructive.pattern}` at offset {pos} "
            f"({snippet!r}) has no preceding backup-tag step"
        )
        assert any(c < pos for c in confirm_positions), (
            f"destructive op `{destructive.pattern}` at offset {pos} "
            f"({snippet!r}) has no preceding STOP-CONFIRM gate"
        )


def test_hard_rules_reference_safety_contract(text):
    """The Hard rules section must pin the safety contract so it can't be dropped quietly."""
    assert "SAFETY CONTRACT" in text, "Hard rules must reference the SAFETY CONTRACT"
