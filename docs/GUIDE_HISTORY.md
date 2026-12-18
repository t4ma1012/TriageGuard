# GUIDE: lịch sử alert trước incident (thăm dò, có giám sát, không phải LLM)

**Mục tiêu:** macro-F1 có trọng số TP/không-TP ≥ 0,80 trên tổ chức hoàn toàn mới. **Kết quả đo: 0,637 (có lịch sử) và 0,644 (chỉ alert sớm). Không đạt 0,80.** Tách khỏi LLM, G1, T30.

## Thiết kế (`src/guide_history.py`: `sample`, `freeze`, `test`)
- **Lịch sử:** với mỗi incident, các alert của **cùng tổ chức** có `Timestamp` **nhỏ hơn hẳn** alert đầu tiên của incident, trong cửa sổ 7 hoặc 30 ngày, loại alert của chính incident, khử trùng theo (OrgId, AlertId), không lọc hay dùng nhãn. `OrgId` chỉ để nối lịch sử; không ID nào là đặc trưng. Đặc trưng: số alert và tốc độ theo ngày, mức độ gặp trước đó của detector:title / category / detector của incident (đầu tiên, lớn nhất, trung bình), tỉ lệ cặp detector:title chưa từng thấy, độ dài lịch sử khả dụng. Không dùng trường kết quả, trạng thái hay analyst.
- **Cùng cửa sổ alert sớm 6 giờ** với `docs/GUIDE_SEQ.md` (proxy, GUIDE không có thời điểm analyst). Hai mô hình cùng cấu hình XGBoost: **chỉ alert sớm** và **alert sớm + lịch sử**.
- **Dev:** tổ chức fit và validation của track chuỗi (mẫu cũ). Cửa sổ lịch sử (30 ngày chọn theo macro-F1 validation của mô hình lịch sử), ngưỡng và mô hình đóng băng chỉ trên dev (`frozen.json`), fit chỉ trên tổ chức fit.
- **Holdout mới thật sự:** các tổ chức không xuất hiện trong bất kỳ mẫu trước (fit, validation, test chuỗi; train và holdout F1; mẫu công bố; train SVM; few-shot). Kiểm toán (`sample.json`): 5.340 tổ chức, 3.615 đã dùng, 1.725 mới, 804 tổ chức có incident được lấy; **0 tổ chức trùng** với mẫu trước.
- **Trái trục thời gian và censoring:** lịch sử lấy từ toàn bộ `GUIDE_Train.csv` (1.265.644 alert khác nhau); alert đầu trong dữ liệu 20/11/2023. Chỉ 1,7×10⁻⁵ incident dev/holdout bị cụt trái trong cửa sổ 30 ngày; trung vị lịch sử khả dụng 30 ngày.

## Kết quả (`results/guide_history/final.json`; 1.404 incident, 804 tổ chức, 468 mỗi grade)
Trọng số: BP 1,759, FP 5,733, TP 1,000 (TP gần như lấy toàn bộ dân số của các tổ chức mới).

| | macro-F1 có trọng số | CI 95% (bootstrap theo tổ chức, ghép cặp) |
|---|---|---|
| Chỉ alert sớm | **0,644** | [0,616; 0,671] |
| Alert sớm + lịch sử 30 ngày | 0,637 | [0,610; 0,664] |
| Lịch sử trừ sớm | −0,007 | [−0,022; +0,007] |

Validation (dev) cũng cho lịch sử không giúp: 0,571 so với 0,612.

## Giới hạn
Không đạt 0,80; lịch sử alert không giúp được gì đo được. Các tổ chức "mới thật sự" là **tổ chức nhỏ** (ít bị chọn trước đó): tỉ lệ lớp khác mẫu trước (TP chỉ 468 trong 3.974 incident dân số), nên con số này không so trực tiếp với các track khác. Cutoff 6 giờ vẫn là proxy, không chứng minh khả dụng tại thời điểm analyst. Dev gồm tổ chức đã dùng ở track chuỗi (không phải holdout). Chỉ một lần chạy; lần `freeze` đầu lỗi chỉ số trùng trước khi có số nào và đã sửa.
