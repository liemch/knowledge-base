#!/usr/bin/env python3
"""kb-upgrade-diff.py — so 2 audit JSON report (before vs after của 1 BẬC upgrade)
THEO TỪNG CHECK, để /kb-upgrade gác cổng deterministic thay vì đọc bằng mắt.

Read-only, stdlib only, deterministic.

Input  : 2 file JSON, mỗi file là 1 report HOẶC {..., "report": {...}} (tự handle cả 2).
Output : bảng text (CHECK | BEFORE | AFTER | DELTA | FLAG) + 1 dòng kết luận.
         --json để in kết quả máy đọc.

Quy tắc REGRESSION (bất kỳ điều kiện nào đúng → regression):
  1. after_score < before_score ở bất kỳ check nào (so điểm từng dòng, không chỉ tổng).
  2. verdict tụt hạng — thứ tự xấu→tốt: FAIL < UNVERIFIED < INDICATIVE_ONLY < PASS.
  3. after có fault_tag/na MỚI mà before không có (check sạch hoá ra lỗi/na).

Exit code:
  0  = OK (giữ/tăng) — an toàn bump engine_version.
  1  = REGRESSION DETECTED — /kb-upgrade phải rollback bậc này.
  2  = lỗi usage / file không đọc được.

Cách /kb-upgrade dùng: chạy script, lấy exit code làm gác cổng (0 → bump, 1 → rollback).
"""

import argparse
import json
import sys

# Thứ tự verdict xấu → tốt. Index càng cao càng tốt.
VERDICT_ORDER = ["FAIL", "UNVERIFIED", "INDICATIVE_ONLY", "PASS"]


def unwrap_report(obj, path):
    """Nhận object đã parse từ JSON; trả về phần 'report' (handle cả envelope)."""
    if not isinstance(obj, dict):
        die(f"{path}: JSON gốc không phải object (dict).")
    if "report" in obj and isinstance(obj["report"], dict):
        return obj["report"]
    return obj


