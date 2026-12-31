"""req-check.py + docx-to-md.py — requirements stay tied to the URD/PRD they quote."""
from __future__ import annotations

import importlib.util
import unicodedata
import zipfile
from pathlib import Path

import pytest

from conftest import load_script
from kb_tools.sections import matching, sections

req_check = load_script("req-check")

PRD = """# PRD

## 1 FR01 — Refund

| BR ID | Rule |
| --- | --- |
| BR01 | Refund within **7 days**.<br>Only a manager may refund. Chỉ quản lý được hoàn. |

## 10 FR10 — Mail

Send one mail.
"""

REQ = """<!-- template note -->

---
id: "REQ-0001"
title: "Refund"
status: "{status}"
source_ref:
  file: 09-requirements/sources/prd.md
  section: "1 FR01 — Refund"
acceptance_criteria_count: 1
---

# REQ-0001 — Refund

### AC-001 — Late refund
- **Given** an order paid 8 days ago
- **When** the manager refunds it
- **Then** it is refused

{basis}

## 12. Open questions

- [ ] Working days?
"""

QUOTE = '> Nguồn: "Refund within 7 days"'


def _kb(tmp_path: Path, basis: str = QUOTE, status: str = "draft") -> Path:
    for folder in ("sources", "backlog"):
        (tmp_path / "09-requirements" / folder).mkdir(parents=True)
    (tmp_path / "09-requirements/sources/prd.md").write_text(PRD, encoding="utf-8")
    req = tmp_path / "09-requirements/backlog/REQ-0001-refund.md"
    req.write_text(REQ.format(basis=basis, status=status), encoding="utf-8")
    return tmp_path


def _check(root: Path) -> "list[str]":
    return req_check.check_req(root, root / "09-requirements/backlog/REQ-0001-refund.md")


@pytest.mark.parametrize("basis, status, problem", [
    (QUOTE, "approved", None),
    ('> Nguồn: "Refund within … manager may refund"', "draft", None),
    ('> Nguồn: "Refund within 9 days"', "draft", "not in the source section"),
    ('> Nguồn: "Send one mail."', "draft", "not in the source section"),
    (unicodedata.normalize("NFD", '> Nguồn: "Chỉ quản lý được hoàn"').replace(unicodedata.normalize("NFD", "Nguồn"), "Nguồn"), "draft", None),
    ("> Quyết định: BA, 2026-01-05, T-1", "approved", None),
    ("> Suy luận: calendar days", "draft", None),
    ("> Suy luận: calendar days", "approved", "still marked"),
    ("", "draft", "needs"),
])
def test_each_criterion_needs_a_basis(tmp_path, basis, status, problem):
    errors = _check(_kb(tmp_path, basis, status))
    assert not errors if problem is None else len(errors) == 1 and problem in errors[0]


def test_check_reports_form_errors(tmp_path):
    root = _kb(tmp_path)
    req = root / "09-requirements/backlog/REQ-0001-refund.md"
    req.write_text(req.read_text(encoding="utf-8").replace("**When**", "**If**").replace("count: 1", "count: 3"),
                   encoding="utf-8")
    errors = "\n".join(_check(root))
    assert "missing When" in errors and "acceptance_criteria_count is 3, found 1" in errors
    assert req_check.main(["--root", str(root), "check"]) == 1
    assert req_check.main(["--root", str(root), "check", "REQ-0009"]) == 1


@pytest.mark.parametrize("old, new, expected", [
    ("7 days", "9 days", "wording changed: AC-001"),
    ("Only a manager", "Only an owner", "quotes unchanged"),
    ("FR01 — Refund", "FR01 — Money back", "not found"),
    ("one mail", "two mails", None),
])
def test_diff_lists_affected_requirements(tmp_path, capsys, old, new, expected):
    root = _kb(tmp_path)
    (root / "new.md").write_text(PRD.replace(old, new), encoding="utf-8")
    assert req_check.main(["--root", str(root), "diff", "09-requirements/sources/prd.md", "new.md"]) == 0
    out = capsys.readouterr().out
    assert expected in out if expected else "0 REQ(s)" in out


def test_google_docs_headings_are_sections():
    lines = [r"1.  **\#\#\# \*\*Orders\*\***", "a", r"2.  ***\#\#\#\# \*\*\*Create\*\*\****", "b", "1. plain item"]
    assert [(s.level, s.title, s.end) for s in sections(lines)] == [(3, "Orders", 5), (4, "Create", 5)]
    assert matching(lines, "create")[0].start == 2


def test_docx_without_pandoc(tmp_path):
    path = Path(__file__).parents[1] / "_sync/drive/inbound/scripts/docx-to-md.py"
    spec = importlib.util.spec_from_file_location("docx_to_md", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    cell = "<w:tc><w:p><w:r><w:t>{}</w:t></w:r></w:p></w:tc>"
    body = ('<w:p><w:pPr><w:pStyle w:val="H2"/></w:pPr><w:r><w:t>Rules</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Max </w:t></w:r><w:del><w:r><w:t>15</w:t></w:r></w:del><w:ins><w:r><w:t>50</w:t></w:r></w:ins></w:p>'
            f'<w:tbl><w:tr>{cell.format("ID")}{cell.format("a|b")}</w:tr><w:tr>{cell.format("1")}</w:tr></w:tbl>')
    with zipfile.ZipFile(tmp_path / "in.docx", "w") as archive:
        archive.writestr("word/document.xml", f"<w:document {ns}><w:body>{body}</w:body></w:document>")
        archive.writestr("word/styles.xml", f'<w:styles {ns}><w:style w:styleId="H2"><w:name w:val="heading 2"/></w:style></w:styles>')
    assert module.main([str(tmp_path / "in.docx"), str(tmp_path / "out.md")]) == 0
    assert (tmp_path / "out.md").read_text(encoding="utf-8") == (
        "## Rules\n\nMax 50\n\n| ID | a\\|b |\n| --- | --- |\n| 1 |  |\n")
    (tmp_path / "bad.docx").write_text("no", encoding="utf-8")
    assert module.main([str(tmp_path / "bad.docx"), str(tmp_path / "x.md")]) == 1
