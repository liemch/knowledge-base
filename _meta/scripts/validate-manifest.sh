#!/usr/bin/env bash
# Validate manifest.yml against schema + cross-check anchors exist in target files.
# Usage: ./_meta/scripts/validate-manifest.sh
set -euo pipefail
export PYTHONUTF8=1  # Windows Python defaults to cp1252

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MANIFEST="$ROOT/_meta/manifest.yml"

cd "$ROOT"

# 1. YAML syntax check. Prefer yq; fall back to python3+pyyaml so a malformed
# manifest is still caught where yq is absent (CI runner has pyyaml via `-e .`).
if command -v yq >/dev/null 2>&1; then
  yq eval '.' "$MANIFEST" > /dev/null
  echo "✓ YAML syntax OK"
elif command -v python3 >/dev/null 2>&1; then
  python3 -c "import sys, yaml; yaml.safe_load(open(sys.argv[1], encoding='utf-8'))" "$MANIFEST"
  echo "✓ YAML syntax OK (python3/pyyaml)"
else
  echo "⚠ neither yq nor python3 — skip YAML syntax check"
fi

# 2. Schema validation (optional — needs ajv-cli or python jsonschema)
if command -v ajv >/dev/null 2>&1; then
  ajv validate -s "$ROOT/_meta/manifest.schema.json" -d "$MANIFEST" --strict=false
  echo "✓ JSON Schema validation OK"
else
  echo "⚠ ajv not installed — skip schema validation (npm i -g ajv-cli)"
fi

# Manifest field extraction. Prefer `yq`; fall back to python3+pyyaml so the
# file/anchor existence checks in section 3 run in EVERY environment. Without
# this fallback the whole ✗ MISSING-FILE block was skipped when yq was absent
# (CI installs the package via `-e .` → pyyaml, but NOT yq), so the Critical
# `manifest-validity` gate was a silent no-op on CI — always 10.0 no matter how
# broken the manifest was (issue #13). Emits pipe-joined rows, one per record.
manifest_rows() {
  # $1 = selector: features|adrs|runbooks|slos|data_entities|events
  if command -v yq >/dev/null 2>&1; then
    case "$1" in
      features)      yq eval '.features[].knowledge_anchors[] | .file + "|" + .anchor' "$MANIFEST" 2>/dev/null ;;
      adrs)          yq eval '.adrs[] | .id + "|" + .file' "$MANIFEST" 2>/dev/null ;;
      runbooks)      yq eval '.runbooks[] | .id + "|" + .file' "$MANIFEST" 2>/dev/null ;;
      slos)          yq eval '.observability.slos[]? | .id + "|" + (.anchor // "")' "$MANIFEST" 2>/dev/null ;;
      data_entities) yq eval '.data_entities[]? | .id + "|" + (.anchor // "")' "$MANIFEST" 2>/dev/null ;;
      events)        yq eval '.events[]? | .id + "|" + (.anchor // "")' "$MANIFEST" 2>/dev/null ;;
    esac
  elif command -v python3 >/dev/null 2>&1; then
    python3 - "$1" "$MANIFEST" <<'PY'
import sys, yaml

sys.stdout.reconfigure(newline="\n")  # a CR from Windows would end up in the paths read by bash
sel, path = sys.argv[1], sys.argv[2]
try:
    with open(path, encoding="utf-8") as fh:
        m = yaml.safe_load(fh) or {}
except (OSError, yaml.YAMLError):
    # Malformed YAML is already caught loudly by the section-1 syntax gate
    # (which aborts under `set -e` before we get here); degrade quietly if we
    # somehow reach this with unreadable/unparseable input.
    sys.exit(0)
if not isinstance(m, dict):
    sys.exit(0)


def _list(obj, key):
    val = obj.get(key) if isinstance(obj, dict) else None
    return val if isinstance(val, list) else []


def emit(*parts):
    print("|".join("" if p is None else str(p) for p in parts))


if sel == "features":
    for feat in _list(m, "features"):
        for ka in _list(feat, "knowledge_anchors"):
            if isinstance(ka, dict):
                emit(ka.get("file"), ka.get("anchor"))
elif sel == "adrs":
    for adr in _list(m, "adrs"):
        if isinstance(adr, dict):
            emit(adr.get("id"), adr.get("file"))
elif sel == "runbooks":
    for rb in _list(m, "runbooks"):
        if isinstance(rb, dict):
            emit(rb.get("id"), rb.get("file"))
