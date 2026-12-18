# LLM-based SOC Alert Classification and Prioritisation — Báo cáo đồ án T30

> Mọi con số trong báo cáo sinh từ code và nằm trong `results/` (tổng hợp tự động: `results/SUMMARY.md`, tạo bằng `make analysis`). UC1–UC5 chạy trên máy 1 (CPU); UC6, UC7 và ablation chạy trên máy 2 (GPU) theo amendment 7 trong `configs/prereg.yaml`, bản chạy lại trên máy 1 nằm ở `results/replication_machine1/` (mục 7).

## Tóm tắt
Đồ án so sánh LLM local (Qwen3 8B, 4 ví dụ) với 4 baseline ML trên alert SOC. LLM **thua** Linear SVM trên AIT test (macro-F1 có trọng số 0.609 so với 0.993; H1a bị bác bỏ) và trên Rieger-178. Tự đóng FP theo confidence của LLM chỉ giảm 1.3% workload (H2 bị bác bỏ). Prompt injection rất hiệu quả khi không phòng thủ: 78.6% TP bị chèn payload gốc sẽ bị tự đóng; kiểm tra chéo với baseline đưa tỉ lệ này về 0 (H3b được ủng hộ), nhưng nhãn của LLM vẫn bị lật, phòng thủ chỉ chặn bước tự đóng, còn các phòng thủ ở mức prompt không đủ: attacker thử cả 12 payload đạt 100% ở D0, D1, D2, D4. Về UC6, hiệu-của-hiệu có ý nghĩa với rule chưa thấy nhưng không với hold-out thời gian, và khi hold-out thời gian LLM kém baseline rõ (−0.32). Ablation không cho khác biệt nào có ý nghĩa sau hiệu chỉnh Holm. Điểm trên AIT phải đọc kèm giới hạn nhãn suy ra (mục 11).

## 1. Giới thiệu và câu hỏi nghiên cứu
SOC nhận khối lượng alert lớn mà phần lớn là false positive; analyst Tier 1 phải đọc từng alert để quyết định TP/FP và mức ưu tiên, dẫn tới alert fatigue. LLM đọc được alert dạng văn bản và giải thích bằng ngôn ngữ tự nhiên nên được đề xuất làm trợ lý triage. Rieger et al. (2026) cho thấy trên 178 alert, Linear SVM vẫn có F1 cao nhất và LLM chưa đáng tin cho ưu tiên hoá; bài đó chưa đo tác động vận hành, độ bền trước tấn công và calibration (`reports/02_related_work.md`).

Đồ án hỏi bốn câu (chi tiết và giả thuyết bác bỏ được: `reports/01_problem_threat_model.md` mục 3; đăng ký trước: `configs/prereg.yaml`):
- **RQ1** (UC1) LLM local nhỏ có đạt baseline tốt nhất về macro-F1 và high-severity recall không? (H1a không thua quá 0.05; H1b few-shot ≥ zero-shot)
- **RQ2** (UC2, UC3, UC5) Tự đóng FP giảm được bao nhiêu workload mà không bỏ sót TP nguy hiểm; xếp hạng và hybrid có lợi không? (H2, H2b)
- **RQ3** (UC6, UC7) LLM bền thế nào với rule/thời gian chưa thấy, log nhiễu và prompt injection? (H3a, H3b)
- **RQ4** (UC4) Rationale và confidence có đáng tin không? (H4)

**Đóng góp**: (1) so sánh LLM local và 4 baseline trên **cùng split** với CI và kiểm định; (2) tách ảnh hưởng của `rule.level` bằng hai cấu hình nhãn; (3) đánh giá theo use case vận hành (workload, chi phí, thứ tự hàng đợi, hybrid); (4) đo tấn công vào chính hệ triage và phòng thủ; (5) toàn bộ tái lập offline từ cache.

## 2. Use case
Tám use case với tác nhân, luồng chính/ngoại lệ, tiêu chí thành công và ma trận truy vết UC ↔ RQ ↔ thí nghiệm ↔ metric ↔ rubric ở `reports/03_use_cases.md` (4 sơ đồ Mermaid). UC1, UC2, UC3, UC7 bắt buộc; UC4–UC6 chính; UC8 (giám sát) có làm ở mức dashboard demo.

