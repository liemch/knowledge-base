"""
test_frontmatter_units.py — Unit tests for pure functions in check-frontmatter.py.

Covers:
- split_frontmatter   (present / absent / unclosed / non-dict)
- validate            (valid / missing keys / bad shapes)
- build_frontmatter   (known stem from DEFAULTS / unknown stem fallback)
- render_frontmatter  (round-trips through split_frontmatter)
- derive_title_from_h1
"""
from __future__ import annotations

from conftest import load_script

cf = load_script("check-frontmatter")


# ---------------------------------------------------------------------------
# split_frontmatter
# ---------------------------------------------------------------------------
class TestSplitFrontmatter:
    def test_present(self):
        text = "---\ntype: glossary\ntitle: G\n---\n# G\n\nbody\n"
        meta, body = cf.split_frontmatter(text)
        assert meta == {"type": "glossary", "title": "G"}
        assert body.startswith("# G")

    def test_absent(self):
        meta, body = cf.split_frontmatter("# Heading\nno frontmatter\n")
        assert meta is None
        assert body.startswith("# Heading")

    def test_unclosed_returns_none(self):
        meta, _ = cf.split_frontmatter("---\ntype: x\nnever closed\n")
        assert meta is None

    def test_non_dict_returns_none(self):
        meta, _ = cf.split_frontmatter("---\n- just\n- a\n- list\n---\nbody\n")
        assert meta is None


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------
class TestValidate:
    def _valid(self):
        return {
            "type": "architecture",
            "title": "Architecture",
            "description": "desc",
            "tags": ["a", "b"],
            "updated": "2026-06-21",
        }

    def test_valid(self):
        assert cf.validate(self._valid()) == []

    def test_none_is_invalid(self):
        problems = cf.validate(None)
        assert len(problems) == 1

    def test_missing_key(self):
        m = self._valid()
        del m["type"]
        assert any("type" in p for p in cf.validate(m))

    def test_empty_type(self):
        m = self._valid()
        m["type"] = "   "
        assert any("empty" in p for p in cf.validate(m))

    def test_tags_must_be_nonempty_list(self):
        m = self._valid()
        m["tags"] = []
        assert any("tags" in p for p in cf.validate(m))
        m["tags"] = "not-a-list"
        assert any("tags" in p for p in cf.validate(m))

    def test_updated_must_be_iso_date(self):
        m = self._valid()
        m["updated"] = "June 2026"
        assert any("updated" in p for p in cf.validate(m))


# ---------------------------------------------------------------------------
# build_frontmatter
# ---------------------------------------------------------------------------
class TestBuildFrontmatter:
    def test_known_stem_uses_defaults(self):
        meta = cf.build_frontmatter("01-architecture", "# Architecture\n", "2026-06-21")
        assert meta["type"] == "architecture"
        assert meta["title"] == "Architecture"
        assert isinstance(meta["tags"], list) and meta["tags"]
        assert meta["updated"] == "2026-06-21"
        # required keys are all present -> validate passes
        assert cf.validate(meta) == []

    def test_unknown_stem_falls_back_to_h1(self):
        meta = cf.build_frontmatter("99-custom", "# My Custom Doc — {{X}}\n", "2026-06-21")
        assert meta["type"] == "reference"
        assert meta["title"] == "My Custom Doc"
        assert cf.validate(meta) == []


# ---------------------------------------------------------------------------
# render_frontmatter round-trip
# ---------------------------------------------------------------------------
class TestRenderRoundTrip:
    def test_round_trip(self):
        meta = cf.build_frontmatter("05-flows", "# End-to-End Flows\n", "2026-06-21")
        rendered = cf.render_frontmatter(meta)
        parsed, _ = cf.split_frontmatter(rendered + "# body\n")
        assert parsed == meta


# ---------------------------------------------------------------------------
# derive_title_from_h1
# ---------------------------------------------------------------------------
class TestDeriveTitle:
    def test_with_emdash_and_placeholder(self):
        assert cf.derive_title_from_h1("# Tech Stack — {{PROJECT_NAME}}\n") == "Tech Stack"

    def test_with_ascii_dash(self):
        assert cf.derive_title_from_h1("# API Catalog - thing\n") == "API Catalog"

    def test_no_h1_returns_empty(self):
        assert cf.derive_title_from_h1("no heading here\n") == ""