def load_report(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
    except FileNotFoundError:
        die(f"Không tìm thấy file: {path}")
    except json.JSONDecodeError as exc:
        die(f"{path}: JSON không hợp lệ — {exc}")
    except OSError as exc:
        die(f"{path}: không đọc được — {exc}")
    return unwrap_report(obj, path)


def die(msg):
    print(f"kb-upgrade-diff: {msg}", file=sys.stderr)
    sys.exit(2)


def verdict_rank(verdict):
    """Trả index trong VERDICT_ORDER; verdict lạ → -1 (coi là rất xấu, không phán bừa)."""
    if not isinstance(verdict, str):
        return -1
    return VERDICT_ORDER.index(verdict) if verdict in VERDICT_ORDER else -1


def index_checks(report):
    """Map id -> check dict. Bỏ qua check không có id."""
    out = {}
    for chk in report.get("checks", []) or []:
        if isinstance(chk, dict) and chk.get("id"):
            out[chk["id"]] = chk
        # check không có id thì không so được theo id → bỏ qua (deterministic).
    return out


def has_fault_or_na(chk):
    """Check có 'lỗi/na' không: na=True HOẶC fault_tag khác None/rỗng."""
    if chk is None:
        return False
    if chk.get("na"):
        return True
    tag = chk.get("fault_tag")
    return bool(tag)


def fmt_score(chk):
    """Định dạng score để in: None (na) → 'N/A', số → 1 chữ số thập phân."""
    if chk is None:
        return "-"
    score = chk.get("score")
    if score is None:
        return "N/A"
    try:
        return f"{float(score):.1f}"
    except (TypeError, ValueError):
        return str(score)


def numeric_score(chk):
    """Trả score dạng float nếu có; None nếu na/thiếu/không phải số."""
    if chk is None:
        return None
    score = chk.get("score")
    if score is None:
        return None
    try:
        return float(score)
    except (TypeError, ValueError):
        return None


def compare(before, after):
    """So 2 report. Trả dict kết quả máy-đọc (cũng dùng để in bảng text)."""
    b_checks = index_checks(before)
    a_checks = index_checks(after)
    all_ids = sorted(set(b_checks) | set(a_checks))

    rows = []
    regression = False
    reasons = []

    for cid in all_ids:
        b = b_checks.get(cid)
        a = a_checks.get(cid)
        bs = numeric_score(b)
        as_ = numeric_score(a)

        flags = []

        # 1) Điểm tụt (chỉ so khi cả 2 đều có số).
        delta = None
        if bs is not None and as_ is not None:
            delta = round(as_ - bs, 4)
            if as_ < bs:
                flags.append("SCORE↓")
                regression = True
                reasons.append(f"{cid}: score {bs:.1f}→{as_:.1f}")

        # 2) na/fault MỚI: before sạch, after có lỗi/na.
        b_fault = has_fault_or_na(b) if b is not None else False
        a_fault = has_fault_or_na(a) if a is not None else False
        if a_fault and not b_fault:
            flags.append("NEW-FAULT/NA")
            regression = True
            tag = (a.get("fault_tag") if a else None) or ("na" if (a and a.get("na")) else "?")
            reasons.append(f"{cid}: lỗi/na mới ({tag})")

        # before có số, after thành na (mất khả năng đo) — cũng là tụt.
        if bs is not None and as_ is None and a is not None:
            if "NEW-FAULT/NA" not in flags:
                flags.append("→N/A")
                regression = True
                reasons.append(f"{cid}: {bs:.1f}→N/A (mất khả năng đo)")

        # check biến mất ở after (before có, after không) — đáng ngờ → flag.
        if b is not None and a is None:
            flags.append("MISSING-AFTER")
            regression = True
            reasons.append(f"{cid}: biến mất khỏi report after")

        # check mới xuất hiện ở after (không tính regression, chỉ ghi chú).
        if b is None and a is not None:
            flags.append("NEW-CHECK")

        flag_str = ",".join(flags) if flags else "ok"
        rows.append(
            {
                "id": cid,
                "before": fmt_score(b),
                "after": fmt_score(a),
                "delta": ("" if delta is None else f"{delta:+.1f}"),
                "flag": flag_str,
                "before_score": bs,
                "after_score": as_,
                "regression": any(
                    f in flags for f in ("SCORE↓", "NEW-FAULT/NA", "→N/A", "MISSING-AFTER")
                ),
            }
        )

    # 3) Verdict tụt hạng.
    b_verdict = before.get("verdict")
    a_verdict = after.get("verdict")
    b_rank = verdict_rank(b_verdict)
    a_rank = verdict_rank(a_verdict)
    verdict_regressed = a_rank < b_rank
    if verdict_regressed:
        regression = True
        reasons.append(f"verdict {b_verdict}→{a_verdict} (tụt hạng)")

    return {
        "regression": regression,
        "reasons": reasons,
        "rows": rows,
        "verdict_before": b_verdict,
        "verdict_after": a_verdict,
        "verdict_regressed": verdict_regressed,
        "aggregate_before": before.get("aggregate"),
        "aggregate_after": after.get("aggregate"),
    }


def print_text(result):
    rows = result["rows"]
    # Tính bề rộng cột.
    headers = ("CHECK", "BEFORE", "AFTER", "DELTA", "FLAG")
    widths = [len(h) for h in headers]
    for r in rows:
        widths[0] = max(widths[0], len(r["id"]))
        widths[1] = max(widths[1], len(r["before"]))
        widths[2] = max(widths[2], len(r["after"]))
        widths[3] = max(widths[3], len(r["delta"]))
        widths[4] = max(widths[4], len(r["flag"]))

    def line(cols):
        return " | ".join(c.ljust(widths[i]) for i, c in enumerate(cols))

    print(line(headers))
    print("-+-".join("-" * w for w in widths))
    for r in rows:
        print(line((r["id"], r["before"], r["after"], r["delta"], r["flag"])))

    print()
    bv, av = result["verdict_before"], result["verdict_after"]
    ba, aa = result["aggregate_before"], result["aggregate_after"]
    print(f"verdict   : {bv} -> {av}" + ("  [TỤT HẠNG]" if result["verdict_regressed"] else ""))
    if ba is not None and aa is not None:
        print(f"aggregate : {ba} -> {aa}")

    print()
    if result["regression"]:
        print("REGRESSION DETECTED")
        for reason in result["reasons"]:
            print(f"  - {reason}")
    else:
        print("OK (giữ/tăng)")


def main():
    ap = argparse.ArgumentParser(
        description="So 2 audit JSON report (before vs after) theo từng check. "
        "Exit 0 = OK, 1 = regression."
    )
    ap.add_argument("before", help="đường dẫn file JSON audit TRƯỚC")
    ap.add_argument("after", help="đường dẫn file JSON audit SAU")
    ap.add_argument("--json", action="store_true", help="in kết quả máy đọc (JSON)")
    args = ap.parse_args()

    before = load_report(args.before)
    after = load_report(args.after)
    result = compare(before, after)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print_text(result)

    sys.exit(1 if result["regression"] else 0)


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    main()