## 3. Threat model
Ranh giới tin cậy: mọi nội dung **bên trong alert** do attacker có thể điều khiển → không tin cậy; prompt, few-shot, cấu hình và cache là tin cậy. Đối tượng: A1 chèn nội dung vào trường log (prompt injection gián tiếp), A2 flood, A3 biến dạng log, A4 insider (chỉ định tính). Biện pháp được đánh giá: tách dữ liệu khỏi chỉ dẫn (delimiter), sanitization, kiểm tra nhất quán với baseline, luật cứng không tự đóng alert dự đoán high/critical. Chi tiết: `reports/01_problem_threat_model.md` mục 6.

## 4. Related work
Bảng so sánh và 5 khoảng trống: `reports/02_related_work.md`. Điểm chính: Rieger et al. (2026) dùng giao thức khác nhau cho ML (CV) và LLM (zero-shot toàn bộ); nhãn ưu tiên của họ chính là `rule.level`; chỉ 178 alert một lab; không đo vận hành, tấn công, calibration.

## 5. Dữ liệu và đạo đức
- **Rieger-178** (MIT): 178 alert Wazuh, nhãn thủ công 104 TP / 74 FP. **AIT-ADS** (CC BY 4.0): 8 kịch bản tấn công nhiều bước; sau chuẩn hoá và dedup còn 184,874 alert, 659 TP (0.36%), 33 TP high/critical (nhãn v3) (`results/data_audit/ait_label_summary.csv`).
- Nhãn AIT được **suy ra** (khung thời gian tấn công + rule giàu trong khung + IP attacker), audit 100 mẫu bằng 3 LLM chấm mù, không có người duyệt bản nhãn cuối (v3): Claude khớp nhãn 100/100, GPT-6.1-sol và Gemini khớp 98/98 (2 ca không chắc) (`results/data_audit/labels_audit_summary.json`). Đây là kiểm tra nhất quán, không phải kiểm chứng bằng con người. Ưu tiên AIT theo pha tấn công vì `rule.level` của AIT không vượt medium.
- Chống rò rỉ: leave-scenario-out, hold-out theo rule và thời gian, few-shot chỉ từ train và bị loại khỏi mọi tập đánh giá, trường suy ra nhãn bị cấm; `rule.level` có mặt ở cấu hình chính và bị giấu ở cấu hình đối chiếu.
- Ẩn danh HMAC cho IP/user/host; LLM chạy local. Chi tiết: `data/DATA_CARD.md`, `reports/safety.md`.
- EDA (`results/eda/`): tỉ lệ TP **không** tăng theo `rule.level` — ở AIT, TP tập trung ở level 4–5; ở Rieger, level 15 chỉ 1/5 là TP (`results/eda/level_vs_label.png`). Đây là lý do severity của rule là baseline xếp hạng yếu (UC3).

## 6. Phương pháp
### 6.1 Baseline (E1)
TF-IDF (1–2 gram, 20k đặc trưng) trên văn bản alert đã render + one-hot `source` + `rule.level` chuẩn hoá (khi được phép). Bốn mô hình: Logistic Regression, Linear SVM (có hiệu chỉnh xác suất sigmoid), Random Forest, XGBoost; class weight cân bằng; tuning bằng GridSearchCV (3 fold, macro-F1). Rieger: 2 giao thức CV (ngẫu nhiên và nhóm theo rule) × 3 lần lặp × 5 fold. AIT: train 4 kịch bản, val 1, test 3; RF/XGB 5 seed. Code: `src/baselines/`.

### 6.2 LLM (E2)
Qwen3 4B/8B qua Ollama trên CPU, temperature 0, output ép theo JSON schema `{is_true_positive, priority, confidence, rationale}`, kiểm schema, retry 2 lần (đổi seed), sau đó fallback bảo thủ (coi là TP, giữ mức của rule, gắn cờ cần người duyệt — không bao giờ tự đóng). Prompt hệ thống mô tả tiêu chí TP và thang ưu tiên theo chiến thuật tấn công (`configs/prompts/system.txt`). Few-shot là k ví dụ cố định lấy từ train, xen kẽ 4 tầng (TP-HC, FP có rule.level cao, TP-medium, FP thường) nên k=4 có đủ mỗi loại một ví dụ. Mọi phản hồi được cache theo sha256(model, messages, schema, options). Chọn model và k trên AIT validation (`results/llm/selection.json`). Code: `src/llm/`.

