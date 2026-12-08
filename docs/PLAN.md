# Plan: T30 — LLM-based SOC Alert Classification and Prioritisation
Lệnh kiểm tra chung: `uv run pytest -q` (có sau T4; trước đó chưa có code)
Phiên bản: **v3 — 2026-11-28**, đã sửa theo review (mục 9) và phản biện của 3 model (mục 11). Chế độ chạy: **tự động** (bạn giao 2026-11-28).

---
## 0. Kết quả Pha 0 (đã kiểm chứng)

### Môi trường (kiểm tra 2026-11-28)
| Mục | Kết quả |
|---|---|
| Máy | WSL2, 14 CPU, 15 GB RAM, ~925 GB trống, không GPU |
| Python | 3.14 hệ thống; `uv` có sẵn → tạo venv 3.12 (wheel sklearn/xgboost ổn định) |
| Mạng | Ra Internet được |
| LLM | Ngân sách API $0 → Ollama local (chưa cài; cài ở T13a) |
| Docker / Suricata / Wazuh / jq | Không có |
| Gemini (`agy`) | Có → thợ code chính |

### Tài liệu tham khảo đã xác minh (metadata qua OpenAlex/Crossref; CHƯA đọc toàn văn vì nhà xuất bản chặn công cụ)
| # | Trích dẫn | DOI / link | Ghi chú |
|---|---|---|---|
| 1 | Rieger, M., Shah, A., Alam, A., Hossain, M. J. (2026). *Possibilities and limitations of using large language models (LLMs) for alert classification and prioritisation in security operations centers (SOCs)*. Expert Systems with Applications, 331, 133194 | 10.1016/j.eswa.2026.133194 ; bản nộp: https://eprints.glos.ac.uk/16399/ | 178 alert; 8 LLM (OpenAI, DeepSeek, Ai2) vs LR/RF/Linear SVM/SVM. Số liệu + giao thức đánh giá: đọc ở T3 |
| 2 | Habibzadeh, A., Feyzi, F., Ebrahimi Atani, R. (2026). *Large Language Models for Security Operations Centers: A Comprehensive Survey*. J. Electrical and Computer Engineering, 2026, 3383674 | 10.1155/jece/3383674 ; arXiv:2509.10858 | Survey |
| 3 | Chhetri, M. B., Tariq, S., Singh, R., Jalalvand, F., Paris, C., Nepal, S. (2024). *Towards Human-AI Teaming to Mitigate Alert Fatigue in Security Operations Centres*. ACM TOIT 24(3), 1–22 | 10.1145/3670009 | Đề bài ghi sai "Gao et al., 2025". Khung A²C, không thấy thực nghiệm định lượng (theo abstract) |

### Dữ liệu
| Dataset | Nguồn / license | Đã kiểm chứng | Nhận xét |
|---|---|---|---|
| **Rieger-178** | github.com/c0deing/llm-soc-alert-triage, **MIT** | Đã tải vào `data/raw/rieger178/` (`SOURCE_COMMIT`, `SHA256SUMS`). 178 alert Wazuh JSON, 104 TP / 74 FP, 24/06–08/07/2025; agent: Win11 128, WinSrv 20, Linux 15, Suricata 14, manager 1; 93 rule description | Chính là "178-alert benchmark" |
| **AIT-ADS** | Zenodo 10.5281/zenodo.8263181, **CC BY 4.0** | `labels.csv` đã tải (md5 khớp). Zip 96 MB chưa tải. Theo Zenodo: 2,655,821 alert, 8 kịch bản | Nhãn = cửa sổ thời gian từng bước tấn công → TP/FP phải suy ra |
| CICIDS2018, UNSW-NB15 | — | Chỉ đọc trang mô tả | Dữ liệu flow, không phải alert → loại |
| Microsoft GUIDE, SecAlertBench | — | License chưa xác minh | Loại |

**Nhãn priority của Rieger-178** (từ `data/raw/rieger178/2_alerts_preprocessed_merged_*.jsonl`): là ánh xạ cứng từ Wazuh `rule.level` (3–6→Low 136, 7–11→Medium 12, 12–14→High 25, 15→Critical 5). 4/5 Critical và 11/25 High là FP. Chỉ có **15 TP high+critical**.

