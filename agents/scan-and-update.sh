#!/usr/bin/env bash
# scan-and-update.sh — Orchestrator: scan source code → update {{KNOWLEDGE_REPO}}
#
# Usage:
#   ./agents/scan-and-update.sh                     # Full run (scan + update)
#   ./agents/scan-and-update.sh --dry-run            # Show changes only
#   ./agents/scan-and-update.sh --service resource   # One service
#
# Pipeline:
#   scan-code.py  →  add-anchors.py  →  gen-knowledge.py  →  diff-manifest.py  →  validate-manifest.sh  →  kb-graph build
#
# Prerequisites: python3, pyyaml (pip install pyyaml)
#
# Run from workspace root or from {{KNOWLEDGE_REPO}}/

set -euo pipefail
export PYTHONUTF8=1  # Windows Python defaults to cp1252

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KNOWLEDGE_ROOT="$(dirname "$SCRIPT_DIR")"
SCRIPTS_DIR="$KNOWLEDGE_ROOT/_meta/scripts"

# ── Colour output ────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'
log()   { echo -e "${BLUE}[scan-agent]${NC} $*"; }
ok()    { echo -e "${GREEN}✓${NC} $*"; }
warn()  { echo -e "${YELLOW}⚠${NC} $*"; }
err()   { echo -e "${RED}✗${NC} $*" >&2; }

# ── Parse args ───────────────────────────────────────────────────────────────
DRY_RUN=""
SERVICE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)          DRY_RUN="--dry-run"; shift ;;
    --service)          [[ $# -ge 2 ]] || { err "--service requires an <id>"; exit 1; }
                        SERVICE="--service $2"; shift 2 ;;
    -h|--help)
      echo "Usage: $0 [--dry-run] [--service <id>]"
      exit 0
      ;;
    *) err "Unknown arg: $1"; exit 1 ;;
  esac
done

# ── Pre-flight ───────────────────────────────────────────────────────────────
log "Pre-flight checks..."

if ! python3 -c "import yaml" 2>/dev/null; then
  err "pyyaml not installed. Run: pip install pyyaml"
  exit 1
fi

for script in scan-code.py add-anchors.py gen-knowledge.py diff-manifest.py validate-manifest.sh; do
  if [[ ! -f "$SCRIPTS_DIR/$script" ]]; then
    err "Missing script: $SCRIPTS_DIR/$script"
    exit 1
  fi
done
ok "Pre-flight OK\n"

# ── Step 1: Code scan → snapshot ─────────────────────────────────────────────
log "Step 1/7 — Scanning source code → snapshot..."
cd "$KNOWLEDGE_ROOT"
mkdir -p _meta/snapshots
# Scan ONCE into latest.json (was scanned twice before — wasteful on large trees),
# then derive the human summary from the JSON instead of re-running the scanner.
python3 "$SCRIPTS_DIR/scan-code.py" --json -o "_meta/snapshots/latest.json" 2>&1
python3 - "_meta/snapshots/latest.json" <<'PY' 2>/dev/null || true
import json, sys
d = json.load(open(sys.argv[1]))
s = d.get("services", {})
print("  services:", len(s))
for k, v in s.items():
    print(f"    - {k}: endpoints={len(v.get('endpoints', []))} "
          f"rpc={len(v.get('rpc_methods', []))} "
          f"workers={len(v.get('state_modules', []))} "
          f"perms={len(v.get('permissions', []))}")
PY
ok "Scan summary printed above\n"

# ── Step 2: Archive dated snapshot ───────────────────────────────────────────
log "Step 2/7 — Archiving dated snapshot..."
if [[ -n "$DRY_RUN" ]]; then
  warn "Dry-run: skip writing dated snapshot copy (latest.json is regenerated, gitignored)\n"
else
  SNAPSHOT_FILE="_meta/snapshots/$(date +%Y-%m-%d).json"
  cp "_meta/snapshots/latest.json" "$SNAPSHOT_FILE"
  ok "Snapshot: $SNAPSHOT_FILE\n"
