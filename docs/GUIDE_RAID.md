# RAID: chính sách tự đóng khi đổi tổ chức — khả thi, kết quả hồi cứu, giao thức

**Kết luận.** Dữ liệu GUIDE cục bộ **không đủ cho nhánh xác nhận** ở mức rủi ro 1%. Nhánh này **dừng**, không chấm điểm incident nào chưa dùng. Mọi số hiệu năng dưới đây là **hồi cứu** trên mẫu 1.200 incident đã mở. Không có suy luận LLM mới ngoài một câu thử "ok".

Nguồn: kế hoạch `RAID_RESEARCH_PLAN.md` · chính sách `configs/raid_policy.json` (mức rủi ro **tạm đặt**, SOC chưa duyệt, không phải đăng ký trước) · số liệu `results/guide_raid/{audit,retro}.json`.

## 1. Kiểm toán nguồn (`src/guide_raid_audit.py`)

| Phân vùng | Dòng | Tổ chức | Incident (có nhãn) | TP |
|---|---|---|---|---|
| GUIDE_Train.csv | 9.516.837 | 5.769 | 730.778 (707.108) | 145.586 |
| GUIDE_Test.csv | 4.147.992 | 4.400 | 303.220 (303.220) | 62.540 |

- **Manifest:** không thiếu manifest nào. 9/9 mẫu cũ (SVM train 5.000, few-shot 200, eval 1.200, F1 train 60.000 / holdout 6.000, chuỗi fit 45.000 / val 12.000 / test 12.000, lịch sử 1.404) được rút lại từ CSV gốc theo seed và **trùng khít tập** với file đã lưu. Hợp lại: 131.070 incident, 4.434/6.115 tổ chức.
- **Trùng phân vùng:** 0 khóa (OrgId, IncidentId) chung; 4.054 tổ chức có ở cả hai; 257.060 cặp (OrgId, AlertId) có ở cả hai. Vì vậy "tổ chức mới" phải xét trên **hợp hai phân vùng**, và hai phân vùng không độc lập ở mức alert.
- **Còn chưa dùng:** 1.681 tổ chức; 1.285 có incident có nhãn; 2.453 incident (FP 2.244, BP 128, **TP 81**).
  - Train: 921 tổ chức, 1.441 incident, **0 TP** (lần lịch sử đã lấy hết).
  - Test: 730 tổ chức, 1.012 incident, 81 TP.
- **Tập trung TP:** 72 tổ chức mang TP, tối đa 2 TP/tổ chức, 10 tổ chức lớn nhất giữ 23%, số tổ chức hiệu dụng (nghịch đảo Herfindahl) 66.
- **Trùng văn bản:** 59/81 TP (và 897/1.012 incident Test còn lại) có văn bản đầu vào trùng nguyên văn với văn bản đã dùng.
- **Đã đụng tới gì:** chỉ đếm nhãn gộp và băm văn bản. Không chấm điểm, không chọn ngưỡng trên phần chưa dùng. Lần nghiên cứu lịch sử trước đây đã đọc alert không nhãn của mọi tổ chức Train (làm đặc trưng).
- **Phạm vi kiểm:** dữ liệu và manifest trong checkout chính. 8 file `requests.json` trong các gói zip máy 2 đều đúng bằng 1.200 incident eval. "Không thiếu manifest" là xét trên 9 mẫu mà mã trong repo sinh ra. Công việc ngoài máy này (nếu có) không kiểm được.

## 2. Khả thi thống kê

Đại lượng rủi ro: trung bình trên các tổ chức có TP của tỉ lệ TP bị tự đóng. Cận: Clopper-Pearson một phía 95% trên tỉ lệ **tổ chức có ít nhất một TP bị đóng**, luôn ≥ rủi ro trên. Power và các xác suất dưới đây tính theo **tỉ lệ tổ chức có ít nhất một TP bị đóng**, đại lượng mà cận kiểm. Giả định: các tổ chức là mẫu độc lập cùng phân bố với quần thể đích. Không cần giả định gì về tương quan trong tổ chức.

| Mức | α | Số tổ chức có TP tối thiểu (0 ca bỏ sót) | Để đạt power 80% khi rủi ro thật = nửa mức |
|---|---|---|---|
| 1% | 0,05 | 299 | 1.941 |
| 1% | 0,05/3 (3 chính sách) | 408 | 2.686 |
| 5% | 0,05 | 59 | 361 |
| 5% | 0,05/3 | 80 | 533 |