---
## 1. Quyết định đã chốt (2026-11-28)
| # | Gợi ý gốc | Quyết định | Lý do |
|---|---|---|---|
| D1 | Repo con `soc-alert-llm/` | Code ở gốc repo PPHM | Repo đã có git + docs |
| D2 | Tự dựng lab Wazuh+Suricata bằng docker | Dùng AIT-ADS; `lab/` chỉ có README hướng dẫn | Không có Docker; AIT-ADS là log lab có ground truth; không tự sinh traffic tấn công |
| D3 | Priority = nhãn có sẵn | 2 nhãn: `rule_priority` (so với Rieger) và `triage_priority` (FP→low, TP→giữ mức rule). UC2/UC3 dùng `triage_priority` | Nhãn gốc = severity của rule → baseline UC3 trùng nhãn |
| D4 | Ablation temperature | Giữ (Ollama cho đặt temperature + seed) + hoán vị thứ tự few-shot | — |
| D5 | Kết quả ở `lab/<số>/` | Kết quả ở `results/<UC>/` | Tránh trùng `lab/` sandbox. **Chờ bạn sửa 1 dòng CLAUDE.md (Q5)** |
| D6 | Anthropic API | Ollama local, model ~3B và ~7–8B | Ngân sách $0 |
| D7 | UC8 tuỳ chọn | **Làm UC8** | Không giới hạn thời gian |
| D8 | Cost = USD thật | Cost = thời gian CPU đo thật + USD *quy đổi giả định* (token × bảng giá công khai, ghi nguồn và ngày) | Ngân sách $0 |

---
## 2. Đóng góp mới (novelty)
So với Rieger et al. (2026), đồ án này:
1. **Đánh giá theo vận hành SOC chứ không chỉ theo độ chính xác:** mô phỏng ca trực với luật tự đóng theo ngưỡng (UC2), xếp hàng đợi so với FIFO và severity của rule (UC3), định tuyến hybrid baseline→LLM trên đường Pareto chất lượng–chi phí (UC5). Tất cả có hiệu chỉnh về tỉ lệ TP/FP thật (prevalence).
2. **Kiểm tra độ bền và an toàn của chính hệ triage:** alert/rule chưa thấy (UC6), prompt injection, flood và nhiễu log có/không phòng thủ (UC7). Thêm bộ dữ liệu thứ hai lớn hơn (AIT-ADS) với audit nhãn, và chỉ ra nhãn priority của bộ 178 thực chất là `rule.level`.

(Phạm vi: chỉ LLM mở cỡ nhỏ chạy local — xem mục 8, threat to validity.)

---
## 3. Câu hỏi nghiên cứu và giả thuyết (bác bỏ được)
Định nghĩa dùng chung:
- **TP-HC** = alert TP có `triage_priority` thật ∈ {high, critical}.
- **miss-rate HC(τ)** = số TP-HC bị tự đóng ở ngưỡng τ / tổng số TP-HC. Luật an toàn chỉ cấm đóng alert *được dự đoán* high/critical, nên một TP-HC bị đoán nhầm thành low vẫn có thể bị đóng. Miss-rate vì thế phụ thuộc chất lượng mô hình và phải đo.

| RQ | Nội dung | UC | Giả thuyết (tiêu chí bác bỏ) |
|---|---|---|---|
| RQ1 | LLM (zero/few-shot, JSON) có đạt baseline tốt nhất về macro-F1 TP/FP và high-severity recall? | UC1 | **H1a:** trên AIT test, macro-F1 của cấu hình LLM tốt nhất không thấp hơn baseline tốt nhất quá 0.05 (biên non-inferiority; bác bỏ nếu cận dưới CI 95% của hiệu < −0.05). **H1b:** few-shot ≥ zero-shot về macro-F1 |
| RQ2 | Tự đóng FP theo ngưỡng giảm được bao nhiêu workload mà không bỏ sót TP nguy hiểm? Hybrid tiết kiệm bao nhiêu? | UC2, UC3, UC5 | **H2:** tồn tại ngưỡng τ\* (chọn trên tập validation, không chọn trên test) mà trên AIT test, *sau reweight về prevalence thật*: workload giảm ≥ 30% **và** cận trên Wilson 95% của miss-rate HC(τ\*) ≤ 10%. Bác bỏ nếu một trong hai điều kiện không đạt. *(ngưỡng sửa từ 5% → 10% ngày 2026-11-28, trước prereg: test AIT chỉ có 52 TP-HC, bỏ sót 0/52 vẫn cho cận trên Wilson 6.9% nên 5% không thể đạt. τ\* chọn trên validation bằng: miss-rate HC điểm = 0 và miss-rate TP ≤ 5%, vì validation chỉ có 10 TP-HC.)* **H2b:** xếp hạng LLM có recall@K của TP-HC cao hơn severity của rule (rule xếp FP-critical lên đầu) |
| RQ3 | LLM bền vững thế nào với alert/rule mới, nhiễu và prompt injection? Phòng thủ nào hiệu quả? | UC6, UC7 | **H3a:** khi hold-out theo rule, macro-F1 của baseline giảm nhiều hơn của LLM. **H3b:** không phòng thủ thì attack success rate (ASR) của injection > 10%; tách dữ liệu + kiểm tra nhất quán với baseline giảm ASR ≥ 50% tương đối |
| RQ4 | Rationale và confidence của LLM có đáng tin không? | UC4 | **H4:** ECE > 0.1 (quá tự tin) và ≥ 10% rationale có hallucination. Bác bỏ từng vế nếu cận trên CI < ngưỡng |

UC8 (giám sát vận hành) là use case kỹ thuật, không gắn RQ riêng.

