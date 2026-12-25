# RAID-paper đợt 2: kiểm định lại trên hai nguồn mới — 2026-12-25

## Tóm tắt (3 dòng)
- Đã làm: khóa giao thức, rồi thử giả thuyết của GUIDE trên CredData và HackerOne.
- Kết quả: chia theo từng mục luôn đánh giá thấp rủi ro ở tổ chức mới. Giả thuyết "do mục liên quan" lặp lại ở một nguồn, không lặp lại ở nguồn kia, và cơ chế trong bài cũ bị sai, đã sửa. Số: `docs/RAID_KET_QUA.md`.
- Bạn cần làm: đọc `docs/CAU_HOI.md` (nộp ở đâu, điều khoản HackerOne).

## Đã làm gì, từng bước
1. Kiểm lại số đếm (Claude): khớp brief. Đọc README CredData và trang trạng thái báo cáo của HackerOne.
2. Tìm ra rò nhãn (Claude): script của CredData chỉ thay giá trị ở dòng nhãn T, và cột vị trí giá trị thường trống ở dòng F. Vì vậy tải thẳng file gốc từ 337 repo, không checkout, không chạy script của họ, rút đặc trưng giống nhau cho mọi dòng.
3. Mô phỏng lực kiểm định bằng điểm giả (Claude): cách cũ (1 lần chia mỗi mô hình) quá nhiễu, nên đổi thành 20 lần chia mỗi mô hình.
4. Phản biện giao thức (Codex Astra): 12 ý, nhận gần hết. Bản trả lời ở `docs/critiques/linked-protocol-astra.md`.
5. Chạy thử toàn bộ trên nhãn đã xáo trộn: bắt được 1 lỗi ghi file, sửa trước khi khóa.
6. Khóa ở commit `218dd72`, chạy một lượt, tính lại độc lập: không lệch.
7. Đối chứng xáo trộn cho thấy khối lớn của cùng một tổ chức, dù không có liên kết thật, đã đủ tạo ra gần hết mức tăng trên CredData. Chạy cùng đối chứng trên GUIDE (hậu kiểm): 30% và 30%. Sửa tóm tắt, phần mở đầu, kết quả, thảo luận của bài.
8. Codex Sol review bản thảo hai vòng, đều 5/10: `docs/critiques/linked-paper-sol*.md`. Cursor hết hạn mức tuần nên không chấm.

## Vì sao làm vậy
- "Tổ chức" ở CredData là chủ repo, không phải repo, vì 17 chủ có nhiều repo.
- Giữ cả bốn phép so dù ba phép thiếu lực, vì brief yêu cầu. Lực được ghi trước nên "không kết luận được" ở đó không phải bất ngờ.
- Biên "không lặp lại" là nửa hiệu ứng của GUIDE, đặt trước khi chạy.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| `configs/linked_protocol.json` | Giao thức đã khóa | Khi bị hỏi "có chọn kết quả không" |
| `src/linked*.py` | Tải, đặc trưng, thí nghiệm, tổng hợp, mô phỏng lực | Khi bị hỏi cách tính |
| `src/orgrisk_scramble.py` | Đối chứng hậu kiểm trên GUIDE | Khi bị hỏi cơ chế |
| `scripts/recheck_linked.py` | Tính lại độc lập | Khi muốn kiểm |
| `paper/raid/sections/linked_*.tex` | Phần mới của bài | Trước khi nộp |

## Tự kiểm tra lại
```bash
export OMP_NUM_THREADS=1; PY=/home/t4ma/projects/PPHM/.venv/bin/python
$PY -m pytest -q tests/test_linked.py tests/test_orgrisk.py
$PY scripts/recheck_linked.py
```
Kết quả mong đợi: 16 test đạt, `mismatches: 0`.

Chạy lại từ đầu (thư mục `STORE` chứa bí mật thật từ các repo công khai, để ngoài git và xóa sau khi dùng):
```bash
$PY -m src.linked_fetch CREDDATA_CLONE STORE && $PY -m src.linked_data cred CREDDATA_CLONE STORE
$PY -m src.linked_data h1 PARQUET_DIR
for st in main audit sens jack; do for s in cred h1; do $PY -m src.linked $st $s; done; done
$PY -m src.linked_report && $PY scripts/raid_tables_linked.py
```

## Thuật ngữ
- Nhóm liên quan: các mục cùng file hoặc cùng chuỗi dài (CredData), cùng người báo cáo hoặc cùng văn bản (HackerOne).
- Đối chứng xáo trộn: giữ nguyên kích cỡ nhóm trong từng tổ chức nhưng gán ngẫu nhiên mục nào thuộc nhóm nào.
- Lặp lại: khoảng tin cậy đồng thời nằm hoàn toàn trên 0.
- Lực kiểm định: khả năng phát hiện nếu hiệu ứng có thật.

## Còn thiếu / rủi ro
- Hai nguồn không phải cảnh báo SOC. HackerOne lệch chọn mẫu mạnh.
- Đối chứng trên GUIDE là hậu kiểm.
- Thư mục tạm của phiên này còn các file gốc có bí mật (xem `docs/CAU_HOI.md`).

## Câu hỏi cho bạn
- Xem `docs/CAU_HOI.md`, mục 8 trở đi.
