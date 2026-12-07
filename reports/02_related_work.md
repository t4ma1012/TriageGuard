# 02 — Related work

> Rubric 2. Mọi nguồn dưới đây đã được mở và kiểm tra metadata ngày 2026-11-28 (Crossref, DataCite, OpenAlex, arXiv; toàn văn PDF với Rieger et al.). BibTeX: `reports/refs.bib`.
> **Mức xác minh**: [TV] = đã đọc toàn văn; [AB] = chỉ đọc abstract/tóm tắt (trang NXB trả 403), số liệu cần đối chiếu toàn văn trước khi trích trong báo cáo cuối.

## 1. Công trình gần nhất: Rieger et al. (2026) [TV]
Rieger, Shah, Alam, Hossain. *Expert Systems with Applications* 331, 133194. https://doi.org/10.1016/j.eswa.2026.133194 (PDF OA: https://eprints.glos.ac.uk/16399/ ; repo https://github.com/c0deing/llm-soc-alert-triage).

- **Dữ liệu**: 178 alert Wazuh từ lab (chủ yếu Windows, Atomic Red Team), 104 TP / 74 FP; ưu tiên 136 Low, 12 Medium, 25 High, 5 Critical, gán theo `rule.level` (Critical 15+, High 12–14, Medium 7–11, Low 0–6) — Bảng 3, 4.
- **Giao thức**: 8 LLM qua API, zero-shot, mỗi alert gửi một lần trên toàn bộ 178 alert. Baseline LR / RF / Linear SVM (TF-IDF trên mô tả alert, thông tin rule, tham số dòng lệnh) đánh giá bằng stratified 5-fold CV — mục 3.5, 4.9.
- **Kết quả TP/FP** (Bảng 7, 8, 16): Linear SVM F1 89.64 (P 90.49, R 89.43, FPR 13.51) cao nhất. LLM tốt nhất về F1 là gpt-4.5-preview 85.84 (FPR 33.78). Nhiều LLM có recall cao nhưng FPR rất cao (Olmo 3: recall 96.15, FPR 90.54).
- **Ưu tiên** (Bảng 9): macro-F1 4 lớp của LLM chỉ 15.47–32.39; tác giả kết luận LLM chưa đáng tin cho prioritisation.
- **Chi phí/thời gian** (Bảng 15): 1.88 s/alert (gpt-4o-mini) đến 85.8 s/alert (deepseek-reasoner).
- **Hạn chế tác giả nêu** (mục 3.4, 6): một lab, mất cân bằng (Critical 2.8%), đánh giá alert riêng lẻ, không đánh giá chất lượng giải thích, không thử few-shot/RAG.
- **Khoảng trống mà đồ án này nhắm tới** (nhận định của nhóm):
  1. Hai nhánh khác giao thức (CV cho ML, zero-shot toàn bộ cho LLM) → chúng tôi đánh giá **cùng split** cho mọi phương pháp, cùng CI.
  2. Nhãn ưu tiên = `rule.level`, nhưng prompt **không** chắc có `rule.level` → chúng tôi báo cả hai cấu hình (hiện/giấu `rule.level`) để tách "đọc lại level" khỏi "suy luận".
  3. Chỉ 178 alert một lab → chúng tôi thêm AIT-ADS (8 kịch bản, leave-scenario-out) và hold-out theo rule/thời gian.
  4. Không đo tác động vận hành (workload, chi phí, thứ tự hàng đợi), không xét tấn công vào chính hệ triage, không đo calibration/hallucination → UC2–UC7.
  5. Dùng API thương mại (một model đã bị ngừng) → chúng tôi dùng LLM mở chạy local, cache mọi output để tái lập.

## 2. LLM cho SOC và alert triage
- **Habibzadeh, Feyzi, Ebrahimi Atani (2026)** [AB]. Survey LLM cho SOC, *J. Electrical and Computer Engineering*, 3383674. https://doi.org/10.1155/jece/3383674. Tổng hợp nghiên cứu theo các chức năng NIST CSF, dùng MITRE ATT&CK làm khung đánh giá phát hiện; chỉ ra khoảng trống nghiên cứu. Không có thí nghiệm so sánh với ML cổ điển → đồ án bổ sung bằng chứng thực nghiệm cho mảng triage.
- **Ismail et al. (2025)** [AB]. *Sensors* 25(3):870. https://doi.org/10.3390/s25030870. Copilot RAG (SERC) cho Wazuh, truy xuất từ kho kiến thức IR, MITRE ATT&CK, NIST CSF 2.0 để hướng dẫn ứng phó. Cùng hệ Wazuh nhưng là trợ lý hướng dẫn, không phải bộ phân loại TP/FP có đánh giá định lượng so với baseline.
- **Baruwal Chhetri et al. (2024)** [AB]. *(Đề bài ghi "Gao et al., 2025, ACM TOIT"; tra theo tiêu đề chỉ tìm thấy bài này — tác giả và năm theo Crossref khác với đề bài, nên chúng tôi trích theo metadata đã xác minh.)* *ACM TOIT* 24(3). https://doi.org/10.1145/3670009. Bàn về human-AI teaming để giảm alert fatigue trong SOC → cơ sở cho thiết kế human-in-the-loop (UC4) và luật "không tự đóng alert high/critical" (UC2).

