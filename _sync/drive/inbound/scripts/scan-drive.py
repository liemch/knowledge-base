#!/usr/bin/env python3
"""
Skeleton script — produce sync plan cho agent.

LƯU Ý: Script này KHÔNG gọi Drive MCP trực tiếp (Claude agent gọi tool MCP).
Mục đích của script này là:
  1. Đọc inbound-map.yml + inbound-state.json
  2. Output JSON plan: agent dùng plan này để biết file nào cần fetch
  3. Diff giữa state hiện tại vs config

Agent workflow:
  - Chạy script này → đọc plan
  - Với mỗi entry "needs_scan: true", agent dùng MCP search_files cho subfolder đó
  - Sau khi nhận response từ MCP, agent compare modifiedTime với state → quyết định create/update/skip

Usage:
    python3 scan-drive.py --json
"""
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[4]
INBOUND_DIR = ROOT / "_sync" / "drive" / "inbound"


USAGE = "usage: scan-drive.py [--json]"


def main() -> None:
    extra = [a for a in sys.argv[1:] if a not in ("--json",)]
    if extra:
        print(f"scan-drive.py: unexpected argument(s): {' '.join(extra)}",
              file=sys.stderr)
        print(USAGE, file=sys.stderr)
        sys.exit(2)

    json_out = "--json" in sys.argv

    config = yaml.safe_load((INBOUND_DIR / "inbound-map.yml").read_text(encoding="utf-8"))
    state_path = INBOUND_DIR / "state" / "inbound-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {
        "inbound_folder_id": None,
        "subfolders": {},
        "files": {}
    }

    plan: dict[str, Any] = {
        "setup_required": [],
        "subfolders_to_scan": [],
        "files_known": [],
        "config_summary": {
            "patterns": len(config["file_patterns"]),
            "subfolders_total": len(config["drive_root"]["subfolders"]),
            "subfolders_active": sum(
                1 for sf in config["drive_root"]["subfolders"]
                if not sf.get("skip_sync")
            ),
        },
    }

    # 1. Check setup
    if state.get("inbound_folder_id") is None:
        plan["setup_required"].append({
            "action": "verify-inbound-folder",
            "instruction": (
                f"Gọi search_files với parentId='{config['drive_root']['parent_id']}' "
                f"để tìm folder '{config['drive_root']['inbound_folder_name']}'. "
                "Lưu id vào state.inbound_folder_id."
            )
        })

    # 2. Subfolders cần verify ID
    for sf in config["drive_root"]["subfolders"]:
        if sf.get("skip_sync"):
            continue
        state_sf = state.get("subfolders", {}).get(sf["name"], {})
        if state_sf.get("drive_folder_id") is None:
            plan["setup_required"].append({
                "action": "verify-subfolder",
                "subfolder_name": sf["name"],
                "instruction": (
                    f"Gọi search_files với parentId=state.inbound_folder_id, "
                    f"q='name = \"{sf['name']}\" and mimeType = \"application/vnd.google-apps.folder\"'. "
                    f"Lưu id vào state.subfolders['{sf['name']}'].drive_folder_id."
                )
            })
        else:
            plan["subfolders_to_scan"].append({
                "name": sf["name"],
                "drive_folder_id": state_sf["drive_folder_id"],
                "target_repo_folder": sf.get("target_repo_folder"),
                "instruction": (
                    f"Gọi search_files với parentId='{state_sf['drive_folder_id']}', "
                    f"filter mimeType docx/xlsx, trashed=false. "
                    f"Match filename với patterns trong config.file_patterns."
                )
            })

    # 3. Files đã sync trước đó (để agent biết state hiện tại)
    for fid, fstate in state.get("files", {}).items():
        plan["files_known"].append({
            "drive_file_id": fid,
            "drive_file_name": fstate.get("drive_file_name"),
            "last_synced_at": fstate.get("last_synced_at"),
            "last_sync_status": fstate.get("last_sync_status"),
            "drive_modified_time_at_last_sync": fstate.get("drive_modified_time"),
            "repo_target_path": fstate.get("repo_target_path"),
            "conflict": fstate.get("conflict", False),
        })

    if json_out:
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        return

    print("=== Inbound Sync Plan ===")
    print(f"Config: {plan['config_summary']['patterns']} patterns, "
          f"{plan['config_summary']['subfolders_active']}/"
          f"{plan['config_summary']['subfolders_total']} subfolders active")
    print()

    if plan["setup_required"]:
        print(f"Setup actions ({len(plan['setup_required'])}):")
        for a in plan["setup_required"]:
            print(f"  • {a['action']}: {a.get('subfolder_name', '')}")
            print(f"    {a['instruction']}")
        print()

    if plan["subfolders_to_scan"]:
        print(f"Subfolders to scan ({len(plan['subfolders_to_scan'])}):")
        for sf in plan["subfolders_to_scan"]:
            print(f"  • {sf['name']} ({sf['drive_folder_id']}) → {sf['target_repo_folder']}")
        print()

    print(f"Files tracked: {len(plan['files_known'])}")
    conflicts = [f for f in plan["files_known"] if f.get("conflict")]
    if conflicts:
        print(f"  ⚠ {len(conflicts)} file(s) đang conflict — cần human merge:")
        for c in conflicts:
            print(f"    - {c['drive_file_name']} → {c['repo_target_path']}")


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    main()
