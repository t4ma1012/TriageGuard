# SecAlertBench: ngân sách 5% tính theo alert và bỏ từng trường — 2026-12-25

## Tóm tắt (3 dòng)
- Đã làm: hiệu chỉnh lại ngưỡng 5% trên đủ 704 alert hiệu chỉnh, chạy 4 nhánh trường dữ liệu trên cùng 400 alert, và kiểm nguồn gốc từng trường.
- Kết quả: đủ trường, SVM bỏ duyệt 105/400 và đóng nhầm 8/209 Attack; Qwen3 bỏ duyệt 24/400 và đóng nhầm 7/209. Đây là mức **thực nghiệm**, không phải bảo đảm. Nguồn: `results/secbench_alert5/results.json`.
- Bạn cần làm: không bắt buộc. Tất cả là thăm dò, vì tập test đã mở từ trước.

## Phép 1: rủi ro 5% theo alert
Rủi ro = Attack bị đóng / tổng Attack. Ngưỡng chọn riêng cho từng model và từng nhánh, trên các mẫu rule không có trong tập fit hay test.

**Dữ liệu dùng được**

| Phần | Alert | Attack | Mẫu rule | Mẫu rule có Attack | Bộ metadata khác nhau | Alert lặp lại bộ đã có |
|---|---|---|---|---|---|---|
| Fit (SVM) | 4.480 | 408 | 35 | 33 | 467 | 4.013 |
| Hiệu chỉnh | 704 | 445 | 34 | 32 | 272 | 432 (201 là Attack) |
| Test | 400 | 209 | 87 | 60 | 296 | 104 (12 là Attack) |

- Giữ mọi dòng đủ điều kiện và số lần lặp gốc. Loại 0 dòng do trùng giữa các phần, ở cả 4 nhánh. Prompt trùng chỉ được tính một lần để đỡ tốn máy; mỗi alert vẫn được đếm riêng.
- "Lặp" là trùng 7 trường metadata. Chưa kiểm tra trùng toàn bản ghi, vì không đọc payload.
- Được phép đóng nhầm tối đa 22/445 Attack khi hiệu chỉnh.

**Kết quả (đủ trường)**

| Model | Hiệu chỉnh: đóng / Attack | Test: đóng / 400 [CI 95%] | Test: Attack bị đóng / 209 [CI 95%] |
|---|---|---|---|
| SVM | 149 / 21 (4,7%) | 105 = 26,3% [14,4; 38,3] | 8 = 3,8% [1,3; 8,0] |
| Qwen3 | 19 / 18 (4,0%) | 24 = 6,0% [2,6; 10,9] | 7 = 3,3% [0,7; 8,2] |

**Ba điều phải đọc kèm**
1. **Một mẫu rule quyết định mẫu số.** Nó chiếm 292/445 Attack hiệu chỉnh (65,6%), và không bị đóng nhầm lần nào ở nhánh đủ trường. Ở 31 mẫu rule còn lại, SVM đóng nhầm 21/153 (13,7%) và Qwen3 18/153 (11,8%). Phép tách này làm sau khi đã thấy kết quả.
2. **Bỏ mẫu rule đó ra thì kết quả đổi hẳn.** Qwen3 trở về "luôn duyệt" ở cả 4 nhánh. SVM đủ trường còn đóng 65 alert, nhầm 2. Lần trước Qwen3 không có ngưỡng nào đạt 5% vì mỗi bộ metadata chỉ tính một lần. Lần này nó đạt nhờ mẫu số lớn hơn, không phải vì model tốt hơn: 18/19 alert nó đóng khi hiệu chỉnh là Attack.
3. **Không có bảo đảm thống kê.** Alert cùng mẫu rule phụ thuộc nhau, nên đơn vị hợp lý là mẫu rule. Cần ít nhất 59 mẫu rule có Attack và không sót lần nào; ở đây chỉ có 32. Giá trị p tốt nhất có thể là 0,194, nên quy trình kiểm định tuần tự dừng ngay bước đầu. Vì vậy không tìm ngưỡng "có chứng nhận", và không nới 5%.

## Phép 2: bỏ từng trường
Cùng 400 alert, cùng prompt, cùng thứ tự dòng. Mỗi nhánh chỉ xóa dòng tương ứng. SVM được huấn luyện lại cho từng nhánh.