Với 72 tổ chức và **0** ca bỏ sót, cận trên là 4,1% (α=0,05) hoặc 5,5% (α=0,05/3). Với 81 TP coi là độc lập: 3,6%. Do đó:
- 1% (mục tiêu chính tạm đặt): **không thể**, kể cả khi mô hình hoàn hảo.
- 5% với 3 chính sách: **không thể**. Với đúng 1 chính sách: chỉ đạt nếu 0 ca bỏ sót; xác suất đó là khoảng 48% khi 1% tổ chức thật sự có bỏ sót, 16% khi 2,5% (72 tổ chức).
- Phần còn lại là các tổ chức nhỏ sót lại sau nhiều lần rút, không đại diện cho "tổ chức mới".

Không dùng 81 TP này. Giữ nguyên chúng.

## 3. Kết quả HỒI CỨU trên 1.200 incident đã mở (`retro`)

400 TP thuộc 177 tổ chức; 479 tổ chức tổng. Coverage = tỉ trọng incident được bỏ lượt duyệt, có trọng số quần thể. "Bỏ sót" = TP bị đóng / 400 (không trọng số; trong một lớp trọng số bằng nhau). CI: bootstrap 2.000 lần theo tổ chức. Cận = theo tổ chức, một phía 95%, **không** hiệu chỉnh đa so sánh.

| Chính sách | Đóng | Coverage [CI 95%] | Bỏ sót [CI 95%] | Cận tổ chức |
|---|---|---|---|---|
| Luôn chuyển người | 0/1200 | 0 | 0/400 (0 theo định nghĩa) | — |
| SVM (quyết định mặc định) | 701 | 64,2% [58,7; 69,3] | 101/400 = 25,3% [17,9; 32,8] | 40,8% |
| Qwen3 ≥ 0,90 | 744 | 62,8% [56,4; 69,1] | 264/400 = 66,0% [58,3; 72,9] | 66,1% |
| Đồng thuận SVM+Qwen3 ≥ 0,90 | 440 | 42,0% [34,9; 49,3] | 73/400 = 18,3% [11,3; 25,9] | 27,2% |
| Qwen3 ≥ 0,95 (ngưỡng prereg) | 0 | 0 | 0/400 | 1,7% (≥1% dù 0 ca) |
| Đồng thuận ≥ 0,95 | 0 | 0 | 0/400 | 1,7% |
| Qwen3 prompt GUIDE ≥ 0,90 | 886 | 73,9% [69,3; 78,1] | 274/400 = 68,5% | 67,7% |
| Đồng thuận (prompt GUIDE) ≥ 0,90 | 586 | 53,6% [47,4; 59,2] | 83/400 = 20,8% | 32,6% |
| Gemma3 ≥ 0,90 | 110 | 10,3% | 35/400 = 8,8% | 13,4% |
| Đồng thuận Gemma3 ≥ 0,90 | 109 | 10,2% | 34/400 = 8,5% | 12,7% |

So ghép cặp với SVM (đồng thuận Qwen3 0,90 trừ SVM): coverage [−28,2; −17,0] điểm %, bỏ sót [−10,2; −4,3] điểm %. Đây là đánh đổi, không chính sách nào đạt 1% hay 5%.

**Đường rủi ro/coverage.**
- Confidence của LLM chỉ có 2–3 mức. Không ngưỡng Qwen3/Gemma/đồng thuận nào có coverage > 0 mà cận ≤ 5%.
- SVM có điểm liên tục. Ngưỡng tốt nhất **chọn ngay trên mẫu này** đóng 208/1200 (coverage 20,5%), bỏ sót 3/400, cận 4,3%. Con số này lạc quan vì chọn và chấm trên cùng dữ liệu; chỉ dùng làm giả thuyết cho dữ liệu mới. Ở 1%: coverage 0.

**Độ nhạy.** 846/1200 văn bản trùng với SVM train, 1.066/1200 incident thuộc tổ chức đã có trong SVM train. Trên 134 incident của tổ chức SVM chưa thấy (47 TP, 45 tổ chức): SVM bỏ sót 10/47, coverage 52,7%; đồng thuận 0,90 bỏ sót 3/47, coverage 24,9%, cận 16,3%. Mẫu quá nhỏ để kết luận.

**Nguồn gốc cache và mô hình.**
- 4 file dự đoán: 1.200/1.200 khóa cache tính lại khớp và có trong cache; 561 khóa khác nhau (văn bản lặp); 0 fallback.
- SVM refit (C=1,0) khớp 1.200/1.200 quyết định đã lưu.
- Ollama cục bộ `tools/ollama` 0.40.17, `qwen3:8b` digest `500a1f067a9f…` khớp lần chạy gốc. WSL không dùng GPU (size_vram=0); một lượt thử gồm nạp model mất 57 s. Muốn chạy nhiều phải dùng máy có GPU. `gemma3:4b` không có trong kho model cục bộ; nhánh Gemma chỉ dùng dự đoán đã lưu.

