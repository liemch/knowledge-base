#!/usr/bin/env python3
"""
docx-to-md.py — Convert a Word document to Markdown with the standard library only.

Usage:
    docx-to-md.py <input.docx> <output.md>

Keeps headings, lists, tables, links to images by name and reviewer comments. Used by
docx-to-md.sh when pandoc is not installed; images themselves are not extracted.
"""
from __future__ import annotations

import re
import sys
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
DELETED = {W + "del", W + "moveFrom"}


class Converter:
    def __init__(self, archive: zipfile.ZipFile) -> None:
        self.headings: "dict[str, int]" = {}
        self.images: "dict[str, str]" = {}
        self.comments: "dict[str, str]" = {}
        names = set(archive.namelist())
        if "word/styles.xml" in names:
            for style in ElementTree.fromstring(archive.read("word/styles.xml")).iter(W + "style"):
                name = style.find(W + "name")
                match = re.fullmatch(r"heading ([1-6])", (name.get(W + "val") or "").lower()) if name is not None else None
                if match:
                    self.headings[style.get(W + "styleId") or ""] = int(match[1])
        if "word/_rels/document.xml.rels" in names:
            for rel in ElementTree.fromstring(archive.read("word/_rels/document.xml.rels")):
                if (rel.get("Type") or "").endswith("/image"):
                    self.images[rel.get("Id") or ""] = (rel.get("Target") or "").rsplit("/", 1)[-1]
        if "word/comments.xml" in names:
            for note in ElementTree.fromstring(archive.read("word/comments.xml")).iter(W + "comment"):
                text = " ".join(t.text or "" for t in note.iter(W + "t"))
                self.comments[note.get(W + "id") or ""] = f"{note.get(W + 'author')}: {text}"
        body = ElementTree.fromstring(archive.read("word/document.xml")).find(W + "body")
        self.body = body if body is not None else ElementTree.Element("empty")

    def inline(self, node: ElementTree.Element) -> str:
        out = []
        for child in node:
            if child.tag in DELETED:
                continue
            if child.tag == W + "t":
                out.append(child.text or "")
            elif child.tag in (W + "br", W + "cr"):
                out.append("\n")
            elif child.tag == W + "tab":
                out.append(" ")
            elif child.tag == W + "commentReference":
                out.append(f" [Bình luận — {self.comments.get(child.get(W + 'id') or '', '')}]")
            elif child.get(R + "embed") in self.images:
                out.append(f"[Hình: {self.images[child.get(R + 'embed') or '']}]")
            else:
                out.append(self.inline(child))
        return "".join(out)

    def paragraph(self, node: ElementTree.Element) -> str:
        text = self.inline(node).strip()
        if not text:
            return ""
        style = node.find(f"{W}pPr/{W}pStyle")
        level = self.headings.get(style.get(W + "val") or "") if style is not None else None
        if level:
            return f"{'#' * level} {' '.join(text.split())}"
        if node.find(f"{W}pPr/{W}numPr") is not None:
            depth = node.find(f"{W}pPr/{W}numPr/{W}ilvl")
            indent = int(depth.get(W + "val") or 0) if depth is not None else 0
            return f"{'  ' * indent}- {text}"
        return text

    def cell(self, node: ElementTree.Element) -> str:
        return "<br>".join(part for part in self.blocks(node) if part).replace("\n", "<br>").replace("|", "\\|")

    def table(self, node: ElementTree.Element) -> str:
        rows = [[self.cell(cell) for cell in self.unwrapped(row, "tc")] for row in self.unwrapped(node, "tr")]
        rows = [row for row in rows if any(row)]
        if not rows:
            return ""
        width = max(len(row) for row in rows)
        lines = [f"| {' | '.join(row + [''] * (width - len(row)))} |" for row in rows]
        return "\n".join([lines[0], "|" + " --- |" * width, *lines[1:]])

    def unwrapped(self, node: ElementTree.Element, tag: str) -> "list[ElementTree.Element]":
        """Children with ``tag``, looking through content controls (w:sdt)."""
        found = []
        for child in node:
            if child.tag == W + tag:
                found.append(child)
            elif child.tag in (W + "sdt", W + "sdtContent"):
                found += self.unwrapped(child, tag)
        return found

    def blocks(self, node: ElementTree.Element) -> "list[str]":
        out = []
        for child in node:
            if child.tag == W + "p":
                out.append(self.paragraph(child))
            elif child.tag == W + "tbl":
                out.append(self.table(child))
            elif child.tag in (W + "sdt", W + "sdtContent"):
                out += self.blocks(child)
        return out


def convert(source: Path) -> str:
    with zipfile.ZipFile(source) as archive:
        converter = Converter(archive)
    text = ""
    previous = ""
    for block in filter(None, converter.blocks(converter.body)):
        in_list = block.lstrip().startswith("- ") and previous.lstrip().startswith("- ")
        text += ("\n" if in_list else "\n\n") + block
        previous = block
    # Word often stores Vietnamese accents as separate characters, which breaks text search.
    return unicodedata.normalize("NFC", text.replace("\xa0", " ")).strip() + "\n"


def main(argv: "list[str]") -> int:
    if len(argv) != 2:
        sys.stderr.write("usage: docx-to-md.py <input.docx> <output.md>\n")
        return 2
    source, target = Path(argv[0]), Path(argv[1])
    try:
        text = convert(source)
    except (OSError, zipfile.BadZipFile, KeyError, ElementTree.ParseError) as error:
        sys.stderr.write(f"cannot read {source}: {error}\n")
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"✓ Converted: {source} → {target}")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main(sys.argv[1:]))
