#!/usr/bin/env python3
"""
Tính SHA-256 hash cho mỗi file trong drive-sync.yml mappings.
So sánh với hash trong state/sync-state.json để biết file nào cần re-upload.

Usage:
    python3 _sync/drive/outbound/scripts/compute-hashes.py           # In ra list cần sync
    python3 _sync/drive/outbound/scripts/compute-hashes.py --json    # Output JSON (cho agent đọc)
"""
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[4]
SYNC_DIR = ROOT / "_sync" / "drive" / "outbound"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


USAGE = "usage: compute-hashes.py [--json]"


def main() -> None:
    extra = [a for a in sys.argv[1:] if a not in ("--json",)]
    if extra:
        print(f"compute-hashes.py: unexpected argument(s): {' '.join(extra)}",
              file=sys.stderr)
        print(USAGE, file=sys.stderr)
        sys.exit(2)

    json_out = "--json" in sys.argv

    config = yaml.safe_load((SYNC_DIR / "drive-sync.yml").read_text(encoding="utf-8"))
    state_path = SYNC_DIR / "state" / "sync-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"files": {}}

    pending = []
    unchanged = []
    missing = []

    for m in config.get("mappings", []):
        if not m.get("include", True):
            continue
        src = ROOT / m["source"]
        if not src.exists():
            missing.append(m["source"])
            continue

        current_hash = sha256_file(src)
        prev = state.get("files", {}).get(m["source"], {})
        prev_hash = prev.get("content_hash")

        entry = {
            "source": m["source"],
            "drive_folder": m["drive_folder"],
            "drive_file_name": m["drive_file_name"],
            "audience": m["audience"],
            "current_hash": current_hash,
            "previous_hash": prev_hash,
            "drive_file_id": prev.get("drive_file_id"),
            "action": (
                "create" if not prev_hash
                else "update" if prev_hash != current_hash
                else "skip"
            ),
        }

        if entry["action"] == "skip":
            unchanged.append(entry)
        else:
            pending.append(entry)

    result: dict[str, Any] = {
        "summary": {
            "total_mappings": len(pending) + len(unchanged),
            "pending": len(pending),
            "unchanged": len(unchanged),
            "missing": len(missing),
        },
        "pending": pending,
        "unchanged": unchanged,
        "missing": missing,
    }

    if json_out:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    print("=== Sync Status ===")
    print(f"Total mappings: {result['summary']['total_mappings']}")
    print(f"  Pending (need sync): {result['summary']['pending']}")
    print(f"  Unchanged (skip): {result['summary']['unchanged']}")
    print(f"  Missing source file: {result['summary']['missing']}")
    print()

    if pending:
        print("Files cần sync:")
        for p in pending:
            print(f"  [{p['action'].upper()}] {p['source']} → {p['drive_folder']}/{p['drive_file_name']}")

    if missing:
        print("\nMissing source files:")
        for m in missing:
            print(f"  ✗ {m}")


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    main()
