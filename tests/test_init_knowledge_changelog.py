"""
test_init_knowledge_changelog.py — CHANGELOG reset in `scripts/init-knowledge.sh`.

A KB is created by cloning this repo verbatim, so the cloned `CHANGELOG.md` still
carries the ENGINE's development history (versions 1.x, pipeline, kb_tools). Left
as-is, `/kb-generate` would append the project's doc entries ON TOP of engine
history and mix the two logs forever. `init-knowledge.sh` therefore resets
`CHANGELOG.md` to a fresh project log:
  - keep the preamble (everything before the first `## [` heading),
  - drop the engine version history,
  - open a clean `## [Unreleased]` with one init entry,
  - stamp a `<!-- project-changelog: … -->` marker so a re-run (or /kb-generate's
    defensive check) is idempotent and never wipes real project entries.

We run the REAL script as a subprocess against a synthetic git-tracked KB fixture
(the script derives its repo root from its own location, so it must be COPIED into
the fixture) and assert on the resulting CHANGELOG — including a second run to
prove the marker gate protects entries added after init.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from conftest import REPO_ROOT

REAL_SCRIPT = REPO_ROOT / "scripts" / "init-knowledge.sh"

ENGINE_CHANGELOG = """\
# Changelog

> PREAMBLE-SENTINEL: this line must survive the reset.

## [Unreleased]

### Added
- engine: some upstream feature

## [1.4.0] — 2026-06-27 — engine release

### Fixed
- engine: an upstream fix

## [1.3.0] — 2026-06-01 — older engine release
"""


@pytest.fixture
def kb(tmp_path: Path) -> Iterator[Path]:
    """A minimal git-tracked KB clone carrying an engine-style CHANGELOG."""
    root = tmp_path / "demo-knowledge"
    (root / "scripts").mkdir(parents=True)
    (root / "_meta" / "versions").mkdir(parents=True)
    (root / "_meta" / "benchmark").mkdir(parents=True)

    shutil.copy(REAL_SCRIPT, root / "scripts" / "init-knowledge.sh")
    (root / "CLAUDE.md").write_text("# {{PROJECT_NAME}} KB\n", encoding="utf-8")
    (root / "_meta" / "manifest.yml").write_text("version: 1\n", encoding="utf-8")
    (root / "_meta" / "versions" / "kb-version.yml").write_text(
        'engine_version: "0.0.0"\nhistory:\n  - { date: 2000-01-01, version: "0.0.0", action: init }\n',
        encoding="utf-8",
    )
    (root / "_meta" / "benchmark" / "kb-expectations.yml").write_text(
        'suite_version: "1.5.0"\n', encoding="utf-8"
    )
    (root / "CHANGELOG.md").write_text(ENGINE_CHANGELOG, encoding="utf-8")

    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@e.st"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)
    yield root


def _init(kb: Path) -> subprocess.CompletedProcess:
    # Pass every flag so no interactive `read` fires — under `set -e` an EOF on a
    # closed stdin would abort the script before it reaches the CHANGELOG step.
    return subprocess.run(
        ["bash", "scripts/init-knowledge.sh",
         "--name", "Demo Platform", "--code", "DEMO", "--owner-email", "x@y.z",
         "--knowledge-repo", "demo-knowledge",
         "--drive-folder", "demo", "--drive-folder-id", "ROOTID"],
        cwd=kb, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
    )


MARKER = "<!-- project-changelog:"


def test_reset_drops_engine_history_and_seeds_project_log(kb: Path):
    r = _init(kb)
    assert r.returncode == 0, r.stderr
    text = (kb / "CHANGELOG.md").read_text(encoding="utf-8")

    # Exactly one version heading remains — the fresh [Unreleased].
    assert len(re.findall(r"(?m)^## \[", text)) == 1
    assert "## [Unreleased]" in text
    # Engine release headings are gone.
    assert "[1.4.0]" not in text and "[1.3.0]" not in text
    assert "an upstream fix" not in text
    # Marker + init entry naming the project are present; preamble survived.
    assert MARKER in text
    assert "Demo Platform" in text
    assert "PREAMBLE-SENTINEL" in text


def test_second_run_is_idempotent_and_preserves_project_entries(kb: Path):
    assert _init(kb).returncode == 0
    changelog = kb / "CHANGELOG.md"

    # Simulate real project activity after init: a new [Unreleased] bullet AND a
    # cut project release heading — exactly what the marker gate must protect.
    text = changelog.read_text(encoding="utf-8")
    text = text.replace(
        "## [Unreleased]\n",
        "## [Unreleased]\n\n### Fixed\n- REAL-PROJECT-ENTRY: a doc fix\n",
        1,
    ) + "\n## [1.5.0] — 2026-07-11 — first project release\n"
    changelog.write_text(text, encoding="utf-8")
    before = changelog.read_bytes()

    # Re-running init must NOT touch the CHANGELOG (marker present).
    assert _init(kb).returncode == 0
    after = changelog.read_bytes()
    assert after == before, "second init run must leave a project-scoped CHANGELOG byte-identical"
    reread = changelog.read_text(encoding="utf-8")
    assert "REAL-PROJECT-ENTRY" in reread
    assert "[1.5.0]" in reread


def test_reset_survives_changelog_without_preamble(kb: Path):
    # Degenerate shape: a CHANGELOG whose very first line is a `## [` heading, so
    # there is no preamble to keep. The reset must still resolve to a valid,
    # single-heading project log (marker present, engine content dropped) and
    # never crash — the preamble is simply empty here.
    (kb / "CHANGELOG.md").write_text(
        "## [Unreleased]\n\n### Added\n- engine thing\n", encoding="utf-8"
    )
    subprocess.run(["git", "commit", "-qam", "degenerate changelog"], cwd=kb, check=True)

    r = _init(kb)
    assert r.returncode == 0, r.stderr
    text = (kb / "CHANGELOG.md").read_text(encoding="utf-8")
    assert len(re.findall(r"(?m)^## \[", text)) == 1
    assert "## [Unreleased]" in text
    assert MARKER in text
    assert "engine thing" not in text
    assert "Demo Platform" in text


def test_init_records_the_base_without_credentials(kb: Path):
    subprocess.run(["git", "remote", "add", "origin", "https://user:s3cret@git.example/kb.git"], cwd=kb, check=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=kb, check=True, capture_output=True, text=True).stdout.strip()
    r = _init(kb)
    assert r.returncode == 0, r.stderr
    text = (kb / "_meta/config/kb-base.yml").read_text(encoding="utf-8")
    assert 'source: "https://git.example/kb.git"' in text and head in text and "s3cret" not in text
