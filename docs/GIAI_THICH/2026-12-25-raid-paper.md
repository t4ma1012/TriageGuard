# RAID-paper: bỏ sót 5% có giữ được khi sang tổ chức mới không — 2026-12-25

## Tóm tắt (3 dòng)
- Đã làm: thí nghiệm trên toàn bộ GUIDE, một mệnh đề, hai nguồn dữ liệu khác, bản thảo LNCS.
- Kết quả: trung bình gần đúng mức, tần suất vượt mức thì không; phần lớn chênh lệch biến mất khi giữ incident dùng chung alert về một phía. Khoảng tin cậy chính quá rộng để kết luận. Số và nguồn: `docs/RAID_KET_QUA.md`.
- Bạn cần làm: đọc bản thảo, điền tác giả và các khai báo, quyết định có nộp không.

## Đã làm gì, từng bước
1. Rà tài liệu (Claude + 2 subagent): góc còn trống nhưng hẹp, `docs/RAID_NOVELTY.md`.
2. Khóa giao thức trước khi chấm (Claude viết, Codex Astra phản biện), `configs/orgrisk_protocol.json`.
3. Chạy 200 lần chia với 3 mô hình, rồi tính khoảng tin cậy bằng cách bỏ lần lượt từng nhóm trong 20 nhóm tổ chức. WSL tắt lúc 14:04 nên phần này chạy lại từ đầu, các phần trước còn nguyên.
4. Chứng minh Mệnh đề 1 (Claude viết). Codex Astra tìm ra phản ví dụ cho bản đầu, do thiếu một giả thiết; đã thêm.
5. Codex Sol viết các phần văn. Claude viết phần lý thuyết và mọi đoạn về nhóm dùng chung alert.
6. Review chéo: Codex Sol chỉ ra 12 điểm, trong đó có incident dùng chung alert ở hai phía. Claude đo thêm và viết lại luận điểm. Codex Sol chấm lần hai, 7 điểm cần sửa, đã sửa. Cursor chấm ba vòng: 5, 4, 4 trên 10.
7. Chấm 600 mô tả bằng qwen3:8b cục bộ: xếp hạng kém hơn ngẫu nhiên, khoảng cách vẫn lặp lại.

## Vì sao làm vậy
- Đổi cả luận điểm sau khi đã có kết quả chính: nếu giữ câu "đổi tổ chức làm vượt mức từ 4% lên 39%" thì người đọc hiểu sai nguyên nhân. Bài ghi rõ phần này là hậu kiểm.
- Không sửa số đã khóa: vẫn báo cáo nguyên, đặt kiểm tra mới ngay cạnh.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| `paper/raid/` | Bản thảo, bảng, hình, tài liệu tham khảo | Trước khi nộp |
| `src/orgrisk*.py` | Thí nghiệm | Khi bị hỏi cách tính |
| `scripts/raid_tables.py` | Sinh mọi bảng và số trong bài | Khi số thay đổi |
| `scripts/recheck_orgrisk.py` | Tính lại độc lập các số chính | Khi muốn kiểm |

## Tự kiểm tra lại
```bash
export OMP_NUM_THREADS=1; PY=/home/t4ma/projects/PPHM/.venv/bin/python
$PY -m pytest -q tests/test_orgrisk.py
$PY scripts/recheck_orgrisk.py
PYTHONPATH=. $PY scripts/raid_tables.py && cd paper/raid && latexmk -pdf main.tex
```
Kết quả mong đợi: test đạt, `mismatches: 0`, có `main.pdf`.

## Thuật ngữ
- TP: incident được khách hàng chấm là tấn công thật.
- RCPS: cách chọn ngưỡng sao cho xác suất vượt mức bỏ sót không quá 10%, nếu các TP độc lập.
- Vượt mức: lần chia có tỉ lệ bỏ sót trên tập kiểm tra lớn hơn 5%.
- Jackknife: bỏ từng nhóm tổ chức rồi chạy lại để ước lượng độ bất định.

## Còn thiếu / rủi ro
- GUIDE đã từng được mở, nên đây không phải đăng ký trước. Nhãn là của khách hàng, nhóm không kiểm lại.
- Phần nhóm dùng chung alert là hậu kiểm.
- Không có nguồn thứ hai nào có mã tổ chức.

## Câu hỏi cho bạn
- Xem `docs/CAU_HOI.md`.
