#!/usr/bin/env bash
# Validate inbound-map.yml + cross-check setup.
set -euo pipefail
export PYTHONUTF8=1  # Windows Python defaults to cp1252

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
CONFIG="$ROOT/_sync/drive/inbound/inbound-map.yml"

cd "$ROOT"

echo "=== Validating inbound-map.yml ==="

# 1. YAML syntax
python3 -c "import sys, yaml; yaml.safe_load(open(sys.argv[1]))" "$CONFIG" && echo "✓ YAML syntax OK" || exit 1

# 2. Cross-check via Python
python3 << 'PYEOF'
import yaml, sys, re
from pathlib import Path

ROOT = Path(".")
cfg = yaml.safe_load(open("_sync/drive/inbound/inbound-map.yml"))

errors = []
warnings = []

# 2.1. drive_root.parent_id must be ALLOWED_ROOT — read from env.
# FAIL-CLOSED (issue #4): an unset ALLOWED_ROOT_ID is an ERROR, not a silent
# skip. "No scope configured" must never mean "whole-Drive access" — the Drive
# scope-guard cannot be enforced without it, so the validator must refuse.
import os
ALLOWED_ROOT = os.environ.get("ALLOWED_ROOT_ID", "").strip()
if not ALLOWED_ROOT:
    errors.append("✗ ALLOWED_ROOT_ID env is not set — Drive scope-guard cannot be enforced; configure it in CLAUDE.local.md / settings.local.json#env")
elif cfg["drive_root"]["parent_id"] != ALLOWED_ROOT:
    errors.append(f"✗ drive_root.parent_id must equal ALLOWED_ROOT_ID ({ALLOWED_ROOT}) — see CLAUDE.local.md")

# 2.2. inbound_folder_name không được trùng outbound subfolder
outbound_cfg_path = ROOT / "_sync" / "drive" / "outbound" / "drive-sync.yml"
if outbound_cfg_path.exists():
    outbound = yaml.safe_load(outbound_cfg_path.read_text())
    outbound_sub = outbound.get("drive_root", {}).get("subfolder_name", "")
    if cfg["drive_root"]["inbound_folder_name"] == outbound_sub:
        errors.append(f"✗ inbound_folder_name '{cfg['drive_root']['inbound_folder_name']}' trùng outbound subfolder — phải tách biệt")

# 2.3. Subfolder target_repo_folder phải tồn tại (trừ skip_sync)
subfolder_names = set()
for sf in cfg["drive_root"]["subfolders"]:
    subfolder_names.add(sf["name"])
    if not sf.get("skip_sync") and sf.get("target_repo_folder"):
        target = ROOT / sf["target_repo_folder"]
        if not target.exists():
            warnings.append(f"⚠ Target folder không tồn tại: {sf['target_repo_folder']} (subfolder '{sf['name']}')")

# 2.4. File patterns regex valid + target_subfolder tham chiếu đúng
for fp in cfg["file_patterns"]:
    try:
        re.compile(fp["pattern"])
    except re.error as e:
        errors.append(f"✗ Invalid regex: {fp['pattern']} — {e}")

    # Named groups id + slug bắt buộc
    if "(?P<id>" not in fp["pattern"]:
        warnings.append(f"⚠ Pattern thiếu named group 'id': {fp['pattern']}")
    if "(?P<slug>" not in fp["pattern"]:
        warnings.append(f"⚠ Pattern thiếu named group 'slug': {fp['pattern']}")

    if fp["target_subfolder"] not in subfolder_names:
        errors.append(f"✗ target_subfolder '{fp['target_subfolder']}' không match subfolders")

    # target_filename template phải chứa {id}
    if "{id}" not in fp["target_filename"]:
        warnings.append(f"⚠ target_filename '{fp['target_filename']}' thiếu placeholder {{id}}")

# 2.5. Conflict policy: auto_merge phải false (đã có const trong schema, double-check)
if cfg["conflict_policy"].get("auto_merge") is not False:
    errors.append("✗ conflict_policy.auto_merge PHẢI là false")

# 2.6. Verify 09-requirements/ folder tồn tại
req_root = ROOT / "09-requirements"
if not req_root.exists():
    warnings.append("⚠ 09-requirements/ chưa tồn tại — inbound sẽ không có target")

# Print
for w in warnings:
    print(w)
for e in errors:
    print(e)

if errors:
    sys.exit(1)
else:
    print(f"\n✓ inbound-map.yml validated ({len(cfg['file_patterns'])} patterns, {len(cfg['drive_root']['subfolders'])} subfolders)")
PYEOF

# 3. JSON Schema (optional)
if command -v ajv >/dev/null 2>&1; then
    ajv validate -s "$ROOT/_sync/drive/inbound/inbound-map.schema.json" -d "$CONFIG" --strict=false && echo "✓ Schema OK"
else
    echo "⚠ ajv not installed — skip JSON Schema validation"
fi

# 4. Verify dependencies
echo ""
echo "=== Dependency check ==="
command -v pandoc >/dev/null && echo "✓ pandoc installed" || echo "⚠ pandoc chưa cài — brew install pandoc"
python3 -c "import openpyxl" 2>/dev/null && echo "✓ openpyxl installed" || echo "⚠ openpyxl chưa cài — pip3 install openpyxl"
python3 -c "import yaml" 2>/dev/null && echo "✓ pyyaml installed" || echo "⚠ pyyaml chưa cài — pip3 install pyyaml"

echo ""
echo "Validation complete."
