"""
test_export_okf.py — Tests for the KB → Open Knowledge Format adapter.

`_meta/scripts/export-okf.py` projects the KB engine's content into a
vendor-neutral OKF v0.1 bundle (flat markdown + YAML frontmatter, one file =
one concept, mandatory `type`). It shares the frontmatter contract + DOC_GLOB
with `check-frontmatter.py` (⚠INVARIANT in the engine impact graph), so the
CONTRACT this file locks down is: **every emitted concept carries a `type`**,
plus the required bundle shape (index.md + log.md entry point/provenance).

Covers:
- slugify              (pure)
- read_frontmatter     (present / absent / unclosed)
- write_concept        (round-trips through read_frontmatter, `type` preserved)
- export()             (end-to-end against the real KB → tmp bundle)
"""
from __future__ import annotations

import yaml

from conftest import load_script

okf = load_script("export-okf")


# ---------------------------------------------------------------------------
# slugify
# ---------------------------------------------------------------------------
class TestSlugify:
    def test_lowercases_and_hyphenates(self):
        assert okf.slugify("Ticket Service") == "ticket-service"

    def test_strips_leading_trailing_separators(self):
        assert okf.slugify("  A/B  ") == "a-b"

    def test_empty_falls_back_to_concept(self):
        assert okf.slugify("!!!") == "concept"


# ---------------------------------------------------------------------------
# read_frontmatter
# ---------------------------------------------------------------------------
class TestReadFrontmatter:
    def test_present(self, tmp_path):
        p = tmp_path / "d.md"
        p.write_text("---\ntype: reference\ntitle: D\n---\n\nbody here\n")
        meta, body = okf.read_frontmatter(p)
        assert meta == {"type": "reference", "title": "D"}
        assert body.strip() == "body here"

    def test_absent_returns_empty_meta(self, tmp_path):
        p = tmp_path / "d.md"
        p.write_text("# Heading\nno frontmatter\n")
        meta, body = okf.read_frontmatter(p)
        assert meta == {}
        assert body.startswith("# Heading")

    def test_unclosed_returns_empty_meta(self, tmp_path):
        p = tmp_path / "d.md"
        p.write_text("---\ntype: x\nnever closed\n")
        meta, _ = okf.read_frontmatter(p)
        assert meta == {}


# ---------------------------------------------------------------------------
# write_concept — round-trips and always keeps `type`
# ---------------------------------------------------------------------------
class TestWriteConcept:
    def test_roundtrip_preserves_type(self, tmp_path):
        target = tmp_path / "nested" / "concept.md"
        okf.write_concept(target, {"type": "feature", "title": "X"}, "# X\n\nprose")
        assert target.exists()
        meta, body = okf.read_frontmatter(target)
        assert meta["type"] == "feature"
        assert meta["title"] == "X"
        assert "prose" in body


# ---------------------------------------------------------------------------
# export() — end-to-end against the real KB, into a tmp bundle
# ---------------------------------------------------------------------------
class TestExportBundle:
    def test_produces_valid_okf_bundle(self, tmp_path):
        out = tmp_path / "okf"
        rc = okf.export(out)
        assert rc == 0

        # Entry point + provenance are mandatory OKF conventions.
        assert (out / "index.md").exists()
        assert (out / "log.md").exists()

        # The taxonomy docs 00-14 are always projected (they carry frontmatter).
        assert list((out / "docs").glob("*.md")), "no taxonomy docs projected"

        # CONTRACT (⚠INVARIANT shared with check-frontmatter): every emitted
        # concept file — index, log, docs, services, features — carries `type`.
        md_files = list(out.rglob("*.md"))
        assert md_files, "bundle is empty"
        for f in md_files:
            meta, _ = okf.read_frontmatter(f)
            assert meta.get("type"), f"{f.relative_to(out)} missing `type` frontmatter"

    def test_rerun_is_clean(self, tmp_path):
        """export() rmtree's the destination first — a second run must not
        leave stale files behind or fail."""
        out = tmp_path / "okf"
        assert okf.export(out) == 0
        first = {p.relative_to(out) for p in out.rglob("*.md")}
        assert okf.export(out) == 0
        second = {p.relative_to(out) for p in out.rglob("*.md")}
        assert first == second

    def test_index_is_parseable_yaml_frontmatter(self, tmp_path):
        out = tmp_path / "okf"
        okf.export(out)
        text = (out / "index.md").read_text(encoding="utf-8")
        assert text.startswith("---\n")
        block = text[3 : text.find("\n---", 3)]
        meta = yaml.safe_load(block)
        assert meta["type"] == "index"
