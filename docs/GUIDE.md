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

Kết quả LLM (18/12): Qwen3-8B không đạt G1 (macro-F1 0,469 so SVM 0,684; Δ −0,215, CI [−0,248, −0,182]); xem `results/guide/comparison.json` và `results/guide/clusters.json`. Gemma3-4B (thăm dò): 0,267, `results/guide_gemma/comparison.json`. Xem [thống kê mẫu](../results/guide/sample_summary.json) và [baseline](../results/guide/baseline.json).

## Model thứ hai (thăm dò): gemma3:4b

Gói `guide_gemma_machine2.zip` (tạo bằng `.venv/bin/python -m src.guide_gemma_eval build`) dành cho RTX 4050 (6 GB). `guide_machine2.zip` và cấu hình Qwen3, hash yêu cầu, G1, T30 giữ nguyên. Gói mới chỉ khác ở model và worker (`src/llm/guide_gemma.py`); `requests.json`, 1.200 mẫu, bốn ví dụ, schema, thử lại, fallback, nhiệt độ 0, ngữ cảnh 8192 và ngưỡng 0,95 giống hệt (file được sao nguyên byte từ zip cũ).

Khác biệt cấu hình, có chủ đích: Gemma3 không có chế độ suy luận, nên bỏ `think=False` khỏi `options`. Hash yêu cầu vì thế khác Qwen3 (model và options đều nằm trong hash) nên cache hai bên không dùng chung. Tên file riêng: `guide_gemma_cache.jsonl`, `guide_gemma_predictions.jsonl`. Gemma3 có thể trả JSON kém hơn Qwen3 với schema này; số fallback được báo trong kết quả.

**Lần chạy đầu trên máy GPU** (README trong gói có lệnh Windows): `ollama pull gemma3:4b`, rồi `python -m src.llm.guide_gemma --check` (3 incident, ghi vào `check/`), rồi `ollama ps`. `--check` in tỉ lệ GPU/CPU; PROCESSOR nên là `100% GPU`. Nếu có CPU offload thì báo lại tỉ lệ đó: độ trễ không so sánh được với lần chạy toàn GPU, nhưng dự đoán vẫn hợp lệ, nên khi smoke cho `source = llm` vẫn được chạy tiếp để lấy chỉ số chất lượng (không báo độ trễ như kết luận). Smoke dùng fallback thì dừng. Sau đó chạy lệnh không tham số để chạy đủ 1.200 incident; gián đoạn thì chạy lại đúng lệnh.

**Trả về:** `guide_gemma_predictions.jsonl` (1.200 dòng), `models.txt`, `ollama_version.txt`, `guide_gemma_cache.jsonl`. Đặt vào `results/guide_gemma/` rồi chạy ở máy 1:

```bash
.venv/bin/python -m src.guide_gemma_eval analyze results/guide_gemma/guide_gemma_predictions.jsonl results/guide_gemma/models.txt results/guide/guide_predictions.jsonl
```

Mã từ chối khi: `models.txt` (UTF-8 hoặc UTF-16 có BOM do PowerShell 5.1) không có `gemma3:4b`; thiếu, thừa hoặc sai ID; `cache_key` khác hash yêu cầu tính lại ở máy 1; cột `model` khác `gemma3:4b`; dự đoán Qwen3 không khớp cùng yêu cầu. Kết quả ghi `results/guide_gemma/comparison.json`: Gemma so với SVM (hàm `compare` của G1, bootstrap ghép cặp phân tầng theo grade) và Gemma trừ Qwen3 (cùng bootstrap, seed 42), kèm độ đồng thuận và số fallback. Tham số thứ ba (Qwen3) là tùy chọn. Không có cờ G1 trong file này.

**Khi nào thêm dataset có ích.** Gemma và Qwen3 chạy trên cùng 1.200 incident, nên khác biệt chỉ nói về model, không nói về dataset. Thêm dataset ngoài chỉ đáng làm khi: (1) cả hai model cùng ra kết luận trên GUIDE và cần xem kết luận có giữ được ở nguồn log khác; (2) phần "văn bản trùng train" (846/1.200) lấn át kết quả và cần tập có văn bản mới; (3) cần ước lượng độ biến thiên theo tổ chức, GUIDE chưa tách được. Nếu Gemma và Qwen3 đảo thứ tự so với SVM, ưu tiên kiểm tra model và prompt trước khi thêm dữ liệu.

## Thử nghiệm độ nhạy prompt (thăm dò)

