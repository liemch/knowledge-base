#!/usr/bin/env python3
"""
kb-benchmark.py — Panel A orchestrator (deterministic, NO LLM).

Chấm điểm TOÀN BỘ knowledge base theo 9 check cấu trúc khai báo trong
`_meta/benchmark/kb-expectations.yml`. Mỗi check 0..10, nhân weight theo tier, tính điểm
tổng risk-weighted (kiểu ossf/scorecard) và xếp verdict (FAIL > UNVERIFIED >
INDICATIVE_ONLY > PASS).

Triết lý: "đừng tin mỗi điểm tổng — luôn xem từng dòng check".

Đặc tính:
  - KHÔNG LLM, KHÔNG yq, KHÔNG phụ thuộc lớp retrieval ngoài. Chỉ stdlib + pyyaml + shell ra
    các script đã có (`validate-manifest.sh`, `diff-manifest.py`) + git/grep-bằng-python.
  - Chỉ ĐỌC cây repo; chỉ GHI vào `_meta/snapshots/` (đã gitignore).
  - Deterministic: hai lần chạy trên cùng một cây cho payload `report` byte-identical
    (sort_keys, không nhúng timestamp vào payload — timestamp nằm ở `envelope`).

Usage:
    python3 _meta/scripts/kb-benchmark.py
    python3 _meta/scripts/kb-benchmark.py --json
    python3 _meta/scripts/kb-benchmark.py --expectations _meta/benchmark/kb-expectations.yml
    python3 _meta/scripts/kb-benchmark.py --determinism-check
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML required: pip install pyyaml\n")
    sys.exit(2)

# Make the kb_tools package importable when run standalone (CI lightweight jobs
# don't `pip install -e .`): add the repo root (where kb_tools/ lives) to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

# ── Paths ────────────────────────────────────────────────────────────────
KNOWLEDGE_ROOT = kb_root(Path(__file__).resolve())
SCRIPTS = KNOWLEDGE_ROOT / "_meta" / "scripts"
SNAPSHOTS = KNOWLEDGE_ROOT / "_meta" / "snapshots"
DEFAULT_EXPECTATIONS = KNOWLEDGE_ROOT / "_meta" / "benchmark" / "kb-expectations.yml"
LATEST_SNAPSHOT = SNAPSHOTS / "latest.json"
MANIFEST = KNOWLEDGE_ROOT / "_meta" / "manifest.yml"
BACKLOG = KNOWLEDGE_ROOT / "09-requirements" / "backlog"
TRACE_MATRIX = KNOWLEDGE_ROOT / "09-requirements" / "traceability-matrix.md"
CHANGELOG = KNOWLEDGE_ROOT / "CHANGELOG.md"

# ── Thresholds (deterministic constants) ─────────────────────────────────
SERVICE_DOC_MIN_BYTES = 200      # service doc dưới ngưỡng này coi là stub
TAXONOMY_MIN_BYTES = 500         # file taxonomy 00-14 dưới ngưỡng coi là rỗng
TAXONOMY_PREFIXES = [f"{i:02d}" for i in range(15)]  # 00..14

# ── Fault tag mỗi check dùng khi score < 10 ──────────────────────────────
FAULT_TAGS = {
    "manifest-validity": "missing_info",
    "manifest-code-drift": "wrong_info",
    "anchor-integrity": "missing_info",
    "requirement-traceability": "missing_info",
    "doc-coverage": "missing_info",
    "source-freshness": "outdated",
    "link-integrity": "missing_info",
    "placeholder-hygiene": "missing_info",
    "changelog-currency": "outdated",
}

PLACEHOLDER_RE = re.compile(r"\{\{[A-Z_][A-Z0-9_]*\}\}")
LINK_RE = re.compile(r"\]\(([0-9A-Za-z._/-]+\.md)(#[A-Za-z0-9-]+)?\)")
# Structural anchor markers ALWAYS occupy their own line. Matching standalone
# lines (whole trimmed line == the comment) avoids false positives from anchor
# SYNTAX shown in prose, inline code, table cells, or regex string literals
# (e.g. `<!-- BEGIN: scan-* -->` documented as an example, or
# r'<!-- BEGIN: (\S+) -->' inside a python code fence). Counting raw text
# occurrences instead would wrongly flag a balanced gold tree as imbalanced.
BEGIN_RE = re.compile(r"^\s*<!--\s*BEGIN:.*?-->\s*$", re.MULTILINE)
END_RE = re.compile(r"^\s*<!--\s*END:.*?-->\s*$", re.MULTILINE)


# ── Helpers ──────────────────────────────────────────────────────────────
def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, cwd=str(cwd) if cwd else None,
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )


def iter_md_files(skip_templates: bool) -> list[Path]:
    """Tất cả *.md dưới repo, sorted. skip_templates: bỏ thư mục _templates."""
    out: list[Path] = []
    for p in sorted(KNOWLEDGE_ROOT.rglob("*.md")):
        parts = set(p.relative_to(KNOWLEDGE_ROOT).parts)
        if ".git" in parts:
            continue
        if skip_templates and "_templates" in parts:
            continue
        out.append(p)
    return out


def iter_text_files(skip_templates: bool) -> list[Path]:
    """*.md + *.yml dưới repo, sorted (cho placeholder scan như Pass D)."""
    out: list[Path] = []
    for pat in ("*.md", "*.yml"):
        for p in KNOWLEDGE_ROOT.rglob(pat):
            parts = set(p.relative_to(KNOWLEDGE_ROOT).parts)
            if ".git" in parts:
                continue
            if skip_templates and "_templates" in parts:
                continue
            name = p.name
            # Pass D bỏ qua file template (`*_template.md`, `*.template`)
            if name.endswith("_template.md") or name.endswith(".template"):
                continue
            out.append(p)
    return sorted(set(out))


def read_frontmatter(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    block = text[3:end]
    try:
        data = yaml.safe_load(block)
        return data if isinstance(data, dict) else {}
    except yaml.YAMLError:
        return {}


def load_manifest() -> dict:
    try:
        return yaml.safe_load(MANIFEST.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def avg(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def mk(check_id: str, spec: dict, score, reason: str, *,
       na: bool = False, na_noscan: bool = False,
       insufficient: bool = False, fault_tag=None) -> dict:
    """Chuẩn hoá một kết quả check."""
    if fault_tag is None and not na and isinstance(score, (int, float)) and score < 10:
        fault_tag = FAULT_TAGS.get(check_id)
    return {
        "id": check_id,
        "tier": spec.get("tier", "?"),
        "weight": spec.get("weight", 0),
        "score": None if na else round(float(score), 2),
        "na": na,
        "na_noscan": na_noscan,
        "insufficient": insufficient,
        "reason": reason,
        "fault_tag": fault_tag,
    }


# ── Individual checks ─────────────────────────────────────────────────────
# NOTE: manifest-validity has no standalone check function — build_report()
# inlines its scoring (it reuses the single validate-manifest.sh run shared with
# anchor-integrity, rather than invoking the validator a second time).
def check_manifest_code_drift(spec: dict) -> dict:
    if not LATEST_SNAPSHOT.exists():
        return mk("manifest-code-drift", spec, 0, na=True, na_noscan=True,
                  fault_tag="ambiguous",
                  reason="Chưa có _meta/snapshots/latest.json — chưa scan code. "
                         "Không đối chiếu được doc↔code → N/A, verdict trần = UNVERIFIED.")
    tmp = SNAPSHOTS / "kb-drift-tmp.json"
    proc = run([sys.executable, str(SCRIPTS / "diff-manifest.py"),
                "--json", "-o", str(tmp), "--snapshot", str(LATEST_SNAPSHOT)],
               cwd=KNOWLEDGE_ROOT)
    if proc.returncode != 0 or not tmp.exists():
        return mk("manifest-code-drift", spec, 0, na=True, na_noscan=True,
                  fault_tag="ambiguous",
                  reason=f"diff-manifest.py không chạy được (exit {proc.returncode}) "
                         f"→ N/A, verdict trần = UNVERIFIED.")
    d = json.loads(tmp.read_text(encoding="utf-8"))
    buckets = ("endpoints", "permissions", "grpc")
    matches = sum(len(d[b]["matches"]) for b in buckets)
    undoc = sum(len(d[b]["in_code_not_in_manifest"]) for b in buckets)
    stale = sum(len(d[b]["in_manifest_not_in_code"]) for b in buckets)
    # DRIFT-APPLICABLE GATE: không có gì scan được từ code → N/A → UNVERIFIED.
    if (matches + undoc) == 0:
        return mk("manifest-code-drift", spec, 0, na=True, na_noscan=True,
                  fault_tag="ambiguous",
                  reason="Không có code scan được (0 endpoint/permission/grpc trong "
                         f"latest.json; manifest khai {stale} mục 'stale' giả). "
                         "Không kết luận được doc khớp code → N/A → verdict trần UNVERIFIED.")
    # stale (in_manifest_not_in_code) nặng 2× trong mẫu số.
    denom = matches + undoc + 2 * stale
    score = 10.0 * matches / denom if denom else 0.0
    reason = (f"matches={matches}, undocumented={undoc}, stale={stale} (stale nặng 2×). "
              f"score=10·{matches}/({matches}+{undoc}+2·{stale}).")
    return mk("manifest-code-drift", spec, score, reason)


def strip_fenced_code(text: str) -> str:
    """Bỏ các khối ```...``` (fenced code) khỏi markdown.

    Anchor cấu trúc THẬT (scanner đọc/ghi) luôn nằm ngoài fence; chỉ ví dụ minh
    hoạ về cú pháp anchor mới nằm trong fence (vd regex `r'<!-- BEGIN: ... -->'`,
    block markdown mẫu). Đếm cả trong fence sẽ báo lệch giả trên cây gold.
    """
    out, in_fence = [], False
    for ln in text.splitlines():
        if ln.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(ln)
    return "\n".join(out)


def check_anchor_integrity(spec: dict, validator_out: str) -> dict:
    imbalanced = []
    for p in iter_md_files(skip_templates=False):
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        text = strip_fenced_code(text)
        b = len(BEGIN_RE.findall(text))
        e = len(END_RE.findall(text))
        if b != e:
            imbalanced.append((p.relative_to(KNOWLEDGE_ROOT).as_posix(), b, e))
    missing = [ln for ln in validator_out.splitlines() if "MISSING ANCHOR" in ln]
    score = max(0.0, 10.0 - len(imbalanced) - len(missing))
    yq_skipped = "yq not installed" in validator_out
    note = (" (anchor cross-check qua manifest bị bỏ qua vì yq vắng mặt — "
            "chỉ kiểm BEGIN/END balance)") if yq_skipped else ""
    if not imbalanced and not missing:
        reason = f"Mọi anchor BEGIN/END cân bằng, không thiếu anchor{note}."
    else:
        reason = (f"{len(imbalanced)} file lệch BEGIN/END, "
                  f"{len(missing)} ⚠ MISSING ANCHOR{note}.")
    return mk("anchor-integrity", spec, score, reason)


def check_requirement_traceability(spec: dict, manifest: dict, min_sample: int) -> dict:
    features = manifest.get("features", []) or []
    # ratio 1: feature có requirement_ids
    feat_with_req = sum(1 for f in features if (f.get("requirement_ids") or []))
    n_feat = len(features)
    # đọc REQ frontmatter trong backlog
    reqs: dict[str, str] = {}  # id -> status
    if BACKLOG.is_dir():
        for p in sorted(BACKLOG.glob("REQ-*.md")):
            fm = read_frontmatter(p)
            rid = fm.get("id")
            if rid:
                reqs[str(rid)] = str(fm.get("status", "")).lower()
    referenced: set[str] = set()
    for f in features:
        for rid in (f.get("requirement_ids") or []):
            referenced.add(str(rid))
    approved = [rid for rid, st in reqs.items() if st in ("approved", "done", "verified")]
    # ratio 2: REQ approved+ được tham chiếu bởi >=1 feature
    appr_ref = sum(1 for rid in approved if rid in referenced)
    n_appr = len(approved)
    # ratio 3: REQ done|verified có test artifact trong traceability-matrix
    done = [rid for rid, st in reqs.items() if st in ("done", "verified")]
    n_done = len(done)
    trace_text = TRACE_MATRIX.read_text(encoding="utf-8") if TRACE_MATRIX.exists() else ""
    test_re = re.compile(r"\.(cs|ts|py|go)\b|TC-\d+")
    done_with_test = 0
    for rid in done:
        for ln in trace_text.splitlines():
            if rid in ln and test_re.search(ln):
                done_with_test += 1
                break

    ratios: list[float] = []
    denoms: list[int] = []
    if n_feat:
        ratios.append(feat_with_req / n_feat); denoms.append(n_feat)
    if n_appr:
        ratios.append(appr_ref / n_appr); denoms.append(n_appr)
    if n_done:
        ratios.append(done_with_test / n_done); denoms.append(n_done)
    score = avg(ratios) * 10.0 if ratios else 0.0
    insufficient = any(dn < min_sample for dn in denoms) if denoms else True
    reason = (f"feature có requirement_ids {feat_with_req}/{n_feat}; "
              f"REQ approved+ được feature tham chiếu {appr_ref}/{n_appr}; "
              f"REQ done|verified có test {done_with_test}/{n_done}"
              f"{' (n_done=0 → bỏ tỷ lệ này)' if not n_done else ''}.")
    if insufficient:
        reason += f" [INSUFFICIENT n<{min_sample}]"
    return mk("requirement-traceability", spec, score, reason, insufficient=insufficient)


def check_doc_coverage(spec: dict, manifest: dict, min_sample: int) -> dict:
    services = manifest.get("services", []) or []
    n_svc = len(services)
    svc_nonstub = 0
    for s in services:
        sid = s.get("id", "")
        doc = KNOWLEDGE_ROOT / "services" / f"{sid}.md"
        if doc.exists() and doc.stat().st_size > SERVICE_DOC_MIN_BYTES:
            svc_nonstub += 1
    # feature knowledge_anchors resolve
    anchors = []
    for f in manifest.get("features", []) or []:
        for a in (f.get("knowledge_anchors") or []):
            anchors.append((a.get("file", ""), a.get("anchor", "")))
    n_anchor = len(anchors)
    anchor_ok = 0
    for fpath, aname in anchors:
        target = KNOWLEDGE_ROOT / fpath
        if target.exists() and f"BEGIN: {aname}" in target.read_text(encoding="utf-8"):
            anchor_ok += 1
    # taxonomy 00-14 present + > bytes (file .md ở root HOẶC thư mục NN-*/)
    tax_present = 0
    for prefix in TAXONOMY_PREFIXES:
        files = sorted(KNOWLEDGE_ROOT.glob(f"{prefix}-*.md"))
        dirs = sorted(d for d in KNOWLEDGE_ROOT.glob(f"{prefix}-*") if d.is_dir())
        if files:
            if any(f.stat().st_size > TAXONOMY_MIN_BYTES for f in files):
                tax_present += 1
        elif dirs:
            # thư mục taxonomy (09-requirements, 10-adr) — coi là có nội dung nếu có >0 file
            if any(any(d.rglob("*.md")) for d in dirs):
                tax_present += 1
    n_tax = len(TAXONOMY_PREFIXES)

    ratios, denoms = [], []
    if n_svc:
        ratios.append(svc_nonstub / n_svc); denoms.append(n_svc)
    if n_anchor:
        ratios.append(anchor_ok / n_anchor); denoms.append(n_anchor)
    ratios.append(tax_present / n_tax); denoms.append(n_tax)
    score = avg(ratios) * 10.0 if ratios else 0.0
    # min_sample chỉ áp cho service/anchor (taxonomy luôn n=15 đủ mẫu)
    insufficient = (n_svc and n_svc < min_sample) or (n_anchor and n_anchor < min_sample)
    reason = (f"service có doc non-stub {svc_nonstub}/{n_svc}; "
              f"feature anchor resolve {anchor_ok}/{n_anchor}; "
              f"taxonomy 00-14 có nội dung {tax_present}/{n_tax}.")
    if insufficient:
        reason += f" [INSUFFICIENT n<{min_sample}]"
    return mk("doc-coverage", spec, score, reason, insufficient=bool(insufficient))


def check_source_freshness(spec: dict, min_sample: int) -> dict:
    if not LATEST_SNAPSHOT.exists():
        return mk("source-freshness", spec, 0, na=True,
                  reason="Chưa có snapshot latest.json → không kết luận được tươi/cũ → N/A.")
    snap = json.loads(LATEST_SNAPSHOT.read_text(encoding="utf-8"))
    code_root = Path(snap.get("code_root", "."))
    services = snap.get("services", {}) or {}
    checked = 0
    matched = 0
    for sid, svc in services.items():
        if not isinstance(svc, dict):
            continue
        sc = svc.get("source_commit")
        if not sc or sc == "unknown":
            continue
        svc_root = code_root / svc.get("path", "")
        proc = run(["git", "-C", str(svc_root), "rev-parse", svc.get("ref") or "HEAD"])
        if proc.returncode != 0 or not proc.stdout.strip():
            continue
        checked += 1
        if proc.stdout.strip() == sc:
            matched += 1
    if checked == 0:
        return mk("source-freshness", spec, 0, na=True,
                  reason="Không service nào có source_commit kiểm chứng được (unknown / "
                         "không phải git) → N/A.")
    score = 10.0 * matched / checked
    insufficient = checked < min_sample
    reason = f"snapshot source_commit khớp HEAD/ref {matched}/{checked} service."
    if matched < checked:
        reason += " Snapshot cũ — re-run scan-code.py."
    if insufficient:
        reason += f" [INSUFFICIENT n<{min_sample}]"
    return mk("source-freshness", spec, score, reason, insufficient=insufficient)


def check_link_integrity(spec: dict) -> dict:
    dead: set[str] = set()
    all_files = [p for p in KNOWLEDGE_ROOT.rglob("*")
                 if p.is_file() and ".git" not in p.relative_to(KNOWLEDGE_ROOT).parts]
    suffix_index = {f"/{p.name}" for p in all_files}
    for md in iter_md_files(skip_templates=True):
        try:
            text = md.read_text(encoding="utf-8")
        except OSError:
            continue
        for m in LINK_RE.finditer(text):
            tgt = m.group(1)
            if (KNOWLEDGE_ROOT / tgt).exists():
                continue
            if (md.parent / tgt).exists():
                continue
            # find . -path "*/$tgt" : có file nào kết thúc bằng "/<tgt>"
            if any(p.as_posix().endswith("/" + tgt) for p in all_files):
                continue
            if ("/" + Path(tgt).name) in suffix_index:
                continue
            dead.add(tgt)
    n_dead = len(dead)
    score = max(0.0, 10.0 - n_dead)
    if n_dead == 0:
        reason = "Mọi internal link .md phân giải tới file tồn tại."
    else:
        reason = f"{n_dead} dead link target: {', '.join(sorted(dead)[:5])}" + (
            " …" if n_dead > 5 else "") + "."
    return mk("link-integrity", spec, score, reason)


def check_placeholder_hygiene(spec: dict) -> dict:
    hits: list[str] = []
    for p in iter_text_files(skip_templates=True):
        try:
            for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if PLACEHOLDER_RE.search(ln):
                    hits.append(f"{p.relative_to(KNOWLEDGE_ROOT).as_posix()}:{i}")
        except OSError:
            continue
    n = len(hits)
    score = max(0.0, 10.0 - n)
    if n == 0:
        reason = "Không còn placeholder {{...}} lạc ngoài _templates/."
    else:
        reason = (f"{n} placeholder {{{{...}}}} ngoài _templates/ "
                  f"(vd {hits[0]}). Repo scaffold còn slot mẫu — kỳ vọng điền khi onboard.")
    return mk("placeholder-hygiene", spec, score, reason)


def check_changelog_currency(spec: dict) -> dict:
    proc = run(["git", "status", "--porcelain"], cwd=KNOWLEDGE_ROOT)
    if proc.returncode != 0:
        return mk("changelog-currency", spec, 0, na=True,
                  reason="Không phải git repo / git lỗi → không kiểm được changelog → N/A.")
    changed = [ln[3:] for ln in proc.stdout.splitlines() if ln.strip()]
    knowledge_changed = [
        f for f in changed
        if (f.endswith(".md") or f.endswith(".yml")) and "CHANGELOG.md" not in f
    ]
    if not knowledge_changed:
        return mk("changelog-currency", spec, 0, na=True,
                  reason="Cây làm việc sạch (không đụng knowledge) → không đòi changelog → N/A.")
    changelog_touched = any("CHANGELOG.md" in f for f in changed)
    if changelog_touched:
        return mk("changelog-currency", spec, 10,
                  reason=f"Diff đụng {len(knowledge_changed)} file knowledge và CHANGELOG.md "
                         "đã được cập nhật cùng diff.")
    return mk("changelog-currency", spec, 0,
              reason=f"Diff đụng {len(knowledge_changed)} file knowledge nhưng CHANGELOG.md "
                     "[Unreleased] CHƯA cập nhật.")


# ── Snapshot version-drift guard (issue #7) ───────────────────────────────
def stale_snapshots(
    current_suite_version: str,
    snapshots_dir: Path = SNAPSHOTS,
) -> list[tuple[Path, str]]:
    """Tìm các snapshot kb-benchmark trên đĩa có suite_version LỆCH bản hiện tại.

    Mỗi snapshot stamp `suite_version` lúc nó được sinh. Sau khi bump suite,
    các file cũ (vd sau version bump không re-run) vẫn nằm trên đĩa với verdict
    cũ → cho cái nhìn sai lệch. Hàm này chỉ ĐỌC đĩa (không xoá), trả về các file
    có suite_version != bản hiện tại để main() cảnh báo.

    KHÔNG gọi trong build_report — đây là tác vụ về file-trên-đĩa + timestamp,
    không-deterministic theo bản chất, nên thuộc về main(), không vào payload.

    Args:
        current_suite_version: suite_version hiện tại (từ kb-expectations.yml).
        snapshots_dir: thư mục chứa snapshot (default `_meta/snapshots/`).

    Returns:
        Danh sách (path, recorded_version) cho từng snapshot bị lệch. File hỏng /
        thiếu key / không phải JSON được bỏ qua êm (không crash).
    """
    stale: list[tuple[Path, str]] = []
    if not snapshots_dir.is_dir():
        return stale
    # Chỉ glob các snapshot benchmark; bỏ qua latest.json (scan snapshot khác,
    # không có suite_version).
    for path in sorted(snapshots_dir.glob("kb-benchmark-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # không đọc được / không phải JSON → bỏ qua
        if not isinstance(data, dict):
            continue
        envelope = data.get("envelope")
        report = data.get("report")
        recorded: object = None
        if isinstance(envelope, dict) and envelope.get("suite_version") is not None:
            recorded = envelope.get("suite_version")
        elif isinstance(report, dict) and report.get("suite_version") is not None:
            recorded = report.get("suite_version")
        if recorded is None:
            continue  # không có suite_version → không phải benchmark snapshot
        recorded_str = str(recorded)
        if recorded_str != current_suite_version:
            stale.append((path, recorded_str))
    return stale


# ── Orchestration ─────────────────────────────────────────────────────────
def build_report(expectations_path: Path) -> dict:
    exp = yaml.safe_load(expectations_path.read_text(encoding="utf-8")) or {}
    suite_version = str(exp.get("suite_version", "?"))
    min_sample = int(exp.get("min_sample", 3))
    spec_by_id = {c["id"]: c for c in exp.get("checks", [])}
    tier_weights = exp.get("tier_weights", {})
    verdict_rules = {v["verdict"]: v.get("rule", "").strip()
                     for v in exp.get("verdict_tiers", [])}

    def spec(cid: str) -> dict:
        s = dict(spec_by_id.get(cid, {}))
        if "weight" not in s and s.get("tier") in tier_weights:
            s["weight"] = tier_weights[s["tier"]]
        return s

    manifest = load_manifest()

    # validate-manifest.sh chạy 1 lần, dùng cho validity + anchor-integrity
    vproc = run(["bash", str(SCRIPTS / "validate-manifest.sh")], cwd=KNOWLEDGE_ROOT)
    validator_out = (vproc.stdout or "") + (vproc.stderr or "")

    checks: list[dict] = []
    # manifest-validity (tái dùng output đã chạy)
    err_lines = [ln for ln in validator_out.splitlines() if ln.lstrip().startswith("✗")]
    if vproc.returncode == 0:
        checks.append(mk("manifest-validity", spec("manifest-validity"), 10.0,
                         "validate-manifest.sh exit 0 — manifest hợp lệ. "
                         "(yq/ajv vắng → bỏ qua YAML-syntax + schema, chỉ ⚠ non-fatal.)"))
    else:
        sc = max(0.0, 10.0 - 2.0 * len(err_lines))
        checks.append(mk("manifest-validity", spec("manifest-validity"), sc,
                         f"validate-manifest.sh exit {vproc.returncode}, "
                         f"{len(err_lines)} dòng ✗ (FATAL)."))
    checks.append(check_manifest_code_drift(spec("manifest-code-drift")))
    checks.append(check_anchor_integrity(spec("anchor-integrity"), validator_out))
    checks.append(check_requirement_traceability(
        spec("requirement-traceability"), manifest, min_sample))
    checks.append(check_doc_coverage(spec("doc-coverage"), manifest, min_sample))
    checks.append(check_source_freshness(spec("source-freshness"), min_sample))
    checks.append(check_link_integrity(spec("link-integrity")))
    checks.append(check_placeholder_hygiene(spec("placeholder-hygiene")))
    checks.append(check_changelog_currency(spec("changelog-currency")))

    # Aggregate: chỉ trên check không-N/A.
    num = sum(c["score"] * c["weight"] for c in checks if not c["na"])
    den = sum(c["weight"] for c in checks if not c["na"])
    aggregate = round(num / den, 2) if den else 0.0

    # Verdict (precedence FAIL > UNVERIFIED > INDICATIVE_ONLY > PASS).
    critical_zero = [c for c in checks
                     if c["tier"] == "Critical" and not c["na"] and c["score"] == 0]
    critical_na_noscan = [c for c in checks
                          if c["tier"] == "Critical" and c["na"] and c["na_noscan"]]
    insufficient = [c for c in checks if c["insufficient"]]

    if critical_zero:
        verdict = "FAIL"
    elif critical_na_noscan:
        verdict = "UNVERIFIED"
    elif insufficient:
        verdict = "INDICATIVE_ONLY"
    else:
        verdict = "PASS"

    watermark = "INDICATIVE-ONLY" if (verdict == "INDICATIVE_ONLY" or insufficient) else None

    report = {
        "suite_version": suite_version,
        "min_sample": min_sample,
        "aggregate": aggregate,
        "verdict": verdict,
        "verdict_rule": verdict_rules.get(verdict, ""),
        "watermark": watermark,
        "insufficient_checks": sorted(c["id"] for c in insufficient),
        "checks": sorted(checks, key=lambda c: c["id"]),
    }
    return report


def render_table(report: dict) -> str:
    lines: list[str] = []
    wm = f"  [{report['watermark']}]" if report.get("watermark") else ""
    lines.append(f"VERDICT: {report['verdict']}  aggregate={report['aggregate']:.1f}/10"
                 f"  suite={report['suite_version']}{wm}")
    if report.get("verdict_rule"):
        lines.append(f"  → {report['verdict_rule']}")
    lines.append("")
    # cột
    cid_w, tier_w, score_w = 26, 9, 6
    header = (f"{'CHECK':<{cid_w}}| {'TIER':<{tier_w}}| {'SCORE':<{score_w}}| REASON")
    lines.append(header)
    lines.append("-" * cid_w + "|" + "-" * (tier_w + 1) + "|"
                 + "-" * (score_w + 1) + "|" + "-" * 40)
    for c in report["checks"]:
        score = "N/A" if c["na"] else f"{c['score']:.1f}"
        reason = c["reason"]
        if len(reason) > 90:
            reason = reason[:89] + "…"
        tag = f" [{c['fault_tag']}]" if c.get("fault_tag") else ""
        lines.append(f"{c['id']:<{cid_w}}| {c['tier']:<{tier_w}}| {score:<{score_w}}"
                     f"| {reason}{tag}")
    lines.append("")
    lines.append('Nguyên tắc: "đừng tin mỗi điểm tổng — luôn xem từng dòng check".')
    lines.append("Panel A = cấu trúc (deterministic). Nội dung (Panel B) cần agent judge riêng.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true",
                        help="In JSON report ra stdout (kèm bảng text).")
    parser.add_argument("--expectations", type=Path, default=DEFAULT_EXPECTATIONS,
                        help="Đường dẫn kb-expectations.yml (default _meta/benchmark/kb-expectations.yml).")
    parser.add_argument("--determinism-check", action="store_true",
                        help="Build report 2 lần, so byte-identical (loại trừ envelope).")
    parser.add_argument("--fail-on-stale-snapshot", action="store_true",
                        help="Exit non-zero nếu còn snapshot cũ trên đĩa có "
                             "suite_version lệch bản hiện tại (mặc định chỉ cảnh báo).")
    args = parser.parse_args()

    if not args.expectations.exists():
        sys.stderr.write(f"✗ Không thấy expectations: {args.expectations}\n")
        return 2

    if args.determinism_check:
        r1 = json.dumps(build_report(args.expectations), sort_keys=True, ensure_ascii=False)
        r2 = json.dumps(build_report(args.expectations), sort_keys=True, ensure_ascii=False)
        if r1 == r2:
            print("DETERMINISM: OK — report payload byte-identical (2 lần build).")
            return 0
        print("DETERMINISM: FAIL — report payload khác nhau giữa 2 lần build.")
        for i, (a, b) in enumerate(zip(r1, r2)):
            if a != b:
                print(f"  lệch tại offset {i}: {r1[max(0,i-30):i+30]!r} vs {r2[max(0,i-30):i+30]!r}")
                break
        return 1

    report = build_report(args.expectations)

    # Envelope (chứa timestamp — KHÔNG nằm trong payload deterministic).
    envelope = {
        "tool": "kb-benchmark",
        "panel": "A-structural",
        "suite_version": report["suite_version"],
        "knowledge_root": str(KNOWLEDGE_ROOT),
        "scanned_at": datetime.now(timezone.utc).isoformat(),
    }
    out = {"envelope": envelope, "report": report}

    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_path = SNAPSHOTS / f"kb-benchmark-{date}.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")

    print(render_table(report))
    sys.stderr.write(f"\n(JSON report → {out_path.relative_to(KNOWLEDGE_ROOT).as_posix()} "
                     "[gitignored])\n")

    # Version-drift guard (issue #7): cảnh báo các snapshot CŨ trên đĩa có
    # suite_version lệch bản hiện tại (chúng phản ánh sai trạng thái thật).
    current = report["suite_version"]
    stale = [(p, v) for (p, v) in stale_snapshots(current) if p != out_path]
    if stale:
        sys.stderr.write(
            f"\n⚠ STALE SNAPSHOT WARNING — suite hiện tại là {current}, "
            f"nhưng {len(stale)} snapshot trên đĩa stamp bản cũ:\n"
        )
        for p, v in stale:
            sys.stderr.write(
                f"    {p.relative_to(KNOWLEDGE_ROOT).as_posix()}  (suite_version {v} ≠ {current})\n"
            )
        sys.stderr.write(
            "  → Đây là audit artifact CŨ chưa re-run sau version bump. "
            "Hãy xoá hoặc regenerate (re-run benchmark) để khỏi đọc nhầm "
            "trạng thái. (Các file này đã gitignored.)\n"
        )
        if args.fail_on_stale_snapshot:
            return 3

    if args.json:
        print()
        print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    sys.exit(main())
