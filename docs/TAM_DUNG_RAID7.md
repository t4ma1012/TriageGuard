# RAID đợt 7: điểm làm tiếp (dừng vì hết hạn mức, 26/12)
Xong: cổng dừng và danh sách số việc B (khóa trước khi tính); việc B đủ bốn số (`results/feat2/added.json`); việc A trên phần phát triển (`results/feat4/dev.json`), cổng TRƯỢT nên không chạy phần xác nhận; đưa vào bài (`sections/experts.tex`, bảng `tab:averages`), biên dịch được, 17 trang.
Còn lại:
1. Đọc `data/interim/feat4/rc_added.log` và `rc_models.log` (tính lại độc lập, chạy nền); chạy lại bằng `PYTHONPATH=. data/interim/feat4/run.sh -m scripts.recheck_feat4 added|models` nếu dở.
2. Chạy toàn bộ test (mới chạy `tests/test_feat4.py`, 3 đạt) và `scripts.recheck_inside`.
3. Cắt bài khoảng nửa trang (giới hạn thêm 1,5 trang); đọc lại PDF.
4. Astra chấm một lượt bản sạch, ghi nguyên văn. Astra CHƯA xem giao thức hay bài đợt này.
5. Viết "Đợt 7" ở đầu `docs/RAID_KET_QUA.md` và `docs/GIAI_THICH/2026-12-26-raid-nhan-chuyen-gia.md`.
Không mở nhãn chuyên gia của phần xác nhận trừ khi người dùng quyết câu 28.