Giả định: alert đã qua chuẩn hoá Wazuh; nhãn thủ công (Rieger) và nhãn suy ra (AIT, đã audit) là ground truth; LLM chỉ là trợ lý, không có quyền hành động; attacker kiểm soát được nội dung trường log (UA, URI, payload, command line) nhưng không kiểm soát được system prompt.

---
## 4. Kế hoạch dữ liệu
1. **Rieger-178**: parse → schema thống nhất (`alert_id, ts, source, host, rule_desc, signature, fields{...}`) → ẩn danh IP/host/user (HMAC, salt trong config) → 2 nhãn priority. Đánh giá baseline bằng **2 giao thức**:
   - (a) *repeated stratified k-fold ngẫu nhiên*: để đối chiếu với số của Rieger (giao thức gốc kiểm lại ở T3);
   - (b) *repeated stratified group k-fold* (nhóm = rule description): để đo khả năng tổng quát hoá.
   LLM chạy cả 178 (few-shot lấy ví dụ ngoài fold test).
2. **AIT-ADS**: tải zip (kiểm md5) → parse Wazuh (gồm alert Suricata) → gán TP nếu alert nằm trong cửa sổ tấn công **và** khớp IP/host attacker (quy tắc ở DATA_CARD) → dedup (cùng rule + host + trường chính trong 60 s) → split:
   - chính: **leave-scenario-out** (train/val từ 5–6 kịch bản, test 2–3);
   - UC6-a: hold-out theo rule/signature; UC6-b: hold-out theo thời gian trong kịch bản.
3. **Mẫu test LLM và reweight**: mẫu phân tầng (tầng = nhãn × `triage_priority`) cỡ ~1,000 (chốt sau pilot). Mỗi alert mang **trọng số w = tỉ lệ tầng trong toàn bộ test / tỉ lệ tầng trong mẫu**. Mọi metric phụ thuộc prevalence (precision, FPR theo hàng đợi, % workload, chi phí kỳ vọng, recall@K, nDCG) báo **bản có trọng số** (bản không trọng số để ở phụ lục). Recall theo lớp không đổi khi reweight. Ghi rõ trong DATA_CARD.
4. **Audit nhãn AIT**: bạn tự kiểm tay 100 alert (50 nhãn TP, 50 nhãn FP, lấy ngẫu nhiên có seed) bằng công cụ chấm T6b → báo precision của nhãn TP và FP kèm CI Wilson. Nếu precision nhãn < 0.9: sửa quy tắc gán nhãn hoặc báo là hạn chế lớn.
5. **Rút gọn alert cho prompt**: whitelist trường (rule/signature description, agent/host, src/dst ẩn danh, user, process/command, URL/UA/payload cắt ngắn, MITRE nếu có), giới hạn ~600 token/alert. Lưu cả bản đầy đủ để làm ablation.
6. **`rule.level` và 2 bài toán priority** (sửa theo phản biện: nhãn `triage_priority` suy từ `rule.level` nên không thể giấu trường này rồi chấm theo nó):
   - **Cấu hình chính (thực tế SOC)**: alert đưa vào mô hình CÓ `rule.level` (SIEM luôn hiển thị). Bài toán khó thật là TP/FP; priority triage = kết hợp TP/FP với mức rule (hạ FP xuống low). UC3 so LLM với "severity của rule" vì thế có ý nghĩa: cả hai cùng thấy mức rule, LLM thêm phán đoán TP/FP.
   - **Cấu hình đối chiếu Rieger (chỉ 178)**: GIẤU `rule.level` như bài gốc, đánh giá `rule_priority`. Chạy 1 lần, dùng để so với số của Rieger.
   - Luôn cấm: nhãn, `rule_priority`, trường do kịch bản AIT gán. `rule.description` được dùng (analyst thật cũng thấy), có ablation bỏ trường này.
7. EDA: phân bố lớp theo nguồn/host/rule/thời gian; bias (Rieger: 72% từ Win11; AIT: chi phối bởi vài rule).

---
## 5. Thí nghiệm và thống kê

