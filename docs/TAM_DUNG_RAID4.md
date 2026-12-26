# Trạng thái đợt 4 (để làm tiếp nếu phiên bị ngắt)
- Xong: việc 0; mã, test; Astra phản biện (`docs/critiques/feat2-protocol-astra.md`); chạy và tính lại phần dev; khóa `configs/feat2_protocol.json`.
- Đang chạy: `data/interim/feat2/confirm.sh` (log `confirm.log` cùng thư mục). Bị ngắt thì gọi lại đúng lệnh đó, nó bỏ qua phần đã có.
- Tiếp: `scripts/recheck_feat2.py confirm fits|rest|later|base|labs` (từng cái một), `scripts/raid_tables_feat2.py`, bài, Codex Sol chấm 2 lượt, tài liệu.
- `codex exec` phải kèm `< /dev/null`.

## Sự cố 26/12 08:39 (WSL hết RAM, khởi động lại 08:44)
- Nguyên nhân: `scripts/recheck_feat2.py` cho mỗi worker tự nạp cả bảng gốc 13,7 triệu dòng, khoảng 3,6 GB một worker, cộng ba tiến trình của dự án khác. Hết 15,7 GB RAM và 4 GB swap. Không mất dữ liệu, git sạch.
- Đã sửa: nạp một lần ở tiến trình cha rồi chia sẻ xuống worker; đọc cột chữ dưới dạng mã. Đỉnh cả nhóm 4,1 GB (trước ước chừng 11 GB).
- Quy tắc: mọi lượt nặng gọi qua `data/interim/feat2/run.sh`. Nó đặt mọi lượt vào một nhóm có trần chung 5,8 GB, không dùng swap; vượt trần thì chỉ nhóm đó chết, không kéo sập WSL. Vẫn tối đa 3 tiến trình tính.
