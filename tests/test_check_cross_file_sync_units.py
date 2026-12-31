"""
test_check_cross_file_sync_units.py — Unit tests for check-cross-file-sync.py.

This script lives under `.claude/skills/kb-review/scripts/` (not `_meta/scripts/`),
so it is loaded directly via importlib rather than the `_meta`-scoped `load_script` helper.

Focus: the RUBRIC-SINGLE-SOURCE check (the rubric must live only in docs/benchmark.md;
agent files must point to it, not copy it) — both PASS and FAIL cases — plus the
RUBRIC_MARKER_RE regex behaviour (distinctive rubric markers match; a bare criterion
reference like "`1` Business Intent" does not).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = (
    REPO_ROOT / ".claude" / "skills" / "kb-review" / "scripts" / "check-cross-file-sync.py"
)


def _load_sync_module():
    spec = importlib.util.spec_from_file_location("check_cross_file_sync", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sync = _load_sync_module()


# ---------------------------------------------------------------------------
# RUBRIC_MARKER_RE — distinctive rubric markers vs. bare references
# ---------------------------------------------------------------------------

class TestRubricMarkerRegex:
    def test_section_header_matches(self):
        assert sync.RUBRIC_MARKER_RE.search("## A. Business & Flow (3 điểm)")
        assert sync.RUBRIC_MARKER_RE.search("## B. Data & Integration (3 điểm)")
        assert sync.RUBRIC_MARKER_RE.search("## C. Rules & Code Context (4 điểm)")

    def test_criterion_bullet_matches(self):
        assert sync.RUBRIC_MARKER_RE.search(
            "- [ ] **1 điểm - Business Intent:** nêu rõ feature..."
        )
        assert sync.RUBRIC_MARKER_RE.search("**10 điểm - Token Optimization:** Markdown sạch")

    def test_bare_criterion_reference_does_not_match(self):
        # The agents legitimately reference criteria by number+name; this is NOT duplication.
        assert not sync.RUBRIC_MARKER_RE.search(
            "`1` Business Intent · `2` Main Flow Mermaid · `10` Token Optimization."
        )

    def test_prose_mentioning_criteria_names_does_not_match(self):
        assert not sync.RUBRIC_MARKER_RE.search(
            "Score the doc against Business Intent and Token Optimization criteria."
        )


# ---------------------------------------------------------------------------
# check_rubric_single_source — PASS / FAIL via a temp ROOT
# ---------------------------------------------------------------------------

class TestCheckRubricSingleSource:
    def _build_kb(self, tmp_path: Path, *, agent_body: str) -> None:
        (tmp_path / "docs").mkdir()
        (tmp_path / "agents").mkdir()
        # Canonical rubric lives only here.
        (tmp_path / "docs" / "benchmark.md").write_text(
            "## A. Business & Flow (3 điểm)\n"
            "- [ ] **1 điểm - Business Intent:** ...\n",
            encoding="utf-8",
        )
        for name in sync.RUBRIC_GUARDED_AGENTS:
            (tmp_path / name).write_text(agent_body, encoding="utf-8")

    def test_pass_when_agents_only_reference_rubric(self, tmp_path, monkeypatch):
        self._build_kb(
            tmp_path,
            agent_body="See docs/benchmark.md. Criteria: `1` Business Intent ... `10` Token Optimization.\n",
        )
        monkeypatch.setattr(sync, "ROOT", tmp_path)
        errors: list[str] = []
        sync.check_rubric_single_source(errors)
        assert errors == []

    def test_fail_when_agent_copies_rubric_section_header(self, tmp_path, monkeypatch):
        self._build_kb(
            tmp_path,
            agent_body="## A. Business & Flow (3 điểm)\nduplicated rubric here\n",
        )
        monkeypatch.setattr(sync, "ROOT", tmp_path)
        errors: list[str] = []
        sync.check_rubric_single_source(errors)
        assert len(errors) == len(sync.RUBRIC_GUARDED_AGENTS)
        assert all("[RUBRIC-SINGLE-SOURCE]" in e for e in errors)

    def test_fail_when_agent_copies_criterion_bullet(self, tmp_path, monkeypatch):
        self._build_kb(
            tmp_path,
            agent_body="- [ ] **1 điểm - Business Intent:** copied definition\n",
        )
        monkeypatch.setattr(sync, "ROOT", tmp_path)
        errors: list[str] = []
        sync.check_rubric_single_source(errors)
        assert len(errors) == len(sync.RUBRIC_GUARDED_AGENTS)

    def test_skips_when_benchmark_absent(self, tmp_path, monkeypatch):
        (tmp_path / "agents").mkdir()
        for name in sync.RUBRIC_GUARDED_AGENTS:
            (tmp_path / name).write_text("## A. Business & Flow (3 điểm)\n", encoding="utf-8")
        monkeypatch.setattr(sync, "ROOT", tmp_path)
        errors: list[str] = []
        sync.check_rubric_single_source(errors)
        assert errors == []  # no rubric source yet → nothing to guard


# ---------------------------------------------------------------------------
# Real repo state — the actual KB must satisfy the invariant
# ---------------------------------------------------------------------------

class TestRealRepoState:
    def test_repo_rubric_single_source_holds(self):
        errors: list[str] = []
        sync.check_rubric_single_source(errors)
        assert errors == [], f"rubric leaked into agent files: {errors}"

    def test_repo_structure_documented_holds(self):
        errors: list[str] = []
        sync.check_structure_documented(errors)
        assert errors == [], f"top-level dirs missing from GUIDEBOOK.md: {errors}"


# ---------------------------------------------------------------------------
# check_structure_documented — every top-level dir must appear in GUIDEBOOK.md
# ---------------------------------------------------------------------------

class TestStructureDocumented:
    def _build_kb(self, tmp_path: Path, *, dirs: list[str], guidebook_body: str) -> None:
        for d in dirs:
            (tmp_path / d).mkdir()
        (tmp_path / "GUIDEBOOK.md").write_text(guidebook_body, encoding="utf-8")

    def test_pass_when_every_dir_named_in_guidebook(self, tmp_path, monkeypatch):
        self._build_kb(
            tmp_path,
            dirs=["services", "kb_tools"],
            guidebook_body="## 2.2\n- services/ ...\n- kb_tools/ ...\n",
        )
        monkeypatch.setattr(sync, "ROOT", tmp_path)
        errors: list[str] = []
        sync.check_structure_documented(errors)
        assert errors == []

    def test_fail_when_a_dir_is_undocumented(self, tmp_path, monkeypatch):
        self._build_kb(
            tmp_path,
            dirs=["services", "kb_tools"],
            guidebook_body="## 2.2\n- services/ ...\n",  # kb_tools/ missing
        )
        monkeypatch.setattr(sync, "ROOT", tmp_path)
        errors: list[str] = []
        sync.check_structure_documented(errors)
        assert len(errors) == 1
        assert "kb_tools" in errors[0]

    def test_excluded_and_hidden_dirs_are_skipped(self, tmp_path, monkeypatch):
        self._build_kb(tmp_path, dirs=list(sync._STRUCTURE_EXCLUDED_DIRS), guidebook_body="## 2.2\n")
        (tmp_path / ".hidden").mkdir()
        monkeypatch.setattr(sync, "ROOT", tmp_path)
        errors: list[str] = []
        sync.check_structure_documented(errors)
        assert errors == []

    def test_skips_when_guidebook_absent(self, tmp_path, monkeypatch):
        (tmp_path / "services").mkdir()
        monkeypatch.setattr(sync, "ROOT", tmp_path)
        errors: list[str] = []
        sync.check_structure_documented(errors)
        assert errors == []  # no tour to keep in sync

    def test_build_artifacts_are_skipped(self, tmp_path, monkeypatch):
        # Generated dirs (egg-info from `pip install -e .`, build/dist/caches) are
        # not part of the tracked repo structure and must not demand a GUIDEBOOK entry.
        self._build_kb(
            tmp_path,
            dirs=["services", "kb_tools.egg-info", "build", "dist", ".pytest_cache"],
            guidebook_body="## 2.2\n- services/ ...\n",  # only services/ documented
        )
        monkeypatch.setattr(sync, "ROOT", tmp_path)
        errors: list[str] = []
        sync.check_structure_documented(errors)
        assert errors == []  # build artifacts skipped, services/ is documented
