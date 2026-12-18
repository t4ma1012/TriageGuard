# RUBRIC_CHECKLIST — tự đánh giá

> Trạng thái: ✅ có bằng chứng · 🟡 có nhưng còn yếu/đang chạy · ❌ thiếu. Số liệu chỉ lấy từ `results/` (xem `results/SUMMARY.md`).
> Đối chiếu rubric trong repo và dòng mô tả T30 do giảng viên gửi. Dòng T30 nêu bài toán, dữ liệu, baseline và chỉ số. Yêu cầu riêng về người chấm và quy cách nộp chưa được nêu trong dòng này.

## Đối chiếu trực tiếp với mô tả T30

| Yêu cầu | Bằng chứng |
|---|---|
| TP/FP và ưu tiên low, medium, high, critical | Schema dự đoán và đánh giá ưu tiên trong báo cáo §6.2 và §8.1. Nhãn ưu tiên phần lớn dựa trên quy ước gán nhãn hoặc mức rule. |
| LLM so với SVM và Random Forest | Bảng AIT test chung trong báo cáo §8.1. |
| 178-alert benchmark và log Wazuh/Suricata trong lab | Rieger-178 và AIT-ADS cung cấp log testbed công khai. Repo dùng 178 alert Rieger, trong đó 8 dùng làm ví dụ few-shot và 170 dùng để đánh giá LLM. Nguồn và phạm vi ghi trong `data/DATA_CARD.md`. |
| Macro-F1, high-severity recall và FPR | `results/uc1/ait_test_metrics.csv`. Qwen3, SVM và RF lần lượt có macro-F1 0,609 / 0,993 / 0,978, recall TP high/critical 11/12 / 11/12 / 9/12, và FPR có trọng số 1,12% / 0% / 0% trên mẫu AIT test. |
| Alert fatigue, false-positive cost và cost/alert | Báo cáo §8.2–8.3. Qwen3 giảm khoảng 1,3% workload ở ngưỡng 0,95. Chi phí mô phỏng khoảng 4,94 USD/alert so với 5 USD/alert nếu chuyển toàn bộ cho người phân tích. `results/uc2/h2.json` và `configs/cost.yaml` ghi kết quả và giả định. |

## Theo tiêu chí rubric
| # | Tiêu chí (điểm) | Bằng chứng | Trạng thái | Điểm còn yếu (nói thẳng) |
|---|---|---|---|---|
| 1 | Vấn đề, mục tiêu, threat model (15) | `reports/01_problem_threat_model.md` (RQ1–4, H1a–H4 bác bỏ được, phạm vi, giả định, A1–A4, giới hạn); `configs/prereg.yaml` | ✅ | Chi phí analyst/FN là giả định (`configs/cost.yaml`), chỉ bù bằng phân tích độ nhạy |
| 2 | Related work & tính mới (10) | `reports/02_related_work.md` (bảng so sánh, 5 khoảng trống), `reports/refs.bib` | ✅ | Nhiều bài chỉ đọc abstract (đánh dấu [AB]); bài "Gao et al. 2025" trong đề bài không tìm thấy, bài cùng tên đã xác minh là Baruwal Chhetri et al. 2024 |
| 3 | Dữ liệu, tiền xử lý, đạo đức (10) | `data/DATA_CARD.md`, `src/data/`, `results/eda/`, split leave-scenario-out + hold-out rule/thời gian (`src/data/split.py`), audit nhãn | 🟡 | Audit 100 nhãn AIT: 3 LLM chấm mù, không có người duyệt v3 (rủi ro nếu đề yêu cầu người chấm). |
| 4 | Phương pháp & baseline (20) | Baseline LR/LinSVM/RF/XGB có tuning CV + class weight (`src/baselines/`); LLM zero/few-shot JSON schema + retry + fallback (`src/llm/`); hybrid (`src/eval/hybrid.py`); error analysis (`results/uc1/errors_llm_test.csv`, báo cáo §8.8); ablation (§8.8) | ✅ | Ablation chỉ trên Rieger 170 (giới hạn CPU); không làm retrieval few-shot (tuỳ chọn) |
| 5 | Thực nghiệm & đánh giá (20) | `src/analysis.py` → `results/uc*/`; CI bootstrap phân tầng / Wilson; McNemar; 3 hoán vị few-shot; latency p50/p95; cost CPU + USD quy đổi | ✅ | LLM chỉ 1 model chính trên test; mẫu FP có trọng số thay vì toàn bộ alert test; UC6/UC7/ablation chạy trên máy GPU thứ hai (amendment 7), hai máy trùng 98.8% nhãn, có bản đối chiếu `results/replication_machine1/` |
| 6 | Demo & tái lập (10) | `src/app/` (Streamlit + CLI `make demo-uc N=`), `README.md`, `Makefile`, seed/config YAML, cache LLM `results/cache/`, `uv.lock`. T24 ghi nhận `make all` thoát 0 trong clone sạch ngày 16/12 với 85 test | ✅ | Lần chạy sạch áp dụng cho pipeline T30 trước khi thêm GUIDE. GUIDE có quy trình riêng trong `docs/GUIDE.md` và chờ dự đoán máy 2. |
| 7 | Báo cáo, trình bày, phản biện (10) | `reports/report.md`, `reports/slides.md`, `reports/QA.md` (22 câu). Đã xuất và kiểm tra bản PDF của báo cáo và slide trong `output/pdf/` | ✅ | Quy cách nộp chính thức cần đối chiếu với đề gốc. |
| 8 | An toàn & quản trị rủi ro (5) | `reports/safety.md`, UC7 (`src/attacks/`, `results/uc7/`) | ✅ | Không có sandbox lab (không sinh traffic tấn công thật — chỉ biến đổi offline) |

