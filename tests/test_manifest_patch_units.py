"""
test_manifest_patch_units.py — Unit + CLI tests for manifest-patch.py.

Covers the text-surgery core (find_section_block / _iter_items / append_entry /
update_entry / remove_entry) against synthetic YAML snippets, plus CLI-level
subprocess tests against a real copy of the seed `_meta/manifest.yml` to lock
in the two properties that motivated this script (see its module docstring):

  1. Only the touched entry's own lines change — every other line (including
     hand-authored comments/section banners) survives byte-for-byte.
  2. A write that would fail `_meta/manifest.schema.json` validation is
     aborted BEFORE anything is written — the file is left untouched.
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
import yaml

from conftest import REPO_ROOT, load_script

manifest_patch = load_script("manifest-patch")

SCRIPT = REPO_ROOT / "_meta" / "scripts" / "manifest-patch.py"
SEED_MANIFEST = REPO_ROOT / "_meta" / "manifest.yml"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True, encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# find_section_block
# ---------------------------------------------------------------------------

class TestFindSectionBlock:
    def test_populated_section(self):
        text = (
            "features:\n"
            "  - id: a\n"
            "    x: 1\n"
            "  - id: b\n"
            "    x: 2\n"
            "adrs: []\n"
        )
        header_idx, body_start, body_end, item_indent, is_empty, comment = (
            manifest_patch.find_section_block(text, "features")
        )
        assert header_idx == 0
        assert body_start == 1
        assert body_end == 5
        assert item_indent == "  "
        assert is_empty is False
        assert comment == ""

    def test_empty_inline_section(self):
        text = "features: []\nadrs: []\n"
        header_idx, body_start, body_end, item_indent, is_empty, comment = (
            manifest_patch.find_section_block(text, "features")
        )
        assert header_idx == 0
        assert body_start == body_end == 1
        assert is_empty is True
        assert comment == ""

    def test_missing_section_raises(self):
        with pytest.raises(manifest_patch.ManifestPatchError, match="not found"):
            manifest_patch.find_section_block("adrs: []\n", "features")

    def test_does_not_match_inside_comment(self):
        # A comment mentioning "features:" at column 0 must not be mistaken
        # for the real top-level key.
        text = "# features: not the real key\nfeatures: []\n"
        header_idx, *_ = manifest_patch.find_section_block(text, "features")
        assert header_idx == 1

    def test_section_terminated_by_comment_banner(self):
        text = (
            "features:\n"
            "  - id: a\n"
            "# ── next section ──\n"
            "adrs: []\n"
        )
        _, body_start, body_end, _, _, _ = manifest_patch.find_section_block(text, "features")
        assert body_end == 2  # banner comment (column 0) ends the block

    def test_captures_trailing_comment_on_empty_inline_header(self):
        text = "features: []  # fill later\nadrs: []\n"
        *_, comment = manifest_patch.find_section_block(text, "features")
        assert comment == "  # fill later"

    def test_captures_trailing_comment_on_block_header(self):
        text = "runbooks:  # ops team owns this\n  - id: RB-001\n"
        *_, comment = manifest_patch.find_section_block(text, "runbooks")
        assert comment == "  # ops team owns this"


# ---------------------------------------------------------------------------
# append_entry
# ---------------------------------------------------------------------------

class TestAppendEntry:
    def test_appends_at_end_preserving_existing_items_and_comments(self):
        text = (
            "# banner\n"
            "features:\n"
            "  - id: a\n"
            "    x: 1\n"
            "adrs: []\n"
        )
        new_text = manifest_patch.append_entry(text, "features", {"id": "b", "x": 2})
        assert "# banner\n" in new_text
        assert new_text.index("id: a") < new_text.index("id: b")
        parsed = yaml.safe_load(new_text)
        assert [f["id"] for f in parsed["features"]] == ["a", "b"]
        assert parsed["adrs"] == []

    def test_appends_into_empty_inline_section(self):
        text = "features: []\nadrs: []\n"
        new_text = manifest_patch.append_entry(text, "features", {"id": "a"})
        parsed = yaml.safe_load(new_text)
        assert parsed["features"] == [{"id": "a"}]
        assert parsed["adrs"] == []

    def test_duplicate_id_rejected(self):
        text = "features:\n  - id: a\n"
        with pytest.raises(manifest_patch.ManifestPatchError, match="already exists"):
            manifest_patch.append_entry(text, "features", {"id": "a"})

    def test_missing_id_rejected(self):
        text = "features: []\n"
        with pytest.raises(manifest_patch.ManifestPatchError, match="'id'"):
            manifest_patch.append_entry(text, "features", {"description": "no id"})

    def test_id_forced_first_regardless_of_payload_key_order(self):
        # _iter_items locates an item by its `- id: ...` line. If `id` isn't
        # dumped first, the entry this tool just wrote becomes invisible to
        # its own later update/remove calls (and to kb-review's grep gate).
        text = "features: []\n"
        new_text = manifest_patch.append_entry(
            text, "features", {"bounded_context": "bc", "id": "a", "owner_service": "svc"}
        )
        lines = new_text.splitlines()
        item_line = next(ln for ln in lines if ln.strip().startswith("- "))
        assert item_line.strip().startswith("- id:"), item_line
        # And the id is now actually findable by update/remove.
        manifest_patch.update_entry(new_text, "features", "a", {"owner_service": "svc2"})

    def test_preserves_trailing_comment_on_empty_inline_header(self):
        text = "features: []  # fill later\nadrs: []\n"
        new_text = manifest_patch.append_entry(text, "features", {"id": "a"})
        assert "features:  # fill later\n" in new_text

    def test_safe_when_empty_inline_section_is_last_line_without_trailing_newline(self):
        text = "adrs: []\nfeatures: []"  # no trailing \n on the last line
        new_text = manifest_patch.append_entry(text, "features", {"id": "a"})
        parsed = yaml.safe_load(new_text)
        assert parsed["features"] == [{"id": "a"}]

    def test_unrelated_lines_untouched(self):
        text = (
            "version: \"0.1.0\"\n"
            "features:\n"
            "  - id: a\n"
            "adrs:\n"
            "  - id: ADR-0001\n"
            "    title: T\n"
        )
        new_text = manifest_patch.append_entry(text, "features", {"id": "b"})
        # Every line outside the features block is byte-identical.
        assert "version: \"0.1.0\"\n" in new_text
        assert "adrs:\n  - id: ADR-0001\n    title: T\n" in new_text


# ---------------------------------------------------------------------------
# update_entry
# ---------------------------------------------------------------------------

class TestUpdateEntry:
    def test_merges_fields_preserving_others(self):
        text = "features:\n  - id: a\n    description: old\n    keep: 1\n"
        new_text = manifest_patch.update_entry(text, "features", "a", {"description": "new"})
        parsed = yaml.safe_load(new_text)
        entry = parsed["features"][0]
        assert entry["description"] == "new"
        assert entry["keep"] == 1

    def test_missing_id_raises(self):
        text = "features:\n  - id: a\n"
        with pytest.raises(manifest_patch.ManifestPatchError, match="not found"):
            manifest_patch.update_entry(text, "features", "missing", {"x": 1})

    def test_cannot_change_id(self):
        text = "features:\n  - id: a\n"
        with pytest.raises(manifest_patch.ManifestPatchError, match="must not change"):
            manifest_patch.update_entry(text, "features", "a", {"id": "b"})

    def test_only_targeted_item_rewritten(self):
        text = "features:\n  - id: a\n    v: 1\n  - id: b\n    v: 2\n"
        new_text = manifest_patch.update_entry(text, "features", "a", {"v": 99})
        assert "id: b\n    v: 2\n" in new_text
        parsed = yaml.safe_load(new_text)
        assert parsed["features"][0]["v"] == 99
        assert parsed["features"][1]["v"] == 2


# ---------------------------------------------------------------------------
# remove_entry
# ---------------------------------------------------------------------------

class TestRemoveEntry:
    def test_removes_only_matching_item(self):
        text = "features:\n  - id: a\n    v: 1\n  - id: b\n    v: 2\n"
        new_text = manifest_patch.remove_entry(text, "features", "a")
        parsed = yaml.safe_load(new_text)
        assert [f["id"] for f in parsed["features"]] == ["b"]

    def test_collapses_to_empty_inline_when_last_item_removed(self):
        text = "runbooks:\n  - id: RB-001\n    title: T\n"
        new_text = manifest_patch.remove_entry(text, "runbooks", "RB-001")
        assert "runbooks: []\n" in new_text
        parsed = yaml.safe_load(new_text)
        assert parsed["runbooks"] == []

    def test_missing_id_raises(self):
        text = "features:\n  - id: a\n"
        with pytest.raises(manifest_patch.ManifestPatchError, match="not found"):
            manifest_patch.remove_entry(text, "features", "missing")

    def test_preserves_trailing_comment_when_collapsing_to_empty(self):
        text = "runbooks:  # ops team owns this\n  - id: RB-001\n    title: T\n"
        new_text = manifest_patch.remove_entry(text, "runbooks", "RB-001")
        assert "runbooks: []  # ops team owns this\n" in new_text

    def test_hand_edited_entry_with_bad_yaml_raises_clean_error(self):
        # A human hand-edited an item and broke its indentation/YAML — update
        # must fail with ManifestPatchError, not a raw yaml.YAMLError traceback.
        text = "features:\n  - id: a\n  bad indent: [unclosed\n"
        with pytest.raises(manifest_patch.ManifestPatchError, match="not valid YAML"):
            manifest_patch.update_entry(text, "features", "a", {"x": 1})


# ---------------------------------------------------------------------------
# CLI / integration — against a real copy of the seed manifest.yml
# ---------------------------------------------------------------------------

def _add_sample_feature(target):
    r = _run(
        "append", "--section", "features", "--file", str(target),
        "--json", json.dumps({"id": "zz.sample", "bounded_context": "ticket-lifecycle", "owner_service": "zz-owner"}),
    )
    assert r.returncode == 0, r.stderr


class TestCliIntegration:
    def test_remove_keeps_following_outer_comment(self, tmp_path):
        target = tmp_path / "manifest.yml"
        target.write_text(SEED_MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
        _add_sample_feature(target)
        lines = target.read_text(encoding="utf-8").splitlines(keepends=True)
        last = max(i for i, ln in enumerate(lines) if "owner_service: zz-owner" in ln)
        lines.insert(last + 1, "# next section banner\n")
        target.write_text("".join(lines), encoding="utf-8")

        r = _run("remove", "--section", "features", "--id", "zz.sample", "--file", str(target))
        assert r.returncode == 0, r.stderr
        assert "# next section banner" in target.read_text(encoding="utf-8")

    def test_update_refuses_entry_with_comments(self, tmp_path):
        target = tmp_path / "manifest.yml"
        target.write_text(SEED_MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
        _add_sample_feature(target)
        original = target.read_text(encoding="utf-8").replace(
            "owner_service: zz-owner", "owner_service: zz-owner  # keep me"
        )
        target.write_text(original, encoding="utf-8")

        r = _run(
            "update", "--section", "features", "--id", "zz.sample",
            "--file", str(target), "--json", json.dumps({"description": "x"}),
        )
        assert r.returncode == 1
        assert "comments" in r.stderr
        assert target.read_text(encoding="utf-8") == original

    def test_append_update_remove_round_trip_is_byte_identical(self, tmp_path):
        target = tmp_path / "manifest.yml"
        target.write_text(SEED_MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
        original = target.read_text(encoding="utf-8")

        r = _run(
            "append", "--section", "features", "--file", str(target),
            "--json", json.dumps({
                "id": "ticket.evaluate",
                "bounded_context": "ticket-lifecycle",
                "owner_service": "ticket",
            }),
        )
        assert r.returncode == 0, r.stderr

        r = _run(
            "update", "--section", "features", "--id", "ticket.evaluate",
            "--file", str(target), "--json", json.dumps({"description": "temp"}),
        )
        assert r.returncode == 0, r.stderr

        r = _run("remove", "--section", "features", "--id", "ticket.evaluate", "--file", str(target))
        assert r.returncode == 0, r.stderr

        assert target.read_text(encoding="utf-8") == original

    def test_duplicate_id_aborts_without_writing(self, tmp_path):
        target = tmp_path / "manifest.yml"
        target.write_text(SEED_MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
        _add_sample_feature(target)
        original = target.read_text(encoding="utf-8")

        r = _run(
            "append", "--section", "features", "--file", str(target),
            "--json", json.dumps({"id": "zz.sample"}),  # already exists
        )
        assert r.returncode == 1
        assert "already exists" in r.stderr
        assert target.read_text(encoding="utf-8") == original

    def test_schema_violation_aborts_without_writing(self, tmp_path):
        target = tmp_path / "manifest.yml"
        original = SEED_MANIFEST.read_text(encoding="utf-8")
        target.write_text(original, encoding="utf-8")

        r = _run(
            "append", "--section", "features", "--file", str(target),
            "--json", json.dumps({
                "id": "ticket.evaluate",
                "bounded_context": "ticket-lifecycle",
                "owner_service": "ticket",
                "not_a_real_field": True,
            }),
        )
        assert r.returncode == 1
        assert "manifest.schema.json" in r.stderr
        assert target.read_text(encoding="utf-8") == original

    def test_dry_run_does_not_write(self, tmp_path):
        target = tmp_path / "manifest.yml"
        original = SEED_MANIFEST.read_text(encoding="utf-8")
        target.write_text(original, encoding="utf-8")

        r = _run(
            "append", "--section", "features", "--file", str(target), "--dry-run",
            "--json", json.dumps({
                "id": "ticket.evaluate",
                "bounded_context": "ticket-lifecycle",
                "owner_service": "ticket",
            }),
        )
        assert r.returncode == 0, r.stderr
        assert "dry-run" in r.stdout
        assert target.read_text(encoding="utf-8") == original

    def test_only_touched_entry_lines_change_rest_is_byte_identical(self, tmp_path):
        target = tmp_path / "manifest.yml"
        original_text = SEED_MANIFEST.read_text(encoding="utf-8")
        target.write_text(original_text, encoding="utf-8")

        r = _run(
            "append", "--section", "runbooks", "--file", str(target),
            "--json", json.dumps({
                "id": "RB-002",
                "title": "New runbook",
                "file": "runbooks/RB-002-new.md",
            }),
        )
        assert r.returncode == 0, r.stderr

        original_lines = original_text.splitlines()
        new_lines = target.read_text(encoding="utf-8").splitlines()
        # Every original line must still be present, in order, in the new file
        # (a pure insertion — nothing else was rewritten).
        it = iter(new_lines)
        for line in original_lines:
            for candidate in it:
                if candidate == line:
                    break
            else:
                pytest.fail(f"original line dropped or reordered: {line!r}")

    def test_help_runs_standalone(self):
        r = _run("--help")
        assert r.returncode == 0, r.stderr

    def test_json_dash_reads_from_stdin(self, tmp_path):
        # Sidesteps bash quoting for payloads containing an apostrophe/quote.
        target = tmp_path / "manifest.yml"
        target.write_text(SEED_MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
        payload = json.dumps({
            "id": "ADR-0099",
            "title": "Don't share the DB across services",
            "status": "proposed",
            "file": "10-adr/ADR-0099-x.md",
        })
        r = subprocess.run(
            [sys.executable, str(SCRIPT), "append", "--section", "adrs", "--file", str(target), "--json", "-"],
            input=payload,
            capture_output=True,
            text=True, encoding="utf-8",
        )
        assert r.returncode == 0, r.stderr
        parsed = yaml.safe_load(target.read_text(encoding="utf-8"))
        titles = [a["title"] for a in parsed["adrs"] if a["id"] == "ADR-0099"]
        assert titles == ["Don't share the DB across services"]

    def test_bad_file_path_reports_clean_error(self, tmp_path):
        missing = tmp_path / "does-not-exist" / "manifest.yml"
        r = _run("append", "--section", "features", "--file", str(missing), "--json", '{"id":"a"}')
        assert r.returncode == 1
        assert "✗" in r.stderr
        assert "Traceback" not in r.stderr

    def test_dry_run_message_format_consistent_across_actions(self, tmp_path):
        target = tmp_path / "manifest.yml"
        target.write_text(SEED_MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")

        _add_sample_feature(target)

        r_append = _run(
            "append", "--section", "features", "--file", str(target), "--dry-run",
            "--json", json.dumps({
                "id": "ticket.evaluate", "bounded_context": "ticket-lifecycle", "owner_service": "ticket",
            }),
        )
        r_update = _run(
            "update", "--section", "features", "--id", "zz.sample",
            "--file", str(target), "--dry-run", "--json", json.dumps({"description": "x"}),
        )
        r_remove = _run("remove", "--section", "runbooks", "--id", "RB-001", "--file", str(target), "--dry-run")

        for r in (r_append, r_update, r_remove):
            assert r.returncode == 0, r.stderr
            assert r.stdout.strip().startswith("(dry-run) would "), r.stdout