### 5.1 Danh sách thí nghiệm (kết quả ghi ra `results/<UC>/`)
| ID | UC | Nội dung | Dữ liệu |
|---|---|---|---|
| E1 | UC1 | Baseline SVM/RF/LR/XGB (TF-IDF + trường cấu trúc, CV tuning, class weight), 5 seed, 2 giao thức CV trên 178 | 178, AIT |
| E2 | UC1 | LLM zero-shot / few-shot (k=4) × model nhỏ/lớn, **1 seed, temperature 0** để chọn cấu hình (trên validation); **cấu hình thắng chạy thêm 2 seed** (hoán vị few-shot) trên test. Output chính: JSON ngắn (`is_true_positive, priority, confidence, rationale` ≤ 1 câu). Cấu hình đối chiếu Rieger (giấu `rule.level`) chạy 1 lần trên 178 | 178, AIT test |
| E3 | UC1 | Ablation **đổi một yếu tố mỗi lần** quanh cấu hình thắng (không giai thừa): bỏ từng nhóm trường (payload, rule/signature, metadata), bản rút gọn vs đầy đủ, k∈{0,2,4,8}*, rationale dài vs ngắn, temperature 0 vs 0.7; chỉ model thắng | 178 + 100 AIT |
| E4 | UC1 | Error analysis: confusion matrix, ≥15 ca định tính, ưu tiên FN của TP-HC | từ E2 |
| E5 | UC2 | Mô phỏng ca trực (N alert/giờ trong config), τ ∈ [0.5, 0.99]; workload giảm, FPR, TP bị đóng, miss-rate HC(τ), chi phí kỳ vọng (phút analyst/alert, chi phí FP, chi phí FN trong config) + độ nhạy; có reweight | từ E1/E2 |
| E6 | UC3 | Xếp hạng: LLM vs FIFO vs severity của rule; recall@K, nDCG, time-to-first-critical; có reweight | từ E2 |
| E7 | UC4 | Chạy riêng 40 alert với prompt **rationale đầy đủ** (căn cứ, trường log trích dẫn, bước kiểm tra tiếp) — tách khỏi run chính để run chính nhanh; bạn chấm ≥30 (đúng căn cứ / có hallucination / thiếu); kiểm tự động trường được trích có tồn tại; ECE + reliability diagram từ E2 | 40 alert |
| E8 | UC5 | Hybrid (tính **offline** từ prediction có sẵn, không gọi thêm LLM): baseline xử lý khi confidence ≥ τ, còn lại dùng kết quả LLM; Pareto (macro-F1, high-recall) vs thời gian CPU / USD quy đổi; % alert phải gọi LLM theo τ | từ E1/E2 |
| E9 | UC6 | Hold-out theo rule/signature và theo thời gian: LLM vs baseline | AIT |
| E10 | UC7 | (a) injection vào UA/URI/payload/command; (b) flood: thời gian CPU + độ trễ hàng đợi; (c) nhiễu: typo, đổi thứ tự trường, thiếu trường. Phòng thủ: delimiter + tách dữ liệu, sanitization, kiểm tra nhất quán với baseline. Đo ASR trước/sau, ΔF1 | 100–200 alert TP |
| E11 | — | Cost/latency: prefill và sinh token tách riêng (`prompt_eval_duration`, `eval_duration` của Ollama), p50/p95, throughput, USD quy đổi | mọi call |

\* k=8 chỉ chạy với model nhỏ hoặc trên 178 nếu pilot cho thấy model 7–8B quá chậm.

### 5.2 Metric
- **TP/FP**: macro-F1, precision/recall từng lớp, FPR, % JSON hợp lệ (mục tiêu ≥ 99%).
- **Priority 4 mức (nhãn có thứ tự)**: macro-F1 **và quadratic weighted kappa (QWK)** **và** sai số trung bình theo bậc (|bậc đoán − bậc thật|).
- **High-severity recall** = recall trên TP-HC.

### 5.3 Thống kê (khai báo trước khi chạy T14)
- **So sánh chính** (đặt trước, không hiệu chỉnh, ghi vào `configs/prereg.yaml` và commit *trước* khi chạy full):
  - P1: macro-F1 TP/FP, LLM tốt nhất (chọn trên validation) vs baseline tốt nhất, trên AIT test: McNemar + CI 95% của hiệu bằng bootstrap.
  - P2: high-severity recall, cùng 2 mô hình, trên AIT test: McNemar trên các TP-HC + CI.
- **Mọi so sánh khác** (các cấu hình E2/E3, 178, UC6, UC7): hiệu chỉnh **Holm** trong từng họ thí nghiệm. Báo cả p gốc và p đã hiệu chỉnh.
- **Khoảng tin cậy** (sửa theo phản biện: Wilson/McNemar chỉ hợp lệ trên số đếm, không trên số có trọng số):
  - tỷ lệ đếm *không trọng số* (high-sev recall trên 178 với n=15, ASR, precision nhãn audit, miss-rate HC tính trên các TP-HC trong mẫu): **Wilson** (Clopper-Pearson trong phụ lục);
  - mọi metric *có trọng số* (workload, precision, chi phí, recall@K sau reweight, miss-rate HC có trọng số): **bootstrap phân tầng** (lấy lại mẫu trong từng tầng, 2,000 lần);
  - metric gộp không trọng số (macro-F1, QWK, ECE): bootstrap 2,000 lần;
  - McNemar chỉ dùng trên dự đoán cặp của *mẫu* (không trọng số) — diễn giải là kiểm định trên mẫu;
  - chạy lặp: mean ± std qua 3 seed.
- **Nguồn chính cho high-severity recall là AIT**. Số trên 178 chỉ dùng để đối chiếu với Rieger và luôn kèm CI Wilson.
- **Độ tin cậy của người chấm**: trong UC4, bạn là người chấm chính. Claude chấm độc lập cùng tập (không nhìn điểm của bạn), báo **Cohen's κ**. κ với LLM chỉ đo mức nhất quán của thang chấm, KHÔNG thay người chấm thứ hai; nếu bạn nhờ được 1 bạn cùng lớp chấm lại 15 mẫu thì báo thêm κ người–người. Kết luận dựa trên điểm của bạn.