## 4. Giao thức cho dữ liệu độc lập mới

**Dữ liệu cần:** nguồn hoặc giai đoạn mới được phép truy cập, tổ chức không nằm trong bất kỳ mẫu nào ở mục 1 (và không thuộc GUIDE đã dùng). Tối thiểu cho phép đạt được ở 5% với 3 chính sách: 80 tổ chức có TP cho **mỗi** phần calibration và test, nên có 533 để đủ power. Cho 1%: 408, nên có 2.686. Cần nhãn TP và trọng số lấy mẫu; trường đầu vào phải có sẵn tại lúc quyết định.

**Đầu vào** CSV cho mỗi phần: `org,incident,label_tp,weight,svm_score,llm_is_tp,llm_confidence`. `svm_score` = decision_function của SVM đã đóng băng (huấn luyện trên `guide_train`, C=1,0). Thiếu dự đoán = để trống: chuyển người, được đếm. Chạy dở dang thì để trống phần còn lại và báo số `missing`; không bỏ dòng.

**Trình tự:** khóa mẫu và seed → suy luận (cùng prompt, options, schema; giữ cache) → `calibrate` (một lần, đóng băng ngưỡng theo fixed-sequence từ chặt đến lỏng) → `evaluate` (một lần, tổ chức test rời calibration, α/3, bootstrap ghép cặp theo tổ chức). Chỉ công nhận mức giảm duyệt khi `risk_target_met`. Không đạt thì coverage = 0, vẫn báo. Script không ghi đè file frozen/kết quả đã có và từ chối khi mã hoặc chính sách đổi; nó **không** ngăn được việc đổi tên file để chạy lại, đó là kỷ luật của người chạy. Mức giảm duyệt được tuyên bố là trường `claimed_coverage` (0 khi không đạt).

Chưa có sẵn: bộ chuyển dữ liệu mới thành CSV trên (phụ thuộc định dạng nguồn). Phân tích độ nhạy theo văn bản trùng cần làm thêm khi có nguồn.

## 5. Bàn giao cho analyst

1. **Mức rủi ro** (quyết trước khi xem test mới): tỉ lệ TP tối đa được phép tự đóng (đang tạm đặt 1%, phụ 5%); loại sự cố luôn phải chuyển người.
2. **Ca ẩn:** `data/interim/guide_raid/analyst_cases.csv`, 60 incident (20 mỗi grade, văn bản khác nhau, từ mẫu đã mở). Mỗi analyst nhận một bản sao, chấm độc lập, không xem `analyst_key.csv`, dự đoán hay nhau. Điền: TP/không-TP/thiếu ngữ cảnh; đủ bằng chứng để đóng; bắt buộc chuyển người; trường nào chỉ biết sau triage. Báo đồng thuận trước phân xử. 60 ca là thử nghiệm mô tả, không đủ để ước lượng tỉ lệ bỏ sót. Văn bản GUIDE là mã ẩn danh nên "thiếu ngữ cảnh" có thể chiếm đa số; đó cũng là một kết quả.
3. **Thời gian:** chỉ cần khi muốn tuyên bố tiết kiệm thời gian: đo giây/ca, có và không có hỗ trợ, phân ca ngẫu nhiên, cân bằng thứ tự. Hiện không có số nào; chỉ được nói "lượt duyệt mô phỏng".

## 6. Cần dữ liệu độc lập mới cho

Mọi tuyên bố về giới hạn bỏ sót trên tổ chức mới, chọn ngưỡng (kể cả ngưỡng SVM coverage 20,5% ở trên), lợi ích của đồng thuận, và so sánh xác nhận giữa các chính sách.

## Tái tạo

Chạy tại gốc worktree; `P` = checkout chính (chỉ đọc).

```bash
P=/home/t4ma/projects/PPHM; export PYTHONDONTWRITEBYTECODE=1; PY=$P/.venv/bin/python
$PY -m src.guide_raid_audit --primary $P      # ~8 phút; xóa results/guide_raid/audit.json để chạy lại
$PY -m src.guide_raid retro --primary $P      # vài giây
$PY -m src.guide_raid handoff --primary $P    # một lần
$PY -m pytest -q -p no:cacheprovider tests
# dữ liệu mới:
$PY -m src.guide_raid calibrate --data cal.csv --frozen frozen.json
$PY -m src.guide_raid evaluate --data test.csv --frozen frozen.json --out final.json
```