fi

# ── Step 3: Ensure anchor blocks ─────────────────────────────────────────────
log "Step 3/7 — Ensuring anchor blocks in service docs + catalog..."
python3 "$SCRIPTS_DIR/add-anchors.py" \
  --scan "_meta/snapshots/latest.json" \
  ${DRY_RUN} 2>&1
ok "Anchor blocks ensured\n"

# ── Step 4: Update knowledge docs ────────────────────────────────────────────
log "Step 4/7 — Updating knowledge docs..."
python3 "$SCRIPTS_DIR/gen-knowledge.py" \
  --scan "_meta/snapshots/latest.json" \
  ${SERVICE} \
  ${DRY_RUN} 2>&1
ok "Knowledge docs updated\n"

# ── Step 5: Drift report ─────────────────────────────────────────────────────
log "Step 5/7 — Computing drift vs manifest..."
python3 "$SCRIPTS_DIR/diff-manifest.py" \
  --snapshot "_meta/snapshots/latest.json" \
  --json \
  -o "_meta/snapshots/drift-report.json" 2>&1
ok "Drift report: _meta/snapshots/drift-report.json\n"

# ── Step 6: Validate manifest ────────────────────────────────────────────────
log "Step 6/7 — Validating manifest..."
# Capture the validator's exit code and propagate it at the end. Running it inside
# the `if` condition stops `set -e` from aborting here, but we must NOT swallow a
# real failure into a warning and still exit 0 — that would make this "CI-friendly"
# orchestrator go green on a broken manifest, defeating validate-manifest's exit 1.
VALIDATE_RC=0
if bash "$SCRIPTS_DIR/validate-manifest.sh" 2>&1; then
  ok "Manifest valid\n"
else
  VALIDATE_RC=1
  warn "Manifest validation reported errors — check above output\n"
fi

# ── Step 7: Rebuild the file-based graph ─────────────────────────────────────
# The graph (_meta/graph/, gitignored) is a DERIVED projection of the manifest +
# this scan's code surface. Rebuilding it here — from the same latest.json the
# steps above consumed — is the wiring that lets `kb-graph` see the freshly
# scanned endpoints/rpc/workers WITH their source files, so `impact --files` and
# endpoint→handler lookups resolve to real code (not just the manifest). Runs on
# a bare CLI process (no daemon); a failure is non-fatal — the graph is an
# accelerator, and Step 6's manifest-validation result is what gates CI.
log "Step 7/7 — Rebuilding kb-graph from manifest + scan..."
if python3 -m kb_tools.graph.cli build --scan "_meta/snapshots/latest.json" 2>&1; then
  ok "Graph rebuilt → _meta/graph/\n"
else
  warn "Graph rebuild failed (non-fatal — kb-graph is a derived accelerator)\n"
fi

# ── Summary ──────────────────────────────────────────────────────────────────
echo ""
log "=== Done ==="
if [[ -f "_meta/snapshots/drift-report.json" ]]; then
  TOTAL=$(python3 -c "import json,sys; d=json.load(open('_meta/snapshots/drift-report.json')); print(sum(len(b['in_code_not_in_manifest'])+len(b['in_manifest_not_in_code']) for b in d.values()))" 2>/dev/null | tr -d '\r' || echo "")
  if [[ -n "$TOTAL" ]]; then
    if [[ "$TOTAL" -eq 0 ]]; then
      ok "No drift — knowledge is in sync with code"
    else
      warn "$TOTAL drift items remain — review _meta/snapshots/drift-report.json"
    fi
  fi
fi

if [[ -n "$DRY_RUN" ]]; then
  echo ""
  warn "Dry-run: no knowledge docs / manifest were modified (derived artifacts in _meta/snapshots/ and _meta/graph/ are regenerated, but they are gitignored). Remove --dry-run to apply doc/manifest changes."
fi

# Propagate the manifest-validation result so a CI job calling this orchestrator
# fails on an invalid manifest (Step 6 captured it as a warning, not an abort).
exit "$VALIDATE_RC"