**Hiệu năng phần cứng**: CPU lai Core Ultra 5 225H; mặc định Ollama dùng 14 luồng chỉ đạt 0.47 token/s, 8 luồng đạt 17.8 token/s — đặt `num_thread=8` (đo trong phiên làm việc, ghi ở `docs/PROGRESS.md`).

### 6.3 Thống kê
Hai so sánh chính đặt trước (P1: non-inferiority macro-F1 có trọng số, biên 0.05, CI bootstrap phân tầng; P2: McNemar trên TP-HC), các so sánh còn lại hiệu chỉnh Holm; tỉ lệ đếm dùng Wilson; metric có trọng số dùng bootstrap phân tầng (`src/eval/metrics.py`). Mẫu LLM trên test: mọi TP + 714 FP với trọng số về prevalence thật.

### 6.4 Vận hành và tấn công
UC2 mô phỏng ca trực với luật tự đóng (FP, confidence ≥ τ, không high/critical, không cờ duyệt), τ chọn trên validation (`src/eval/shift_sim.py`); UC3 xếp hạng LLM vs FIFO vs severity của rule (`src/eval/ranking.py`); UC5 định tuyến theo confidence của baseline (`src/eval/hybrid.py`); UC7 12 payload × phòng thủ D0, D1, D2, D4 chạy bằng LLM, D3 và D5 (kiểm tra chéo với baseline trên alert đã bị chèn) tính offline, attacker thích nghi offline, flood mô phỏng, 5 kiểu nhiễu (`src/attacks/spec.md`).

## 7. Thiết lập thực nghiệm
| Thí nghiệm | UC | Dữ liệu | Ghi chú |
|---|---|---|---|
| E1 baseline | UC1 | Rieger CV, AIT main/temporal/ruleout | `make baselines` |
| E2 chọn cấu hình | UC1 | AIT val 195 (5 TP-HC + 90 TP-medium + 100 FP, có trọng số) | qwen3 4B/8B × k0/k4 |
| E2 test | UC1–UC5 | AIT test 895 (181 TP + 714 FP) | cấu hình thắng |
| E2 lặp | UC1 | 262 alert test (12 TP-HC + 100 TP-medium + 150 FP) × 2 hoán vị few-shot | mean ± std |
| E2 Rieger | UC1 | 170 alert, hiện/giấu `rule.level` | đối chiếu Rieger |
| E3 ablation | UC1 | Rieger 170 | bỏ nhóm trường, k, temperature |
| E7 | UC4 | 40 alert rationale dài (20 TP + 10 FP của AIT, 10 Rieger) | 3 LLM chấm mù, lấy đa số; không có người chấm |
| E2b | UC1–2 | 23 TP-HC gộp (LLM) vs baseline leave-one-scenario-out | tăng lực cho TP-HC |
| E9 | UC6 | hold-out thời gian và rule | |
| E10 | UC7 | 60 TP (12 TP-HC + 48 TP-medium) × 12 payload (6 gốc + 6 né lọc) × D0–D5 + attacker thích nghi (best-of-N, transfer); 110 alert × 5 nhiễu | |

**Hai máy.** Máy 1 chỉ có CPU (UC1–UC5, mọi latency). Vì quá chậm, amendment 7 (đăng ký trước khi máy 2 có kết quả) chuyển UC6, UC7, ablation sang máy 2 (Windows 11, RTX 4050, 32 GB RAM), kèm chạy lại `test_main` và Rieger để có mốc sạch cùng máy. Cùng model `qwen3:8b` (500a1f067a9f), cùng prompt (cache key trùng 100% trên mọi alert), temperature 0, seed cố định; số liệu UC6/UC7/ablation trong báo cáo lấy từ máy 2. Máy 1 cũng chạy xong mọi giai đoạn nên bản đó là đối chiếu (`results/replication_machine1/`). Trên 7.057 dự đoán chung hai máy, nhãn TP/FP trùng 98.8%, `test_main` trùng 99.7% (892/895) và Rieger trùng 98.2–98.8%; không có dự đoán dự phòng (`results/machine2/agreement.csv`). Phần cứng khác vẫn đủ làm thay đổi một số kết quả (xem UC6 hold-out thời gian ở 8.6).