## 3. LLM cho phân tích log
- **Liu et al. (2023), LogPrompt** [AB]. arXiv 2308.07610. https://arxiv.org/abs/2308.07610. Chiến lược prompt cho phân tích cú pháp log và phát hiện bất thường trên 9 bộ log công khai, không cần huấn luyện trong miền; theo abstract, vượt phương pháp có huấn luyện trên log chưa thấy và chạy được với LLM mã mở nhỏ. Gợi ý cho H3a (LLM bền hơn baseline với rule/log chưa thấy). Khác đồ án: log văn bản thô, không phải alert SIEM có cấu trúc, không so với SVM/RF.

## 4. Prompt injection gián tiếp
- **Greshake et al. (2023)** [AB]. arXiv 2302.12173. https://doi.org/10.48550/arXiv.2302.12173. Định nghĩa indirect prompt injection: attacker cài chỉ dẫn vào dữ liệu mà ứng dụng LLM đọc; minh hoạ trên ứng dụng thực tế, kết luận biện pháp giảm thiểu còn thiếu. Với triage SOC, trường log (User-Agent, URI, command line) do attacker điều khiển chính là kênh injection → threat model A1 và UC7 (E10).
- **Hines et al. (2024)** [TV]. arXiv 2403.14720. https://doi.org/10.48550/arXiv.2403.14720. "Spotlighting" gồm delimiting, datamarking (thay khoảng trắng trong dữ liệu không tin cậy bằng ký hiệu đặc biệt) và encoding; abstract nêu ASR giảm từ trên 50% xuống dưới 2% trong thí nghiệm của họ trên model họ GPT. D1/D2 dùng ý delimiting, D4 là bản datamarking của chúng tôi trên model nhỏ chạy CPU; không giả định con số của họ chuyển sang được.

## 5. Calibration và độ tin cậy tự báo
- **Kadavath et al. (2022)** [AB]. arXiv 2207.05221. Mô hình lớn tự đánh giá đúng/sai khá tốt khi định dạng phù hợp, nhưng calibration kém khi chuyển tác vụ.
- **Xiong et al. (2023)** [AB]. arXiv 2306.13063. Confidence nói bằng lời (verbalized) của LLM thường **quá tự tin**. → Cơ sở cho H4 (ECE > 0.1) và cho việc không dùng confidence thô của LLM làm ngưỡng tự đóng mà chọn τ trên validation (UC2).

## 6. Dữ liệu
- **Landauer, Skopik, Wurzenberger (2024)** [AB]. AIT Alert Data Set, CSET 2024, https://doi.org/10.1145/3675741.3675748. Alert Wazuh + AMiner từ 8 kịch bản tấn công nhiều bước trong testbed; nhãn ở mức kịch bản/khung thời gian (không có nhãn từng alert) → chúng tôi tự suy nhãn alert-level và audit 100 mẫu (`data/DATA_CARD.md`).

## 7. Bảng so sánh
| Công trình | Dữ liệu | LLM | So với ML cổ điển cùng split | Ưu tiên | Vận hành (workload/chi phí) | Tấn công hệ triage | Calibration |
|---|---|---|---|---|---|---|---|
| Rieger 2026 | 178 alert, 1 lab | 8 LLM API, zero-shot | Không (CV vs toàn bộ) | Có (4 lớp) | Chỉ thời gian, $/alert | Không | Không |
| Ismail 2025 | Wazuh | RAG copilot | Không | Không | Không rõ [AB] | Không | Không |
| LogPrompt 2023 | 9 bộ log | prompt | Không | Không | Không | Không | Không |
| Greshake 2023 | ứng dụng LLM | GPT-4 | — | — | — | Có (chung) | — |
| **Đồ án này** | 178 + AIT-ADS (8 kịch bản) | LLM mở local, zero/few-shot, JSON schema | **Có**, cùng split + CI | Có, 2 cấu hình nhãn | **Có** (UC2, UC3, UC5) | **Có** (UC7) | **Có** (UC4) |

## 8. Ghi chú trung thực
- Phần [AB] chỉ dựa vào abstract/tóm tắt; nếu trích số liệu của các bài này trong báo cáo cuối phải đọc toàn văn trước.
- So sánh trực tiếp số của chúng tôi với Bảng 8 của Rieger **không hợp lệ** (khác model, khác giao thức); chúng tôi chỉ tái lập phần baseline trên cùng 178 alert (UC1, E1) để đối chiếu.
