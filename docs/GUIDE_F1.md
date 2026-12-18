# GUIDE: mô hình có giám sát trên đặc trưng cấu trúc (thăm dò, không phải LLM)

**Mục tiêu người dùng:** macro-F1 có trọng số TP/không-TP ≥ 0,80, cố gắng 0,90. **Kết quả đã đo: 0,706 (CI 95% [0,694; 0,718]). Không đạt 0,80 và không đạt 0,90.** Track này tách khỏi Qwen3/Gemma, G1 và gói T30 (không đổi).

## Phương pháp (`src/guide_f1.py`)
- **Đặc trưng, chỉ dùng thông tin có lúc suy luận:** mỗi incident gồm số alert, số dòng, số detector/tiêu đề/category/loại entity khác nhau, đếm theo `DetectorId`, `AlertTitle`, cặp detector:title, `Category`, từng kỹ thuật MITRE, `EntityType`, và log khoảng thời gian giữa alert đầu và cuối. Từ vựng chỉ giữ đặc trưng gặp ≥ 20 incident, học trên phần train của mỗi fold.
- **Loại bỏ:** `IncidentGrade`, `ActionGrouped/Granular`, `LastVerdict`, `SuspicionLevel`, `EvidenceRole` và mọi trường định danh. `OrgId`, `IncidentId` chỉ làm khóa nhóm, không phải đặc trưng.
- **Dữ liệu:** đọc luồng từ `GUIDE_Train.csv` (lấy 20.000 incident mỗi grade) và `GUIDE_Test.csv`. Trọng số mỗi grade = dân số grade / cỡ mẫu, như mẫu công bố.
- **Đóng băng chỉ dùng train:** CV 5 fold nhóm theo `OrgId` trên mẫu train. Ba cấu hình XGBoost (độ sâu 4/6/8); chọn theo macro-F1 có trọng số OOF, ngưỡng chọn trên OOF (0,23). Baseline khớp: TF-IDF + LinearSVC (cùng mẫu, cùng fold, lưới C như baseline cũ). Ghi ở `results/guide_f1/frozen.json` trước khi chạm holdout.
- **Holdout chấm đúng một lần:** 6.000 incident mới (2.000 mỗi grade) từ `GUIDE_Test.csv`, loại 1.200 incident của mẫu công bố (mẫu đó không bị đọc hay dùng chọn gì). Lệnh `final` từ chối chạy lại nếu `final.json` đã có.
- Chạy: `sample`, `freeze`, `final` (`python -m src.guide_f1 <bước>`). Dữ liệu trung gian ở `data/interim/guide_f1/` (gitignored).

## Kết quả (`results/guide_f1/final.json`)

| | macro-F1 có trọng số | CI 95% | CV nhóm theo tổ chức (train) |
|---|---|---|---|
| Boosting đặc trưng cấu trúc | **0,706** | [0,694; 0,718] | 0,600 |
| TF-IDF SVM khớp | 0,714 | [0,703; 0,725] | 0,572 |
| Boosting trừ SVM | −0,008 | [−0,015; −0,0004] | |

Recall theo grade (boosting): TP 0,77; FP 0,19; BP 0,26. Macro-F1 không trọng số 0,755. Trọng số holdout: BP 73,9, FP 46,0, TP 31,1.

## Giới hạn
- **Không vượt SVM và không đạt mục tiêu.** Ba cấu hình boosting cho CV 0,594–0,600 gần nhau, nên không phải do chọn cấu hình kém. Giới hạn nằm ở thông tin: nếu chỉ dùng cấu trúc alert, FP và BP rất khó tách khỏi TP.
- **Holdout không tách tổ chức:** 98,5% tổ chức holdout có trong mẫu train và 82,1% văn bản đã gặp. Vì vậy 0,706 phản ánh trường hợp đã thấy tổ chức đó, giống mẫu công bố; CV tách tổ chức chỉ 0,600. Đây là ước lượng khái quát hóa sang tổ chức mới, thấp hơn đáng kể.
- Thử nghiệm chỉ có một lần chạy, mẫu train 60.000 trong 730.778, chưa dùng các trường khác (IP, thiết bị, hành động, vai trò entity) vì bị loại hoặc không có lúc suy luận. Các điểm số công khai cao hơn trên GUIDE dựa trên nhiều trường hơn; tôi không bảo đảm chạm được 0,80 hay 0,90 với các đặc trưng được phép.
- Chưa tính CI theo cụm tổ chức/văn bản cho holdout.
