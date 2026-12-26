# Trạng thái đợt 4 (để làm tiếp nếu phiên bị ngắt)
- Xong: việc 0 đến 5. Khóa protocol ở commit `93d998e`, confirm chạy một lượt, số ở `results/feat2/results.json` và `labs.json`.
- Tính lại (`scripts/recheck_feat2.py confirm fits|rest|later|base|labs`): 0 chỗ lệch. Đang thêm stage `more` (xáo cột, trong nội bộ tổ chức, 9 feature dùng chung, dấu của giá trị, ba ca minh họa, khoảng tin cậy phụ): chạy `dev more` rồi `confirm more`.
- Bài: đã viết lại quanh feature, thân bài khoảng 14 trang, bản cũ xuống phụ lục. Bảng và macro sinh bằng `scripts/raid_tables_feat2.py`.
- Đang làm: Codex Sol (`gpt-6.2-sol`, high) chấm lượt 1. Rồi sửa, chấm lượt 2, lưu cả hai vào `docs/critiques/feat2-paper-sol.md`.
- Còn lại: việc 9 (`docs/RAID_KET_QUA.md`, `docs/GIAI_THICH/2026-12-26-raid-feature-2.md`), `docs/CAU_HOI.md`, `docs/PROGRESS.md`, commit. Không push.
- `codex exec` phải kèm `< /dev/null`.

## Sự cố 26/12 08:39 (WSL hết RAM, khởi động lại 08:44)
- Nguyên nhân: `scripts/recheck_feat2.py` cho mỗi worker tự nạp cả bảng gốc 13,7 triệu dòng, khoảng 3,6 GB một worker, cộng ba tiến trình của dự án khác. Hết 15,7 GB RAM và 4 GB swap. Không mất dữ liệu, git sạch.
- Đã sửa: nạp một lần ở tiến trình cha rồi chia sẻ xuống worker; đọc cột chữ dưới dạng mã. Đỉnh cả nhóm 4,1 GB (trước ước chừng 11 GB).
- Quy tắc: mọi lượt nặng gọi qua `data/interim/feat2/run.sh`. Nó đặt mọi lượt vào một nhóm có trần chung 5,8 GB, không dùng swap; vượt trần thì chỉ nhóm đó chết, không kéo sập WSL. Vẫn tối đa 3 tiến trình tính.