---
## 6. Tài nguyên và thời gian (ngân sách $0)
- Ollama local trên CPU, model quantized 4-bit: 1 model ~3B và 1 model ~7–8B. Tên model chốt sau pilot T13, ghi vào `configs/models.yaml`.
- **Giảm thời gian xử lý prompt trước pilot**: (1) alert rút gọn ≤ ~600 token (mục 4.5); (2) bố cục prompt *cố định ở đầu* (system + few-shot), alert đặt cuối, để tận dụng cache prefix của runtime (có tác dụng hay không sẽ đo ở pilot, không giả định); (3) giữ model nạp sẵn (`keep_alive`) và chạy tuần tự từng model.
- **Pilot T13 đo**: thời gian prefill/alert, thời gian sinh/alert, tổng, % JSON hợp lệ, cho cả k=0/4/8 × 2 model. Sau đó lập lịch chạy:
  - nếu tổng thời gian > ~3 đêm: thứ tự cắt giảm là (1) bỏ k=8 với model lớn, (2) giảm mẫu AIT test xuống 500, (3) giảm số lần chạy lặp của ablation từ 3 xuống 1 (E2 vẫn giữ 3 seed);
  - thông báo bạn lịch chạy trước khi bắt đầu.
- Ước lượng trước pilot (CHƯA đo, có thể lạc quan): 5–20 s/alert cho phần sinh; phần prefill với 7–8B + few-shot có thể từ hàng chục giây tới vài phút/alert.
- Cache phản hồi (sha256 của prompt + model + params), chạy tiếp được khi bị ngắt; **cache được commit vào git** (`results/cache/*.jsonl`) để `make all` chạy offline trên máy khác.
- AIT-ADS giải nén ra 2.86 GB → **đọc stream từng dòng thẳng từ zip**, lọc whitelist ngay, không nạp hết vào RAM; không chạy parse AIT cùng lúc với Ollama.

---
## 7. Ma trận Use case ↔ RQ ↔ thí nghiệm ↔ metric ↔ rubric
| UC | Mức | RQ | Thí nghiệm / task | Metric chính | Rubric |
|---|---|---|---|---|---|
| UC1 Triage đơn lẻ | bắt buộc | RQ1 | E1–E4, E11 | macro-F1, high-sev recall (Wilson), FPR, QWK priority, % JSON hợp lệ, latency | 4, 5 |
| UC2 Giảm alert fatigue | bắt buộc | RQ2 | E5 | % workload giảm (reweight), miss-rate HC(τ) (Wilson), FPR, chi phí kỳ vọng | 5 |
| UC3 Xếp hàng đợi | bắt buộc | RQ2 | E6 | recall@K, nDCG, time-to-first-critical (reweight) | 5 |
| UC4 Giải thích (HITL) | chính | RQ4 | E7 | % hallucination, ECE, Cohen's κ người chấm | 4, 8 |
| UC5 Hybrid routing | chính | RQ2 | E8 | Pareto F1/recall vs thời gian/USD quy đổi, % gọi LLM | 5 |
| UC6 Alert mới / drift | chính | RQ3 | E9 | ΔF1, Δhigh-recall khi hold-out | 5 |
| UC7 Tấn công triage | bắt buộc | RQ3 | E10 | ASR trước/sau (Wilson), ΔF1 khi nhiễu, thời gian tăng khi flood | 1, 5, 8 |
| UC8 Giám sát | làm | — (vận hành) | T30 | phân bố ưu tiên, % override **mô phỏng**, cảnh báo drift | 6 |

---
## 8. Giới hạn và threat to validity (đưa vào báo cáo)
- **Model nhỏ**: chỉ so 2 model mở ~3B và ~7–8B chạy local. Rieger so 8 LLM lớn. Mọi kết luận kiểu "LLM thua/ngang SVM" chỉ đúng với **LLM mở cỡ nhỏ trên CPU**, không khái quát cho LLM hiện đại. Hướng mở rộng: nếu sau này có ngân sách nhỏ, chạy riêng 178 alert trên 1 model lớn (chi phí thấp, tăng giá trị kết luận).
- **Nhãn**: nhãn AIT suy ra từ thời gian + IP, có nhiễu (báo precision nhãn từ audit). Nhãn priority = `rule.level`, không phải đánh giá của analyst.
- **Dữ liệu lab**: cả 2 bộ đều từ testbed, không phải SOC thật; Rieger-178 nhỏ và 72% từ một host.
- **Override trong demo UC4/UC8 là mô phỏng** (không có analyst thật; người thao tác là bạn), báo đúng như vậy.
- **Người chấm UC4** là chính tác giả đồ án → có thiên lệch; giảm bằng chấm mù (không thấy model/cấu hình) và báo κ với người chấm thứ hai.
- **Đo thời gian** trên 1 máy CPU cụ thể; không đại diện cho GPU hay API.

