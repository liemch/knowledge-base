#!/usr/bin/env bash
# Validate drive-sync.yml + cross-check source files tồn tại + audience coverage.
set -euo pipefail
export PYTHONUTF8=1  # Windows Python defaults to cp1252

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
CONFIG="$ROOT/_sync/drive/outbound/drive-sync.yml"

cd "$ROOT"

echo "=== Validating drive-sync.yml ==="

# 1. YAML syntax
python3 -c "import sys, yaml; yaml.safe_load(open(sys.argv[1]))" "$CONFIG" && echo "✓ YAML syntax OK" || exit 1

# 2. Source files tồn tại + folder name match
python3 << 'PYEOF'
import yaml, sys
from pathlib import Path

ROOT = Path(".")
cfg = yaml.safe_load(open("_sync/drive/outbound/drive-sync.yml"))

folder_names = {f["name"] for f in cfg["folders"]}
errors = []
warnings = []

# Mappings
for m in cfg.get("mappings", []):
    src = ROOT / m["source"]
    if not src.exists():
        errors.append(f"✗ Missing source: {m['source']}")
    if m["drive_folder"] not in folder_names:
        errors.append(f"✗ Unknown drive_folder '{m['drive_folder']}' for {m['source']}")
    if m["audience"] not in {"ba", "pm", "both"}:
        errors.append(f"✗ Invalid audience '{m['audience']}' for {m['source']}")

# Cross-check excluded list không trùng include
excluded_paths = {e["source"] for e in cfg.get("excluded", [])}
included_paths = {m["source"] for m in cfg.get("mappings", []) if m.get("include", True)}
overlap = excluded_paths & included_paths
if overlap:
    errors.append(f"✗ Files in both included & excluded: {overlap}")

# Audit: list .md files trong knowledge NOT trong include/exclude
all_md = set()
for p in ROOT.rglob("*.md"):
    if any(part.startswith("_") for part in p.parts):
        continue
    all_md.add(p.as_posix())

declared = included_paths | excluded_paths
unclassified = all_md - declared
if unclassified:
    warnings.append(f"⚠ {len(unclassified)} file(s) chưa được phân loại (include/exclude):")
    for u in sorted(unclassified):
        warnings.append(f"    {u}")

# Drive root constraint — read ALLOWED_ROOT from the ALLOWED_ROOT_ID env var
# (configured per developer in .claude/settings.local.json#env or CLAUDE.local.md).
# FAIL-CLOSED (issue #4): an unset ALLOWED_ROOT_ID is an ERROR, not a silent
# skip. "No scope configured" must never mean "whole-Drive access" — the Drive
# scope-guard cannot be enforced without it, so the validator must refuse.
import os
ALLOWED_ROOT = os.environ.get("ALLOWED_ROOT_ID", "").strip()
if not ALLOWED_ROOT:
    errors.append("✗ ALLOWED_ROOT_ID env is not set — Drive scope-guard cannot be enforced; configure it in CLAUDE.local.md / settings.local.json#env")
elif cfg["drive_root"]["parent_id"] != ALLOWED_ROOT:
    errors.append(f"✗ drive_root.parent_id must equal ALLOWED_ROOT_ID ({ALLOWED_ROOT}) — see CLAUDE.local.md")

# Print
for w in warnings:
    print(w)
for e in errors:
    print(e)

if errors:
    sys.exit(1)
else:
    print(f"\n✓ {len(cfg['mappings'])} mappings + {len(cfg.get('excluded', []))} excluded validated")
PYEOF

# 3. JSON Schema (optional)
if command -v ajv >/dev/null 2>&1; then
    ajv validate -s "$ROOT/_sync/drive/outbound/drive-sync.schema.json" -d "$CONFIG" --strict=false && echo "✓ Schema OK"
else
    echo "⚠ ajv not installed — skip JSON Schema validation"
fi

echo ""
echo "Validation complete."