**Số đóng / số Attack bị đóng (trên 400 / 209)**

| Nhánh | SVM mặc định | SVM ngưỡng 5% | Qwen3 mặc định | Qwen3 ngưỡng 5% |
|---|---|---|---|---|
| Đủ trường | 78 / 5 | 105 / 8 | 120 / 84 | 24 / 7 |
| Bỏ `attack_type` | 110 / 10 | 107 / 8 | 152 / 91 | 32 / **16 (7,7%)** |
| Bỏ `kill_chain_all` | 89 / 8 | 113 / **13 (6,2%)** | 163 / 87 | 16 / 0 |
| Bỏ cả hai | 122 / 10 | 122 / 10 | 239 / 127 | 26 / 10 |

Hai ô in đậm vượt 5% trên test dù đạt 5% khi hiệu chỉnh.

**Chênh lệch tỉ lệ Attack bị đóng, điểm phần trăm [CI 95% từng phép]**

| | Bỏ `attack_type` | Bỏ `kill_chain_all` | Bỏ cả hai | Tương tác |
|---|---|---|---|---|
| SVM mặc định | +2,4 [−0,5; 5,6] | +1,4 [0,0; 4,0] | +2,4 [−0,5; 6,0] | −1,4 [−2,8; 0,0] |
| SVM 5% | 0,0 [−2,8; 2,2] | +2,4 [−1,6; 6,2] | +1,0 [−2,5; 4,5] | −1,4 [−5,1; 2,6] |
| Qwen3 mặc định | +3,3 [−18,3; 24,4] | +1,4 [−4,1; 5,3] | **+20,6 [6,6; 38,3]** | +15,8 [2,2; 27,0] |
| Qwen3 5% | +4,3 [−1,4; 13,2] | −3,3 [−8,2; −0,6] | +1,4 [−3,6; 7,1] | +0,5 [−5,3; 6,3] |

**Chênh lệch tỉ lệ bỏ duyệt, điểm phần trăm [CI 95% từng phép]**

| | Bỏ `attack_type` | Bỏ `kill_chain_all` | Bỏ cả hai | Tương tác |
|---|---|---|---|---|
| SVM mặc định | **+8,0 [3,8; 13,3]** | +2,8 [−1,3; 8,3] | **+11,0 [5,3; 18,5]** | +0,3 [−2,7; 3,9] |
| SVM 5% | +0,5 [−5,1; 5,9] | +2,0 [−2,5; 7,7] | +4,3 [−2,3; 11,9] | +1,8 [−2,2; 6,2] |
| Qwen3 mặc định | +8,0 [−6,1; 20,8] | +10,8 [2,0; 22,7] | **+29,8 [16,6; 44,4]** | +11,0 [2,7; 19,6] |
| Qwen3 5% | +2,0 [−3,1; 8,0] | −2,0 [−5,3; 0,9] | +0,5 [−3,5; 4,6] | +0,5 [−4,2; 5,4] |

In đậm = khoảng tin cậy vẫn không chứa 0 sau khi hiệu chỉnh cho cả 32 phép so (Bonferroni). Tương tác = "bỏ cả hai" trừ đi tổng hai tác động riêng lẻ.

**Đọc thế nào**
- Rõ nhất: Qwen3 mặc định đóng nhầm nhiều hơn hẳn khi mất **cả hai** trường; khoảng đã hiệu chỉnh là [1,8; 47,3].
- Từng trường riêng lẻ, và tương tác: **chưa kết luận được**. Tương tác của Qwen3 mặc định (+15,8) gợi ý hai trường thay thế nhau, nhưng khoảng đã hiệu chỉnh [−2,5; 32,3] chứa 0.
- Sau khi đặt ngưỡng 5%, không phép so nào vượt qua hiệu chỉnh.
- Độ nhạy thấp. Với tỉ lệ Attack bị đóng, mức chênh lệch phát hiện được (xấp xỉ, 80% lực) là 2,7–8,1 điểm cho SVM và 7,8–46,4 điểm cho Qwen3. "Không thấy khác" không có nghĩa là "không khác".
- Khoảng tin cậy giữ cố định SVM và ngưỡng đã chọn, nên chưa tính biến động khi hiệu chỉnh. Khi bỏ lần lượt từng mẫu rule hiệu chỉnh, SVM đủ trường đóng từ 65 đến 111 alert và nhầm từ 2 đến 11 Attack.

