#!/usr/bin/env python3
"""
Đọc drive-sync.yml + state.json, chuẩn bị content cho mỗi file:
- Đọc raw markdown
- Prepend header sync metadata
- Output ra _sync/drive/outbound/state/prepared-uploads.json để agent loop upload

Idempotent: skip file đã được sync (hash unchanged).
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
SYNC_DIR = ROOT / "_sync" / "drive" / "outbound"

HEADER_TEMPLATE = """---
> ⚠ **AUTO-SYNCED từ `{{KNOWLEDGE_REPO}}`** — KHÔNG sửa trực tiếp trên Drive.
> Mọi sửa đổi phải được commit vào repo `{{KNOWLEDGE_REPO}}` rồi sync lại.
>
> **Source:** `{source}` · **Audience:** `{audience}` · **Synced:** `{synced_at}`
>
> 💡 Sơ đồ Mermaid trong file này: copy block ` ```mermaid ... ``` ` paste vào https://mermaid.live để xem.
---

"""


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main():
    config = yaml.safe_load((SYNC_DIR / "drive-sync.yml").read_text(encoding="utf-8"))
    state = json.loads((SYNC_DIR / "state" / "sync-state.json").read_text(encoding="utf-8"))

    folder_map = {f["name"]: state["folders"][f["name"]]["drive_folder_id"]
                  for f in config["folders"] if f["name"] in state["folders"]}

    now = datetime.now(timezone.utc).isoformat()
    prepared = []

    for m in config.get("mappings", []):
        if not m.get("include", True):
            continue
        src = ROOT / m["source"]
        if not src.exists():
            continue

        raw = src.read_text(encoding="utf-8")
        current_hash = sha256_text(raw)

        prev = state.get("files", {}).get(m["source"], {})
        if prev.get("content_hash") == current_hash:
            continue  # skip unchanged

        header = HEADER_TEMPLATE.format(
            source=m["source"],
            audience=m["audience"],
            synced_at=now,
        )
        final_content = header + raw

        prepared.append({
            "source": m["source"],
            "drive_folder": m["drive_folder"],
            "drive_folder_id": folder_map.get(m["drive_folder"]),
            "drive_file_name": m["drive_file_name"],
            "audience": m["audience"],
            "action": "update" if prev.get("drive_file_id") else "create",
            "drive_file_id": prev.get("drive_file_id"),
            "content": final_content,
            "content_hash": current_hash,
            "content_size_bytes": len(final_content.encode("utf-8")),
        })

    out_path = SYNC_DIR / "state" / "prepared-uploads.json"
    out_path.write_text(json.dumps({
        "generated_at": now,
        "count": len(prepared),
        "uploads": prepared,
    }, ensure_ascii=False, indent=2))
    print(f"✓ Prepared {len(prepared)} uploads → {out_path}")
    for p in prepared:
        size_kb = p["content_size_bytes"] / 1024
        print(f"  [{p['action'].upper()}] {p['source']} → {p['drive_folder']}/{p['drive_file_name']} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    main()
