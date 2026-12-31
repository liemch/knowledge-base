#!/usr/bin/env python3
"""
Extract 1 upload entry từ prepared-uploads.json.
Usage:
  python3 _sync/drive/outbound/scripts/extract-upload.py <index>           # in metadata
  python3 _sync/drive/outbound/scripts/extract-upload.py <index> --content # in content only
"""
import json
import sys
from pathlib import Path

USAGE = "usage: extract-upload.py <index> [--content]"

positional = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(positional) != 1:
    print(USAGE, file=sys.stderr)
    sys.exit(2)

try:
    idx = int(positional[0])
except ValueError:
    print(f"extract-upload.py: <index> must be an integer, got {positional[0]!r}",
          file=sys.stderr)
    print(USAGE, file=sys.stderr)
    sys.exit(2)

for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
    _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]

content_only = "--content" in sys.argv

prepared = json.loads(Path(__file__).resolve().parents[4].joinpath("_sync/drive/outbound/state/prepared-uploads.json").read_text(encoding="utf-8"))
entry = prepared["uploads"][idx]

if content_only:
    sys.stdout.write(entry["content"])
else:
    print(f"index: {idx}")
    print(f"source: {entry['source']}")
    print(f"drive_folder: {entry['drive_folder']}")
    print(f"drive_folder_id: {entry['drive_folder_id']}")
    print(f"drive_file_name: {entry['drive_file_name']}")
    print(f"audience: {entry['audience']}")
    print(f"action: {entry['action']}")
    print(f"content_hash: {entry['content_hash']}")
    print(f"size: {entry['content_size_bytes']} bytes")
