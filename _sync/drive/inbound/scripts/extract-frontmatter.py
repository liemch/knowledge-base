#!/usr/bin/env python3
"""
Parse markdown đã convert từ docx/xlsx → detect template type + populate YAML frontmatter.

Logic:
1. Detect template (srs / user-story / use-case / business-rule) từ:
   - Filename prefix (REQ/US/UC/BR)
   - H1 keyword
   - Section H2 count
2. Generate frontmatter prepend vào markdown body.
3. Fill placeholders best-effort từ heading + section content.
4. Field thiếu → leave value = null + log warning.

Usage:
    extract-frontmatter.py --input REQ-0042.md --filename "REQ-0042 - title.docx" \
                           --template-hint srs --output REQ-0042.final.md
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

import yaml

# Heuristic patterns ───────────────────────────────────────────────────

FILENAME_PATTERNS = [
    (re.compile(r"^REQ-(?P<id>\d{4})[ _\-](?P<slug>.+?)\.\w+$"), "requirement", "REQ"),
    (re.compile(r"^US-(?P<id>\d{4})[ _\-](?P<slug>.+?)\.\w+$"), "user-story", "REQ"),
    (re.compile(r"^UC-(?P<id>\d{4})[ _\-](?P<slug>.+?)\.\w+$"), "use-case", "REQ"),
    (re.compile(r"^BR-(?P<id>\d{3})[ _\-](?P<slug>.+?)\.\w+$"), "business-rule", "BR"),
]

TEMPLATE_HEURISTICS = [
    (re.compile(r"(?i)\b(use\s*case|tác nhân|actor)\b"), "use-case"),
    (re.compile(r"(?i)\b(user\s*story|as\s+a\b)\b"), "user-story"),
    (re.compile(r"(?i)\b(business\s*rule|quy tắc nghiệp vụ)\b"), "business-rule"),
]


def detect_from_filename(filename: str):
    """Returns (id, slug, type, id_prefix) or (None, None, None, None)."""
    for pattern, type_, prefix in FILENAME_PATTERNS:
        m = pattern.match(filename)
        if m:
            return m.group("id"), m.group("slug"), type_, prefix
    return None, None, None, None


def slugify(text: str) -> str:
    """Convert text → kebab-case slug."""
    text = text.lower().strip()
    # Bỏ dấu tiếng Việt cơ bản
    replacements = {
        "à á ạ ả ã â ầ ấ ậ ẩ ẫ ă ằ ắ ặ ẳ ẵ": "a",
        "è é ẹ ẻ ẽ ê ề ế ệ ể ễ": "e",
        "ì í ị ỉ ĩ": "i",
        "ò ó ọ ỏ õ ô ồ ố ộ ổ ỗ ơ ờ ớ ợ ở ỡ": "o",
        "ù ú ụ ủ ũ ư ừ ứ ự ử ữ": "u",
        "ỳ ý ỵ ỷ ỹ": "y",
        "đ": "d",
    }
    for chars, replacement in replacements.items():
        for c in chars.split():
            text = text.replace(c, replacement)
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text[:60]


def detect_template_type(text: str, template_hint: str | None = None) -> str:
    """Heuristic detect template from H1 + content."""
    if template_hint and template_hint in ("srs", "user-story", "use-case", "business-rule"):
        return template_hint

    # Lấy H1 đầu tiên
    h1_match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    h1 = h1_match.group(1) if h1_match else ""

    head_text = "\n".join(text.split("\n")[:50])

    for pattern, type_ in TEMPLATE_HEURISTICS:
        if pattern.search(h1) or pattern.search(head_text):
            return type_

    return "srs"  # default


def extract_h1_title(text: str) -> str:
    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    return m.group(1).strip() if m else ""


def extract_section_value(text: str, section_names: list) -> str | None:
    """Tìm section H2/H3 với tên trong danh sách + lấy line content kế."""
    for name in section_names:
        # Format `## Status: approved` hoặc `## Status\napproved`
        pattern = re.compile(
            rf"^#{{2,3}}\s*{re.escape(name)}[:\s]*(?P<inline>.*?)$\n(?P<next>.*?)$",
            re.MULTILINE | re.IGNORECASE,
        )
        m = pattern.search(text)
        if m:
            val = m.group("inline").strip() or m.group("next").strip()
            # Bỏ markdown formatting
            val = re.sub(r"[*_`]", "", val)
            return val[:200] if val else None
    return None


def build_frontmatter(filename: str, body: str, template_type: str, drive_owner: str | None = None) -> dict:
    """Build frontmatter dict best-effort."""
    file_id, slug, type_from_name, id_prefix = detect_from_filename(filename)

    # Override type bằng heuristic nếu filename không match
    if not file_id:
        # Fallback: generate placeholder
        file_id = "0000"
        slug = slugify(extract_h1_title(body) or "untitled")
        id_prefix = "REQ" if template_type != "business-rule" else "BR"

    full_id = f"{id_prefix}-{file_id}"

    title = extract_h1_title(body) or slug.replace("-", " ").title()
    today = date.today().isoformat()

    # Build frontmatter chung
    fm = {
        "id": full_id,
        "title": title,
        "type": template_type,
        "status": extract_section_value(body, ["Status", "Trạng thái"]) or "draft",
        "priority": extract_section_value(body, ["Priority", "Ưu tiên"]) or "medium",
        "target_service": extract_section_value(body, ["Target service", "Service", "Service đích"]),
        "bounded_context": extract_section_value(body, ["Bounded context", "BC"]),
        "author": drive_owner or extract_section_value(body, ["Author", "Tác giả"]) or "",
        "reviewers": [],
        "created": today,
        "updated": today,
        "sprint": extract_section_value(body, ["Sprint"]),
        "supersedes": None,
        "superseded_by": None,
        "related_requirements": [],
        "parent_epic": None,
        "business_rules": [],
        "source_docs": [filename],
        "acceptance_criteria_count": len(re.findall(r"^### AC-", body, re.MULTILINE)),
    }

    # Loại bỏ key value None để giữ frontmatter gọn
    return {k: v for k, v in fm.items() if v is not None or k in ("status", "priority", "type")}


def find_warnings(body: str, fm: dict) -> list:
    warnings = []
    if fm.get("acceptance_criteria_count", 0) == 0:
        warnings.append("Không tìm thấy section AC-NNN — REQ phải có ít nhất 1 AC trước khi approved")
    if not fm.get("target_service"):
        warnings.append("Field 'target_service' chưa fill — agent cần infer hoặc hỏi PM/BA")
    if "{{" in body:
        warnings.append("Body còn placeholder {{...}} chưa fill")
    if fm["status"] not in ("draft", "reviewing", "approved", "in-development", "done", "verified", "rejected", "archived"):
        warnings.append(f"Status '{fm['status']}' không trong enum — sẽ reset về 'draft'")
        fm["status"] = "draft"
    return warnings


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True, help="Markdown file đầu vào (đã convert)")
    p.add_argument("--filename", required=True, help="Tên file gốc trên Drive (để parse ID)")
    p.add_argument("--template-hint", default=None,
                   choices=[None, "srs", "user-story", "use-case", "business-rule"])
    p.add_argument("--drive-owner", default=None, help="Email owner Drive file (→ frontmatter.author)")
    p.add_argument("--output", type=Path, help="Output .md với frontmatter prepend")
    p.add_argument("--target-base", default="09-requirements",
                   help="Base folder target (default 09-requirements)")
    args = p.parse_args()

    if not args.input.exists():
        print(f"ERROR: Input không tồn tại: {args.input}", file=sys.stderr)
        sys.exit(1)

    body = args.input.read_text(encoding="utf-8")
    template_type = detect_template_type(body, args.template_hint)
    fm = build_frontmatter(args.filename, body, template_type, args.drive_owner)
    warnings = find_warnings(body, fm)

    # Tính target path
    if template_type == "business-rule":
        target_subfolder = "business-rules"
    else:
        target_subfolder = "backlog"
    target_filename = f"{fm['id']}-{slugify(fm['title'])}.md"
    target_path = f"{args.target_base}/{target_subfolder}/{target_filename}"

    # Emit
    yaml_fm = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True, default_flow_style=False)
    output_text = f"---\n{yaml_fm}---\n\n<!-- _target_path: {target_path} -->\n\n{body}"

    if warnings:
        output_text = "<!-- WARNINGS:\n" + "\n".join(f"  - {w}" for w in warnings) + "\n-->\n\n" + output_text
        print("WARNINGS:", file=sys.stderr)
        for w in warnings:
            print(f"  ⚠ {w}", file=sys.stderr)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output_text, encoding="utf-8")
        print(f"✓ {args.input} → {args.output}", file=sys.stderr)
        print(f"  type:        {template_type}", file=sys.stderr)
        print(f"  id:          {fm['id']}", file=sys.stderr)
        print(f"  target_path: {target_path}", file=sys.stderr)
    else:
        print(output_text)


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    main()