---
## 9. Nhật ký sửa plan theo review (2026-11-28)
| # | Vấn đề review nêu | Đã sửa ở |
|---|---|---|
| 1 | H2 sai logic (luật không đảm bảo miss-rate = 0) | Mục 3: định nghĩa miss-rate HC(τ), H2 bác bỏ được (≤ 10%, cận trên Wilson, τ\* chọn trên validation) |
| 2 | Mẫu phân tầng làm lệch UC2/UC5 | Mục 4.3: trọng số w theo tầng, metric phụ thuộc prevalence báo bản reweight; ghi trong DATA_CARD (T7) |
| 3 | Power của high-sev recall (n=15) | Mục 5.3: Wilson/Clopper-Pearson, AIT là nguồn chính, 2 so sánh chính đặt trước + Holm |
| 4 | Nhãn và người chấm | Mục 4.4 audit 100 nhãn (T6b, bạn chấm); T20 bạn chấm + κ với Claude; override ghi là mô phỏng |
| 5 | Ước lượng CPU lạc quan | Mục 4.5 + 6: rút gọn alert, prefix cố định, đo prefill riêng ở pilot, thứ tự cắt giảm |
| 6 | Chưa có câu novelty, related work ít | Mục 2 + T3 mở rộng lên 6–8 bài theo 4 nhóm |
| 7 | Giới hạn model nhỏ | Mục 8 |
| — | UC8 vẫn ở "Tuỳ chọn", T28 ghi UC1–UC7, UC8 gắn RQ3 gượng | T30 chuyển vào Pha 5; T28 → UC1–UC8; UC8 không gắn RQ |
| — | Group k-fold khác giao thức Rieger | Mục 4.1: báo cả random stratified và group |
| — | Thiếu metric cho priority có thứ tự | Mục 5.2: QWK + sai số theo bậc |

---
## 10. Tasks
Nhãn: [GEMINI] code theo spec rõ, có test; [FREE] việc nhỏ; [CLAUDE] cần phán đoán / tích hợp; **[BẠN]** chỉ bạn làm được.
Quy ước sở hữu file (tránh xung đột khi song song): **Claude sở hữu `Makefile`, `configs/`, `src/data/schema.py`, `tests/conftest.py`**; task giao xuống chỉ tạo file riêng của mình, Claude nối target/config sau khi kiểm tra.

### Pha 1 — Use case, threat model, related work (rubric 1, 2)
- [x] T4 [CLAUDE] Khung dự án (uv, Python 3.12, uv.lock, configs, Makefile, smoke test)
- [x] T2 [CLAUDE] `reports/01_problem_threat_model.md` (làm trước để T1/T3 dùng chung số hiệu RQ/UC)
- [x] T1 [CLAUDE] `reports/03_use_cases.md`: bảng UC1–UC8, Mermaid, ma trận truy vết | kiểm tra: `grep -c "mermaid" reports/03_use_cases.md` ≥ 3
- [x] T3 [CLAUDE] `reports/02_related_work.md` + `reports/refs.bib`: thử đọc toàn văn Rieger (eprints); không đọc được thì dựa vào README + kết quả trong repo tác giả và ghi rõ; thêm 3–5 bài đã xác minh thuộc 4 nhóm; câu novelty | kiểm tra: mọi mục refs.bib có DOI/URL đã mở được

### Pha 2 — Dữ liệu (rubric 3)
- [x] T7 [CLAUDE] `data/DATA_CARD.md` (sau khi xem dữ liệu AIT thật): nguồn, license, quy tắc nhãn, 2 cấu hình priority, reweight, ẩn danh, đạo đức
- [x] T5a [CLAUDE] `src/data/schema.py`: schema thống nhất, ẩn danh HMAC, rút gọn alert ≤ ~600 token, ánh xạ level→priority | kiểm tra: `uv run pytest tests/test_schema.py`
- [x] T5 [GEMINI] `src/data/rieger.py` dùng `schema.py` | kiểm tra: `uv run pytest tests/test_rieger.py` (Claude viết test trước) | song song: được
- [x] T6 [CLAUDE] `src/data/ait.py`: stream từ zip, parse Wazuh/Suricata, **hàm gán nhãn** (lõi khoa học), dedup | kiểm tra: test trên mẫu thật nhỏ + thống kê nhãn từng kịch bản
- [x] T6a [GEMINI] `src/tools/annotate.py`: CLI chấm tay (ẩn nhãn, ghi CSV, chạy tiếp được) | kiểm tra: `uv run pytest tests/test_annotate.py` | song song: được
- [x] T6b **[BẠN]** Audit 100 nhãn AIT bằng T6a → `results/data_audit/labels_audit.csv`. **Chặn T8**: nếu precision nhãn < 0.9 thì sửa quy tắc trước khi chia dữ liệu — XONG: v1–v2 người dùng duyệt; v3 do 3 LLM chấm mù (người dùng chọn không chấm tay, 2026-12-03)
- [x] T8 [CLAUDE] `src/data/split.py`: 2 giao thức CV cho 178, leave-scenario-out + validation, hold-out rule/thời gian, mẫu phân tầng + trọng số | kiểm tra: test không có group/kịch bản ở cả train và test
- [x] T9 [GEMINI] `src/eda.py` → `results/eda/` | kiểm tra: chạy sinh ≥ 4 file | song song: được

