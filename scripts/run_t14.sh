#!/bin/bash
# Chạy tách khỏi phiên Claude: Ollama + baseline AIT (nice, 4 job) + toàn bộ thí nghiệm LLM (run_all, chạy tiếp được).
# Dùng: setsid nohup scripts/run_t14.sh > logs/t14_driver.log 2>&1 &
cd "$(dirname "$0")/.."
if ! curl -s -m 3 127.0.0.1:11434/api/version >/dev/null; then
  OLLAMA_MODELS=$PWD/.ollama_models OLLAMA_HOST=127.0.0.1:11434 OLLAMA_KEEP_ALIVE=30m OLLAMA_NUM_PARALLEL=1 \
    ./tools/ollama/bin/ollama serve >> logs/ollama.log 2>&1 &
  until curl -s -m 3 127.0.0.1:11434/api/version >/dev/null; do sleep 2; done
fi
[ -f results/uc1/baseline_preds_ait.parquet ] || (nice -n 10 uv run python -m src.baselines.run --only ait > logs/baseline_ait.log 2>&1; echo "EXIT=$?" >> logs/baseline_ait.log) &
uv run python -m src.llm.run_all > logs/run_all.log 2>&1
echo "run_all EXIT=$?" >> logs/run_all.log
wait
