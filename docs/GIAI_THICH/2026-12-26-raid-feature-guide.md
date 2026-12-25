# Soi feature của GUIDE — 2026-12-26

## Tóm tắt (3 dòng)
- Đã làm: mô tả đủ 45 cột, đo từng cột ở tổ chức cũ và tổ chức mới, rồi thử xem đổi bộ cột có làm ngưỡng tự đóng an toàn hơn không.
- Kết quả: tên cảnh báo và mã detector xếp hạng tốt ở tổ chức đã gặp (AUC 0,84 và 0,82) nhưng gần mức đoán mò ở tổ chức mới (0,55 và 0,57). Bỏ detector không cho thay đổi nào chứng minh được. Số: `results/feat/results.json`.
- Bạn cần làm: đọc phần "Thầy có thể hỏi gì về feature" bên dưới và `docs/CAU_HOI.md` (câu 12 trở đi).

## Hiểu nhanh trong 5 phút
**Câu hỏi.** Mô hình học từ các công ty A, B, C. Đem sang công ty D chưa từng thấy, cột nào còn giúp đoán ca nào là tấn công thật (TP)?

**Thước đo.** AUC: lấy ngẫu nhiên một ca TP và một ca không phải TP, AUC là xác suất cột đó chấm ca TP cao hơn. 0,50 là đoán mò, 1,00 là hoàn hảo.

**Cách đo công bằng.** Cùng một ca kiểm tra được chấm hai lần: một lần bằng bảng tra học từ chính tổ chức của ca đó ("đã gặp"), một lần bằng bảng tra học từ các tổ chức khác ("mới"). Hai bảng học từ cách chia giống nhau, nên chênh lệch chủ yếu là do đã gặp hay chưa gặp tổ chức.

| Cột | Tổ chức đã gặp | Tổ chức mới | Mất đi (khoảng tin cậy) | Đọc thế nào |
|---|---|---|---|---|
| OrgId | 0,95 | 0,50 | không kiểm định | Chỉ cần biết tên công ty là đoán được nhãn; sang công ty mới thì vô dụng |
| AccountUpn (tài khoản email) | 0,88 | 0,51 | không kiểm định | Thực chất là tên công ty trá hình |
| AlertTitle | 0,84 | 0,55 | 0,29 [0,13; 0,46] | Mất nhiều nhất trong 5 cột bài dùng |
| DetectorId | 0,82 | 0,57 | 0,25 [0,04; 0,46] | Cũng mất nhiều |
| EntityType | 0,70 | 0,57 | 0,13 [−0,00; 0,27] | Chưa kết luận được |
| Category | 0,68 | 0,59 | 0,09 [−0,05; 0,23] | Chưa kết luận được |
| MitreTechniques | 0,59 | 0,56 | 0,03 [−0,04; 0,10] | Chưa kết luận được |

**Không cột nào trong 5 cột được chứng minh là có ích ở tổ chức mới** (so với chỉ biết cột có giá trị hay để trống). Điểm ước lượng đều dương nhỏ (0,05 đến 0,09), nhưng khoảng tin cậy rộng và chứa 0. Đây là "chưa chứng minh được", không phải "đã chứng minh là vô ích".

**Cùng đầu vào, khác nhãn.** Hai ca giống hệt nhau với mô hình, cùng một tổ chức: 5% bị chấm khác nhau. Hai ca giống hệt nhau, khác tổ chức: 32%. Nhãn phụ thuộc vào khách hàng, mà các cột này không nói ra. Dữ liệu không cho biết đó là do môi trường khác nhau hay do cách chấm khác nhau.

**Nối với ngưỡng.** Thử 18 bộ cột. Với bộ nào thì tổ chức mới cũng vượt ngân sách nhiều hơn tổ chức cũ (22–44% số lần chia ở tổ chức mới, cao nhất 8% ở tổ chức cũ). Phép so duy nhất được kiểm định là bỏ detector, so với đủ 5 cột:

| Đại lượng ở tổ chức mới | Thay đổi khi bỏ detector | Khoảng tin cậy đồng thời |
|---|---|---|
| Tần suất vượt ngân sách | +0,3 điểm | −10,9 đến 11,5 |
| Chênh lệch mới − cũ của tần suất đó | +1,5 điểm | −9,7 đến 12,7 |
| Tỉ lệ ca được đóng | +1,3 điểm | −1,4 đến 4,0 |
| AUC | +0,006 | −0,019 đến 0,030 |

Cả bốn đều **không kết luận được**: chưa thấy tác động, nhưng khoảng còn rộng nên cũng chưa loại trừ được một tác động vừa phải.

