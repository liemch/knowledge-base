#!/usr/bin/env bash
# SessionStart hook — bơm "KB-first routing" vào context của phiên.
#
# Vì sao: agent vào workspace root / một repo source (KB nằm cạnh dưới dạng thư
# mục sibling/child) thường rơi về phản xạ mặc định = grep/search source để tự
# suy ra, BỎ QUA knowledge base đã biên soạn. Hook này in một khối định-hướng ra
# stdout — Claude Code chèn nó làm session context — nhắc đọc KB TRƯỚC khi search,
# kèm map service -> doc lấy thẳng từ manifest. Đối xứng với hook của kit engine
# (.claude/hooks/session-context.sh).
#
# Hook input (stdin): một sự kiện SessionStart (không có tool_input). Bỏ qua.
# Mọi thứ đều guard: thiếu file / vắng git / vắng yq không bao giờ lỗi. LUÔN exit 0.

set -uo pipefail
export PYTHONUTF8=1  # Windows Python defaults to cp1252

# Drain stdin để producer không bị broken pipe; ta không cần nội dung.
cat >/dev/null 2>&1 || true

PROJECT_DIR="${CLAUDE_PROJECT_DIR:-}"
if [ -z "$PROJECT_DIR" ]; then
  PROJECT_DIR="$(pwd 2>/dev/null || echo '')"
fi
[ -z "$PROJECT_DIR" ] && exit 0

# Một thư mục là KB hợp lệ khi có CẢ _meta/manifest.yml LẪN CLAUDE.md (giống
# kb_root() của engine). Tìm theo thứ tự: $KNOWLEDGE_BASE_DIR -> children ->
# siblings. Lấy match đầu tiên. Bounded depth 1, không đệ quy sâu (rẻ + an toàn).
is_kb() { [ -f "$1/_meta/manifest.yml" ] && [ -f "$1/CLAUDE.md" ]; }

KB=""
# 1) Override tường minh (relative theo PROJECT_DIR, hoặc absolute).
if [ -n "${KNOWLEDGE_BASE_DIR:-}" ]; then
  case "$KNOWLEDGE_BASE_DIR" in
    /*) cand="$KNOWLEDGE_BASE_DIR" ;;
    *)  cand="$PROJECT_DIR/$KNOWLEDGE_BASE_DIR" ;;
  esac
  is_kb "$cand" && KB="$cand"
fi
# 2) PROJECT_DIR có tự là KB không (chạy ngay trong KB).
[ -z "$KB" ] && is_kb "$PROJECT_DIR" && KB="$PROJECT_DIR"
# 3) Children (workspace root: KB là thư mục con).
if [ -z "$KB" ]; then
  for d in "$PROJECT_DIR"/*/; do
    [ -d "$d" ] || continue
    if is_kb "${d%/}"; then KB="${d%/}"; break; fi
  done
fi
# 4) Siblings (đang trong một repo: KB nằm cạnh).
if [ -z "$KB" ]; then
  for d in "$PROJECT_DIR"/../*/; do
    [ -d "$d" ] || continue
    if is_kb "${d%/}"; then KB="${d%/}"; break; fi
  done
fi

# Không tìm thấy KB -> im lặng, không chèn gì (đừng làm phiền repo không có KB).
[ -z "$KB" ] && exit 0

# Đường dẫn KB hiển thị tương đối cho gọn nếu nằm dưới PROJECT_DIR / cạnh nó.
KB_REL="$(python3 -c 'import os,sys;sys.stdout.write(os.path.relpath(sys.argv[1],sys.argv[2]).replace(os.sep,"/"))' "$KB" "$PROJECT_DIR" 2>/dev/null || echo "$KB")"

# Tên project (best-effort) từ manifest.
PROJECT_NAME=""
if command -v yq >/dev/null 2>&1; then
  PROJECT_NAME="$(yq -r '.project.name // ""' "$KB/_meta/manifest.yml" 2>/dev/null || echo '')"
fi
[ -z "$PROJECT_NAME" ] || [ "$PROJECT_NAME" = "null" ] && PROJECT_NAME="this project"

echo "=== $PROJECT_NAME — knowledge base (READ THIS FIRST) ==="
echo "A curated knowledge base for this project lives at: $KB_REL/"
echo ""
echo "RULE: consult the KB BEFORE you grep/search source code. Do NOT re-derive"
echo "from source what the KB already documents — that wastes the curated knowledge."
echo "Fall back to reading source only when the KB is silent, or to verify that"
echo "code (the source of truth) still matches a doc."
echo ""
echo "When you change code (the developer does not have to ask):"
echo "  - before: python3 $KB_REL/_meta/scripts/kb-task.py before <2-4 terms>  (rules, code, past lessons)"
echo "  - after:  python3 $KB_REL/_meta/scripts/kb-task.py after               (KB lines now wrong)"
echo ""
echo "How to route a question:"
echo "  - $KB_REL/_meta/scripts/manifest-query.py find <word>   (feature / service / ADR)"
echo "  - $KB_REL/_meta/scripts/doc-read.py find <word>, then get <doc> <heading>  (one section, not the file)"
echo "  - 'what is X / how is it wired / which service owns Y / which API·DB·flow'"
echo "    -> the matching $KB_REL/NN-*.md or $KB_REL/services/<id>.md"
echo "       (full routing table: $KB_REL/CLAUDE.md section 2)"

# Liệt kê service -> doc từ manifest (yq nếu có; nếu không thì bỏ qua phần này).
if command -v yq >/dev/null 2>&1; then
  SVC="$(yq -r '.services[] | "  - " + .id + " -> '"$KB_REL"'/services/" + .id + ".md"' "$KB/_meta/manifest.yml" 2>/dev/null || echo '')"
  if [ -n "$SVC" ]; then
    echo ""
    echo "Services (from manifest):"
    printf '%s\n' "$SVC"
  fi
fi

echo ""
echo "To run KB skills (/kb-which-service, /kb-feature-task, /kb-audit, /kb-upgrade, ...):"
echo "  cd $KB_REL  first — they resolve the KB root from the current directory."
exit 0
