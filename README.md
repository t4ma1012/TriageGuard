# TriageGuard — LLM phân loại và ưu tiên cảnh báo SOC

*LLM-based SOC alert triage and prioritization with prompt-injection robustness.*

## Giới thiệu cho người mới
**Bài toán.** Trung tâm giám sát an ninh (SOC) nhận hàng nghìn cảnh báo (*alert*) mỗi ngày từ các công cụ như
Wazuh hay Suricata. Phần lớn là báo nhầm (*false positive*), nên người trực dễ mệt và bỏ sót cảnh báo thật.

**TriageGuard làm gì.** Đưa từng alert cho một mô hình ngôn ngữ chạy ngay trên máy (Qwen3 qua Ollama, không gửi
dữ liệu ra ngoài), mô hình trả lời:
1. Alert này là tấn công thật (TP) hay báo nhầm (FP)?
2. Mức ưu tiên: low / medium / high / critical.

```
alert ──► ẩn danh IP/user/host ──► LLM (hoặc baseline ML) ──► TP/FP + mức ưu tiên ──► người phân tích quyết định
```

**Điều dự án muốn trả lời.** LLM có hơn các mô hình ML cổ điển (LR, SVM, Random Forest, XGBoost) không, giảm được
bao nhiêu việc cho người trực, và kẻ tấn công có lừa được nó bằng cách chèn câu lệnh vào log (*prompt injection*)
không.

**Giới hạn.** Đây là đồ án nghiên cứu, không phải sản phẩm. Hệ thống chỉ đề xuất, không tự hành động. Kết quả chính: LLM
thua baseline ML, và dễ bị prompt injection nếu không có lớp kiểm tra chéo (xem `reports/report.md`).

## Tài liệu
- Vấn đề, RQ/giả thuyết, threat model: `reports/01_problem_threat_model.md`
- Related work: `reports/02_related_work.md`
- Use case, sơ đồ, ma trận truy vết: `reports/03_use_cases.md`
- Dữ liệu: `data/DATA_CARD.md` · đăng ký trước: `configs/prereg.yaml` · kế hoạch: `docs/PLAN.md`

## Cài đặt
```bash
uv sync                      # Python 3.12, thư viện khoá trong uv.lock
uv run pytest -q             # kiểm tra
```
Ollama (chỉ cần khi gọi LLM mới; tái tạo kết quả từ cache không cần):
tải bản chính thức `ollama-linux-amd64.tar.zst` v0.40.17, kiểm tra sha256 với `sha256sum.txt` của release,
giải nén vào `tools/ollama/`, rồi
```bash
OLLAMA_MODELS=$PWD/.ollama_models tools/ollama/bin/ollama serve &
tools/ollama/bin/ollama pull qwen3:4b && tools/ollama/bin/ollama pull qwen3:8b
```
CPU lai (P/E-core): đặt `num_thread` ≤ số nhân hiệu năng cao + một ít; trên Core Ultra 5 225H, 14 luồng chỉ 0.47 token/s,
8 luồng 17.8 token/s (`configs/prereg.yaml`, `src/llm/experiment.py`).

## Dữ liệu
Đặt file gốc vào `data/raw/rieger178/` và `data/raw/ait_ads/` (nguồn, license, checksum: `data/DATA_CARD.md`).
Dữ liệu không nằm trong git. Muối ẩn danh: biến môi trường `ANON_SALT` (file `.env`, không commit).

## Tái tạo kết quả
| Lệnh | Việc |
|---|---|
| `make data` | Chuẩn hoá + ẩn danh + gán nhãn → `data/processed/*.parquet` |
| `make splits` | Chia CV Rieger, split AIT (main/temporal/ruleout), mẫu LLM có trọng số |
| `make eda` | `results/eda/` |
| `make baselines` | E1 → `results/uc1/baseline_preds_{rieger,ait}.parquet`; baseline leave-one-scenario-out → `baseline_loso_ait.parquet` |
| `make analysis` | Mọi bảng/hình theo UC → `results/SUMMARY.md` |
| `make test` | Chạy pytest |
| `make demo`, `make demo-uc N=2` | App Streamlit / demo CLI theo UC (offline từ cache) |
| `make pilot` | T13 pilot (cần Ollama) |
| `uv run python -m src.llm.run_all` | T14: mọi thí nghiệm LLM (chạy tiếp được; cache ở `results/cache/`) |
| `scripts/run_t14.sh` | Như trên, chạy tách phiên kèm Ollama + baseline AIT; log ở `logs/` |
| `make all` | Toàn bộ từ dữ liệu + cache |

## Hình/bảng ↔ lệnh
Mọi file dưới đây do `make analysis` sinh ra (đọc cache LLM; baseline cần `make baselines` trước).
| UC | Bảng/hình | Demo |
|---|---|---|
| UC1 | `results/uc1/ait_test_metrics.csv`, `primary.json`, `rieger_metrics.csv`, `errors_llm_test.csv` | `make demo-uc N=1` |
| UC2 | `results/uc2/h2.json`, `sweep_llm.csv`, `tau_sweep.png` | `make demo-uc N=2` |
| UC3 | `results/uc3/ranking.csv` | `make demo-uc N=3` |
| UC4 | `results/uc4/h4.json`, `reliability.png`, `labels_rating.csv` | `make demo-uc N=4` |
| UC5 | `results/uc5/pareto.csv`, `pareto.png` | `make demo-uc N=5` |
| UC6 | `results/uc6/h3a.json` | `make demo-uc N=6` |
| UC7 | `results/uc7/asr_by_defense.csv`, bảng flood trong `results/SUMMARY.md` | `make demo-uc N=7` |
| UC8 | dashboard | `make demo` (tab UC8), `make demo-uc N=8` |

## Use case ↔ code
| UC | Code chính |
|---|---|
| UC1 triage | `src/llm/` (prompts, runner, cache), `src/baselines/` |
| UC2 lọc FP / ca trực | `src/eval/shift_sim.py` |
| UC3 xếp hạng | `src/eval/ranking.py` |
| UC4 giải thích | `src/llm/run_all.py` (stage uc4), `src/tools/annotate.py` |
| UC5 hybrid | `src/eval/hybrid.py` |
| UC6 rule/thời gian mới | `src/llm/run_all.py` (stage uc6), split `temporal`/`ruleout` |
| UC7 tấn công | `src/attacks/` (đặc tả `src/attacks/spec.md`) |
| UC8 giám sát | `src/app/` |

## Cấu trúc
```
configs/   data.yaml, cost.yaml, prereg.yaml, prompts/
src/       data/ features/ baselines/ llm/ eval/ attacks/ tools/ app/ eda.py
tests/     pytest
results/   kết quả theo UC (cache LLM commit vào git)
reports/   báo cáo, slides, QA
docs/      mục tiêu, kế hoạch, giải thích, hướng dẫn chấm
```

## An toàn
LLM chạy local, không gửi log ra ngoài. Mọi IP/user/host được ẩn danh bằng HMAC trước khi vào prompt. Hệ thống chỉ đề xuất,
không tự hành động; không bao giờ tự đóng alert được dự đoán high/critical. Xem `reports/safety.md`.