## Đã làm gì, từng bước
1. Rà tài liệu (Claude): bài gốc GUIDE không nói cách mã hóa ô trống. Một kho mã công khai (24/11/2026) đã chấm từng cột trên cách chia có sẵn, nên phần đó không được nhận là mới. Xem `docs/RAID_NOVELTY.md`.
2. Phiếu mô tả cột (Claude), không dùng nhãn, đủ 13,66 triệu dòng: `results/feat/card.json`, bảng ở phụ lục của bài.
3. Viết kế hoạch đo và mã; Codex Astra phản biện 12 ý, sửa mã, chạy lại toàn bộ phần phát triển.
4. Khóa ở commit `fc7cac9` rồi mới chạy trên 70% tổ chức xác nhận, một lượt.
5. Tính lại các số chính bằng mã thứ hai (`scripts/recheck_feat.py`): 0 chỗ lệch.
6. Codex Sol review mã và bản thảo: mã có 11 ý, các lỗi có thể đổi số đã được đo trên dữ liệu thật và không xảy ra (`scripts/recheck_feat_inputs.py`); bản thảo được **6/10, nghiêng về từ chối** (đợt trước 5/10). Đã sửa theo các ý, chưa chấm lại.

## Vì sao làm vậy
- **Tách "có giá trị hay để trống" khỏi giá trị.** Một cột có thể có ích chỉ vì nó có mặt (ví dụ có thư thì có mã thư). Phải trừ phần đó ra mới biết bản thân giá trị có chuyển sang nơi mới không.
- **Khoảng tin cậy theo tổ chức.** Các ca của một công ty giống nhau, nên coi 760.055 ca là độc lập sẽ cho khoảng tin cậy hẹp giả. Tôi bỏ lần lượt từng nhóm trong 20 nhóm tổ chức rồi tính lại.
- **Không gọi là đăng ký trước.** GUIDE đã mở từ các đợt trước, chỉ khóa lựa chọn chứ không làm dữ liệu thành mới.

## Thầy có thể hỏi gì về feature

**1. GUIDE có bao nhiêu cột, em dùng cột nào, vì sao?**
45 cột. Mô hình đọc 5 cột: DetectorId, AlertTitle, Category, MitreTechniques, EntityType. Chúng có ngay khi cảnh báo sinh ra, và phủ gần hết các dòng (riêng MitreTechniques trống 57%). Cột về máy, tài khoản, IP phần lớn trống và riêng của từng công ty. Phụ lục của bài ghi lý do cho từng cột.

**2. Sao không đưa OrgId vào, nó mạnh nhất mà?**
Mạnh vì học thuộc công ty nào hay chấm TP. Ở tổ chức mới nó là 0,50. Đề tài hỏi đúng về tổ chức mới nên không dùng. Em có thử thêm vào: khi chia ngẫu nhiên, tỉ lệ đóng ca tăng từ 44% lên 69%, còn ở tổ chức mới vẫn khoảng 15%. Tức là con số đẹp chỉ có khi kiểm tra trên khách hàng cũ.

**3. DeviceId, IpAddress… hầu như dòng nào cũng có giá trị, sao em nói là trống?**
24 cột không có ô trống nhưng có một mã chiếm từ 64% số dòng trở lên. Mã đó luôn là mã lớn nhất của cột, và xuất hiện ở ít nhất 99,97% các dòng mà loại entity không thể có trường đó (ví dụ dòng về thư mà có DeviceId). Nên em đọc nó là "không có giá trị". Đây là suy luận từ dữ liệu, tác giả GUIDE không ghi.

**4. Mã số trong GUIDE có ý nghĩa thứ tự không?**
Có, ngoài ý muốn: số càng nhỏ thì giá trị càng hay gặp (tương quan hạng từ −0,82 trở xuống ở cả 29 cột mã đã kiểm). Nếu đưa mã vào mô hình như số thường, mô hình biết được độ phổ biến tính trên cả hai file Train và Test. Bài này dùng mã như tên gọi, không như số.

**5. Vì sao tiêu đề cảnh báo lại không chuyển được?**
98% số tiêu đề chỉ có ở một tổ chức, tuy chỉ chiếm 29% số dòng. Ở tổ chức mới, 37% số ca có toàn tiêu đề chưa gặp. Với tiêu đề đã gặp, công ty khác nhau có thể chấm khác nhau.

**6. Vậy các cột này vô dụng ở công ty mới?**
Không nói được như thế. Trong nội bộ một công ty mới, tiêu đề và detector vẫn xếp hạng được phần nào (AUC trung bình 0,62, khoảng 0,57–0,66; phân tích phụ). Cái khó là so ca của công ty này với ca của công ty kia, và một ngưỡng chung phải làm đúng việc đó.

