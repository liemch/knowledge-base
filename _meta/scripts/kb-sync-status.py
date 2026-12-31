#!/usr/bin/env python3
"""
kb-sync-status.py — Trạng thái đồng bộ giữa CODE và KNOWLEDGE BASE (read-only).

Trả lời 3 câu hỏi mà người vận hành KB hay hỏi khi mở một session mới:

  1. "Lần trước làm tới đâu rồi?"          → RESUME (checkpoint phase nào chưa xong)
  2. "Code có đổi từ lần scan cuối không?"  → code AHEAD → cần re-scan + sync docs
  3. "Có tài liệu nào nói về code không tồn tại không?" → docs AHEAD → cảnh báo

Cơ chế: so 3 nguồn sự thật, KHÔNG đoán —
  - `_meta/state/kb-sync-state.yml`     : checkpoint (commit + phase đã hoàn tất per service)
  - `_meta/snapshots/latest.json` : scan gần nhất (mang `source_commit` mỗi service)
  - `git rev-parse HEAD` mỗi repo : trạng thái code SỐNG hiện tại
  - `diff-manifest.py`            : undocumented (code→manifest) vs stale (manifest→code)
  - manifest features             : feature nào có `knowledge_anchors` (doc) / chưa có

Read-only: chỉ ĐỌC + in báo cáo. KHÔNG ghi gì (checkpoint do skill ghi qua --emit-template).
Deterministic: cùng cây code + cùng state → cùng output (trừ dòng timestamp ở envelope).

Usage:
    python3 _meta/scripts/kb-sync-status.py            # báo cáo text + verdict
    python3 _meta/scripts/kb-sync-status.py --json     # kèm JSON máy đọc
    python3 _meta/scripts/kb-sync-status.py --emit-template   # in mẫu kb-sync-state.yml
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML required: pip install pyyaml\n")
    sys.exit(2)

# Make the kb_tools package importable when run standalone (CI lightweight jobs
# don't `pip install -e .`): add the repo root (where kb_tools/ lives) to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

KNOWLEDGE_ROOT = kb_root(Path(__file__).resolve())
SCRIPTS = KNOWLEDGE_ROOT / "_meta" / "scripts"
SNAPSHOTS = KNOWLEDGE_ROOT / "_meta" / "snapshots"
CONFIG = KNOWLEDGE_ROOT / "_meta" / "config" / "scan-config.yml"
MANIFEST = KNOWLEDGE_ROOT / "_meta" / "manifest.yml"
STATE = KNOWLEDGE_ROOT / "_meta" / "state" / "kb-sync-state.yml"
KB_VERSION = KNOWLEDGE_ROOT / "_meta" / "versions" / "kb-version.yml"
LATEST = SNAPSHOTS / "latest.json"


def engine_changed(current: str, scanned_with: str, has_snapshot: bool) -> bool:
    """True when the current KB engine differs from the one that produced the scan.

    The checkpoint records ``scan_engine_version`` (the engine version at the
    time the scan-pipeline phase was chalked). When the engine is later upgraded
    (``/kb-upgrade`` bumps ``kb-version.yml#engine_version``) the scanner may have
    changed, so the existing scan/docs are stale *even if the source commit is
    unchanged* — the reason a plain re-run of ``/kb-generate`` silently skips the
    scan and never picks up an engine fix. Fires only when a scan exists and the
    current engine version is known; an absent/blank recorded version counts as
    stale (legacy checkpoints predate this field → force one re-scan that records
    it). Pure/deterministic — unit-tested without fixtures."""
    current = (current or "").strip()
    if not current or not has_snapshot:
        return False
    return (scanned_with or "").strip() != current

# Các phase của luồng kb-generate — checkpoint đánh dấu phase nào đã xong.
PHASES = ["explore", "wire-config", "scan-pipeline", "manifest-review", "docs-features", "taxonomy-fill", "audit"]


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)


def git_head(repo_dir: Path, ref: str = "HEAD") -> str:
    try:
        out = run(["git", "-C", str(repo_dir), "rev-parse", ref])
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def load_yaml(p: Path) -> dict:
    if not p.exists():
        return {}
    try:
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def load_json(p: Path) -> dict:
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def short(sha: str) -> str:
    return sha[:12] if sha else "—"


def compute(run_drift: bool = True) -> dict:
    cfg = load_yaml(CONFIG)
    code_root = (KNOWLEDGE_ROOT / cfg.get("code_root", "..")).resolve()
    cfg_services = {s["id"]: s for s in cfg.get("services", [])}

    state = load_yaml(STATE)
    snap = load_json(LATEST)
    manifest = load_yaml(MANIFEST)

    snap_services = snap.get("services", {}) or {}
    # Accept services as either a dict keyed by id, or a list of {id, ...} entries.
    raw_state_services = state.get("services") or {}
    if isinstance(raw_state_services, list):
        state_services = {s["id"]: s for s in raw_state_services if isinstance(s, dict) and s.get("id")}
    elif isinstance(raw_state_services, dict):
        state_services = raw_state_services
    else:
        state_services = {}

    is_seed = cfg.get("code_root") == "." or any(
        s.get("id") == "ticket" for s in cfg.get("services", []))

    # ── Per-service sync status ──
    svc_rows = []
    for sid, scfg in cfg_services.items():
        svc_root = code_root / scfg.get("path", "")
        ref = scfg.get("ref") or cfg.get("scan_ref") or "HEAD"
        live = git_head(svc_root, ref)
        snap_commit = (snap_services.get(sid, {}) or {}).get("source_commit", "")
        ckpt_commit = (state_services.get(sid, {}) or {}).get("scanned_at_commit", "")

        if not svc_root.exists():
            status = "PATH_MISSING"
        elif not live:
            status = "NOT_GIT"
        elif not snap_commit or sid not in snap_services:
            status = "NEVER_SCANNED"
        elif snap_commit != live:
            status = "CODE_AHEAD"          # code đã đi tiếp kể từ lần scan → cần re-scan
        elif not ckpt_commit:
            status = "SCANNED_NO_CHECKPOINT"
        elif ckpt_commit != live:
            status = "CHECKPOINT_STALE"     # đã scan ở HEAD nhưng checkpoint ghi commit cũ
        else:
            status = "SYNCED"
        svc_rows.append({
            "id": sid, "status": status, "live": live,
            "snapshot_commit": snap_commit, "checkpoint_commit": ckpt_commit,
        })

    # ── Drift (code↔manifest) ──
    drift: dict[str, Any] = {"undocumented": None, "stale": None, "matches": None, "error": None,
                             "stale_sample": [], "undocumented_sample": []}
    if run_drift and LATEST.exists():
        tmp = SNAPSHOTS / "kb-sync-drift-tmp.json"
        proc = run([sys.executable, str(SCRIPTS / "diff-manifest.py"),
                    "--json", "-o", str(tmp), "--snapshot", str(LATEST)], cwd=KNOWLEDGE_ROOT)
        d = load_json(tmp)
        if proc.returncode == 0 and d:
            buckets = ("endpoints", "permissions", "grpc")
            drift["undocumented"] = sum(len(d[b]["in_code_not_in_manifest"]) for b in buckets)
            drift["stale"] = sum(len(d[b]["in_manifest_not_in_code"]) for b in buckets)
            drift["matches"] = sum(len(d[b]["matches"]) for b in buckets)
            # Name offenders so a cold session knows WHICH endpoint is stale/undocumented
            # (CODE_AHEAD already names the service; DOCS_AHEAD needs the endpoint).
            for b in buckets:
                drift["stale_sample"] += d[b]["in_manifest_not_in_code"]
                drift["undocumented_sample"] += d[b]["in_code_not_in_manifest"]
            try:
                tmp.unlink()
            except OSError:
                pass
        else:
            drift["error"] = f"diff-manifest.py exit {proc.returncode}"

    # ── docs/features coverage ──
    features = manifest.get("features", []) or []
    feat_total = len(features)
    feat_with_doc = sum(1 for f in features if (f.get("knowledge_anchors") or []))
    # Resolve anchor → file thực sự tồn tại + có marker (doc thật, không phải reference treo)
    feat_doc_ok = 0
    feat_doc_broken = []
    for f in features:
        for a in (f.get("knowledge_anchors") or []):
            fp = KNOWLEDGE_ROOT / a.get("file", "")
            anchor = a.get("anchor", "")
            if fp.exists() and f"BEGIN: {anchor}" in fp.read_text(encoding="utf-8"):
                feat_doc_ok += 1
            else:
                feat_doc_broken.append(f"{f.get('id')} → {a.get('file')}#{anchor}")
            break  # chỉ tính anchor đầu cho coverage

    # ── Resume: phase nào chưa xong trong checkpoint ──
    done_phases = state.get("phases_done", []) or []
    pending_phases = [p for p in PHASES if p not in done_phases]
    checkpoint_status = state.get("status", "none" if not state else "unknown")

    # ── Engine-version staleness (engine đổi từ lần scan → scanner có thể đã đổi) ──
    cur_engine = str(load_yaml(KB_VERSION).get("engine_version", "")).strip()
    scan_engine = str(state.get("scan_engine_version", "")).strip()
    is_engine_changed = engine_changed(cur_engine, scan_engine, bool(snap))

    # ── Verdict tổng (precedence) ──
    statuses = {r["status"] for r in svc_rows}
    if is_seed and not state:
        verdict = "INIT_NEEDED"
        action = "Chưa wire codebase thật (scan-config còn seed). Chạy /kb-generate mode INIT."
    elif not snap:
        verdict = "INIT_NEEDED"
        action = "Chưa có snapshot. Chạy /kb-generate mode INIT từ Bước 0."
    elif pending_phases and checkpoint_status not in ("done", "unknown"):
        verdict = "RESUME_NEEDED"
        action = f"Checkpoint dở dang — tiếp tục từ phase: {pending_phases[0]} (còn: {', '.join(pending_phases)})."
    elif is_engine_changed:
        verdict = "ENGINE_CHANGED"
        action = (f"Engine KB đổi ({scan_engine or '—'} → {cur_engine}) kể từ lần scan cuối — scanner có thể "
                  "đã đổi nên scan/docs cũ đã STALE dù source-commit không đổi. /kb-generate mode SYNC BẮT BUỘC "
                  "re-scan (vô hiệu checkpoint scan-pipeline), hoặc chạy ./agents/scan-and-update.sh.")
    elif "CODE_AHEAD" in statuses or "NEVER_SCANNED" in statuses:
        n = sum(1 for r in svc_rows if r["status"] in ("CODE_AHEAD", "NEVER_SCANNED"))
        verdict = "CODE_AHEAD"
        action = f"{n} service có code mới hơn lần scan → /kb-generate mode SYNC (re-scan + sync docs)."
    elif drift["undocumented"]:
        verdict = "CODE_AHEAD"
        sample = ", ".join(drift["undocumented_sample"][:3])
        action = (f"{drift['undocumented']} endpoint/permission trong code chưa có trong manifest "
                  f"(vd: {sample}) → SYNC (review feature).")
    elif drift["stale"]:
        verdict = "DOCS_AHEAD"
        sample = ", ".join(drift["stale_sample"][:5])
        action = (f"⚠ {drift['stale']} mục trong manifest KHÔNG thấy trong code "
                  f"(vd: {sample}) — tài liệu nói về code chưa tồn tại / đã xoá. "
                  "Kiểm tra: feature spec trước khi có code, hoặc code đã xoá mà quên dọn doc. "
                  "Chạy `diff-manifest.py` để xem đủ danh sách.")
    elif "CHECKPOINT_STALE" in statuses or "SCANNED_NO_CHECKPOINT" in statuses:
        verdict = "CHECKPOINT_STALE"
        action = "Code khớp scan nhưng checkpoint chưa cập nhật → chạy audit + emit checkpoint mới."
    elif feat_doc_broken:
        verdict = "DOC_LINK_BROKEN"
        action = f"{len(feat_doc_broken)} feature có knowledge_anchor treo (file/anchor không tồn tại)."
    else:
        verdict = "UP_TO_DATE"
        action = "KB đồng bộ với code tại HEAD. Không cần làm gì."

    return {
        "verdict": verdict,
        "action": action,
        "is_seed": is_seed,
        "engine": {"current": cur_engine, "scanned_with": scan_engine, "changed": is_engine_changed},
        "checkpoint_status": checkpoint_status,
        "phases_done": done_phases,
        "phases_pending": pending_phases,
        "services": svc_rows,
        "drift": drift,
        "docs_coverage": {
            "features_total": feat_total,
            "features_with_doc": feat_with_doc,
            "features_doc_resolved": feat_doc_ok,
            "broken_anchors": feat_doc_broken,
        },
        "last_audit": state.get("last_audit", {}),
    }


TEMPLATE = """\
# kb-sync-state.yml — Checkpoint đồng bộ CODE ↔ KNOWLEDGE BASE
#
# Ghi bởi luồng /kb-generate (init/sync) SAU khi hoàn tất mỗi phase.
# Đọc bởi _meta/scripts/kb-sync-status.py để biết "lần trước làm tới đâu" +
# "code có đổi từ lần scan cuối không". Commit file này vào git.
#
# Quy ước:
# - scanned_at_commit: git HEAD của repo nguồn TẠI LÚC scan service đó.
# - phases_done: các phase đã hoàn tất của lần chạy hiện tại (xem PHASES trong script).
# - status: "in-progress" khi đang chạy dở | "done" khi đã chạy hết tới audit.

schema_version: "1.0.0"
status: "in-progress"          # in-progress | done
updated_at: "{now}"

# Engine version TẠI LÚC chạy scan-pipeline (copy từ _meta/versions/kb-version.yml#engine_version).
# Khi engine được /kb-upgrade nâng lên khác giá trị này → verdict ENGINE_CHANGED → BẮT BUỘC re-scan
# (scanner có thể đã đổi nên docs cũ stale dù source-commit không đổi). Ghi ở phase scan-pipeline.
scan_engine_version: ""

# Phase đã hoàn tất (đánh dấu dần khi chạy). Thiếu phase nào = cần resume từ đó.
# explore → wire-config → scan-pipeline → manifest-review → docs-features → taxonomy-fill → audit
phases_done: []

# Mỗi service: commit nguồn tại lần scan gần nhất đã được "chốt".
services:
  # - id: "infra-info-service"
  #   scanned_at_commit: "0000000000000000000000000000000000000000"

# Kết quả audit gần nhất (Panel A) — để so verdict qua các lần.
last_audit:
  # verdict: "PASS"
  # aggregate: 8.3
  # at_commit_kb: "0000000"
  # date: "YYYY-MM-DD"
"""


def render(report: dict) -> str:
    L = []
    L.append(f"KB-SYNC VERDICT: {report['verdict']}")
    L.append(f"  → {report['action']}")
    L.append("")
    L.append(f"Checkpoint: status={report['checkpoint_status']} | "
             f"done={report['phases_done'] or '—'} | pending={report['phases_pending'] or '—'}")
    eng = report.get("engine") or {}
    if eng.get("changed"):
        L.append(f"⚠ Engine: scan cũ chạy bằng {eng.get('scanned_with') or '—'} nhưng engine hiện tại là "
                 f"{eng.get('current')} → cần re-scan (scanner có thể đã đổi).")
    la = report.get("last_audit") or {}
    if la:
        L.append(f"Last audit: {la.get('verdict','?')} aggregate={la.get('aggregate','?')} "
                 f"@kb={la.get('at_commit_kb','?')} ({la.get('date','?')})")
    L.append("")
    L.append("SERVICE                                  | STATUS                | LIVE HEAD    | SCAN @       | CKPT @")
    L.append("-" * 110)
    for r in report["services"]:
        L.append(f"{r['id']:<40} | {r['status']:<21} | {short(r['live']):<12} | "
                 f"{short(r['snapshot_commit']):<12} | {short(r['checkpoint_commit'])}")
    L.append("")
    d = report["drift"]
    if d.get("error"):
        L.append(f"Drift: ERROR — {d['error']}")
    elif d["matches"] is None:
        L.append("Drift: chưa chạy (không có snapshot).")
    else:
        L.append(f"Drift code↔manifest: matches={d['matches']} | "
                 f"undocumented(code→manifest)={d['undocumented']} | stale(manifest→code)={d['stale']}")
        if d.get("stale"):
            sample = d.get("stale_sample", [])
            L.append(f"  ⚠ stale (manifest nói có, code KHÔNG có): {', '.join(sample[:5])}"
                     + (f" … (+{len(sample)-5})" if len(sample) > 5 else ""))
        if d.get("undocumented"):
            sample = d.get("undocumented_sample", [])
            L.append(f"  + undocumented (code có, manifest chưa): {', '.join(sample[:5])}"
                     + (f" … (+{len(sample)-5})" if len(sample) > 5 else ""))
    cov = report["docs_coverage"]
    L.append(f"docs/features coverage: {cov['features_doc_resolved']}/{cov['features_total']} feature có doc resolve được "
             f"({cov['features_with_doc']} khai anchor).")
    if cov["broken_anchors"]:
        L.append(f"  ⚠ {len(cov['broken_anchors'])} anchor treo: {', '.join(cov['broken_anchors'][:3])}"
                 + (" …" if len(cov["broken_anchors"]) > 3 else ""))
    L.append("")
    L.append("Ý nghĩa STATUS: SYNCED=khớp & đã chốt · CODE_AHEAD=code mới hơn scan (cần sync) ·")
    L.append("  CHECKPOINT_STALE=đã scan HEAD nhưng chưa chốt checkpoint · NEVER_SCANNED · PATH_MISSING/NOT_GIT.")
    return "\n".join(L)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--json", action="store_true", help="In JSON report kèm bảng text.")
    p.add_argument("--emit-template", action="store_true",
                   help="In mẫu _meta/state/kb-sync-state.yml ra stdout (không ghi đè).")
    p.add_argument("--no-drift", action="store_true", help="Bỏ qua diff-manifest (nhanh hơn).")
    args = p.parse_args()

    if args.emit_template:
        print(TEMPLATE.format(now=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
        return 0

    report = compute(run_drift=not args.no_drift)
    print(render(report))
    if args.json:
        print()
        print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    sys.exit(main())