## Phép 3: các trường có sẵn lúc triage không?
Nguồn: repo tác giả, commit `42a84889fda912ca432c994924a1ccd4b9df6274`. A, B, C là `enterprise_{a,b,c}_examples.json` trong thư mục `0x01`, mỗi doanh nghiệp 3 ví dụ. Chỉ đọc tên khóa và giá trị metadata. Số đếm: `results/secbench_alert5/provenance.json`.

| Trường | Có trong bản xử lý | Khóa cùng tên ở A (dòng) | Khóa gần nghĩa ở B, C (dòng; cách ghép là của mình) |
|---|---|---|---|
| `rule_name` | 8.322 | 19, 75, 134 | B `threat_name` 10, 27, 44; C `event_name` 6, 30, 54 |
| `attack_type` | 8.322 | 10, 66, 124 | B `secondary_alert_type` 9, 26, 43; C `security_type` 7, 31, 55 |
| `kill_chain_all` | 8.322 | 25, 82, 141 | B `attack_stage` 14, 31, 48; C **không có** |
| `proto` | 8.322 | 26, 83, 142 | B, C không có khóa riêng |
| `method` | 8.317 | 17, 73, 132 | B không có; C `response_method` 21, 45, 69 (giá trị "无", tức "không có") |
| `dport` | 8.322 | 34, 91, 150 | B không có; C `destination_port` 12, 36, 60 |
| `rsp_status` | 8.317 (894 giá trị 0) | 35, 92, 151 | B, C không có khóa riêng |

**Kết luận cho từng trường**

| Trường | Có trong bản xuất thô | Thiết bị sinh ra lúc phát hiện | Analyst gán |
|---|---|---|---|
| `rule_name` | Có ở A; B, C có khóa gần nghĩa | Có khả năng cao, tài liệu không nói rõ | Không thấy dấu hiệu |
| `attack_type` | Có ở A; B, C có khóa gần nghĩa | Có khả năng, **chưa xác nhận** | Không thấy dấu hiệu, **chưa loại trừ** |
| `kill_chain_all` | Có ở A; B chỉ có tên giai đoạn, không có mã; C không có | Có khả năng ở A; **không rõ** ở B, C | **Chưa loại trừ** việc điền thêm khi chuẩn hóa |
| `proto`, `method`, `dport` | Có ở A; B, C thiếu một phần | Có khả năng: thuộc tính của lưu lượng | Không thấy dấu hiệu |
| `rsp_status` | Có ở A | Chỉ có sau khi máy chủ trả lời; không dùng được cho quyết định chặn trước phản hồi | Không thấy dấu hiệu |

**Bằng chứng**
- README dòng 44: alert do IDS/IPS, WAF và nền tảng kiểm tra lưu lượng sinh ra. Dòng 51: bản xử lý giữ các trường "required for Tier-1 alert triage", gồm alert type và rule name; mốc thời gian đã bị xóa. `kill_chain_all` chỉ xuất hiện trong bản ghi mẫu (dòng 63), không được giải thích.
- README dòng 7 chỉ nói có "standardization and annotation". Không nói ai gán, gán trường nào, hay ánh xạ B, C sang khóa chung ra sao.
- `rule_name` gần như quyết định hai trường kia: 239/241 tên rule chỉ có một `attack_type`, 240/241 chỉ có một `kill_chain_all`. Điều này khớp với giả thuyết chúng lấy từ danh mục rule, nhưng không chứng minh thời điểm.
- Ở A, `@timestamp` chỉ muộn hơn `write_date` 5, 6 và 7 giây (dòng 5/54, 61/112, 119/170; giả định múi giờ +08:00). Bản ghi ra đời sát lúc phát hiện, nhưng không loại trừ việc sửa trường sau đó.
- **Điểm đáng ngờ:** cả 8.322 dòng dùng đúng dạng mã `tên:0x…` của A, trong khi ví dụ B không có mã và ví dụ C không có trường giai đoạn. Hoặc dữ liệu chủ yếu theo định dạng A, hoặc trường này được điền khi chuẩn hóa. Bản xử lý không có mã doanh nghiệp nên không phân biệt được.
- Không tìm thấy bài báo của tác giả: arXiv trả 0 kết quả; Crossref, OpenAlex và tìm web không ra bài này. Không tìm được tài liệu nhà cung cấp cho các khóa trên. Chưa liên hệ ai.