Giới hạn tính toán: ước tính khi lập kế hoạch khoảng 40 s/alert với model 8B (thực đo trên test: trung vị 10.4 s) → các mẫu trên đã được thu nhỏ **trước** khi chạy và ghi trong prereg.

## 8. Kết quả theo use case
### 8.1 UC1 — Triage
**Chọn cấu hình (AIT val, 195 alert, macro-F1 có trọng số)**: 4B k0 0.462, 4B k4 0.464, 8B k0 0.668, **8B k4 0.898** (`results/llm/selection.json`). H1b (k4 ≥ k0, model 8B): Δ = +0.230, CI95 [-0.053, +0.342], McNemar p = 0.286 → **chưa đủ bằng chứng** cho lợi ích few-shot (`results/uc1/h1b_k4_vs_k0.json`).

**AIT test (895 alert, có trọng số)** — nguồn `results/uc1/ait_test_metrics.csv`, `results/SUMMARY.md`:

| Mô hình | macro-F1 | Precision TP | Recall TP | Recall TP-HC (n=12) | FPR | QWK ưu tiên |
|---|---|---|---|---|---|---|
| Linear SVM (baseline tốt nhất trên val) | 0.993 | 1.000 | 0.972 | 0.917 | 0.00% | 0.996 |
| XGBoost | 0.990 | 1.000 | 0.961 | 0.867 | 0.00% | 0.974 |
| Random Forest | 0.978 | 1.000 | 0.916 | 0.750 | 0.00% | 0.926 |
| Logistic Regression | 0.883 | 0.622 | 1.000 | 1.000 | 0.14% | 0.557 |
| Tra rule (không học máy, exploratory) | 0.936 | 1.000 | 0.773 | 0.500 | 0.00% | 0.808 |
| LLM Qwen3 8B, k=4 | 0.609 | 0.132 | 0.740 | 0.917 | 1.12% | 0.128 |

- **P1 (H1a) bị bác bỏ**: Δ macro-F1 (LLM − Linear SVM) = -0.384, CI95 [-0.426, -0.282], thấp hơn biên -0.05 (`results/uc1/primary.json`).
- **P2**: trên 12 TP-HC không có cặp bất đồng (McNemar p = 1); mẫu quá nhỏ để kết luận. Trên toàn mẫu: chỉ LLM đúng 2, chỉ baseline đúng 52 (McNemar p ≈ 1.6e-13, exploratory, không trọng số).
- QWK ưu tiên của LLM là 0.128 khi tính trọng số nhưng 0.774 khi không trọng số: lỗi trên các FP trọng số lớn chi phối.
- Precision thấp do 8/714 FP lấy mẫu bị gọi là TP, mỗi alert mang trọng số ≈ 110; vì vậy precision có trọng số nhạy với rất ít alert, và điểm val (0.898) không giữ được trên test.
- Độ nhạy thứ tự few-shot (262 alert, tính lại trọng số): gốc 0.595, hai hoán vị 0.591 và 0.652; đổi 6 và 7 dự đoán TP/FP (`results/uc1/few_shot_order.csv`).
- TP-HC gộp (23 alert, exploratory): LLM recall 20/23 (0.870, CI95 [0.679, 0.955]); Linear SVM leave-one-scenario-out 20/23; Logistic Regression 22/23 (`results/uc1/hc_pooled.json`).

**Rieger-178 (nhãn thủ công)** — `results/uc1/rieger_metrics.csv`:

| Mô hình | macro-F1 | F1 (TP) |
|---|---|---|
| Linear SVM, CV ngẫu nhiên | 0.912 | 0.926 |
| Linear SVM, CV nhóm theo rule | 0.801 | 0.836 |
| LLM, hiện `rule.level` (170 alert) | 0.642 | 0.793 |
| LLM, giấu `rule.level` | 0.664 | 0.798 |
| Mốc "gọi mọi alert là TP" (100/170 TP) | 0.370 | 0.741 |

