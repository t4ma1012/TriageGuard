#!/bin/bash
# Gán nhãn lại AIT sau audit T6b (luật protocol_anomaly), rồi chạy lại toàn bộ T14. Chạy lại được.
cd "$(dirname "$0")/.." || exit 1
set -e
PY=".venv/bin/python"
echo "$(date) data"; $PY -m src.data.ait
echo "$(date) splits"; $PY -m src.data.split
echo "$(date) audit v2"; $PY -c "from src.data.audit_sample import main; main(seed=7, tag='_v2')"
echo "$(date) eda"; $PY -m src.eda || true
echo "$(date) T14"; exec scripts/run_t14.sh
