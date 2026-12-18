# GUIDE — kiểm tra ngoài theo Amendment 8

## Máy 1

Từ thư mục gốc, dùng môi trường Python 3.12 của repo và hai file GUIDE_Train.csv, GUIDE_Test.csv trong `data/raw/guide/`.

```bash
.venv/bin/python -m src.data.guide
.venv/bin/python -m src.guide_eval baseline
.venv/bin/python -m src.guide_bundle
.venv/bin/python -m pytest -q
```

Mỗi file được đọc hai lượt theo khối. Khóa incident gồm OrgId và IncidentId. Lượt đầu đếm nhãn và lấy mẫu theo seed 42. Lượt sau lấy các dòng evidence của incident đã chọn. Văn bản liệt kê tối đa 20 AlertId khác nhau theo thời gian, đếm EntityType trên toàn bộ evidence và ghi tổng số alert nếu vượt 20. Không đưa ID tổ chức, ID incident, timestamp, EvidenceRole hay kết luận điều tra vào prompt. AlertTitle và DetectorId là mã số ẩn danh.

Các lựa chọn triển khai ngoài chi tiết đã đăng ký gồm chia gần đều 5.000 incident train theo ba nhãn, giữ riêng 200 incident để lấy 2 TP và 2 không-TP, dùng LinearSVC cân bằng lớp và chọn C trong {0,1 / 1 / 10} bằng macro-F1 không trọng số trên 5 fold train phân tầng nhị phân. TF-IDF được fit lại trong mỗi fold. SVM và LLM nhận cùng văn bản incident. Giữ nguyên system prompt Wazuh, nên có độ lệch ngữ cảnh với GUIDE. Ví dụ TP điền medium, không-TP điền low để đáp ứng schema. Đây là giá trị quy ước, không có nhãn priority để chấm.

## Máy 2

Giải nén `guide_machine2.zip` vào thư mục mới trên máy GPU, làm theo README.txt trong gói. Gói có văn bản đã xử lý và bốn ví dụ có nhãn, không chứa nhãn test hay CSV gốc. Ollama chạy cục bộ với qwen3:8b, temperature 0. Khi gián đoạn, chạy lại lệnh cuối ở cùng thư mục. Mỗi prompt giống hệt được dùng lại từ cache. Chuyển guide_predictions.jsonl, models.txt và ollama_version.txt về máy 1, giữ cache để đối chiếu.

## Sau khi có kết quả thật

Đặt các file trả về trong `results/guide/` rồi chạy ở máy 1.

```bash
.venv/bin/python -m src.guide_eval analyze results/guide/guide_predictions.jsonl
```

Mã kiểm tra ID và hash yêu cầu, sau đó ghi `results/guide/comparison.json`. G1 dùng cận dưới CI 95% của chênh lệch macro-F1 có trọng số (LLM trừ SVM), bootstrap ghép cặp phân tầng theo grade, 2.000 lần. Cận dưới dưới −0,05 không đạt tiêu chí không thua kém. Kết quả bỏ BP giữ nguyên dự đoán và chỉ lọc mẫu đánh giá. Tỉ lệ tự đóng dùng trọng số. Tỉ lệ đóng nhầm trên TP dùng Wilson vì mọi TP có cùng trọng số. Các nhóm trùng và mới theo văn bản chỉ dùng thăm dò, không chọn lại cấu hình.

## Kết quả trước khi có dự đoán Qwen3

GUIDE đánh giá ở cấp incident. Trong 730.778 incident train, 23.670 thiếu nhãn, còn 707.108 đủ điều kiện. Cả 303.220 incident test đều có nhãn. Hai tập không giao nhau theo cặp OrgId và IncidentId. Lấy 400 incident mỗi nhóm TP, FP, BP để đánh giá, rồi gán trọng số theo số incident từng nhóm trong test gốc. Phân tích chính gộp FP và BP thành không-TP.

Linear SVM trên TF-IDF của 5.000 incident train đạt **macro-F1 có trọng số 0,6840** (CI 95% 0,6576–0,7111, bootstrap 2.000 lần theo nhóm nhãn). Khi bỏ BP khỏi mẫu đánh giá và giữ nguyên mô hình, điểm là 0,7605. Hai phân tích có quần thể đích khác nhau.

Chỉ có 561 văn bản khác nhau trong 1.200 incident test sau khi gộp trường. Phân tích thăm dò sau khi xem baseline cho thấy macro-F1 là 0,6762 trên 846 incident có văn bản trùng train và 0,6926 trên 354 incident còn lại. Văn bản mới vẫn có thể dùng detector đã gặp. CI trên lấy mẫu lại từng incident và chưa tính phụ thuộc theo tổ chức hay mẫu văn bản. Vì vậy chưa thể suy rộng sang tổ chức mới.

Chưa có dự đoán Qwen3 trên GUIDE để kết luận G1 hoặc đánh giá tự đóng ở ngưỡng 0,95. Xem [thống kê mẫu](../results/guide/sample_summary.json) và [baseline](../results/guide/baseline.json).
