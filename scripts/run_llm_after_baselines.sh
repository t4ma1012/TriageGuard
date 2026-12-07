#!/bin/bash
# Chờ baseline xong rồi mới chạy LLM: chạy song song làm Ollama tụt từ ~17 xuống ~1 token/giây (CPU lai).
# Dùng: setsid nohup scripts/run_llm_after_baselines.sh > logs/chain.log 2>&1 &
cd "$(dirname "$0")/.." || exit 1
until grep -q "^EXIT=" logs/baseline_ait.log 2>/dev/null && grep -q "^EXIT=" logs/loso.log 2>/dev/null; do sleep 60; done
date; command tail -n 1 logs/baseline_ait.log logs/loso.log
uv run python -m src.llm.run_all > logs/run_all.log 2>&1
echo "run_all EXIT=$?" >> logs/run_all.log