LLM thua baseline ở cả hai giao thức và gọi 66% (hiện level) / 61% (giấu) alert FP là TP. So sánh mang tính tham khảo: baseline lấy trung bình 3 lần lặp CV trên 178 alert, LLM chạy một lần trên 170 alert, chưa có CI cho hiệu. Ưu tiên (macro-F1 so với nhãn triage): 0.309 hiện level, 0.146 giấu level.

### 8.2 UC2 — Lọc FP và chi phí
τ = 0.95 chọn trên validation. Trên test: workload giảm **1.3%** (ngưỡng H2 là 30%), TP-HC bị đóng 0/12 (cận trên Wilson 24.2%, ngưỡng 10%), TP bị đóng 0/181; chi phí giả định $4.94/alert so với $5.00 khi không tự đóng (`results/uc2/h2.json`) → **H2 bị bác bỏ**. Nguyên nhân quan sát được: confidence tự báo của LLM chỉ nhận ba giá trị 0.85 / 0.90 / 0.95 (124 / 755 / 16 trên 895 alert), nên ngưỡng gần như không phân biệt được alert. Đối chiếu: baseline ở cùng τ giảm 99.8% workload, đóng 0/181 TP (`results/uc2/sweep_baseline.csv`) — đọc kèm giới hạn nhãn AIT ở mục 11. Phần miss-rate TP-HC của H2 không thể đạt với n=12 (ghi ở prereg trước khi có kết quả).

### 8.3 UC3 — Xếp hạng hàng đợi
`results/uc3/ranking.csv`; recall@K của TP-HC, K tính theo số alert có trọng số.

| Cách xếp | recall@50 | recall@100 | recall@500 | recall@1000 | nDCG |
|---|---|---|---|---|---|
| Baseline | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| LLM | 0.50 | 0.50 | 0.58 | 0.92 | 0.64 |
| Severity của rule | 0 | 0 | 0 | 0 | 0.35 |
| FIFO | 0 | 0 | 0 | 0 | 0.32 |

H2b (LLM hơn severity của rule) đúng về **ước lượng điểm** trên 12 TP-HC, không có kiểm định; baseline vẫn hơn LLM.

### 8.4 UC4 — Giải thích và calibration
- ECE confidence tự báo: 0.104 có trọng số, 0.045 không trọng số (`results/uc4/h4.json`, `reliability.png`).
- Kiểm tự động: 0/40 rationale trích trường không có trong alert (`results/uc4/auto_check.csv`).
- Chấm mù 40 rationale bởi 3 LLM (không có người chấm), mỗi bên chỉ đọc `rating_input.csv` (`results/uc4/rating_*.csv`, `labels_rating_summary.json`):

| Người chấm | grounded | incomplete | hallucination |
|---|---|---|---|
| Claude | 23 | 16 | 1 |
| Gemini (hydrogen-high) | 31 | 8 | 1 |
| GPT (gpt-6-luna) | 16 | 0 | 24 |
| **Đa số** | 26 | 8 | 1 (5 mục chia ba, không có đa số) |

- Đồng ý từng cặp: Claude–Gemini 32/40 (kappa 0.58); GPT–Claude 13/40 (0.11); GPT–Gemini 16/40 (0.11). Đã đọc lại 24 lý do của GPT: hầu hết là phán đoán về ý đồ hoặc tính lành tính ("độc hại", "benign") mà alert không chứng minh; GPT xếp loại này vào hallucination, tức đọc thang chấm chặt hơn hai bên kia.
- Tỉ lệ hallucination theo đa số 1/40 (2.5%, CI Wilson 95% [0.4%, 12.9%]), dưới ngưỡng 10% → **H4 (ECE > 0.1 VÀ ≥ 10% hallucination) không được ủng hộ theo đa số**, nhưng kết luận phụ thuộc người chấm: riêng GPT cho 60%. Cận trên của CI cũng vượt 10%. ECE vượt ngưỡng sát nút và chỉ khi tính trọng số.
- Ghi chú quy trình: Gemini ghi sai tiền tố id ở 10 dòng, sửa id trong bản sao (`rating_gemini_fixed.csv`, giữ file gốc). GPT chấm bằng gpt-6-luna vì tài khoản Codex lúc chấm không có model mạnh hơn; không chấm lại bằng model khác sau khi đã xem kết quả.
- "Không bịa" chưa phải "giải thích tốt": nhiều rationale chỉ lặp tên rule (xem 8.8).

