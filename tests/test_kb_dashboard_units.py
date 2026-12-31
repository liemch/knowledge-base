"""kb-dashboard.py — the numbers on the page, and that project text cannot break it."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from conftest import load_script

dash = load_script("kb-dashboard")

DOC = """# Trả tiền

- Refund (`Pay.cs:2`), limit (`Pay.cs:5`), old (`Gone.cs:1`).

## Business Rules

- Refund window is **15 days** (`Pay.cs:2`).
| BR-1 | Only admins refund |
|---|---|

```mermaid
A --> B[a step of the diagram]
```

## Code Map

- a very long line that is only about code

## Changelog

- was (`Pay.cs:2`)
"""
MATRIX = """| REQ ID | Test file |
|---|---|
| REQ-0001 | PayTests.cs |
| REQ-0002 | — |

```
| REQ ID | Test file |
| REQ-0003 | Sample.cs |
```
"""


def _commit(repo: Path, files: "dict[str, str]", title: str) -> str:
    for name, text in files.items():
        (repo / name).write_text(text, encoding="utf-8")
    base = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*base, "add", "-A"], check=True, capture_output=True)
    subprocess.run([*base, "commit", "-qm", title], check=True, capture_output=True)
    return subprocess.run([*base, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def kb(tmp_path: Path) -> Path:
    repo, root = tmp_path / "api", tmp_path / "kb"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    synced = _commit(repo, {"Pay.cs": "a\nb\nc\nd\ne\n", "New.cs": "1\n"}, "feat: pay")
    _commit(repo, {"Pay.cs": "a\nB\nc\nd\ne\n"}, "fix(pay): </script><b>x")
    _commit(repo, {"New.cs": "2\n"}, "chore: new")
    for sub in ("docs/features", "docs/lessons", "09-requirements/backlog", "_meta/state"):
        (root / sub).mkdir(parents=True)
    files = {
        "CLAUDE.md": "", "docs/features/pay.md": DOC, "docs/lessons/pay.md": "# L\n\n- 2026-01-01 · T-1 · careful\n",
        "09-requirements/traceability-matrix.md": MATRIX,
        "09-requirements/backlog/REQ-0001-pay.md": "---\nid: REQ-0001\ntitle: Pay\nstatus: done\n---\n\n### AC-1 — ok\n\ntext\n",
        "09-requirements/backlog/REQ-0002-x.md": "---\nid: REQ-0002\ntitle: X\nstatus: draft\n---\n",
        "_meta/state/kb-sync-state.yml": f"services:\n  - {{id: api, scanned_at_commit: '{synced}'}}\n",
        "_meta/manifest.yml": "project: {name: Demo}\nservices:\n  - {id: api, repo: api}\n  - {id: web, repo: web}\nfeatures:\n"
                              "  - {id: pay.refund, owner_service: api, description: Refund, endpoints: [GET /pay],"
                              " knowledge_anchors: [{file: docs/features/pay.md}]}\n  - {id: no.doc, owner_service: api}\n",
    }
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")
    return root


def test_numbers(kb):
    data = dash.collect(kb, "2026-01-02 03:04")
    pay, nodoc = data["features"]
    assert pay["ids"] == ["pay.refund"] and pay["title"] == "Trả tiền" and len(pay["lessons"]) == 1
    assert pay["code"] == ["api/Pay.cs"] and nodoc["name"] == "no.doc" and nodoc["doc"] == ""
    assert [(s["line"], s["status"]) for s in data["stale"]["docs/features/pay.md"]] == [(3, "changed"), (3, "missing"), (7, "changed")]
    assert [c["docs"] for c in data["commits"] if c["fix"]] == [["docs/features/pay.md"]]
    assert sum("New.cs" in c["uncited"] for c in data["commits"]) == 2
    assert [(r["id"], r["ac"], r["tested"]) for r in data["reqs"]] == [("REQ-0001", 1, True), ("REQ-0002", 0, False)]
    assert data["absent"] == ["web"] and data["sources"][0]["behind"] == 2


def test_page_keeps_project_text_as_data(kb, tmp_path, capsys):
    out = tmp_path / "page.html"
    assert dash.main(["--root", str(kb), "--out", str(out)]) == 0
    html = out.read_text(encoding="utf-8")
    assert html.count("</script>") == 2 and "web is not next to the KB" in capsys.readouterr().out
    match = re.search(r'id="data">(.*?)</script>', html, re.DOTALL)
    assert match and any("</script>" in c["title"] for c in json.loads(match[1])["commits"])
    assert "innerHTML" not in html and not re.search(r'(?:src|href)="?https?:', html)


def test_rules_are_quoted_from_business_sections_only(kb):
    assert dash.rules(kb) == [
        ["docs/features/pay.md", 7, "Business Rules", "Refund window is **15 days** (`Pay.cs:2`)."],
        ["docs/features/pay.md", 8, "Business Rules", "BR-1 · Only admins refund"],
        ["docs/lessons/pay.md", 3, "L", "2026-01-01 · T-1 · careful"]]


def test_works_without_source_repos(kb, tmp_path):
    (tmp_path / "api").rename(tmp_path / "elsewhere")
    data = dash.collect(kb, "2026-01-02 03:04")
    assert data["absent"] == ["api", "web"] and data["commits"] == [] and data["stale"] == {}
    assert len(data["features"]) == 2


def test_missing_manifest_is_an_error(tmp_path, capsys):
    assert dash.main(["--root", str(tmp_path)]) == 2
    assert "✗" in capsys.readouterr().err


def test_fetch_brings_new_commits_and_leaves_the_checkout_alone(kb, tmp_path, capsys):
    api, origin = tmp_path / "api", tmp_path / "origin"
    subprocess.run(["git", "clone", "-q", str(api), str(origin)], check=True)
    subprocess.run(["git", "-C", str(api), "remote", "add", "origin", str(origin)], check=True)
    (kb / "_meta/config").mkdir()
    (kb / "_meta/config/scan-config.yml").write_text("services:\n  - {id: api, ref: origin/main}\n", encoding="utf-8")
    before = _commit(api, {"Local.cs": "x"}, "wip")
    new = _commit(origin, {"Pay.cs": "z"}, "fix(pay): from a colleague")
    (api / "Pay.cs").write_text("unsaved work", encoding="utf-8")
    assert dash.main(["--root", str(kb), "--fetch"]) == 0
    assert "could not fetch" not in capsys.readouterr().out
    assert dash.collect(kb, "now")["sources"][0]["commit"] == new[:8]
    assert (api / "Pay.cs").read_text(encoding="utf-8") == "unsaved work"
    assert subprocess.run(["git", "-C", str(api), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() == before


def test_fetch_offline_still_makes_the_page(kb, capsys):
    assert dash.main(["--root", str(kb), "--fetch"]) == 0  # this repo has no remote
    assert "could not fetch api" in capsys.readouterr().out
    assert (kb / dash.OUT).exists()