**Hệ quả:** nhánh "bỏ cả hai" là phép kiểm thận trọng nhất, vì không dựa vào hai trường chưa rõ thời điểm.

## Đã làm gì, từng bước
1. Claude Opus 5.6 viết mã, thử toàn bộ quy trình bằng câu trả lời giả và nhãn xáo trộn, rồi khóa giao thức lúc 21:28 ngày 24/12, trước khi chấm điểm.
2. Qwen3:8b chạy cục bộ 21:28–00:18. 4.416/4.416 dòng hợp lệ ngay lần đầu, 0 lỗi, 0 lần khởi động lại. Có 1.280 prompt mới; phần còn lại lấy từ cache cũ, đã đối chiếu từng khóa.
3. Gửi lại 12 prompt cũ: 12/12 quyết định giống hệt, 10/12 giống từng chữ.
4. Tính lại độc lập bằng mã riêng: 56 phép kiểm khớp. Chạy lại `evaluate` ra file trùng từng byte.
5. Test toàn dự án: 119 đạt, 1 bỏ qua. Chưa có review chéo; Codex sẽ tính lại độc lập.

## File thay đổi
| File | Nội dung |
|---|---|
| `configs/secbench_alert5_protocol.json` | giao thức đã khóa: ID, seed, prompt, ước lượng, mã băm của code |
| `src/secbench_alert5.py`, `src/secbench_provenance.py` | mã chạy |
| `scripts/recheck_secbench_alert5.py` | tính lại độc lập, không dùng `src` |
| `tests/test_secbench_alert5.py`, `tests/test_secbench_provenance.py` | 8 test mới |
| `results/secbench_alert5/{results,provenance}.json` | số gộp |
| `data/interim/secbench_alert5/` | chỉ ở máy: `decisions.csv` (điểm, ngưỡng, quyết định từng alert), `ids.csv`, `{test,cal}_*.jsonl`, `cache.jsonl` |

Các file và kết quả của nghiên cứu cũ giữ nguyên. Chưa commit, chưa push.

## Tự kiểm tra lại
```bash
cd /home/t4ma/orca/workspaces/PPHM/raid-org-risk
PY=/home/t4ma/projects/PPHM/.venv/bin/python; export PYTHONDONTWRITEBYTECODE=1
$PY scripts/recheck_secbench_alert5.py          # chỉ đọc
$PY -m src.secbench_alert5 llm                  # chạy tiếp được; đã đủ thì không gọi model
$PY -m src.secbench_alert5 evaluate             # khoảng 1 phút, ghi lại results.json và các CSV
$PY -m src.secbench_provenance                  # ghi lại provenance.json
$PY -m pytest -q -p no:cacheprovider tests/test_secbench_alert5.py tests/test_secbench_provenance.py
```
Kết quả mong đợi: dòng đầu in `independent checks passed 56`; 8 test đạt. `freeze` từ chối ghi đè. Sửa mã trong ba file `src/secbench*.py` đã băm sẽ làm `llm` và `evaluate` từ chối chạy.

## Thuật ngữ
- Đóng nhầm: alert Attack bị tự động đóng, không ai xem.
- Mẫu rule: tên rule sau khi bỏ mã CVE, số và ghi chú trong ngoặc.
- Bootstrap theo mẫu rule: lấy lại mẫu cả mẫu rule (50.000 lần), vì alert cùng rule giống nhau.
- Bonferroni: nới rộng khoảng tin cậy để bù cho việc so nhiều lần.

## Còn thiếu / rủi ro
- Một cách chia rule, một model nhỏ, một nguồn. Hậu kiểm trước đó với 20 cách chia cho thấy SVM dao động rất mạnh.
- Hiệu chỉnh có 63% Attack, test có 52%, và cơ cấu mẫu rule khác nhau.
- Mẫu rule là cách gom theo tên; rule gần nghĩa nhưng khác tên vẫn có thể phụ thuộc nhau.
- Kết quả test của "đủ trường" và "bỏ cả hai" (mặc định) đã biết trước khi khóa.