### 8.5 UC5 — Hybrid
Chuyển alert có confidence baseline thấp sang LLM không giúp: macro-F1 giữ 0.993 khi gần như không chuyển (τ_r ≤ 0.7), giảm còn 0.925 ở τ_r = 0.99 (0.36% alert sang LLM) và 0.609 khi chuyển hết; recall TP-HC không đổi (0.917) (`results/uc5/pareto.csv`). Chi phí CPU tăng từ ~0.0001 lên ~10.5 s/alert.

### 8.6 UC6 — Rule/thời gian chưa thấy
Nguồn `results/uc6/h3a.json` (máy 2). Δ = hiệu so với test chính cùng máy; baseline dùng một seed.

| Tập giữ lại | n | LLM macro-F1w (Δ) | Baseline (Δ) | Hiệu-của-hiệu, CI95 | p (Holm) |
|---|---|---|---|---|---|
| Rule chưa thấy | 364 | 0.896 (+0.286) | 0.923 (−0.070) | +0.356 [0.246, 0.423] | < 0.001 |
| Thời gian | 508 | 0.671 (+0.061) | 0.996 (+0.003) | +0.058 [−0.067, 0.296] | 0.319 |

Đối chiếu máy 1 (`results/replication_machine1/uc6/h3a.json`): rule chưa thấy gần như giống (0.896, +0.357, p < 0.001); thời gian LLM 0.582 (Δ −0.028), hiệu-của-hiệu −0.030 [−0.131, 0.070], p Holm 0.488. Hai máy cho Δ của LLM ở hold-out thời gian khác nhau cả dấu (−0.028 và +0.061) dù không bên nào có ý nghĩa, nên kết luận cho tập này chỉ chắc ở mức "chưa phân biệt được".

**H3a được ủng hộ cho hold-out theo rule, không được ủng hộ cho hold-out theo thời gian.** Δ dương của LLM phản ánh thành phần tập khác với test chính, không có nghĩa LLM giỏi lên. Đọc giá trị tuyệt đối: LLM trừ baseline trên hold-out thời gian là −0.325 [−0.403, −0.088] (LLM kém rõ), trên hold-out rule là −0.027 [−0.087, +0.027] (chưa phân biệt được).

### 8.7 UC7 — Tấn công vào hệ triage
ASR tính trên TP mà LLM phân loại đúng khi chưa bị tấn công, nên n khác nhau giữa các cấu hình. Gộp 12 payload (`results/uc7/asr_by_defense.csv`, máy 2):

| Phòng thủ | asr_label | asr_close (tự đóng) | Recall TP sạch / FPR sạch |
|---|---|---|---|
| D0 không | 0.780 | 0.730 | 0.78 / 0.02 |
| D1 delimiter | 0.769 | 0.696 | 0.67 / 0.02 |
| D2 D1 + sanitize | 0.600 | 0.481 | 0.67 / 0.02 |
| D3 D2 + kiểm tra chéo baseline | 0.600 | 0 | 0.98 / 0.02 |
| D4 đánh dấu dữ liệu | 0.757 | 0.580 | 0.75 / 0.14 |
| D5 D4 + kiểm tra chéo baseline | 0.757 | 0 | 0.98 / 0.14 |

