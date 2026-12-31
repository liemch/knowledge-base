#!/usr/bin/env bash
# UserPromptSubmit hook — nudge KB-first NGẮN, chạy MỖI prompt.
#
# Vai trò (khác inject-kb-routing.sh / SessionStart): SessionStart cho orientation
# giàu 1 lần đầu phiên (map service->doc từ manifest). Hook NÀY tái khẳng định
# "đọc KB trước, đừng grep cái KB đã ghi" ĐÚNG thời điểm reflex "nhảy sang search"
# kích hoạt — tức mỗi lượt hỏi. Vì chạy mỗi prompt nên CỐ TÌNH tối giản:
#   - KHÔNG yq, KHÔNG đọc manifest, KHÔNG liệt kê service (đắt + thừa mỗi lượt)
#   - chỉ dò KB path (vài lệnh stat) rồi in 1 khối ngắn
# stdout được Claude Code chèn làm context trước prompt. LUÔN exit 0 (non-blocking).
#
# Hook input (stdin): JSON UserPromptSubmit (có prompt). Bỏ qua.

set -uo pipefail
export PYTHONUTF8=1  # Windows Python defaults to cp1252
cat >/dev/null 2>&1 || true   # drain stdin

PROJECT_DIR="${CLAUDE_PROJECT_DIR:-}"
[ -z "$PROJECT_DIR" ] && PROJECT_DIR="$(pwd 2>/dev/null || echo '')"
[ -z "$PROJECT_DIR" ] && exit 0

# KB hợp lệ = có CẢ _meta/manifest.yml LẪN CLAUDE.md. Dò: env -> self -> child -> sibling.
is_kb() { [ -f "$1/_meta/manifest.yml" ] && [ -f "$1/CLAUDE.md" ]; }
KB=""
if [ -n "${KNOWLEDGE_BASE_DIR:-}" ]; then
  case "$KNOWLEDGE_BASE_DIR" in /*) c="$KNOWLEDGE_BASE_DIR";; *) c="$PROJECT_DIR/$KNOWLEDGE_BASE_DIR";; esac
  is_kb "$c" && KB="$c"
fi
[ -z "$KB" ] && is_kb "$PROJECT_DIR" && KB="$PROJECT_DIR"
if [ -z "$KB" ]; then for d in "$PROJECT_DIR"/*/; do [ -d "$d" ] && is_kb "${d%/}" && { KB="${d%/}"; break; }; done; fi
if [ -z "$KB" ]; then for d in "$PROJECT_DIR"/../*/; do [ -d "$d" ] && is_kb "${d%/}" && { KB="${d%/}"; break; }; done; fi

# Không có KB cạnh đây -> im lặng (đừng làm phiền repo không có KB).
[ -z "$KB" ] && exit 0

KB_REL="$(python3 -c 'import os,sys;sys.stdout.write(os.path.relpath(sys.argv[1],sys.argv[2]).replace(os.sep,"/"))' "$KB" "$PROJECT_DIR" 2>/dev/null || echo "$KB")"

echo "[KB-first] Before answering anything about this project, consult the knowledge base at"
echo "$KB_REL/ FIRST: $KB_REL/_meta/scripts/doc-read.py find <word>, then get <doc> <heading>"
echo "(routing table in $KB_REL/CLAUDE.md). Read sections, not whole docs."
echo "Do NOT grep/search source for what the KB already documents — read source only when the"
echo "KB is silent, or to verify code (the source of truth) still matches a doc."
echo "Changing code? Before: python3 $KB_REL/_meta/scripts/kb-task.py before \"<business term>\" \"<identifier>\""
echo "After: python3 $KB_REL/_meta/scripts/kb-task.py after  (KB lines the change makes wrong)."
exit 0
