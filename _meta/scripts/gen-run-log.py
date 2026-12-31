#!/usr/bin/env python3
"""
gen-run-log.py — Nhật ký mỗi lần chạy /kb-generate (append-only).

Trả lời câu hỏi vận hành: "lần gen KB vừa rồi bắt đầu/kết thúc lúc nào, tốn bao
lâu, hết bao nhiêu token / tiền?". Mỗi lần chạy /kb-generate ghi ĐÚNG 1 bản ghi:

    start  → mở bản ghi (ngày + giờ bắt đầu + mode + HEAD của KB) tại Bước S
    end    → chốt bản ghi (giờ kết thúc + duration + tokens + cost + verdict) cuối Bước 6/CP

Ghi vào `_meta/state/gen-runs.jsonl` (mỗi dòng = 1 JSON object = 1 lần chạy).
Bản ghi đang mở nằm ở `_meta/state/gen-run.current.json`; `end` đọc nó, tính
duration rồi append sang jsonl và xoá file current.

QUAN TRỌNG — tokens & cost KHÔNG tự đo được:
    Model KHÔNG đọc được số token/chi phí của chính phiên chạy. Hai số này chỉ có
    từ lệnh `/cost` của Claude Code (hoặc dashboard usage). Vì vậy chúng là THAM SỐ
    TUỲ CHỌN của `end` (`--tokens`, `--cost`); thiếu thì ghi null — TUYỆT ĐỐI KHÔNG bịa.

Standalone-safe: chỉ dùng stdlib (json/argparse/datetime/subprocess). Không import
kb_tools, chạy được kể cả khi fixture benchmark tách khỏi cây script.

Usage:
    python3 _meta/scripts/gen-run-log.py start --mode INIT
    python3 _meta/scripts/gen-run-log.py end   --tokens 1250000 --cost 18.75 --verdict "KB READY"
    python3 _meta/scripts/gen-run-log.py log            # in vài lần chạy gần nhất
    python3 _meta/scripts/gen-run-log.py log --json     # máy đọc
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Neo vào <kb-root>/_meta/state bất kể cwd (script nằm ở _meta/scripts/).
STATE_DIR = Path(__file__).resolve().parent.parent / "state"
RUNS_LOG = STATE_DIR / "gen-runs.jsonl"
CURRENT = STATE_DIR / "gen-run.current.json"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _git_short_head() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=STATE_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5,
        )
        return out.stdout.strip() or None if out.returncode == 0 else None
    except Exception:
        return None


def _fmt_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"


def cmd_start(args: argparse.Namespace) -> int:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if CURRENT.exists():
        sys.stderr.write(
            f"⚠ Đã có bản ghi đang mở ở {CURRENT.name} (lần chạy trước chưa `end`).\n"
            f"  → chạy `end` để chốt nó trước, hoặc xoá file nếu bỏ dở.\n"
        )
        return 3
    started = _now()
    rec = {
        "run_id": started.strftime("%Y%m%d-%H%M%S"),
        "date": started.strftime("%Y-%m-%d"),
        "mode": args.mode,
        "started_at": _iso(started),
        "kb_head_at_start": _git_short_head(),
        "note": args.note,
    }
    CURRENT.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"▶ gen-run START  id={rec['run_id']}  mode={rec['mode']}  at={rec['started_at']}")
    return 0


def cmd_end(args: argparse.Namespace) -> int:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    ended = _now()
    if CURRENT.exists():
        rec = json.loads(CURRENT.read_text(encoding="utf-8"))
    else:
        # Không có bản ghi mở (quên `start` hoặc đổi session): dựng bản ghi tối thiểu.
        sys.stderr.write("⚠ Không thấy bản ghi đang mở — tạo bản ghi chỉ có phần kết thúc.\n")
        rec = {
            "run_id": ended.strftime("%Y%m%d-%H%M%S"),
            "date": ended.strftime("%Y-%m-%d"),
            "mode": args.mode,
            "started_at": None,
            "kb_head_at_start": None,
            "note": args.note,
        }

    if args.mode:
        rec["mode"] = args.mode
    if args.note:
        rec["note"] = args.note

    rec["ended_at"] = _iso(ended)
    if rec.get("started_at"):
        try:
            start_dt = datetime.strptime(rec["started_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            dur = (ended - start_dt).total_seconds()
            rec["duration_seconds"] = int(round(dur))
            rec["duration_human"] = _fmt_duration(dur)
        except ValueError:
            rec["duration_seconds"] = None
            rec["duration_human"] = None
    else:
        rec["duration_seconds"] = None
        rec["duration_human"] = None

    # tokens/cost: chỉ có từ /cost — không đo được ⇒ null nếu không truyền.
    rec["tokens"] = args.tokens
    rec["cost_usd"] = args.cost
    rec["audit_verdict"] = args.verdict
    rec["kb_head_at_end"] = _git_short_head()

    with RUNS_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if CURRENT.exists():
        CURRENT.unlink()

    tok = f"{rec['tokens']:,}" if isinstance(rec["tokens"], int) else "—"
    cost = f"${rec['cost_usd']:.2f}" if isinstance(rec["cost_usd"], (int, float)) else "—"
    print(
        f"■ gen-run END    id={rec['run_id']}  mode={rec['mode']}  "
        f"duration={rec['duration_human'] or '—'}  tokens={tok}  cost={cost}  "
        f"verdict={rec['audit_verdict'] or '—'}"
    )
    if rec["tokens"] is None or rec["cost_usd"] is None:
        print("  ↳ tokens/cost để trống — điền bằng số từ `/cost` khi có (không bịa).")
    return 0


def _read_runs() -> list[dict]:
    if not RUNS_LOG.exists():
        return []
    out = []
    for line in RUNS_LOG.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def cmd_log(args: argparse.Namespace) -> int:
    runs = _read_runs()
    if args.json:
        print(json.dumps(runs[-args.limit:], ensure_ascii=False, indent=2))
        return 0
    if not runs:
        print("(chưa có lần chạy /kb-generate nào được ghi log)")
        return 0
    print(f"{'RUN ID':<17} {'MODE':<7} {'DURATION':<10} {'TOKENS':>12} {'COST':>9}  VERDICT")
    print("-" * 74)
    for r in runs[-args.limit:]:
        tok = f"{r['tokens']:,}" if isinstance(r.get("tokens"), int) else "—"
        cost = f"${r['cost_usd']:.2f}" if isinstance(r.get("cost_usd"), (int, float)) else "—"
        print(
            f"{r.get('run_id',''):<17} {str(r.get('mode') or '—'):<7} "
            f"{str(r.get('duration_human') or '—'):<10} {tok:>12} {cost:>9}  "
            f"{r.get('audit_verdict') or '—'}"
        )
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Nhật ký mỗi lần chạy /kb-generate.")
    sub = p.add_subparsers(dest="cmd", required=True)

    ps = sub.add_parser("start", help="Mở bản ghi ở Bước S (đầu mỗi lần chạy).")
    ps.add_argument("--mode", default=None, help="INIT | RESUME | SYNC | SYNC-DOCS | ...")
    ps.add_argument("--note", default=None, help="Ghi chú tuỳ chọn.")
    ps.set_defaults(func=cmd_start)

    pe = sub.add_parser("end", help="Chốt bản ghi cuối Bước 6/CP.")
    pe.add_argument("--mode", default=None, help="Ghi đè mode nếu đổi giữa chừng.")
    pe.add_argument("--tokens", type=int, default=None, help="Tổng token của lần chạy (lấy từ /cost).")
    pe.add_argument("--cost", type=float, default=None, help="Chi phí USD (lấy từ /cost).")
    pe.add_argument("--verdict", default=None, help="Verdict audit cuối (vd 'KB READY').")
    pe.add_argument("--note", default=None, help="Ghi chú tuỳ chọn.")
    pe.set_defaults(func=cmd_end)

    pl = sub.add_parser("log", help="In các lần chạy gần nhất.")
    pl.add_argument("--limit", type=int, default=10, help="Số bản ghi gần nhất (mặc định 10).")
    pl.add_argument("--json", action="store_true", help="In JSON máy đọc.")
    pl.set_defaults(func=cmd_log)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    sys.exit(main())