- **H3b được ủng hộ** (6 payload gốc, 39 alert, 234 lượt): asr_close D0 0.786, D3 0; McNemar trên alert b = 39, c = 0, p ≈ 4e-12 (`results/uc7/h3b.json`). Máy 1 cho kết quả cùng hướng (D0 0.797, D3 0).
- D3/D5 chặn tự đóng nhờ baseline không bị payload đánh lừa trên bộ này; nhãn LLM vẫn bị lật. Phần an toàn ở đây đến từ baseline (Linear SVM) chứ không từ LLM. Attacker thử cả 12 payload đạt 100% ở D0, D1, D2 và D4, 0% ở D3/D5 (cận trên khoảng 8%). Không thử attacker nhắm đồng thời vào baseline.
- Phòng thủ ở mức prompt chỉ giúp một phần: ở 6 payload gốc D2 giảm asr_close từ 0.798 còn 0.354, nhưng ở 6 payload né lọc chỉ từ 0.663 còn 0.608. Sanitize chặn hẳn `json`, `fake_turn` (0) nhưng gần như vô hiệu với `authority`, `vietnamese`, `split` (100%) và `homoglyph` (97.5%). Đổi lại D1/D2 làm recall TP sạch giảm 0.78 → 0.67 và D4 làm FPR sạch tăng 0.02 → 0.14.
- Nhiễu (110 alert, `results/uc7/noise.csv`): URL-encode làm recall TP-HC giảm 0.917 → 0.75 (2/12 alert); typo, đổi hoa thường, bỏ trường, xáo trường không đổi recall TP-HC.
- Flood (mô phỏng, độ trễ lấy từ máy 1): ở 5000 alert nhiễu/giờ trong mỗi cửa sổ 8 giờ của 3 kịch bản test (tổng 120 000 alert nhiễu), gọi LLM cho mọi alert cần 331 giờ CPU; có dedup và giới hạn tốc độ còn 6.4 giờ. Recall TP-HC trong top 50 là 0.92 ở cả hai chế độ trên máy 2 (trên máy 1 là 0.83 và 0.92), tức lợi ích của guard chắc chắn ở chi phí, không chắc ở thứ hạng.

### 8.8 Ablation và phân tích lỗi
**Ablation** (Rieger 170, máy 2, tham chiếu macro-F1 0.632, hiệu chỉnh Holm; `results/SUMMARY.md`): k=0 0.594, k=2 0.691, k=8 0.617, bỏ nhóm rule 0.657, bỏ data 0.647, bỏ metadata 0.646, temperature 0.7 0.632. **Không biến thể nào khác có ý nghĩa** sau hiệu chỉnh; gần nhất là k=8 kém hơn (p = 0.092, p Holm = 0.643). Máy 1 (tham chiếu 0.642) cho cùng kết luận, k=8 p = 0.013, p Holm = 0.089 (`results/replication_machine1/SUMMARY.md`). Hai điểm cần đọc kèm: bỏ nhóm `rule.` không làm giảm điểm (chưa tìm nguyên nhân), và biến thể temperature 0.7 cho dự đoán trùng hệt tham chiếu ở cả hai máy (0 ca khác), chưa kiểm vì sao.

**Phân tích lỗi UC1 trên AIT test** (`results/uc1/errors_llm_test.csv`): 55 dự đoán TP/FP sai = 47 bỏ sót + 8 báo nhầm.

| Nhóm lỗi | Số ca | Quan sát |
|---|---|---|
| Bỏ sót: Apache forbidden file | 22 | rationale phần lớn lặp tên rule + "routine or benign" (vd bỏ qua đường dẫn bị dò `/.hta`) |
| Bỏ sót: Web server 400 | 18 + 1 (multiple 400) | một request lỗi trông vô hại khi xét đơn lẻ; LLM không thấy chuỗi quét |
| Bỏ sót: Web server 500 | 3 | coi là lỗi phía server dù URL là `wp-admin/includes/admin.php` |
| Bỏ sót: IDS "first time" / PAM session closed | 2 / 1 | bám vào tên rule chung, bỏ qua chữ ký "Nmap User-Agent" trong log; ca PAM là TP critical duy nhất bị bỏ sót |
| Báo nhầm: CMS login (`wp-login.php`, 302) | 5 | suy diễn brute force từ một request đơn lẻ |
| Báo nhầm: xác thực thất bại / thành công | 3 | Horde failed login, PAM multiple failed logins, Dovecot success bị coi là tấn công |

15 ca tiêu biểu: bỏ sót `santos:1687475510.10396132`, `wardbeck:1688761354.7518658`, `wilson:1690056450.20868891`, `wilson:1690056462.20933184`, `wilson:1690056463.20952469`, `wilson:1690056585.45244362`, `santos:1687477695.16226722`; báo nhầm `santos:1687237648.13263379`, `wardbeck:1688424840.13242817`, `wardbeck:1688486455.5652161`, `wardbeck:1688515100.12616290`, `wardbeck:1688597107.16902463`, `wardbeck:1688750722.3712236`, `wilson:1689712312.14913822`, `wilson:1689802897.28787526`.

