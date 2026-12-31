#!/usr/bin/env bash
# Convert .docx → markdown qua pandoc; không có pandoc thì dùng docx-to-md.py (không tách ảnh).
#
# Usage:
#   docx-to-md.sh <input.docx> <output.md>
#
# pandoc (tùy chọn, để tách ảnh): brew install pandoc
set -euo pipefail

INPUT="${1:?Cần input .docx path}"
OUTPUT="${2:?Cần output .md path}"

if [ ! -f "$INPUT" ]; then
  echo "ERROR: Input không tồn tại: $INPUT" >&2
  exit 1
fi

if ! command -v pandoc >/dev/null 2>&1; then
  exec python3 "$(dirname "$0")/docx-to-md.py" "$INPUT" "$OUTPUT"
fi

# Media (image) extract vào folder cạnh output
MEDIA_DIR="${OUTPUT%.md}.media"
mkdir -p "$(dirname "$OUTPUT")"

pandoc "$INPUT" \
  --from=docx \
  --to=gfm \
  --wrap=preserve \
  --extract-media="$MEDIA_DIR" \
  --output="$OUTPUT"

# Cleanup: nếu media folder rỗng → xóa
if [ -d "$MEDIA_DIR" ] && [ -z "$(ls -A "$MEDIA_DIR" 2>/dev/null)" ]; then
  rmdir "$MEDIA_DIR"
fi

echo "✓ Converted: $INPUT → $OUTPUT"
[ -d "$MEDIA_DIR" ] && echo "  Media extracted to: $MEDIA_DIR"