elif sel == "slos":
    obs = m.get("observability") if isinstance(m.get("observability"), dict) else {}
    for slo in _list(obs, "slos"):
        if isinstance(slo, dict):
            emit(slo.get("id"), slo.get("anchor") or "")
elif sel == "data_entities":
    for ent in _list(m, "data_entities"):
        if isinstance(ent, dict):
            emit(ent.get("id"), ent.get("anchor") or "")
elif sel == "events":
    for ev in _list(m, "events"):
        if isinstance(ev, dict):
            emit(ev.get("id"), ev.get("anchor") or "")
PY
  fi
}

# 3. Verify every knowledge_anchor file exists + anchor marker exists.
# Note: each `while` loop is driven via process substitution (`done < <(...)`)
# so the body runs in the parent shell — otherwise ERRORS would be incremented in
# a subshell and lost when the pipe closes (the original bug: validator always
# exit 0). Rows come from `manifest_rows` (yq or python3 fallback, see above).
ERRORS=0

# Features → knowledge_anchors[]
while IFS='|' read -r file anchor; do
  [ -z "$file" ] && continue
  # Unresolved scaffold placeholders ({{...}}) are template slots, not real
  # missing files — skip so a fresh scaffold validates cleanly.
  case "$file" in *'{{'*) continue ;; esac
  if [ ! -f "$ROOT/$file" ]; then
    echo "✗ MISSING FILE: $file (referenced by feature anchor=$anchor)"
    ERRORS=$((ERRORS + 1))
    continue
  fi
  if ! grep -q "BEGIN: $anchor" "$ROOT/$file"; then
    echo "⚠ MISSING ANCHOR: '$anchor' in $file (expected '<!-- BEGIN: $anchor -->')"
  fi
done < <(manifest_rows features)

# ADRs → file existence + anchor `adr-NNNN`
while IFS='|' read -r id file; do
  [ -z "$id" ] && continue
  case "$file" in *'{{'*) continue ;; esac
  if [ ! -f "$ROOT/$file" ]; then
    echo "✗ MISSING ADR FILE: $file (id=$id)"
    ERRORS=$((ERRORS + 1))
    continue
  fi
  # Anchor name is derived: ADR-0001 → adr-0001
  anchor=$(echo "$id" | tr '[:upper:]' '[:lower:]')
  if ! grep -q "BEGIN: $anchor" "$ROOT/$file"; then
    echo "⚠ MISSING ADR ANCHOR: '$anchor' in $file"
  fi
done < <(manifest_rows adrs)

# Runbooks → file existence + anchor `runbook-NNN` (derive number from RB-NNN)
while IFS='|' read -r id file; do
  [ -z "$id" ] && continue
  case "$file" in *'{{'*) continue ;; esac
  if [ ! -f "$ROOT/$file" ]; then
    echo "✗ MISSING RUNBOOK FILE: $file (id=$id)"
    ERRORS=$((ERRORS + 1))
    continue
  fi
  # RB-001 → runbook-001
  anchor="runbook-${id#RB-}"
  if ! grep -q "BEGIN: $anchor" "$ROOT/$file"; then
    echo "⚠ MISSING RUNBOOK ANCHOR: '$anchor' in $file"
  fi
done < <(manifest_rows runbooks)

# SLOs → anchor in 11-observability.md
while IFS='|' read -r id anchor; do
  [ -z "$id" ] && continue
  [ -z "$anchor" ] && continue
  if ! grep -q "BEGIN: $anchor" "$ROOT/11-observability.md" 2>/dev/null; then
    echo "⚠ MISSING SLO ANCHOR: '$anchor' in 11-observability.md (slo=$id)"
  fi
done < <(manifest_rows slos)

# Data entities → anchor in 13-data-dictionary.md
while IFS='|' read -r id anchor; do
  [ -z "$id" ] && continue
  [ -z "$anchor" ] && continue
  if ! grep -q "BEGIN: $anchor" "$ROOT/13-data-dictionary.md" 2>/dev/null; then
    echo "⚠ MISSING DATA-ENTITY ANCHOR: '$anchor' in 13-data-dictionary.md (entity=$id)"
  fi
done < <(manifest_rows data_entities)

# Events → anchor in 14-events.md
while IFS='|' read -r id anchor; do
  [ -z "$id" ] && continue
  [ -z "$anchor" ] && continue
  if ! grep -q "BEGIN: $anchor" "$ROOT/14-events.md" 2>/dev/null; then
    echo "⚠ MISSING EVENT ANCHOR: '$anchor' in 14-events.md (event=$id)"
  fi
