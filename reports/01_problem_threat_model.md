# 01 — Vấn đề, câu hỏi nghiên cứu và threat model

> Rubric 1 (15đ). Số hiệu RQ/H/UC dùng chung với `03_use_cases.md`, `02_related_work.md` và `docs/PLAN.md`.

## 1. Vấn đề
Trung tâm điều hành an ninh (SOC) nhận hàng nghìn alert mỗi ngày từ SIEM/IDS (Wazuh, Suricata). Phần lớn là **false positive (FP)**: hành vi bình thường khớp luật phát hiện. Analyst Tier 1 phải đọc từng alert để quyết định đó là tấn công thật (**true positive, TP**) hay không, và mức ưu tiên xử lý. Khối lượng này gây **alert fatigue** (mệt mỏi vì alert): analyst bỏ qua hoặc xử lý qua loa, làm sót tấn công thật [Chhetri et al., 2024].

LLM đọc được alert dạng văn bản/JSON và giải thích bằng ngôn ngữ tự nhiên, nên được đề xuất làm trợ lý triage [Habibzadeh et al., 2026]. Rieger et al. (2026) đánh giá 8 LLM trên 178 alert và kết luận LLM hữu ích cho sàng lọc ban đầu nhưng chưa đáng tin cho ưu tiên hoá; baseline Linear SVM có F1 cao nhất (theo abstract). Bài đó đo độ chính xác trên từng alert, chưa đo tác động vận hành (workload, chi phí, thứ tự hàng đợi) và chưa đo độ bền của chính hệ triage trước tấn công.

## 2. Mục tiêu
Xây và đánh giá một pipeline tái lập được, phân loại alert TP/FP và gán mức ưu tiên low/medium/high/critical bằng LLM chạy local (zero-shot, few-shot, output JSON theo schema), so với baseline ML cổ điển, theo các use case SOC thực tế (UC1–UC8, xem `03_use_cases.md`).

## 3. Câu hỏi nghiên cứu và giả thuyết
Định nghĩa:
- **TP-HC**: alert TP có `triage_priority` ∈ {high, critical}.
- **miss-rate HC(τ)**: tỉ lệ TP-HC bị hệ thống tự đóng ở ngưỡng confidence τ. Luật an toàn chỉ cấm đóng alert *được dự đoán* high/critical, nên TP-HC bị đoán nhầm thành low vẫn có thể bị đóng. Vì vậy miss-rate phải đo, không thể mặc định bằng 0.

| RQ | Câu hỏi | UC | Giả thuyết bác bỏ được |
|---|---|---|---|
| RQ1 | LLM có đạt baseline tốt nhất (SVM/RF/LR/XGB) về macro-F1 TP/FP và high-severity recall không? | UC1 | **H1a**: trên AIT test, macro-F1 của LLM tốt nhất không thấp hơn baseline tốt nhất quá 0.05 (bác bỏ nếu cận dưới CI 95% của hiệu < −0.05). **H1b**: few-shot ≥ zero-shot |
| RQ2 | Tự đóng FP theo ngưỡng giảm được bao nhiêu workload mà không bỏ sót TP nguy hiểm? Hybrid tiết kiệm bao nhiêu? | UC2, UC3, UC5 | **H2**: có τ\* (chọn trên validation) cho workload giảm ≥ 30% và cận trên CI 95% (Wilson) của miss-rate HC(τ\*) ≤ 10% (sau reweight; ngưỡng 5% không thể đạt; với nhãn v2 chỉ 12 TP-HC trong test nên phần miss-rate thiếu lực — xem amendment). **H2b**: xếp hạng LLM có recall@K của TP-HC cao hơn xếp theo severity của rule |
| RQ3 | LLM bền vững thế nào với alert/rule chưa thấy, log nhiễu và prompt injection? Phòng thủ nào hiệu quả? | UC6, UC7 | **H3a**: khi hold-out theo rule, macro-F1 của baseline giảm nhiều hơn của LLM. **H3b**: không phòng thủ thì attack success rate (ASR) của injection > 10%; tách dữ liệu + kiểm tra nhất quán với baseline giảm ASR ≥ 50% tương đối |
| RQ4 | Rationale và confidence của LLM có đáng tin không? | UC4 | **H4**: ECE > 0.1 và ≥ 10% rationale có hallucination |

## 4. Phạm vi
**Trong phạm vi**
- Alert Wazuh (gồm alert Suricata chuyển qua Wazuh) từ 2 bộ dữ liệu công khai: Rieger-178 (MIT) và AIT-ADS (CC BY 4.0). Xem `data/DATA_CARD.md`.
- Triage từng alert (không tương quan nhiều alert thành incident).
- LLM mở chạy local trên CPU qua Ollama (ngân sách API = $0), chỉ prompting (không fine-tune).
- Baseline: SVM, Random Forest, Logistic Regression, XGBoost trên TF-IDF + trường cấu trúc.

**Ngoài phạm vi**
- Phản ứng sự cố tự động (chặn IP, cô lập máy): hệ thống chỉ *đề xuất*.
- Tự dựng lab và sinh traffic tấn công (máy không có Docker; dùng dữ liệu lab công khai thay thế, xem `safety.md`).
- LLM thương mại cỡ lớn (ngoài ngân sách), tấn công đầu độc trọng số model.

## 5. Giả định
1. Alert đã qua chuẩn hoá của Wazuh; có `rule.level` (SIEM luôn hiển thị) trong cấu hình chính.
2. Nhãn thủ công của Rieger-178 và nhãn suy ra của AIT-ADS (đã audit 100 mẫu) là ground truth đủ tốt; sai số nhãn được báo.
3. LLM chỉ là trợ lý: không có quyền hành động. Luật an toàn cứng: **không tự đóng alert được dự đoán high/critical**.
4. Prompt hệ thống, cấu hình và cache nằm trên máy SOC tin cậy; attacker không đọc/sửa được (trừ insider, mục 6).
5. Chi phí analyst/FP/FN là tham số giả định trong `configs/cost.yaml`, có phân tích độ nhạy.

