#!/bin/bash
# Giao việc cho Gemini (chỉ sửa file). $1 = file prompt, $2 = file log. Model: biến GMODEL (mặc định hydrogen-medium).
cd "$(dirname "$0")/.."
timeout 1800 agy -p "$(cat "$1")" --model "${GMODEL:-gemini-4-hydrogen-medium}" --mode accept-edits --print-timeout 25m > "$2" 2>&1
echo "exit=$?" >> "$2"
