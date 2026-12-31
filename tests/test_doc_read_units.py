"""doc-read.py — one section instead of the whole doc."""
from __future__ import annotations

from pathlib import Path

import pytest

from conftest import load_script

doc_read = load_script("doc-read")

DOC = """# Pay

## Rules

Refund within 7 days.

### Limits

Max 5.

```bash
## not a heading
```

## Code Map

PayService.cs
"""


@pytest.fixture
def kb(tmp_path: Path) -> Path:
    (tmp_path / "docs/features").mkdir(parents=True)
    (tmp_path / "docs/features/pay.md").write_text(DOC, encoding="utf-8")
    return tmp_path


def _run(kb: Path, *args: str) -> int:
    return doc_read.main(["--root", str(kb), *args])


def test_get_prints_the_section_with_its_subsections_only(kb, capsys):
    assert _run(kb, "get", "docs/features/pay.md", "rules") == 0
    out = capsys.readouterr().out
    assert "Refund" in out and "Max 5" in out and "## not a heading" in out
    assert "PayService" not in out


def test_get_can_target_a_subsection(kb, capsys):
    assert _run(kb, "get", "docs/features/pay.md", "Limits") == 0
    assert "Refund" not in capsys.readouterr().out


def test_unknown_heading_lists_the_available_ones(kb, capsys):
    assert _run(kb, "get", "docs/features/pay.md", "nope") == 1
    assert "Code Map" in capsys.readouterr().err


def test_outline_ignores_headings_in_code_fences(kb, capsys):
    assert _run(kb, "outline", "docs/features/pay.md") == 0
    out = capsys.readouterr().out
    assert "Rules" in out and "not a heading" not in out


def test_find_points_at_the_innermost_section(kb, capsys):
    assert _run(kb, "find", "max") == 0
    assert "docs/features/pay.md:9 § Limits" in capsys.readouterr().out
    assert _run(kb, "find", "refund", "missing") == 1


def test_missing_doc_fails(kb):
    assert _run(kb, "outline", "docs/features/none.md") == 1
