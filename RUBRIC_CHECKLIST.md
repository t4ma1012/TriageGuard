# RUBRIC_CHECKLIST — tự đánh giá

> Trạng thái: ✅ có bằng chứng · 🟡 có nhưng còn yếu/đang chạy · ❌ thiếu. Số liệu chỉ lấy từ `results/` (xem `results/SUMMARY.md`).
> Cập nhật lần cuối: xem `git log -- RUBRIC_CHECKLIST.md`.

## Theo tiêu chí rubric
| # | Tiêu chí (điểm) | Bằng chứng | Trạng thái | Điểm còn yếu (nói thẳng) |
|---|---|---|---|---|
| 1 | Vấn đề, mục tiêu, threat model (15) | `reports/01_problem_threat_model.md` (RQ1–4, H1a–H4 bác bỏ được, phạm vi, giả định, A1–A4, giới hạn); `configs/prereg.yaml` | ✅ | Chi phí analyst/FN là giả định (`configs/cost.yaml`), chỉ bù bằng phân tích độ nhạy |
| 2 | Related work & tính mới (10) | `reports/02_related_work.md` (bảng so sánh, 5 khoảng trống), `reports/refs.bib` | ✅ | Nhiều bài chỉ đọc abstract (đánh dấu [AB]); bài "Gao et al. 2025" trong đề bài không tìm thấy, bài cùng tên đã xác minh là Baruwal Chhetri et al. 2024 |
| 3 | Dữ liệu, tiền xử lý, đạo đức (10) | `data/DATA_CARD.md`, `src/data/`, `results/eda/`, split leave-scenario-out + hold-out rule/thời gian (`src/data/split.py`), audit nhãn | 🟡 | Audit 100 nhãn AIT: 3 LLM chấm mù, không có người duyệt v3 (rủi ro nếu đề yêu cầu người chấm). |
| 4 | Phương pháp & baseline (20) | Baseline LR/LinSVM/RF/XGB có tuning CV + class weight (`src/baselines/`); LLM zero/few-shot JSON schema + retry + fallback (`src/llm/`); hybrid (`src/eval/hybrid.py`); error analysis (`results/uc1/errors_llm_test.csv`, báo cáo §8.8); ablation đang chạy | 🟡 | Chưa có kết quả ablation; ablation chỉ trên Rieger 170 (giới hạn CPU); không làm retrieval few-shot (tuỳ chọn) |
| 5 | Thực nghiệm & đánh giá (20) | `src/analysis.py` → `results/uc*/`; CI bootstrap phân tầng / Wilson; McNemar; 3 hoán vị few-shot; latency p50/p95; cost CPU + USD quy đổi | 🟡 | UC6, UC7, ablation đang chạy; LLM chỉ 1 model chính trên test; mẫu FP có trọng số thay vì toàn bộ alert test |
| 6 | Demo & tái lập (10) | `src/app/` (Streamlit + CLI `make demo-uc N=`), `README.md`, `Makefile`, seed/config YAML, cache LLM `results/cache/`, `uv.lock` | 🟡 | Chưa kiểm chạy lại từ venv sạch (T24) |
| 7 | Báo cáo, trình bày, phản biện (10) | `reports/report.md` (§8.1–8.5, 8.8 lỗi, §9 đã viết), `reports/slides.md`, `reports/QA.md` (22 câu) | 🟡 | Còn tóm tắt, §8.6, §8.7, ablation; chưa xuất PDF |
| 8 | An toàn & quản trị rủi ro (5) | `reports/safety.md`, UC7 (`src/attacks/`, `results/uc7/`) | ✅ | Không có sandbox lab (không sinh traffic tấn công thật — chỉ biến đổi offline) |

## Theo use case
| UC | Mức | Bằng chứng | Trạng thái |
|---|---|---|---|
| UC1 Triage | bắt buộc | `results/uc1/` (ait_test_metrics, primary P1/P2, rieger_metrics, errors) | 🟡 còn ablation |
| UC2 Lọc FP | bắt buộc | `results/uc2/` (sweep, τ*, H2, sensitivity, tau_sweep.png) | ✅ (H2 bị bác bỏ) |
| UC3 Xếp hạng | bắt buộc | `results/uc3/ranking.csv` | ✅ (LLM thua baseline) |
| UC4 Giải thích | chính | `results/uc4/` (ECE, reliability.png, auto_check, 40 rationale, 3 LLM chấm mù) | ✅ nhưng người chấm bất đồng mạnh, không có người |
| UC5 Hybrid | chính | `results/uc5/pareto.csv/png` | ✅ (hybrid không thắng baseline) |
| UC6 Cold start / drift | chính | `results/uc6/h3a.json` | 🟡 chờ T14 |
| UC7 Tấn công | bắt buộc | `src/attacks/spec.md`, `results/uc7/` (ASR theo payload × phòng thủ, nhiễu); flood: `src/attacks/flood.py` | 🟡 chờ T14 |
| UC8 Giám sát | tuỳ chọn (đã làm) | `src/app/` tab UC8 (override mô phỏng, drift) | 🟡 |