**Câu hỏi:** kết quả GUIDE tệ có phải vì system prompt viết cho Wazuh không? **Thiết kế:** 2 model (qwen3:8b, gemma3:4b) × 2 prompt. Hai ô "prompt Wazuh" là hai lần chạy đã lưu (`results/guide/`, `results/guide_gemma/`), không chạy lại. Hai ô mới dùng một system prompt cố định cho incident GUIDE (`src/llm/guide_system.txt`, SHA-256 `2ee25e97…`), viết từ mô tả trường GUIDE (detector và title_id là mã ẩn danh, category là tactic, mitre, entities), phân biệt TP với FP và BP, giữ `priority` trong schema nhưng nói rõ không chấm điểm. Prompt đóng băng trước khi có dự đoán và không chỉnh theo kết quả test.

**Giữ nguyên, kiểm bằng mã** (`src.guide_prompt.swap`, chạy trong `build` và `analyze`): chỉ `messages[0]` đổi nội dung; mọi `messages[1:]` (ví dụ few-shot, thứ tự, văn bản incident), 1.200 ID và thứ tự giống hệt. Options từng model lấy trực tiếp từ worker cũ (Qwen3 có `think=False`, Gemma không có), cùng schema, thử lại, fallback, nhãn, trọng số, ngưỡng 0,95. `guide_machine2.zip`, `guide_gemma_machine2.zip`, `comparison.json` của G1 không bị ghi.

**Gói:** `output/GUIDE-prompt-machine2.zip` (`.venv/bin/python -m src.guide_prompt build`; không có nhãn test hay CSV gốc). README tiếng Việt cho Windows PowerShell, i7-13620H và RTX 4050 Laptop: chạy lần lượt Qwen3 rồi Gemma3, `--check` (3 incident mỗi model vào `check/`), chạy tiếp được khi gián đoạn, cache và đầu ra riêng từng ô (`guide_prompt_{qwen,gemma}_{cache,predictions}.jsonl`).

**Trả về:** hai file predictions (1.200 dòng), hai cache, `environment_qwen.json` và `environment_gemma.json` (phiên bản Ollama, digest model đầy đủ, tỉ lệ GPU/CPU đọc từ `/api/ps` lúc model còn nạp), `models.txt`, `ollama_version.txt`, thư mục `check/`. Đặt vào một thư mục rồi chạy ở máy 1:

```bash
.venv/bin/python -m src.guide_prompt analyze DIR
```

Mã từ chối khi: ID thiếu/thừa, hash yêu cầu không khớp hash tính lại (prompt mới), cột `model` sai, `models.txt` thiếu model, file môi trường thiếu digest. Kết quả `results/guide_prompt/comparison.json`, mỗi model: macro-F1 prompt cũ và mới so SVM (hàm `compare` của G1), hiệu mới trừ cũ (bootstrap ghép cặp phân tầng theo grade, 2.000 lần, seed 42), tỉ lệ dự đoán TP, đồng thuận cũ–mới, fallback, tự đóng ở 0,95 và TP đóng nhầm (Wilson). Thêm **tương tác** = (hiệu prompt Qwen3) − (hiệu prompt Gemma) với cùng bootstrap. Cờ `digest_matches_original_run` cho biết trọng số model có trùng lần chạy cũ không.

**Phạm vi và yếu tố gây nhiễu.** Thăm dò, không thuộc G1 hay T30, không dùng chọn lại cấu hình; chỉ một prompt mới nên "prompt tốt hơn" không suy ra từ đây. Một prompt đổi nhiều thứ cùng lúc (nội dung giải thích trường, cách định nghĩa TP/BP/FP, ngôn ngữ về priority), không tách được từng yếu tố. Prompt mới viết sau khi đã biết Qwen3 và Gemma kém, nên có thiên lệch kỳ vọng dù không xem nhãn test; kết quả dương cần lặp lại trên mẫu khác. Hai lần chạy cũ và hai lần mới có thể khác thời điểm, phiên bản Ollama và tỉ lệ GPU/CPU (ghi trong môi trường). Cả bốn ô dùng cùng 1.200 incident, 561 văn bản khác nhau, nên khoảng tin cậy theo incident hẹp hơn mức bất định theo tổ chức/văn bản (xem `clusters.json`). Tương tác chỉ mô tả hai model cụ thể, không phải "model nhỏ so với lớn". Độ trễ không so sánh nếu có CPU offload.