done < <(manifest_rows events)

# 3b. Referential integrity: every feature.cross_service_dependencies entry must
# name a service declared under services[]. This is the cross-service impact edge
# (issue: declarative graph edges with no validator), so a dangling id is a real
# defect, not a warning. python3 only (set-membership is awkward in yq/bash);
# degrade quietly where python3 is absent, like the other gates.
if command -v python3 >/dev/null 2>&1; then
  if ! python3 - "$MANIFEST" <<'PY'
import sys, yaml
try:
    with open(sys.argv[1], encoding="utf-8") as fh:
        m = yaml.safe_load(fh) or {}
except (OSError, yaml.YAMLError):
    sys.exit(0)
if not isinstance(m, dict):
    sys.exit(0)
svc_ids = {s.get("id") for s in (m.get("services") or []) if isinstance(s, dict)}
bad = 0
for feat in (m.get("features") or []):
    if not isinstance(feat, dict):
        continue
    fid = feat.get("id", "?")
    for dep in (feat.get("cross_service_dependencies") or []):
        if not isinstance(dep, str) or "{{" in dep:  # skip scaffold placeholders
            continue
        if dep not in svc_ids:
            print(f"✗ UNKNOWN cross_service_dependency: '{dep}' in feature "
                  f"'{fid}' (not a declared services[].id)")
            bad += 1
sys.exit(1 if bad else 0)
PY
  then
    ERRORS=$((ERRORS + 1))
  fi
fi

# 4. Source Freshness Gate (non-fatal, ⚠ only).
# If a scan snapshot exists, compare the source_commit each service was scanned
# from against the live HEAD of that service's source tree. A mismatch means the
# snapshot (and any docs generated from it) may be stale — re-run the scanner.
# This NEVER affects the exit code: warning only, so CI does not break before a
# first scan has been run.
SNAPSHOT="$ROOT/_meta/snapshots/latest.json"
if [ -f "$SNAPSHOT" ] && command -v python3 >/dev/null 2>&1; then
  # `|| true`: the gate is warning-only and MUST never change the exit code,
  # even if a hand-edited/malformed snapshot makes the python below raise.
  python3 - "$SNAPSHOT" <<'PY' || true
import json, subprocess, sys
from pathlib import Path

snap_path = Path(sys.argv[1])
try:
    snap = json.loads(snap_path.read_text(encoding="utf-8"))
except (OSError, ValueError) as exc:
    print(f"⚠ freshness: cannot read snapshot ({exc}) — skip")
    sys.exit(0)

# Defensive: a malformed snapshot may not match the expected shape. The gate
# tolerates bad state by design — bail quietly instead of raising.
if not isinstance(snap, dict):
    sys.exit(0)
code_root = Path(snap.get("code_root", "."))
services = snap.get("services", {}) or {}
if not isinstance(services, dict):
    sys.exit(0)
checked = stale = 0

for sid, svc in services.items():
    if not isinstance(svc, dict):
        continue
    snap_commit = svc.get("source_commit")
    if not snap_commit or snap_commit == "unknown":
        continue
    svc_root = code_root / svc.get("path", "")
    try:
        out = subprocess.run(
            ["git", "-C", str(svc_root), "rev-parse", svc.get("ref") or "HEAD"],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        continue
    if out.returncode != 0:
        continue
    head = out.stdout.strip()
    if not head:
        continue
    checked += 1
    if head != snap_commit:
        stale += 1
        print(f"⚠ snapshot stale (source_commit != HEAD) for '{sid}': "
              f"snapshot={snap_commit[:12]} HEAD={head[:12]} "
              f"— re-run ./_meta/scripts/scan-code.py")

if checked and not stale:
    print(f"✓ source freshness OK ({checked} service(s) match HEAD)")
PY
else
  echo "⚠ no scan snapshot (_meta/snapshots/latest.json) — skip source freshness gate"
fi

echo ""
if [ "$ERRORS" -gt 0 ]; then
  echo "✗ Manifest validation FAILED: $ERRORS error(s) — see ✗ lines above."
  echo "  (⚠ warnings, e.g. missing anchors, are non-fatal and do not affect exit code.)"
  exit 1
fi

echo "Manifest validation complete — no errors."
exit 0