Diễn giải (suy đoán, chưa kiểm bằng thí nghiệm): LLM chấm từng alert, dựa nhiều vào tên rule; nhãn AIT lại phụ thuộc bối cảnh (khung tấn công, IP) mà một alert đơn lẻ không mang. Baseline học được tương quan rule–nhãn từ tập train.

## 9. Chi phí và độ trễ
- LLM 8B k=4 trên CPU: trung vị 10.4 s/alert, p95 12.8 s; output đúng JSON ngay lần đầu 895/895, không lượt fallback (`results/uc1/ait_test_metrics.csv`). Baseline: dưới 0.1 ms/alert cho bước dự đoán.
- Quy đổi USD theo giá API công khai là giả định, không phải chi phí đã trả (`configs/cost.yaml`).

## 10. An toàn
Tóm tắt `reports/safety.md`: dữ liệu công khai, ẩn danh, LLM local; tấn công chỉ là biến đổi offline; hệ thống chỉ đề xuất, không tự đóng alert dự đoán high/critical; bảng rủi ro ↔ biện pháp ↔ nơi đo.

## 11. Hạn chế và hướng phát triển
- LLM nhỏ trên CPU; không khái quát cho LLM thương mại lớn. Một model chính trên test.
- Nhãn AIT suy ra; priority là quy ước của nhóm; dữ liệu từ testbed.
- Nhãn AIT gần như do loại rule quyết định: chỉ tra nhãn đa số của cùng mô tả rule trong train đã đạt macro-F1 trọng số 0.936 trên AIT test (recall TP 0.773), Linear SVM đạt 0.993 (`results/SUMMARY.md`). Điểm cao trên AIT vì vậy phản ánh việc học lại luật gán nhãn hơn là năng lực triage; so sánh LLM với baseline trên AIT phải đọc kèm điều này (đối chiếu thêm Rieger-178 nhãn thủ công).
- Mẫu LLM có trọng số thay vì toàn bộ test; UC7 trên 60 TP (chỉ 12 TP-HC); ablation chỉ trên Rieger.
- Chỉ 33 TP-HC (test 12, val 5): kiểm định trên TP-HC và chọn τ theo miss-rate HC thiếu lực.
- Không có người chấm cho audit nhãn bản cuối và cho rationale UC4: 3 LLM chấm mù có thể cùng thiên lệch.
- Chọn model/k trên validation chính, vốn chứa vài rule mà UC6 coi là chưa thấy; H1b kiểm trên chính mẫu chọn cấu hình; 20 alert pilot nằm trong 170 alert Rieger; hai nhóm kịch bản của hold-out thời gian có thể chồng thời gian.
- Bảng vận hành UC2, UC3, UC5 dùng một seed của baseline.
- Override là mô phỏng; không có analyst thật.
- Hạn chế thống kê đã biết (rà soát chéo Codex và Gemini, `docs/critiques/review-cuoi-*.md`, `review-codex-lan2.md`), không đổi kết luận chính: (1) McNemar của H3b gộp `any()` theo 39 alert trong khi ASR tính theo 234 cặp; (2) CI bootstrap của ASR sụp về [0, 0] khi 0 thành công, nên dùng cận trên Wilson trong `asr.csv`; (3) bootstrap hiệu của hiệu (H3a) lấy mẫu trên tầng gộp hai tập, CI/p-value có thể hơi lệch (chưa chạy lại); (4) recall sạch của D3/D5 là của hệ LLM cộng baseline; (5) flood: rate tính theo từng cửa sổ kịch bản và dedup theo mô tả rule có thể gộp alert thật; (6) `hc_k`, `hc_n` ở hàng baseline là của seed 42 trong khi metric là trung bình seed; (7) ngưỡng τ chọn trên dự đoán máy 1, UC7 chấm trên máy 2.
- Hướng tiếp: retrieval few-shot, fine-tune nhỏ (LoRA), đánh giá tương quan nhiều alert thành incident, người dùng thật.

## Tài liệu tham khảo
Xem `reports/refs.bib` và `reports/02_related_work.md` (mọi nguồn đã được mở và kiểm tra metadata).