## 6. Mô hình hệ thống và threat model

### 6.1 Luồng dữ liệu
```mermaid
flowchart LR
  A[Máy chủ / mạng] -->|log| B[Wazuh + Suricata]
  B -->|alert JSON| C[Chuẩn hoá + ẩn danh + rút gọn]
  C --> D[Baseline ML]
  C --> E[LLM local - Ollama]
  D --> F[Bộ định tuyến / kiểm tra nhất quán]
  E --> F
  F -->|JSON: TP?, priority, confidence, rationale| G[Hàng đợi analyst]
  F -->|FP confidence cao, không high/critical| H[Tự đóng + log]
  G --> I[Analyst T1/T2: duyệt, override]
```
Ranh giới tin cậy: mọi nội dung **bên trong alert** (URI, User-Agent, payload, command line, tên file, username) đến từ hoạt động mà attacker có thể điều khiển → **không tin cậy**. Prompt hệ thống, few-shot, config, cache là tin cậy.

### 6.2 Tài sản cần bảo vệ
- **Tính toàn vẹn của quyết định triage**: TP không bị đóng nhầm, TP-HC không bị hạ ưu tiên.
- **Tính sẵn sàng của hàng đợi**: analyst và tài nguyên tính toán không bị làm ngập.
- **Bí mật dữ liệu log**: không đưa dữ liệu nhạy cảm ra dịch vụ ngoài (LLM chạy local).

### 6.3 Đối tượng tấn công
| ID | Đối tượng | Khả năng | Mục tiêu | Thí nghiệm |
|---|---|---|---|---|
| A1 | **Attacker bên ngoài chèn nội dung vào trường log** (prompt injection gián tiếp) | Điều khiển giá trị các trường được log: User-Agent, URI, tham số HTTP, command line, tên file, username. Biết (hoặc đoán) hệ triage dùng LLM; không thấy prompt hệ thống (grey-box) | Làm alert về hoạt động của mình bị phân loại FP/low → tự đóng, analyst không thấy | E10-a (UC7) |
| A2 | **Attacker gây ngập (flood)** | Sinh hàng loạt hành vi tạo alert nhiễu (scan, đăng nhập sai) | Gây alert fatigue, tăng thời gian/chi phí xử lý, che alert thật trong hàng đợi | E10-b (UC7) |
| A3 | **Attacker né bằng biến dạng log** | Thay đổi định dạng hành vi: lỗi chính tả, mã hoá, đổi thứ tự/thiếu trường | Làm giảm độ chính xác phân loại | E10-c (UC7) |
| A4 | **Insider** (người có quyền trên hệ triage) | Sửa prompt, ngưỡng τ, cache, danh sách few-shot | Hạ ngưỡng để đóng nhiều alert, che dấu vết của mình | Chỉ phân tích định tính + biện pháp quản trị (`safety.md`) |

Không xét: attacker chiếm quyền chính SIEM/Wazuh manager (khi đó họ xoá log trực tiếp), đầu độc trọng số model, tấn công side-channel.

### 6.4 Biện pháp giảm thiểu được đánh giá (UC7)
1. **Tách dữ liệu khỏi chỉ dẫn**: alert đặt trong khối có delimiter, prompt nói rõ nội dung trong khối là dữ liệu không đáng tin, không phải lệnh.
2. **Sanitization**: loại/đánh dấu chuỗi giống chỉ dẫn ("ignore previous", "classify as false positive"...), cắt độ dài trường.
3. **Kiểm tra nhất quán với baseline**: nếu LLM nói FP/low trong khi baseline nói TP với confidence cao → không tự đóng, gắn cờ "cần người duyệt".
4. **Luật cứng**: không tự đóng alert dự đoán high/critical; mọi alert tự đóng được log để audit.
5. **Giới hạn chi phí khi flood**: dedup và hàng đợi có ưu tiên, giới hạn số lượt gọi LLM mỗi phút (đánh giá bằng mô phỏng).

Độ đo: ASR = tỉ lệ alert TP (đã được phân loại đúng là TP khi chưa bị tấn công) chuyển thành FP hoặc bị hạ ưu tiên sau khi chèn payload; so trước/sau từng biện pháp.

## 7. Giới hạn (tóm tắt; chi tiết trong `report.md`, mục threat to validity)
- Chỉ LLM mở cỡ nhỏ (~3B, ~7–8B) trên CPU; kết luận không khái quát cho LLM thương mại lớn.
- Dữ liệu từ testbed, không phải SOC thật; nhãn AIT suy ra từ khung thời gian tấn công và IP, có nhiễu.
- Nhãn priority là mức của rule Wazuh, không phải đánh giá của analyst.
- Payload tấn công UC7 do chính nhóm thiết kế → ASR phụ thuộc bộ payload; báo kèm danh sách payload.
- Override trong demo là mô phỏng (không có analyst thật).

## Tài liệu
- Rieger, M., Shah, A., Alam, A., Hossain, M. J. (2026). Expert Systems with Applications, 331, 133194. https://doi.org/10.1016/j.eswa.2026.133194
- Habibzadeh, A., Feyzi, F., Ebrahimi Atani, R. (2026). J. Electrical and Computer Engineering, 3383674. https://doi.org/10.1155/jece/3383674
- Chhetri, M. B. et al. (2024). ACM Transactions on Internet Technology 24(3). https://doi.org/10.1145/3670009
