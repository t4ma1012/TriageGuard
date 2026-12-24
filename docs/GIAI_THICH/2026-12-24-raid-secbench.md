# SecAlertBench: bỏ được bao nhiêu lượt duyệt alert, và mất bao nhiêu Attack

**Kết luận (400 alert test, 209 Attack, chỉ dùng metadata).** SVM huấn luyện lại trên phần dev của đích bỏ được 28% hàng đợi và đóng nhầm 7/209 Attack (3,3%). Qwen3 cục bộ với prompt và ngưỡng cũ (0,90/0,95) bỏ được 3% và đóng nhầm 5/209; 5 trong 12 alert nó đóng là Attack. Không chính sách nào cho phép tuyên bố an toàn để triển khai.

## Nguồn và điều khoản
- [Dxsssu/SecAlertBench](https://github.com/Dxsssu/SecAlertBench), commit `42a84889fda912ca432c994924a1ccd4b9df6274`, `secalertbench.json` (SHA-256 `33f95305d1c42f8e…2ea3`), README cùng commit (`e7be19b79d551afb…3351`).
- Repo **không có file LICENSE** tại commit này. Dữ liệu chỉ tải về `data/external/` (gitignore), không phân phối lại. Không chạy mã của repo. Chỉ xuất số gộp.
- Công bố chính chủ (README): 8.322 alert của 3 doanh nghiệp, 241 loại, nhãn Attack/Non-Attack, 16 LLM với nội dung alert đầy đủ: TPR trung bình 79,71%, FPR 44,13%, F1 70,92%. Chưa tìm thấy bản arXiv của bài. Bản xử lý không có mã doanh nghiệp.

## Giao thức (`configs/secbench_protocol.json`, khóa trước khi chấm test)
- **Đầu vào:** rule_name, attack_type, tên giai đoạn kill chain, proto, method, dport, rsp_status. Đây là **giả định** rằng các trường này có sẵn trước triage; tài liệu nguồn không xác nhận ai gán attack_type/kill chain.
- **Bỏ:** Label (tách ra trước khi dựng đặc trưng), IP, sport, host, xff, uri, parameter, header, body. Trường thiếu giá trị thì không ghi vào văn bản (alert vẫn giữ), không điền thay. 16 dòng có tên rule đáng ngờ được thay bằng `unlisted`. Phần bị mất: parameter không rỗng ở 6.078 dòng, req_body 4.561, rsp_body 6.241. Kết quả chỉ nói về phạm vi metadata.
- **Nhóm và chia:** 210/241 tên rule chỉ có một nhãn (4.851 dòng), nên chia theo mẫu tên rule (226 nhóm). Dev 5.184 dòng/69 nhóm, test 3.138/157, trùng nhóm 0, trùng bộ metadata 0. 2.334 bộ metadata duy nhất; 94 dòng thuộc bộ có hai nhãn.
- **Mẫu:** 400 alert test, ngẫu nhiên theo hash, không trọng số, không khử trùng (296 prompt duy nhất; 87 nhóm, hiệu dụng 27,7, nhóm lớn nhất 10%).
- **Lệch cần biết:** dev bị một mẫu rule chiếm 64% (số nhóm hiệu dụng 2,4). Tỉ lệ Attack ở test là 52%, toàn bộ benchmark là 30%.
- **LLM:** `qwen3:8b` (digest `500a1f067a9f`), `configs/prompts/system.txt` nguyên văn, 0-shot, temperature 0, seed 0. Không gửi `rule.level`; không dùng trường hay prompt của GUIDE. Ánh xạ: rule_name→`rule.description`, attack_type→`data.alert.category`, kill chain→`rule.groups`, còn lại→`data.proto`, `data.http.http_method`, `data.dstport`, `data.http.status`.
- **SVM:** TF-IDF + LinearSVC, **huấn luyện lại trên dev của đích** (không phải chuyển giao zero-shot). Không chạy SVM đóng băng từ AIT/GUIDE vì khác schema. Điểm .90/.95 của SVM là recall Attack đo bằng dự đoán out-of-fold trên dev; .90/.95 của Qwen3 là ngưỡng confidence. Hai trục này khác nhau.
- **Lỗi:** câu trả lời không hợp lệ thì chuyển người, có đếm. `evaluate` từ chối chấm khi lượt chạy còn dở.
- Trước khi khóa: đã xem số nhãn gộp theo từng cột; đo giờ trên 4 alert dev rồi nâng mẫu 300→400.

## Kết quả trên 400 alert (CI 95% bootstrap theo mẫu rule)
"Đóng nhầm" = Attack bị đóng / 209. "Cận nhóm" = cận trên một phía 95% của tỉ lệ mẫu rule có Attack mà bị đóng ít nhất một.

| Chính sách | Bỏ duyệt | Đóng nhầm | Recall Attack [CI] | Macro-F1 [CI] | Cận nhóm |
|---|---|---|---|---|---|
| Luôn chuyển người | 0 | 0/209 | 1,000 | 0,343 [0,276; 0,398] | 4,9% |
| SVM mặc định | 113 = 28,2% [18,6; 37,9] | 7 = 3,3% | 0,967 [0,930; 1,000] | 0,756 [0,654; 0,828] | 12,4% |
| SVM điểm .90 | 144 = 36,0% [24,7; 47,8] | 17 = 8,1% | 0,919 [0,855; 0,967] | 0,792 [0,696; 0,861] | 26,6% |
| SVM điểm .95 | 129 = 32,3% [21,3; 43,3] | 11 = 5,3% | 0,947 [0,884; 0,995] | 0,781 [0,680; 0,857] | 14,6% |
| Qwen3 mặc định | 120 = 30,0% [18,2; 44,9] | 84 = 40,2% | 0,598 [0,381; 0,802] | 0,371 [0,267; 0,474] | 54,8% |
| Qwen3 ≥ .90 hoặc ≥ .95 | 12 = 3,0% [0,8; 6,0] | 5 = 2,4% | 0,976 [0,933; 1,000] | 0,376 [0,300; 0,445] | 12,4% |
| Đồng thuận SVM + Qwen3 ≥ .90/.95 | 0 | 0/209 | 1,000 | 0,343 | 4,9% |

- LLM: 400/400 câu trả lời hợp lệ ngay lần đầu, 0 phải chuyển người do lỗi. 292/400 có confidence 0,95; không có giá trị trong [0,90; 0,95) nên hai ngưỡng trùng nhau. Tổng 3.389 s, trung vị 8,1 s/alert (CPU). Đây là giờ máy, không phải phút analyst.
- SVM trên toàn bộ 3.138 alert test: mặc định bỏ 27,7%, đóng nhầm 70/1.643 (4,3%); điểm .90: 36,1%, 145 (8,8%), recall 0,912 (trên mục tiêu 0,90); điểm .95: 30,9%, 88 (5,4%), recall 0,946 (dưới mục tiêu 0,95).
- **Độ nhạy (bảng riêng, chia theo bộ metadata thay vì theo rule):** 3.511/3.874 alert test có mẫu rule đã xuất hiện ở dev; bộ metadata không trùng. Tập này khác test chính (chung 1.748 alert). SVM mặc định bỏ 53,8%, đóng nhầm 27/1.481 (1,8%), macro-F1 0,904. Khi rule đã thấy, số đẹp hơn nhiều; vì hai tập test khác nhau, chưa tách được bao nhiêu chênh lệch là do rule đã thấy.

## Hậu kiểm: 20 cách chia theo mẫu rule (thăm dò, chạy sau khi đã xem kết quả)
Chỉ SVM, chia lại và huấn luyện lại với seed 0–19; không chạy lại LLM; kết quả đã khóa giữ nguyên. Số liệu: `results/secbench/svm_seeds.json`, lệnh `$PY -m src.secbench_seeds`.

| SVM | Bỏ duyệt: trung vị [min; max] | Attack bị đóng: trung vị [min; max] |
|---|---|---|
| Mặc định | 38,7% [18,0; 90,3] | 5,7% [0,5; 24,1] |
| Điểm .90 | 48,3% [23,6; 90,4] | 8,7% [0,8; 37,7] |
| Điểm .95 | 38,2% [18,0; 81,8] | 3,9% [0,3; 25,6] |

Kết quả phụ thuộc rất mạnh vào việc mẫu rule nào rơi vào dev. Tập test cũng đổi cỡ từ 1.315 đến 4.161 alert (270–1.986 Attack) vì có mẫu rule rất lớn. **Không nên đọc 28% / 3,3% như ước lượng ổn định**, và điểm .90/.95 chọn trên dev không giữ được mục tiêu recall ở một số cách chia. CI bootstrap ở bảng chính không bao gồm biến thiên này. Các cách chia chồng nhau, nên khoảng min–max không phải khoảng tin cậy.

## So với GUIDE hồi cứu (đơn vị khác, không gộp số)
GUIDE là **incident**, 1.200 ca, có trọng số (`docs/GUIDE_RAID.md`): SVM bỏ 64,2% và đóng nhầm 101/400 TP; đồng thuận .90 bỏ 42,0%, đóng nhầm 73/400; Qwen3 .95 không đóng ca nào. SecAlertBench là **alert**. Điểm chung chỉ là định tính: giảm duyệt đi kèm đóng nhầm, và confidence của LLM quá thô để điều khiển. G1, 81 TP chưa dùng và kết quả cũ không bị đụng tới.

## Đóng góp thêm cho bài đo lường RAID, và giới hạn
Benchmark gốc đánh giá phân loại (TPR/FPR/F1) trên nội dung đầy đủ. Phần thêm ở đây là đo **hàng đợi duyệt**: phần bỏ được đi kèm số Attack bị đóng, CI theo nhóm rule, và chênh lệch giữa rule mới với rule đã thấy. Chưa rà soát đủ tài liệu để tuyên bố đây là điểm mới.

Giới hạn:
- Không có phép so trực tiếp với số của benchmark: khác đầu vào, model, mẫu và tỉ lệ lớp.
- Không có mã doanh nghiệp: **không** suy ra được gì về an toàn xuyên tổ chức.
- Không đo phút analyst, không đo mức incident.
- Một nguồn, một lần chia cho kết quả chính (xem hậu kiểm), một model nhỏ; prompt viết cho Wazuh/AIT.
- Mẫu tên rule là heuristic; rule gần nghĩa nhưng khác tên vẫn có thể nằm ở hai phía.
- Nhãn và thời điểm có sẵn của metadata chưa kiểm được độc lập.
- Cần thêm: dữ liệu có mã tổ chức và thời gian, SOC duyệt ngân sách đóng nhầm.

## Tái tạo
Tại gốc worktree; `PY` = venv của checkout chính; Ollama cục bộ đã có `qwen3:8b`.

```bash
PY=/home/t4ma/projects/PPHM/.venv/bin/python; export PYTHONDONTWRITEBYTECODE=1
D=data/external/secalertbench/42a84889; mkdir -p $D
curl -sfL "https://raw.githubusercontent.com/Dxsssu/SecAlertBench/42a84889fda912ca432c994924a1ccd4b9df6274/0x02.%20Processed%20SecAlertBench%20Dataset/secalertbench.json" -o $D/secalertbench.json
OLLAMA_MODELS=/home/t4ma/projects/PPHM/.ollama_models /home/t4ma/projects/PPHM/tools/ollama/bin/ollama serve &
$PY -m src.secbench llm        # ~1 giờ CPU, chạy tiếp được; từ chối nếu prompt/mẫu đổi
$PY -m src.secbench evaluate   # -> results/secbench/{results,audit}.json
$PY -m pytest -q -p no:cacheprovider tests
```
`freeze` đã chạy một lần và từ chối ghi đè. Dự đoán và cache nằm ở `data/interim/secbench/` (gitignore). Mã không được băm trong protocol; SHA-256 của `src/secbench.py` lúc khóa: `69adb8b68f4a313c…e255da7`.