**7. Cột nào bị nghi rò nhãn?**
ActionGrouped, ActionGranular là hành động xử lý, ghi sau khi đã quyết định. LastVerdict, SuspicionLevel, EvidenceRole không rõ ghi lúc nào. Cả năm cột bị loại khỏi mọi bộ cột đem đi đóng ca, và không được nói là dùng được ở tổ chức mới dù điểm có cao.

**8. Sao không dùng mô hình mạnh hơn?**
Mức trần đến từ đầu vào: 63% số ca nằm trong những đầu vào có cả hai loại nhãn. Kể cả khi biết trước tỉ lệ TP của từng đầu vào, AUC tối đa là 0,92 và tối đa đóng được 52% số ca ở mức bỏ sót 5%. Con số này lạc quan vì tính ngay trên dữ liệu đó, và chỉ đúng cho 5 cột trong một giờ đầu.

**9. Feature có phải nguyên nhân làm ngưỡng vượt ngân sách không?**
Chưa chứng minh được, và bài không nói thế. Đổi 18 bộ cột thì phần vượt vẫn còn. Khi xáo điểm của các ca TP giữa các tổ chức, tần suất vượt giảm từ khoảng 40% xuống khoảng 3%. Điều đó hợp với giải thích "các ca TP của cùng một khách hàng có điểm giống nhau", nhưng phép xáo cũng phá luôn các nhóm ca dùng chung alert, nên chưa tách được hai thứ. Có một bẫy cần tránh: chỉ dùng tiêu đề thì tần suất vượt giảm còn 22%, nhưng vì ngưỡng gần như không đóng ca nào (4%), không phải vì an toàn hơn.

**10. Phần này có gì mới so với người khác?**
Đã có người làm: OrgId gần như quyết định nhãn, điểm giảm khi giữ riêng tổ chức, ba mã ô trống. Của mình: đo từng cột ở tổ chức mới trên cùng ca kiểm tra, tách phần "có mặt", đo tỉ lệ khác nhãn trong và ngoài tổ chức, và nối với ngân sách bỏ sót. Chỉ dựa trên 5 truy vấn web, không phải tổng quan hệ thống.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| `configs/feat_protocol.json` | Kế hoạch đo đã khóa | Khi bị hỏi "có chọn kết quả không" |
| `src/feat*.py` | Rút cột, chấm từng cột, bộ cột và ngưỡng, tổng hợp | Khi bị hỏi cách tính |
| `scripts/recheck_feat.py` | Tính lại độc lập | Khi muốn kiểm |
| `results/feat/` | Phiếu cột, kết quả phát triển và xác nhận | Khi cần số |
| `paper/raid/sections/columns.tex`, `appendix.tex` | Mục mới và phụ lục | Trước khi nộp |

## Tự kiểm tra lại
```bash
PY=/home/t4ma/projects/PPHM/.venv/bin/python
$PY -m pytest -q tests/test_feat.py
$PY scripts/recheck_feat.py
```
Kết quả mong đợi: 11 test đạt, `mismatches: 0`.

Chạy lại từ đầu (tối đa 3 tiến trình, dưới 2,5 giờ; nhớ `OPENBLAS_NUM_THREADS=1`, thiếu nó thì hai bộ có định danh chậm hơn khoảng 20 lần):
```bash
for s in wide card lists; do $PY -m src.feat_data $s; done
for s in group scan who jack; do $PY -m src.feat $s confirm; done
export OPENBLAS_NUM_THREADS=1
$PY -m src.feat_sets sets confirm 60 && $PY -m src.feat_sets jack confirm 60 "no detector"
$PY -m src.feat_report confirm && $PY scripts/raid_tables_feat.py
```

## Thuật ngữ
- Tổ chức xác nhận: 70% tổ chức để dành, chỉ chạy sau khi khóa kế hoạch.
- Mã ô trống: con số GUIDE điền vào khi trường không có giá trị.
- Khoảng tin cậy đồng thời: đủ rộng để cả nhóm phép so cùng đúng với xác suất 95%.
- Vượt ngân sách: ngưỡng làm sót hơn 5% số ca TP trên phần kiểm tra.

## Còn thiếu / rủi ro
- Khoảng tin cậy rộng, vì vài công ty lớn giữ phần lớn ca TP.
- Bài gốc không ghi thời điểm từng trường được điền, nên "có trước khi phân loại" là suy từ mô tả.
- Chỉ đo từng cột riêng lẻ và một số bộ cột, không thử mọi tổ hợp.
- Một bộ dữ liệu duy nhất.
- Ở phần phát triển, tiêu đề từng có lợi ích vừa đủ khác 0 tại tổ chức mới; phần xác nhận không lặp lại.

## Câu hỏi cho bạn
- Xem `docs/CAU_HOI.md`, câu 12 trở đi.
