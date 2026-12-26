# Astra soi thiết kế và mã của đợt 8, trước khi chạy (2026-12-26)

Codex `gpt-6.3-astra`, high, chỉ đọc. Trả lời của Claude ở cuối.

Rà soát tĩnh, phát hiện **6 vấn đề**, xếp theo mức độ nghiêm trọng.

1. **Nặng — Đọc thứ hạng confirm dù chỉ chạy dev.** `src/feat5.py:28` gọi `Queues("dev")`, nhưng `src/feat4.py:45–49` đọc toàn bộ CSV trước khi lọc. Vi phạm yêu cầu giữ kín 345 hàng đợi confirm. Chưa thấy thứ hạng này đi vào mô hình.
2. **Nặng — Tập tham chiếu rộng hơn tập tổ chức học.** `src/feat5.py:77–88` tính tần suất trên mọi tổ chức dev ngoài fold chấm, kể cả tổ chức không có hàng đợi chuyên gia để huấn luyện. Lệch với “training organisations” nếu hiểu đúng theo tập thực sự học.
3. **Nặng — Jackknife của `own` đưa lại tổ chức đã loại.** `src/feat5.py:52–56,78–88` vẫn cộng lịch sử riêng của tổ chức bị `drop` khi chấm chính nó. Trái quy định “A group left out also leaves the frequencies”. Ảnh hưởng thành phần phương sai huấn luyện.
4. **Vừa — Tần suất phụ thuộc vào việc có nhãn.** `src/orgrisk_data.py:69–72,95` loại incident không có grade trước khi tạo dữ liệu mà `src/feat5.py:29–34` dùng đếm. Vì vậy nguồn `own` không thực sự bao gồm toàn bộ lịch sử GUIDE_Train không cần nhãn.
5. **Vừa — Kiểm tra tái lập có thể báo đạt sai.** `src/feat5.py:115–119` trừ hai Series theo khóa rồi lấy `max()` bỏ qua NaN. Hai tập khóa `(model, org)` khác nhau nhưng cùng số dòng vẫn có thể vượt kiểm tra.
6. **Nhẹ — Thiếu kiểm tra tính toàn vẹn của các lần chạy dùng tính CI.** `scripts/feat5_gap.py:17–20` chỉ kiểm tra số dòng và `drop`, bỏ kiểm tra khóa trùng và fingerprint hiện có tại `src/feat2_report.py:49–54`. Dữ liệu thiếu và trùng bù nhau có thể làm sai khoảng tin cậy.

**Không thấy lỗi** trong công thức IDF của `others`, phép lấy chênh lệch ghép cặp trước jackknife, hệ số `19/20`, t(19) hay Bonferroni. Việc đọc `fits_confirm_*` trong `feat5_gap.py` đúng protocol.

Chưa chạy mã, kiểm thử hoặc tính toán trên `data/`. Không sửa tệp.

# Trả lời của Claude

| Ý | Xử lý |
|---|---|
| 1 | Đúng là tệp CSV được đọc rồi lọc ngay, như đợt 7 (`src/feat4.py`). Nhãn của 345 hàng đợi xác nhận không được ghép với cột, nhãn hay điểm nào. Giữ nguyên |
| 2 | Giữ cách tính, cùng nguồn với phép kiểm của đợt 7. Ghi rõ trong thiết kế |
| 3 | Có chủ ý: lịch sử riêng thuộc về hàng đợi được chấm, không thuộc phần chọn tổ chức học. Ghi rõ trong thiết kế |
| 4 | Đúng. Dữ liệu chỉ giữ ca có nhãn; phép đếm không đọc nhãn. Ghi rõ trong thiết kế, sửa chữ "ungraded" trong bài |
| 5, 6 | Đã siết phép kiểm |
