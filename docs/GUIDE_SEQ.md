# GUIDE: chuỗi alert sớm trong incident (thăm dò, có giám sát, không phải LLM)

**Mục tiêu:** macro-F1 có trọng số TP/không-TP ≥ 0,80 trên tổ chức chưa từng thấy. **Kết quả đo được: 0,612 (mô hình chuỗi), không đạt 0,80.** Tách khỏi Qwen3/Gemma, G1, T30 và `docs/GUIDE_F1.md`.

## Nguồn gốc và thời điểm (`results/guide_seq/timestamps.json`)
`Timestamp` là thời điểm từng alert. GUIDE **không có** thời điểm tạo incident hay thời điểm analyst quyết định, nên cửa sổ "6 giờ kể từ alert đầu" chỉ là **ước lượng gần đúng (early-window proxy)**; nó không chứng minh được thông tin có sẵn tại thời điểm analyst làm việc. 87,1% incident chỉ có một alert (trung vị khoảng thời gian bằng 0; 88,3% incident nằm trọn trong 1 giờ, 94,8% trong 6 giờ), nên phần "chuỗi" gần như không tồn tại với đa số incident. Đếm alert lịch sử không nhãn theo tổ chức (tùy chọn) **không dùng**: cần thêm một lượt đọc toàn bộ dữ liệu và không có cách kiểm chứng tính nghiêm ngặt về thời gian cho mẫu này.

## Thiết kế (`src/guide_seq.py`; `sample`, `inspect`, `freeze`, `test`)
- **Tách tổ chức:** theo `OrgId` thành fit 60%, validation 15%, test 25% (hoán vị cố định seed 42), toàn bộ từ `GUIDE_Train.csv`. Không incident nào của mẫu công bố hay holdout của `GUIDE_F1` (cùng lấy từ `GUIDE_Test.csv`) bị dùng lại. Ghi trùng tổ chức: trong 646 tổ chức test có 100 tổ chức trùng mẫu công bố và 273 trùng holdout F1 (khác incident; tổ chức đó vẫn chưa xuất hiện trong fit/validation của track này).
- **Mẫu:** fit 15.000, validation 4.000, test 4.000 incident mỗi grade; trọng số = dân số grade của phân vùng / cỡ mẫu (test: BP 15,56, FP 17,60, TP 12,85).
- **Đặc trưng, chỉ alert trong cửa sổ từ alert đầu:** nền (đếm detector, title, cặp, category, MITRE, entity; không thứ tự, không thời gian) và chuỗi (thêm thứ tự: category/detector:title ở vị trí 1–3, chuyển tiếp giữa alert liền kề, khoảng cách thời gian, số alert theo khoảng 0–1, 1–5, 5–30 phút, số detector mới, thời gian đến category thứ hai). Không dùng trường kết quả, trạng thái hay analyst; ID chỉ để nối và nhóm.
- **Ba mô hình trên đúng cùng quan sát sớm:** XGBoost chuỗi, XGBoost nền (cùng cấu hình), TF-IDF + LinearSVC (C=1) trên văn bản cửa sổ. Một cấu hình cố định, không lưới.
- **Đóng băng trước test:** cutoff (1 giờ hoặc 6 giờ) chọn theo macro-F1 validation của mô hình chuỗi; ngưỡng chỉnh trên tổ chức validation; mô hình chỉ fit trên fit. Ghi `frozen.json`. `test` từ chối chạy lại khi `final.json` đã có.
- **Lần chạy đầu của `test` lỗi** do thiếu cột khi tính CI, xảy ra trước khi ghi hay in bất kỳ số nào; đã sửa và chạy lại (mô hình có seed, chấm một lần có kết quả).

## Kết quả (`results/guide_seq/final.json`; cutoff 6 giờ, 12.000 incident, 646 tổ chức)

| | macro-F1 có trọng số | CI 95% (bootstrap theo tổ chức) | validation |
|---|---|---|---|
| Chuỗi (boosting) | **0,612** | [0,518; 0,689] | 0,612 |
| Nền (boosting, không thứ tự) | 0,621 | [0,524; 0,703] | 0,611 |
| TF-IDF SVM | 0,539 | [0,458; 0,629] | 0,615 |

Chuỗi trừ nền: −0,009 [−0,029; +0,009]. Chuỗi trừ SVM: +0,073 [−0,043; +0,181]. Recall TP/BP/FP của mô hình chuỗi: 0,70/0,55/0,25.

## Giới hạn
Không đạt 0,80; chuỗi **không** giúp hơn đặc trưng nền (khác biệt không phân biệt được với 0). Validation 0,61 báo trước kết quả test. Khoảng tin cậy rộng vì cụm lớn (tổ chức lớn nhất 1.597 incident, 13% mẫu) và 193 tổ chức có cả hai nhãn. Thứ tự, thời gian và cutoff chỉ là proxy. Chưa chứng minh tính khả dụng tại thời điểm quyết định.
