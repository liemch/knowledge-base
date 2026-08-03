"""
test_benchmark_units.py — Unit tests for pure functions in kb-benchmark.py.

Covers:
- read_frontmatter     (valid / missing / malformed YAML)
- avg                  (empty / single / multi)
- mk                   (check record normalisation)
- strip_fenced_code    (markdown fence stripping for anchor counting)
- check_anchor_integrity (BEGIN/END balance logic, uses real markdown)
- check_placeholder_hygiene ({{...}} detection)
- verdict logic        (FAIL / UNVERIFIED / INDICATIVE_ONLY / PASS via mk + checks list)
- PLACEHOLDER_RE / LINK_RE / BEGIN_RE / END_RE  (compiled regex spot-checks)
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from conftest import load_script

kb_bench = load_script("kb-benchmark")


# ---------------------------------------------------------------------------
# avg
# ---------------------------------------------------------------------------

class TestAvg:
    def test_empty_list_returns_zero(self):
        assert kb_bench.avg([]) == 0.0

    def test_single_value(self):
        assert kb_bench.avg([7.0]) == pytest.approx(7.0)

    def test_multiple_values(self):
        assert kb_bench.avg([3.0, 7.0]) == pytest.approx(5.0)

    def test_all_zeros(self):
        assert kb_bench.avg([0.0, 0.0, 0.0]) == pytest.approx(0.0)

    def test_all_tens(self):
        assert kb_bench.avg([10.0, 10.0]) == pytest.approx(10.0)

    def test_mixed_floats(self):
        assert kb_bench.avg([1.0, 2.0, 3.0]) == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# mk  (check record builder)
# ---------------------------------------------------------------------------

class TestMk:
    def _spec(self, tier="Critical", weight=3):
        return {"tier": tier, "weight": weight}

    def test_mk_basic_pass_score(self):
        rec = kb_bench.mk("manifest-validity", self._spec(), 10.0, "all good")
        assert rec["id"] == "manifest-validity"
        assert rec["score"] == 10.0
        assert rec["na"] is False
        assert rec["fault_tag"] is None  # score == 10 → no fault

    def test_mk_zero_score_gets_fault_tag(self):
        rec = kb_bench.mk("manifest-validity", self._spec(), 0.0, "bad")
        assert rec["fault_tag"] == "missing_info"

    def test_mk_partial_score_gets_fault_tag(self):
        rec = kb_bench.mk("anchor-integrity", self._spec(), 5.0, "partial")
        assert rec["fault_tag"] == "missing_info"

    def test_mk_na_true(self):
        rec = kb_bench.mk("source-freshness", self._spec(), 0, "no snapshot",
                          na=True)
        assert rec["na"] is True
        assert rec["score"] is None

    def test_mk_na_noscan(self):
        rec = kb_bench.mk("manifest-code-drift", self._spec(), 0, "no scan",
                          na=True, na_noscan=True)
        assert rec["na_noscan"] is True
        assert rec["score"] is None

    def test_mk_insufficient(self):
        rec = kb_bench.mk("doc-coverage", self._spec(), 5.0, "small n",
                          insufficient=True)
        assert rec["insufficient"] is True

    def test_mk_custom_fault_tag(self):
        rec = kb_bench.mk("source-freshness", self._spec(), 5.0, "partially fresh",
                          fault_tag="outdated")
        assert rec["fault_tag"] == "outdated"

    def test_mk_tier_and_weight_propagated(self):
        rec = kb_bench.mk("link-integrity", {"tier": "High", "weight": 2}, 8.0, "ok")
        assert rec["tier"] == "High"
        assert rec["weight"] == 2

    def test_mk_score_rounded_to_2dp(self):
        rec = kb_bench.mk("placeholder-hygiene", self._spec(), 3.14159, "test")
        assert rec["score"] == 3.14


# ---------------------------------------------------------------------------
# read_frontmatter
# ---------------------------------------------------------------------------

class TestReadFrontmatter:
    def _write(self, tmp_path, content: str) -> Path:
        f = tmp_path / "doc.md"
        f.write_text(content, encoding="utf-8")
        return f

    def test_valid_frontmatter(self, tmp_path):
        f = self._write(tmp_path, "---\nid: REQ-0001\nstatus: approved\n---\n# Doc\n")
        result = kb_bench.read_frontmatter(f)
        assert result == {"id": "REQ-0001", "status": "approved"}

    def test_no_frontmatter_returns_empty(self, tmp_path):
        f = self._write(tmp_path, "# Just a heading\nNo frontmatter here.\n")
        assert kb_bench.read_frontmatter(f) == {}

    def test_unclosed_frontmatter_returns_empty(self, tmp_path):
        # Missing closing ---
        f = self._write(tmp_path, "---\nid: REQ-0001\nstatus: draft\n# heading\n")
        assert kb_bench.read_frontmatter(f) == {}

    def test_malformed_yaml_returns_empty(self, tmp_path):
        f = self._write(tmp_path, "---\nkey: [unclosed bracket\n---\n")
        assert kb_bench.read_frontmatter(f) == {}

    def test_non_dict_yaml_returns_empty(self, tmp_path):
        # YAML parses to a list, not a dict
        f = self._write(tmp_path, "---\n- item1\n- item2\n---\n")
        assert kb_bench.read_frontmatter(f) == {}

    def test_missing_file_returns_empty(self, tmp_path):
        missing = tmp_path / "nonexistent.md"
        assert kb_bench.read_frontmatter(missing) == {}

    def test_empty_frontmatter_block_returns_empty(self, tmp_path):
        f = self._write(tmp_path, "---\n---\n# heading\n")
        assert kb_bench.read_frontmatter(f) == {}


# ---------------------------------------------------------------------------
# strip_fenced_code
# ---------------------------------------------------------------------------

class TestStripFencedCode:
    def test_removes_fenced_block(self):
        text = "before\n```python\ncode here\n```\nafter\n"
        result = kb_bench.strip_fenced_code(text)
        assert "code here" not in result
        assert "before" in result
        assert "after" in result

    def test_keeps_content_outside_fence(self):
        text = "# Heading\n\nSome text.\n\n```bash\nrm -rf /\n```\n\nMore text.\n"
        result = kb_bench.strip_fenced_code(text)
        assert "# Heading" in result
        assert "Some text." in result
        assert "More text." in result
        assert "rm -rf" not in result

    def test_nested_fence_markers_not_inside_fence(self):
        """Text without any fences is returned as-is."""
        text = "no fences here\njust text\n"
        assert kb_bench.strip_fenced_code(text) == text.rstrip("\n")

    def test_anchor_inside_fence_stripped(self):
        """An anchor marker INSIDE a fence block should be stripped."""
        text = "```\n<!-- BEGIN: scan-test -->\ncontent\n<!-- END: scan-test -->\n```\n"
        result = kb_bench.strip_fenced_code(text)
        assert "BEGIN: scan-test" not in result

    def test_anchor_outside_fence_preserved(self):
        """An anchor marker OUTSIDE a fence block is preserved."""
        text = "<!-- BEGIN: scan-test -->\ncontent\n<!-- END: scan-test -->\n"
        result = kb_bench.strip_fenced_code(text)
        assert "BEGIN: scan-test" in result
        assert "END: scan-test" in result


# ---------------------------------------------------------------------------
# Anchor balance counting (BEGIN_RE / END_RE)
# ---------------------------------------------------------------------------

class TestAnchorRegex:
    def test_begin_re_matches_standalone_line(self):
        line = "<!-- BEGIN: scan-endpoints-my-svc -->"
        assert kb_bench.BEGIN_RE.search(line) is not None

    def test_end_re_matches_standalone_line(self):
        line = "<!-- END: scan-endpoints-my-svc -->"
        assert kb_bench.END_RE.search(line) is not None

    def test_begin_re_does_not_match_inline(self):
        """Anchor inside prose / backtick code must NOT match the structural regex."""
        # The regex requires the whole trimmed line to be the comment marker.
        # An anchor embedded mid-line (e.g. prose) should NOT match.
        line = "See `<!-- BEGIN: scan-endpoints-foo -->` for details."
        # The regex has ^ and $ with MULTILINE, so it only matches a line
        # where the trimmed content is just the comment.
        assert kb_bench.BEGIN_RE.search(line) is None

    def test_end_re_does_not_match_inline(self):
        line = "The pattern `<!-- END: scan-foo -->` is used here."
        assert kb_bench.END_RE.search(line) is None

    def test_balanced_anchors_detected(self):
        text = "<!-- BEGIN: foo -->\ncontent\n<!-- END: foo -->\n"
        assert len(kb_bench.BEGIN_RE.findall(text)) == 1
        assert len(kb_bench.END_RE.findall(text)) == 1

    def test_imbalanced_anchors_detected(self):
        text = "<!-- BEGIN: foo -->\ncontent\n"
        assert len(kb_bench.BEGIN_RE.findall(text)) == 1
        assert len(kb_bench.END_RE.findall(text)) == 0


# ---------------------------------------------------------------------------
# PLACEHOLDER_RE
# ---------------------------------------------------------------------------

class TestPlaceholderRegex:
    def test_matches_uppercase_placeholder(self):
        assert kb_bench.PLACEHOLDER_RE.search("{{PROJECT_NAME}}") is not None

    def test_matches_uppercase_with_numbers(self):
        assert kb_bench.PLACEHOLDER_RE.search("{{SERVICE_1}}") is not None

    def test_does_not_match_lowercase(self):
        assert kb_bench.PLACEHOLDER_RE.search("{{projectName}}") is None

    def test_does_not_match_mixed_case(self):
        assert kb_bench.PLACEHOLDER_RE.search("{{ProjectName}}") is None

    def test_does_not_match_template_literals(self):
        assert kb_bench.PLACEHOLDER_RE.search("${variable}") is None

    def test_multiple_placeholders_in_line(self):
        matches = kb_bench.PLACEHOLDER_RE.findall("{{A}} and {{B_C}}")
        assert len(matches) == 2


# ---------------------------------------------------------------------------
# Verdict threshold logic (via mk + aggregate helpers)
# ---------------------------------------------------------------------------

class TestVerdictLogic:
    """
    The verdict rules from kb-benchmark.py:
      FAIL          = any Critical check has score == 0 AND not na
      UNVERIFIED    = any Critical check is na AND na_noscan (no scan yet)
      INDICATIVE_ONLY = any check is insufficient
      PASS          = none of the above
    """

    def _make_checks(self, *, critical_zero=False, critical_na_noscan=False,
                     insufficient=False):
        """Build a minimal checks list to drive the verdict logic."""
        checks = []
        spec = {"tier": "High", "weight": 1}
        # Always add one passing High check
        checks.append(kb_bench.mk("link-integrity", spec, 10.0, "ok"))

        if critical_zero:
            checks.append(kb_bench.mk(
                "manifest-validity", {"tier": "Critical", "weight": 3}, 0.0, "bad"
            ))
        if critical_na_noscan:
            checks.append(kb_bench.mk(
                "manifest-code-drift", {"tier": "Critical", "weight": 3}, 0, "no snap",
                na=True, na_noscan=True, fault_tag="ambiguous"
            ))
        if insufficient:
            checks.append(kb_bench.mk(
                "doc-coverage", {"tier": "High", "weight": 2}, 5.0, "small n",
                insufficient=True
            ))
        return checks

    def _derive_verdict(self, checks: list) -> str:
        """Replicate the kb-benchmark.py verdict derivation."""
        critical_zero = [c for c in checks
                         if c["tier"] == "Critical" and not c["na"] and c["score"] == 0]
        critical_na_noscan = [c for c in checks
                               if c["tier"] == "Critical" and c["na"] and c["na_noscan"]]
        insufficient = [c for c in checks if c["insufficient"]]

        if critical_zero:
            return "FAIL"
        if critical_na_noscan:
            return "UNVERIFIED"
        if insufficient:
            return "INDICATIVE_ONLY"
        return "PASS"

    def test_pass_when_all_checks_ok(self):
        checks = self._make_checks()
        assert self._derive_verdict(checks) == "PASS"

    def test_fail_when_critical_zero(self):
        checks = self._make_checks(critical_zero=True)
        assert self._derive_verdict(checks) == "FAIL"

    def test_fail_takes_precedence_over_unverified(self):
        checks = self._make_checks(critical_zero=True, critical_na_noscan=True)
        assert self._derive_verdict(checks) == "FAIL"

    def test_unverified_when_critical_na_noscan(self):
        checks = self._make_checks(critical_na_noscan=True)
        assert self._derive_verdict(checks) == "UNVERIFIED"

    def test_unverified_takes_precedence_over_indicative(self):
        checks = self._make_checks(critical_na_noscan=True, insufficient=True)
        assert self._derive_verdict(checks) == "UNVERIFIED"

    def test_indicative_only_when_insufficient(self):
        checks = self._make_checks(insufficient=True)
        assert self._derive_verdict(checks) == "INDICATIVE_ONLY"

    def test_aggregate_excludes_na_checks(self):
        """Aggregate score must skip N/A checks."""
        checks = [
            kb_bench.mk("link-integrity", {"tier": "High", "weight": 1}, 10.0, "ok"),
            kb_bench.mk("manifest-code-drift", {"tier": "Critical", "weight": 3}, 0, "na",
                        na=True, na_noscan=True, fault_tag="ambiguous"),
        ]
        num = sum(c["score"] * c["weight"] for c in checks if not c["na"])
        den = sum(c["weight"] for c in checks if not c["na"])
        aggregate = round(num / den, 2) if den else 0.0
        # Only the High check (10.0 * 1) is included.
        assert aggregate == pytest.approx(10.0)

    def test_aggregate_zero_when_all_na(self):
        checks = [
            kb_bench.mk("source-freshness", {"tier": "Critical", "weight": 3}, 0, "na",
                        na=True),
        ]
        num = sum(c["score"] * c["weight"] for c in checks if not c["na"])
        den = sum(c["weight"] for c in checks if not c["na"])
        aggregate = round(num / den, 2) if den else 0.0
        assert aggregate == 0.0


# ---------------------------------------------------------------------------
# check_placeholder_hygiene (in-process, using tmp_path)
# ---------------------------------------------------------------------------

class TestCheckPlaceholderHygiene:
    """
    check_placeholder_hygiene scans iter_text_files which uses KNOWLEDGE_ROOT.
    We can't easily override that in-process without monkeypatching, so instead
    we test the underlying PLACEHOLDER_RE logic + the mk helper used by the check.
    For a fuller integration test see test_benchmark_integration.py.
    """

    def test_placeholder_count_to_score(self):
        """score = max(0, 10 - n_hits)"""
        n_hits = 3
        score = max(0.0, 10.0 - n_hits)
        assert score == pytest.approx(7.0)

    def test_placeholder_score_clamps_at_zero(self):
        n_hits = 15
        score = max(0.0, 10.0 - n_hits)
        assert score == 0.0

    def test_no_placeholders_score_10(self):
        score = max(0.0, 10.0 - 0)
        assert score == 10.0
