# RAID: vì sao dừng nhánh xác nhận
- **Đã làm:** rút lại 9 mẫu cũ theo seed (khớp hết), đếm phần GUIDE chưa dùng, so chính sách trên 1.200 incident đã mở.
- **Vì sao dừng:** chỉ còn 81 TP thuộc 72 tổ chức; muốn chứng minh bỏ sót ≤1% cần ít nhất 299 tổ chức có TP, không sai ca nào.
- **Thấy gì (hồi cứu):** SVM mặc định bỏ sót 25%; Qwen3 ở 0,90 bỏ sót 66%; đồng thuận 18% nhưng đóng ít hơn.
- **Kiểm tra:** `pytest tests` 102 qua, 1 bỏ qua; khóa cache khớp 1.200/1.200.
- **Chi tiết và lệnh tái tạo:** `docs/GUIDE_RAID.md`.
