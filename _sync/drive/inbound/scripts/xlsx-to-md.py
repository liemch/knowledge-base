#!/usr/bin/env python3
"""
Convert .xlsx → markdown.

Convention:
- Mỗi sheet → 1 markdown section (H2).
- Row 1 = header → table header.
- Sheet "Frontmatter" (nếu có) = key-value pairs → emit YAML frontmatter block đầu file.
- Merged cell → split + duplicate giá trị.

Usage:
    xlsx-to-md.py <input.xlsx> [--output output.md]
    xlsx-to-md.py REQ-0042.xlsx > REQ-0042.md
"""
import argparse
import sys
from pathlib import Path

try:
    import openpyxl
except ImportError:
    print("ERROR: openpyxl chưa cài. pip3 install openpyxl", file=sys.stderr)
    sys.exit(1)


def cell_to_str(cell) -> str:
    """Format cell value cho markdown — escape pipe + newline."""
    if cell.value is None:
        return ""
    s = str(cell.value).strip()
    # Escape pipes (markdown table delimiter)
    s = s.replace("|", "\\|")
    # Replace newlines với <br>
    s = s.replace("\n", "<br>").replace("\r", "")
    return s


def sheet_to_markdown(ws) -> str:
    """Convert 1 sheet → markdown table."""
    rows = list(ws.iter_rows())
    if not rows:
        return "_(sheet empty)_\n"

    # Header
    header = [cell_to_str(c) for c in rows[0]]
    max_cols = len([h for h in header if h])
    if max_cols == 0:
        return "_(sheet không có header)_\n"

    out = []
    out.append("| " + " | ".join(header[:max_cols]) + " |")
    out.append("| " + " | ".join(["---"] * max_cols) + " |")

    for row in rows[1:]:
        cells = [cell_to_str(c) for c in row[:max_cols]]
        if not any(cells):
            continue  # skip empty row
        out.append("| " + " | ".join(cells) + " |")

    return "\n".join(out) + "\n"


def extract_frontmatter(ws) -> dict:
    """Sheet 'Frontmatter' — col A = key, col B = value."""
    fm = {}
    for row in ws.iter_rows(min_row=1, max_col=2, values_only=True):
        key, value = row[0], row[1] if len(row) > 1 else None
        if key and str(key).strip():
            fm[str(key).strip()] = value if value is not None else ""
    return fm


def main():
    parser = argparse.ArgumentParser(description="Convert xlsx → markdown")
    parser.add_argument("input", type=Path, help="Input .xlsx file")
    parser.add_argument("--output", "-o", type=Path, help="Output .md file (default: stdout)")
    parser.add_argument("--frontmatter-sheet", default="Frontmatter",
                        help="Tên sheet chứa frontmatter (default: Frontmatter)")
    args = parser.parse_args()

    if not args.input.exists():
        print(f"ERROR: Input không tồn tại: {args.input}", file=sys.stderr)
        sys.exit(1)

    wb = openpyxl.load_workbook(args.input, data_only=True)

    output_lines = []

    # Frontmatter từ sheet riêng
    if args.frontmatter_sheet in wb.sheetnames:
        fm = extract_frontmatter(wb[args.frontmatter_sheet])
        if fm:
            output_lines.append("---")
            for k, v in fm.items():
                # YAML escape: nếu value có ký tự đặc biệt → quote
                if isinstance(v, str) and (":" in v or "#" in v):
                    output_lines.append(f'{k}: "{v}"')
                else:
                    output_lines.append(f"{k}: {v}")
            output_lines.append("---")
            output_lines.append("")

    # Mỗi sheet còn lại → 1 section
    for sheet_name in wb.sheetnames:
        if sheet_name == args.frontmatter_sheet:
            continue
        ws = wb[sheet_name]
        output_lines.append(f"## {sheet_name}")
        output_lines.append("")
        output_lines.append(sheet_to_markdown(ws))
        output_lines.append("")

    output = "\n".join(output_lines)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8")
        print(f"✓ Converted: {args.input} → {args.output}", file=sys.stderr)
    else:
        print(output)


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    main()