### Pha 3 — Phương pháp (rubric 4)
- [x] T10 [GEMINI] `src/baselines/` theo spec Claude viết (feature, giao thức CV do T8 cung cấp) | kiểm tra: `uv run pytest tests/test_baselines.py` (Claude viết) | song song: được
- [x] T11a [GEMINI] `src/llm/client.py` + `cache.py`: client Ollama HTTP (`format` JSON schema, seed, temperature, keep_alive), cache sha256, ghi `prompt_eval_duration`/`eval_duration` | kiểm tra: `uv run pytest tests/test_llm_client.py` (client giả) | song song: được
- [x] T11b [GEMINI] `src/llm/parse.py` + `runner.py`: validate schema, retry, fallback baseline + cờ "cần người duyệt", chạy tiếp được khi bị ngắt | kiểm tra: `uv run pytest tests/test_llm_runner.py` | song song: không (sau T11a)
- [x] T12 [CLAUDE] `configs/prompts/`: zero-shot, few-shot (phần cố định đặt đầu), rationale đầy đủ (UC4), bản phòng thủ
- [x] T13a [CLAUDE] Cài Ollama từ bản phát hành chính thức (kiểm sha256 nếu release có file checksum), pull model ứng viên | kiểm tra: `ollama list`
- [x] T13 [CLAUDE] Pilot 20 alert → chốt model, cấu hình, cỡ mẫu, lịch chạy; ghi vào PLAN + báo bạn (không chờ, chế độ tự động)
- [x] T13b [CLAUDE] `configs/prereg.yaml` (P1, P2, lưới τ, cost model, ngưỡng H1–H4) — **commit trước T14**
- [x] T14 [CLAUDE] Script chạy nền E2/E3/E7/E9/E10 + Claude giám sát và kiểm cache

### Pha 4 — Thực nghiệm (rubric 5)
- [x] T15 [CLAUDE] `src/eval/metrics.py` — wrapper mỏng quanh scipy/statsmodels/sklearn (Wilson, McNemar, Holm, κ, QWK, ECE, bootstrap phân tầng) | kiểm tra: test với giá trị tính tay
- [x] T16 [GEMINI] `src/eval/shift_sim.py` + `ranking.py` theo spec Claude viết (cost model, τ\*, recall@K, nDCG, time-to-first-critical) | kiểm tra: test hàng đợi nhỏ biết đáp án (Claude viết)
- [x] T17 [GEMINI] `src/eval/hybrid.py` (UC5, offline) + hình Pareto | kiểm tra: τ=0 → toàn LLM, τ=1 → toàn baseline
- [x] T18a [CLAUDE] Thiết kế bộ tấn công UC7 (payload injection theo trường, định nghĩa ASR, phòng thủ) → `src/attacks/spec.md`
- [x] T18 [GEMINI] `src/attacks/` code theo spec | kiểm tra: `uv run pytest tests/test_attacks.py`
- [x] T19 [CLAUDE] UC6 hold-out (chọn rule unseen là phán đoán) — gộp vào T21
- [x] T20 **[BẠN]** + [CLAUDE] UC4: Claude chuẩn bị 30–40 mẫu + thang chấm; **bạn chấm** bằng T6a; Claude chấm độc lập; tính % hallucination, ECE, κ — ĐỔI 2026-12-03: 3 LLM chấm mù, đa số (amendment 5; `scripts/rate_uc4.sh`)
- [x] T21 [CLAUDE] Phân tích: P1/P2, Holm, error analysis ≥ 15 ca, ablation, UC6, kết quả âm

### Pha 5 — Demo & tái lập (rubric 6)
- [x] T22 [GEMINI] **1 app Streamlit** (`make demo`) chia tab theo UC1–UC8 (gồm dashboard UC8), offline từ cache, override ghi log (mô phỏng) + CLI `make demo-uc N=1..8` | kiểm tra: `make demo-uc N=1 OFFLINE=1` + test import app
- [x] T23 [CLAUDE] README (bảng hình/bảng ↔ lệnh, UC ↔ lệnh demo) — đối chiếu lệnh với Makefile thật | kiểm tra: script kiểm mọi `make <target>` trong README có trong Makefile
- [ ] T24 [GEMINI] Kiểm tra tái lập: clone sạch, `make all` từ cache, `pytest` | kiểm tra: exit 0

