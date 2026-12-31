#!/usr/bin/env python3
"""
check-cross-file-sync.py — Kiểm các BẤT BIẾN cross-file của KB (read-only, deterministic).

Mục đích: bắt lỗi "sửa nơi này mà quên đồng bộ nơi kia". Chỉ kiểm những bất biến
KIỂM CHỨNG ĐƯỢC + ZERO false-positive (KHÔNG quét mọi path-mention vì nhiều file là
runtime do skill tự tạo — vd kb-sync-state.yml, snapshots/). Gọi bởi /kb-review
(Step 2c) trước khi commit.

Các bất biến kiểm:
  1. ENGINE-VERSION-SYNC: engine_version trong _meta/versions/kb-version.yml PHẢI khớp
     suite_version trong _meta/benchmark/kb-expectations.yml (suite là nguồn chính thức).
     Lệch = ai đó bump 1 chỗ quên chỗ kia.
  2. SKILL-REGISTERED: mỗi skill .claude/skills/<name>/SKILL.md PHẢI được đăng ký ở
     CẢ .claude/skills/README.md LẪN CLAUDE.md §5. Thêm skill mà quên đăng ký = lệch.
  3. EXAMPLE-PAIR: nếu _meta/versions/kb-version.yml tồn tại thì _meta/versions/kb-version.example.yml
     cũng phải tồn tại (convention scaffold, giống scan-config.example.yml).
  4. RUBRIC-SINGLE-SOURCE: rubric 10/10 chỉ được định nghĩa MỘT nơi — docs/benchmark.md.
     Các agent (kb-benchmark-judge.md, kb-auditor.md) chỉ được TRỎ về nó, KHÔNG
     sao chép. Nếu các marker đặc trưng của rubric (section "## A./B./C." hoặc bullet
     "**N điểm - <tiêu chí>:**") xuất hiện trong file agent = rubric bị nhân bản → lệch.
  5. HARD-RULES-SINGLE-SOURCE: nội dung Hard Rules (CLAUDE.md §6) là NGUỒN DUY NHẤT.
     Không file entrypoint nào khác (AGENTS/AUTOMATION/GUIDEBOOK/README) được CHÉP NGUYÊN
     VĂN block bullet đó. Các file đó CHỉ được trỏ link tới §6 + tóm tắt diễn đạt lại.
     Phát hiện ≥2 bullet canonical xuất hiện y nguyên (verbatim) ngoài CLAUDE.md = ai đó
     paste lại rule thay vì trỏ link → lệch (zero false-positive: chỉ bắt copy nguyên văn,
     KHÔNG bắt summary đã diễn đạt lại).
  6. STRUCTURE-DOCUMENTED: mỗi thư mục top-level (trừ dotdir + __pycache__) PHẢI được
     nhắc tên trong GUIDEBOOK.md (bản tour cả repo). Bắt lỗi "thêm component mới mà quên
     tài liệu hoá" — ví dụ kb_tools/ từng 0-mention suốt 2 release. Zero false-positive:
     chỉ cần tên thư mục xuất hiện đâu đó trong GUIDEBOOK, không đòi đúng §2.2.
  7. KIT-XREF-INTEGRITY: mọi tham chiếu TỚI FILE của kit (agent `agents/<x>.md`, skill
     `.claude/skills/<x>/SKILL.md`, hook `.claude/hooks/<x>.sh`) từ trong file kit khác PHẢI
     phân giải tới file tồn tại. Bắt lỗi "đổi tên / xoá / di chuyển một agent|skill|hook nhưng
     để lại tham chiếu treo" (vd skill còn trỏ `agents/kb-scan.md` sau khi nó bị
     rename). Zero false-positive: agent/skill/hook là file commit (KHÔNG runtime-generated) +
     vocabulary kebab-case đóng — không đụng path runtime (services/, docs/features/, ...).
     LƯU Ý PHẠM VI: chỉ kiểm mức-FILE — KHÔNG bắt được "đổi tên SECTION" (vd cite "Pass F" của
     một agent sau khi section đó đổi tên); loại drift đó vẫn cần review tay (một matcher
     heading tổng quát sẽ phá nguyên tắc zero-false-positive của script này).

Exit 0 = mọi bất biến giữ; exit 1 = có lệch (in rõ cái nào). Read-only.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def check_engine_version_sync(errors: list[str]) -> None:
    kbver = ROOT / "_meta" / "versions" / "kb-version.yml"
    kbexp = ROOT / "_meta" / "benchmark" / "kb-expectations.yml"
    if not kbver.exists():
        return  # KB chưa pin version (scaffold trước init) — không phải lỗi ở đây
    if not kbexp.exists():
        errors.append("[ENGINE-VERSION-SYNC] có kb-version.yml nhưng thiếu kb-expectations.yml")
        return
    m_ver = re.search(r'^engine_version:\s*"?([0-9][^"\s]*)"?', read(kbver), re.MULTILINE)
    m_suite = re.search(r'^suite_version:\s*"?([0-9][^"\s]*)"?', read(kbexp), re.MULTILINE)
    if not m_ver:
        errors.append("[ENGINE-VERSION-SYNC] kb-version.yml thiếu engine_version hợp lệ")
        return
    if not m_suite:
        errors.append("[ENGINE-VERSION-SYNC] kb-expectations.yml thiếu suite_version hợp lệ")
        return
    if m_ver.group(1) != m_suite.group(1):
        errors.append(
            f"[ENGINE-VERSION-SYNC] engine_version ({m_ver.group(1)}) ≠ suite_version "
            f"({m_suite.group(1)}). Bump 1 chỗ quên chỗ kia? Đồng bộ 2 file."
        )


def _skill_path_registered(name: str, text: str) -> bool:
    """Kiểm xem <name>/SKILL.md (với name là path-segment riêng biệt) có trong text không.

    Để tránh false-positive kiểu "kb-audit" thoả mãn vì chuỗi đó xuất hiện trong
    mô tả của kb-generate, ta yêu cầu token đăng ký thực sự — tức là đường dẫn
    `<name>/SKILL.md` phải có mặt với name đứng sau '/' hoặc '[' (không dính vào phần tên khác).

    Pattern khớp các dạng đăng ký hợp lệ:
      - README.md row:  [kb-audit](./kb-audit/SKILL.md)
      - CLAUDE.md §5 row: `.claude/skills/kb-audit/SKILL.md`
    """
    pattern = r"(?:^|[\[\s(/`])" + re.escape(name) + r"/SKILL\.md(?:\b|[)\]`\s]|$)"
    return bool(re.search(pattern, text, re.MULTILINE))


def _skill_registered_in_claude_md(name: str, text: str) -> bool:
    r"""Kiểm đăng ký trong CLAUDE.md §5 — chấp nhận hai dạng:

    1. Path-form (chuẩn cho skills mới):
          `.claude/skills/<name>/SKILL.md`  trong ô bảng §5
    2. Slash-command cross-reference (dạng cũ cho commit):
          `/name` xuất hiện trong CODE-SPAN bên trong bảng §5, dạng `\`/name\``
          Dùng cho skill được tham chiếu qua trigger `/name` ở §4 hoặc §5 thay vì
          path đầy đủ (ví dụ: commit được gọi tới qua `/kb-commit` trong mô tả
          kb-review). Đây là dạng ngầm hợp lệ — skill có mặt trong bảng,
          chỉ không có dòng riêng.

    Ưu tiên path-form; slash-form là fallback để không chặn các skill cũ chưa
    có dòng riêng. Skills mới PHẢI dùng path-form.
    """
    if _skill_path_registered(name, text):
        return True
    # Fallback: `/name` trong code-span (chỉ dùng cho skill đã tồn tại từ trước)
    slash_pattern = r"`/" + re.escape(name) + r"`"
    return bool(re.search(slash_pattern, text))


def check_skills_registered(errors: list[str]) -> None:
    skills_dir = ROOT / ".claude" / "skills"
    if not skills_dir.is_dir():
        return
    readme = read(skills_dir / "README.md")
    claude_md = read(ROOT / "CLAUDE.md")
    for sk in sorted(skills_dir.glob("*/SKILL.md")):
        name = sk.parent.name
        # Đăng ký trong README skills: PHẢI có dòng `[name](./name/SKILL.md)`.
        # Dùng path-match thay substring-match để tránh false-positive: tên skill có thể xuất hiện
        # trong prose mô tả của skill khác (vd "kb-audit" trong mô tả kb-generate) mà KHÔNG
        # có dòng đăng ký thực sự — substring-match báo PASS sai. Chỉ coi là đăng ký khi token
        # `<name>/SKILL.md` có mặt (với name là path-segment, không dính vào tên khác).
        if not _skill_path_registered(name, readme):
            errors.append(f"[SKILL-REGISTERED] skill '{name}' chưa đăng ký trong .claude/skills/README.md (thiếu dòng `[{name}](./{name}/SKILL.md)` hoặc tương đương)")
        # Đăng ký trong CLAUDE.md §5: chuẩn là path-form; slash-form `/name` là fallback
        # cho skill cũ đã có cross-reference trong bảng (xem _skill_registered_in_claude_md).
        if not _skill_registered_in_claude_md(name, claude_md):
            errors.append(f"[SKILL-REGISTERED] skill '{name}' chưa đăng ký trong CLAUDE.md §5 (thiếu dòng `.claude/skills/{name}/SKILL.md` hoặc tương đương)")


# Marker đặc trưng của rubric trong docs/benchmark.md. Nếu BẤT KỲ marker nào xuất hiện
# trong file agent = rubric đã bị sao chép vào agent (thay vì chỉ trỏ về benchmark.md).
# Chọn marker đủ "đặc trưng" để không false-positive khi agent chỉ tham chiếu tên tiêu chí
# (dạng "`1` Business Intent" là tham chiếu hợp lệ, KHÔNG khớp các pattern dưới):
#   - section header rubric:  "## A. Business & Flow", "## B. ...", "## C. ..."
#   - bullet định nghĩa tiêu chí: "**1 điểm - Business Intent:**" … "**10 điểm - ...:**"
RUBRIC_MARKER_RE = re.compile(
    r"^##\s+[ABC]\.\s+(?:Business\s*&\s*Flow|Data\s*&\s*Integration|Rules\s*&\s*Code\s*Context)"
    r"|\*\*\d{1,2}\s*điểm\s*-\s*"
    r"(?:Business Intent|Main Flow Mermaid|Actors|High-level Data Schema|APIs|Dependencies"
    r"|Business Rules|Edge Cases|Code Map|Token Optimization)",
    re.MULTILINE,
)

# Các file agent KHÔNG được chứa rubric (chỉ được trỏ về docs/benchmark.md).
RUBRIC_GUARDED_AGENTS = ("agents/kb-benchmark-judge.md", "agents/kb-auditor.md")


def check_rubric_single_source(errors: list[str]) -> None:
    """RUBRIC-SINGLE-SOURCE: rubric 10/10 chỉ sống ở docs/benchmark.md.

    Bắt lỗi khi rubric bị sao chép lại vào file agent. Phát hiện bằng các marker đặc trưng
    của rubric (section "## A./B./C." hoặc bullet "**N điểm - <tiêu chí>:**"). Tham chiếu
    tên tiêu chí trần (vd "`1` Business Intent") KHÔNG bị tính là nhân bản.
    """
    benchmark = ROOT / "docs" / "benchmark.md"
    if not benchmark.exists():
        return  # KB chưa có rubric — không phải lỗi ở đây
    for rel in RUBRIC_GUARDED_AGENTS:
        agent = ROOT / rel
        if not agent.exists():
            continue
        if RUBRIC_MARKER_RE.search(read(agent)):
            errors.append(
                f"[RUBRIC-SINGLE-SOURCE] {rel} chứa marker đặc trưng của rubric 10/10 "
                f"(section '## A./B./C.' hoặc bullet '**N điểm - ...:**'). Rubric chỉ được "
                f"định nghĩa ở docs/benchmark.md — xoá bản sao trong agent, chỉ trỏ về file đó."
            )


# ── STRUCTURE-DOCUMENTED: every top-level dir is named in the GUIDEBOOK tour ──
# Root cause this guards: a whole top-level directory (e.g. kb_tools/) shipped and
# stayed UNMENTIONED in GUIDEBOOK.md for 2 releases — the "whole repo tour" silently
# drifted from the repo. State-based + zero-false-positive: we only require the dir
# NAME to appear somewhere in GUIDEBOOK.md (mention-anywhere), which is exactly the
# signal that failed (0 mentions). Hidden dirs and git/CI plumbing are excluded.
_STRUCTURE_EXCLUDED_DIRS = {".git", ".github", ".claude", "__pycache__"}
# Build/tooling artifacts that aren't part of the repo's tracked structure — they
# are generated (e.g. `kb_tools.egg-info/` from `pip install -e .` in CI, `build/`,
# `dist/`, `.venv/`, `node_modules/`) and must never demand a GUIDEBOOK entry.
_STRUCTURE_EXCLUDED_SUFFIXES = (".egg-info",)
_STRUCTURE_EXCLUDED_BUILD_DIRS = {"build", "dist", "node_modules", ".venv", "venv", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def _is_structural_dir(name: str) -> bool:
    """A top-level dir that should be documented (not git/CI plumbing or a build artifact)."""
    if name in _STRUCTURE_EXCLUDED_DIRS or name in _STRUCTURE_EXCLUDED_BUILD_DIRS:
        return False
    if name.startswith("."):
        return False
    if name.endswith(_STRUCTURE_EXCLUDED_SUFFIXES):
        return False
    return True


def check_structure_documented(errors: list[str]) -> None:
    guidebook = ROOT / "GUIDEBOOK.md"
    if not guidebook.exists():
        return  # no tour to keep in sync — not this check's job to fail
    text = read(guidebook)
    for child in sorted(ROOT.iterdir()):
        if not child.is_dir():
            continue
        name = child.name
        if not _is_structural_dir(name):
            continue
        if name not in text:
            errors.append(
                f"[STRUCTURE-DOCUMENTED] thư mục top-level '{name}/' không được nhắc trong "
                f"GUIDEBOOK.md (bản tour cả repo). Thêm 1 dòng mô tả ở §2.2 — đừng để component "
                f"mới trôi ngoài tài liệu."
            )


def check_example_pair(errors: list[str]) -> None:
    pairs = [
        ("_meta/versions/kb-version.yml", "_meta/versions/kb-version.example.yml"),
    ]
    for live, example in pairs:
        if (ROOT / live).exists() and not (ROOT / example).exists():
            errors.append(f"[EXAMPLE-PAIR] có {live} nhưng thiếu mẫu {example} (convention scaffold)")


# ── G5: Hard-Rules single-source check ─────────────────────────────────────────
# Self-contained block (added by gate G5). Keeps Hard Rules (CLAUDE.md §6) as the
# ONE canonical copy: any other entrypoint doc that re-pastes the rule bullets
# verbatim is a drift. Reworded summaries + pointer links are explicitly allowed,
# so we match VERBATIM bullet lines only (zero false-positive by design).

# Entrypoint docs that are allowed to *point at* §6 but must not *re-paste* it.
_HARD_RULES_SATELLITES = ["AGENTS.md", "AUTOMATION.md", "GUIDEBOOK.md", "README.md"]
# How many verbatim canonical bullets in one file count as a re-pasted block.
_HARD_RULES_DUP_THRESHOLD = 2


def _extract_hard_rules_bullets(claude_md: str) -> list[str]:
    """Return normalized canonical bullet lines from CLAUDE.md §6 'Hard rules'.

    Slices from the '## 6. Hard rules' heading to the next '## ' heading, then
    keeps top-level '- ' bullet lines. Normalization = collapse whitespace so an
    incidental reflow doesn't hide a true copy, but wording stays significant.
    """
    m = re.search(r"^##\s*6\.\s*Hard rules.*?$", claude_md, re.MULTILINE | re.IGNORECASE)
    if not m:
        return []
    rest = claude_md[m.end():]
    nxt = re.search(r"^##\s", rest, re.MULTILINE)
    section = rest[: nxt.start()] if nxt else rest
    bullets: list[str] = []
    for line in section.splitlines():
        s = line.strip()
        if s.startswith("- "):
            norm = re.sub(r"\s+", " ", s).strip()
            if len(norm) > 30:  # ignore trivially short lines
                bullets.append(norm)
    return bullets


def check_hard_rules_single_source(errors: list[str]) -> None:
    claude_md = read(ROOT / "CLAUDE.md")
    bullets = _extract_hard_rules_bullets(claude_md)
    if not bullets:
        return  # §6 not found (scaffold/renamed) — not this check's job to fail
    for fname in _HARD_RULES_SATELLITES:
        text = read(ROOT / fname)
        if not text:
            continue
        norm_text = re.sub(r"\s+", " ", text)
        copied = [b for b in bullets if b in norm_text]
        if len(copied) >= _HARD_RULES_DUP_THRESHOLD:
            errors.append(
                f"[HARD-RULES-SINGLE-SOURCE] {fname} chép nguyên văn "
                f"{len(copied)} bullet Hard Rules của CLAUDE.md §6. Thay block đó bằng "
                f"link tới `CLAUDE.md §6` + tóm tắt diễn đạt lại (đừng paste rule)."
            )
# ── end G5 block ───────────────────────────────────────────────────────────────


# ── KIT-XREF-INTEGRITY: references to kit FILES (agent/skill/hook) must resolve ──
# Guards the drift class that slipped past every gate during the audit/scan/dev-flow
# consolidation: a kit file kept pointing at another kit file that had been renamed.
# Scoped to a CLOSED, committed vocabulary (agents/<x>.md, .claude/skills/<x>/SKILL.md,
# .claude/hooks/<x>.sh) so it never touches runtime/instance paths (services/, docs/
# features/, 09-requirements/, snapshots/) — that is what keeps it zero-false-positive.
# File-level only by design: a renamed *section* ("Pass F") has no path to resolve, so
# it is out of scope (a generic heading matcher would false-positive — see docstring §7).

# (compiled pattern, resolver from the captured name → absolute path under ROOT)
_KIT_XREF_RULES = [
    (re.compile(r"agents/([a-z0-9][a-z0-9-]*)\.md"), lambda n: ROOT / "agents" / f"{n}.md"),
    (re.compile(r"\.claude/skills/([a-z0-9][a-z0-9-]*)/SKILL\.md"),
     lambda n: ROOT / ".claude" / "skills" / n / "SKILL.md"),
    (re.compile(r"\.claude/hooks/([a-z0-9][a-z0-9-]*\.sh)"),
     lambda n: ROOT / ".claude" / "hooks" / n),
]


def _kit_xref_source_files() -> list[Path]:
    """Kit files that may reference other kit files (agents, skills, their READMEs, §5 router)."""
    files: list[Path] = []
    agents_dir = ROOT / "agents"
    if agents_dir.is_dir():
        files += sorted(agents_dir.glob("*.md"))
    skills_dir = ROOT / ".claude" / "skills"
    if skills_dir.is_dir():
        files += sorted(skills_dir.glob("*/SKILL.md"))
    for extra in (".claude/README.md", ".claude/skills/README.md", "CLAUDE.md",
                  "AGENTS.md", "AUTOMATION.md", "GUIDEBOOK.md"):
        p = ROOT / extra
        if p.exists():
            files.append(p)
    return files


def check_kit_xref_integrity(errors: list[str]) -> None:
    seen: set[tuple[str, str]] = set()
    for f in _kit_xref_source_files():
        text = read(f)
        rel_f = f.relative_to(ROOT).as_posix()
        for rx, resolve in _KIT_XREF_RULES:
            for m in rx.finditer(text):
                token = m.group(0)
                key = (rel_f, token)
                if key in seen:
                    continue
                seen.add(key)
                if not resolve(m.group(1)).exists():
                    errors.append(
                        f"[KIT-XREF-INTEGRITY] {rel_f} trỏ '{token}' nhưng file đó không tồn tại "
                        f"(agent|skill|hook đã đổi tên/xoá/di chuyển? sửa tham chiếu hoặc khôi phục file)."
                    )
# ── end KIT-XREF-INTEGRITY block ─────────────────────────────────────────────────


def main() -> int:
    errors: list[str] = []
    check_engine_version_sync(errors)
    check_skills_registered(errors)
    check_example_pair(errors)
    check_rubric_single_source(errors)
    check_hard_rules_single_source(errors)  # G5
    check_structure_documented(errors)
    check_kit_xref_integrity(errors)

    if errors:
        for e in errors:
            print(f"✗ {e}")
        print(f"\nTổng: {len(errors)} lệch cross-file (chặn). Đồng bộ rồi chạy lại.")
        return 1
    print("✓ Cross-file sync OK — engine_version khớp suite_version, mọi skill đã đăng ký, example đủ cặp, rubric single-source, Hard Rules single-source (CLAUDE.md §6), mọi thư mục top-level có trong GUIDEBOOK, kit-xref (agent|skill|hook) phân giải.")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    sys.exit(main())
