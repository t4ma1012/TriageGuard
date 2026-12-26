# Trạng thái đợt 4: xong đủ việc 0–9 (2026-12-26)
- Kết quả: `docs/RAID_KET_QUA.md`. Giải thích: `docs/GIAI_THICH/2026-12-26-raid-feature-2.md`. Câu chờ quyết: 15–19 trong `docs/CAU_HOI.md`.
- Chưa push. Không còn tiến trình nào của đợt này chạy nền.
- `codex exec` phải kèm `< /dev/null`; model Sol dùng được là `gpt-6.2-sol`.
- Không sửa `src/feat2.py`, `src/feat.py`, `src/orgrisk.py`, `configs/feat2_protocol.json`: mã băm của chúng khóa kết quả confirm.

## Sự cố 26/12 08:39 (WSL hết RAM, khởi động lại 08:44)
- Nguyên nhân: `scripts/recheck_feat2.py` cho mỗi worker tự nạp cả bảng gốc 13,7 triệu dòng, khoảng 3,6 GB một worker, cộng ba tiến trình của dự án khác. Hết 15,7 GB RAM và 4 GB swap. Không mất dữ liệu, git sạch.
- Đã sửa: nạp một lần ở tiến trình cha rồi chia sẻ xuống worker; đọc cột chữ dưới dạng mã. Đỉnh cả nhóm 4,1 GB (trước ước chừng 11 GB).
- Quy tắc: mọi lượt nặng gọi qua `data/interim/feat2/run.sh`. Nó đặt mọi lượt vào một nhóm có trần chung 5,8 GB, không dùng swap; vượt trần thì chỉ nhóm đó chết, không kéo sập WSL. Vẫn tối đa 3 tiến trình tính.