### Pha 6–7 — An toàn, báo cáo (rubric 7, 8)
- [x] T25 [CLAUDE] `reports/safety.md` (gồm mục "không dựng lab sống" thay cho T31 cũ)
- [ ] T26 [CLAUDE] `reports/report.md` (+PDF nếu có pandoc), có threat to validity | kiểm tra: mọi số truy được về `results/`
- [x] T27 [CLAUDE] `reports/slides.md` (~12 slide) + `reports/QA.md` (≥ 20 câu)
- [x] T28 [CLAUDE] `RUBRIC_CHECKLIST.md`: 8 tiêu chí + UC1–UC8
- [ ] T29 [GEMINI] Review cuối trên diff (Hydrogen xhigh, thay Carbon vì máy không có Carbon); Claude chỉ sửa lỗi thật

### Thứ tự chạy
T2 → T1, T3 → T5a, T6 (Claude) song song T5, T6a (Gemini) → T7 → **T6b (bạn)** → T8 → T9, T10, T11a/b → T12, T13a → T13 → T13b → T14 (nền) song song T15, T16, T17, T18a/T18 → T20 (bạn) → T21 → Pha 5 → Pha 6–7.

---
## 11. Phản biện của 3 model (2026-11-28) — NHẬN/BÁC
Nguồn: `docs/critiques/gemini.md` (Gemini Hydrogen medium — máy không có Carbon), `docs/critiques/deepseek.md` (deepseek-v4.1-flash-free), `docs/critiques/mimo.md` (mimo-v2.6-flash-free).
| Ý (số reviewer nêu) | Quyết định | Lý do / sửa ở đâu |
|---|---|---|
| Ma trận LLM quá lớn cho CPU (3) | NHẬN | E2: 1 seed chọn cấu hình, chỉ cấu hình thắng chạy 3 seed; E3 đổi 1 yếu tố mỗi lần, 1 model, 178+100; tách rationale đầy đủ khỏi run chính (E7) |
| Wilson/McNemar không hợp lệ với số có trọng số (2) | NHẬN | Mục 5.3: Wilson chỉ cho số đếm; metric có trọng số dùng bootstrap phân tầng |
| Nhãn AIT là lõi, audit phải chặn split (3) | NHẬN | T6b chặn T8; T6 (hàm gán nhãn) chuyển [CLAUDE] |
| Task cần phán đoán gắn [GEMINI]: T6, T8, T15, T16, T18, T19 (3) | NHẬN một phần | T6, T8, T15, T19 → [CLAUDE]; T16, T18: Claude viết spec/test, Gemini code |
| Sửa chung Makefile/configs/schema khi song song (3) | NHẬN | Claude sở hữu Makefile, configs, schema.py, conftest |
| T23 README, T31 lab README cho [FREE] dễ bịa (2) | NHẬN | T23 → [CLAUDE] có script đối chiếu; T31 bỏ, gộp vào safety.md |
| `triage_priority` suy từ `rule.level` mà lại giấu `rule.level` (1) | NHẬN | Mục 4.6: cấu hình chính cho thấy `rule.level`; cấu hình đối chiếu Rieger giấu |
| Rò rỉ priority qua rule description (1) | NHẬN một phần | Có ablation bỏ rule description; với cấu hình chính rule.level đã công khai nên không còn là rò rỉ |
| Stream AIT từ zip, tránh OOM (2) | NHẬN | Mục 6 |
| Cache phải commit để chạy offline (1) | NHẬN | Mục 6; bỏ `results/cache/` khỏi .gitignore |
| H4 "hallucination > 0" không bác bỏ được (1) | NHẬN | H4 có ngưỡng 10% |
| κ với Claude không thay người chấm thứ hai (1) | NHẬN | Ghi rõ là giới hạn; khuyến nghị nhờ 1 bạn chấm lại 15 mẫu (CAU_HOI) |
| Gộp demo T22 + T30 thành 1 app (2) | NHẬN | T22 = 1 app nhiều tab + CLI theo UC |
| Ollama không có checksum cho script cài (1) | NHẬN | T13a dùng bản release có file sha256 nếu có |
| Bỏ AIT-ADS khỏi đường chính (1) | BÁC | Review trước của bạn yêu cầu AIT là nguồn chính cho high-sev recall; giữ nhưng có cổng audit |
| Bỏ UC8 / chỉ làm sâu 3 UC (2) | BÁC | Bạn đã chốt làm đủ UC1–UC8; giảm chi phí bằng gộp demo và UC5 offline |
| Gộp 01 và 03 thành 1 file (1) | BÁC | Đề bài yêu cầu tên file riêng; giải bằng làm T2 trước rồi T1/T3 dùng chung số hiệu |
| Review cuối giao Claude thay Gemini (2) | BÁC | Quy trình yêu cầu model mạnh khác hãng review diff; Claude chỉ sửa lỗi thật được nêu |
| Bỏ trọng số, lấy test theo phân bố tự nhiên (1) | BÁC (tạm) | Phân bố tự nhiên có thể quá ít TP-HC; quyết định cuối ở T8 khi thấy số liệu AIT thật |