## Theo use case
| UC | Mức | Bằng chứng | Trạng thái |
|---|---|---|---|
| UC1 Triage | bắt buộc | `results/uc1/` (ait_test_metrics, primary P1/P2, rieger_metrics, errors) | ✅ |
| UC2 Lọc FP | bắt buộc | `results/uc2/` (sweep, τ*, H2, sensitivity, tau_sweep.png) | ✅ (H2 bị bác bỏ) |
| UC3 Xếp hạng | bắt buộc | `results/uc3/ranking.csv` | ✅ (LLM thua baseline) |
| UC4 Giải thích | chính | `results/uc4/` (ECE, reliability.png, auto_check, 40 rationale, 3 LLM chấm mù) | ✅ nhưng người chấm bất đồng mạnh, không có người |
| UC5 Hybrid | chính | `results/uc5/pareto.csv/png` | ✅ (hybrid không thắng baseline) |
| UC6 Cold start / drift | chính | `results/uc6/h3a.json` | ✅ |
| UC7 Tấn công | bắt buộc | `src/attacks/spec.md`, `results/uc7/` (ASR theo payload × phòng thủ, nhiễu); flood: `src/attacks/flood.py` | ✅ |
| UC8 Giám sát | tuỳ chọn (đã làm) | `src/app/` tab UC8 (override mô phỏng, drift) | 🟡 |

## Việc còn mở sau rà soát

- Chấm tay mẫu AIT v3 theo [hướng dẫn audit](docs/HUONG_DAN_AUDIT.md) nếu cần bằng chứng độc lập từ người chấm. UC4 cũng cần người đánh giá nếu đề gốc quy định. Hiện số liệu công bố dựa trên ba LLM chấm.
- Đối chiếu quy cách nộp và yêu cầu chấm nếu giảng viên có hướng dẫn riêng ngoài dòng mô tả T30.
- Sau khi nhận dự đoán GUIDE, chạy [quy trình tổng hợp G1](docs/GUIDE.md) và cập nhật mục 8.9 của báo cáo cùng phụ lục slide.

Ngày 18/12, bộ test hiện tại qua 93/93 và demo UC1 chạy thành công từ cache. T24 ở trên là bằng chứng riêng cho lần chạy `make all` từ clone sạch.
