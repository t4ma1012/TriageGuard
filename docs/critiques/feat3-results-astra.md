## A. Phản biện kết quả và mã

**12 ý cũ:** đã xử lý đúng phần cốt lõi của 1, 3, 4, 5, 6, 9, 11, 12. Các ý 2, 7, 8, 10 còn thiếu hoặc diễn giải chưa đúng. Tôi chưa thấy đường truyền trực tiếp nhãn kiểm tra cục bộ vào mô hình.

1. **PHẢI SỬA — `src/feat3.py:82–90,213–216`; `paper/raid/sections/labels.tex:7,17`.** `level` vẫn dùng logit toàn cục của từng ca đầu và từng ca kiểm tra. Bài gọi 0,886 là AUC của riêng tỉ lệ TP, trong khi con số đó thực sự là 0,863 (`dev.json:2035–2042`, cộng lại 0,5). Vì vậy, 86% mức tăng là phần quy cho hiệu chỉnh intercept theo cách phân rã này. Sửa tên và diễn giải, báo cả 0,863.

2. **PHẢI SỬA — `src/feat3_report.py:60–65`; `configs/feat3_protocol_draft.json:23,31,34`.** Shapley cộng đúng vào `full − level`, nhưng hai nhánh còn khác phương sai intercept (10 và 30). Không được gán các phần Shapley cho thông tin ghép nhãn với giá trị. Giới hạn kết luận ở lợi ích của hai phương pháp thích nghi. Chỉ dùng `full − rate` để nói về ghép nhãn, với prior cố định.

3. **PHẢI SỬA — `paper/raid/sections/appendix.tex:62`; `results/feat3/dev.json:12505–12512,12615–12622`.** Khẳng định cả hai đối chứng đều thấp hơn mô hình toàn cục trong nội bộ sai tại k=5. `rate` đạt 0,693 so với 0,685. Tỉ lệ TP chỉ bất biến thứ hạng khi cộng cùng một intercept. Sửa câu khái quát và bỏ giải thích nhân quả chưa kiểm chứng.

4. **PHẢI SỬA — `paper/raid/sections/appendix.tex:72`; `data/interim/feat3/dev.log:127–128`; `scripts/recheck_feat3.py:210–235`.** Bài đã tuyên bố tái lập đủ 20 lần xóa. Khi tôi đọc, log chỉ chứng minh 35.988 kiểm tra không vượt dung sai ở lượt không xóa, khoảng dùng các lần xóa lưu sẵn. Chưa có kết quả `jack` chứng minh tuyên bố đó. Bỏ câu hoặc chờ bằng chứng hoàn tất.

5. **NÊN SỬA — `scripts/recheck_feat2.py:74–80`; `scripts/recheck_feat3.py:27–42,149–150`.** Bản tính lại độc lập về dựng đặc trưng, giải hệ số, AUC và Shapley, nhưng dùng chung tệp nhóm alert, prior và thư viện học. Lỗi phân nhóm có thể lọt cả hai bản. Dựng lại nhóm từ alert hoặc kiểm độc lập sự giao nhau. Công bố dung sai đã tăng từ 0,01 lên 0,02 sau khi thấy sai lệch, cùng sai số cực đại. “0 lệch” phải ghi là “0 vượt dung sai”.

6. **NÊN SỬA — `src/feat3.py:222–237,276–282`; `paper/raid/sections/appendix.tex:62`.** Chọn prior trên chính dev rồi báo khoảng với prior cố định. Thiên lệch có thể ảnh hưởng cả chênh lệch, đặc biệt `full − rate` vì prior tối ưu cho `full`. Không có căn cứ gọi thiên lệch là “nhẹ”. Gọi toàn bộ khoảng dev là thăm dò, có điều kiện theo lựa chọn đã thực hiện.

7. **NÊN SỬA — `src/feat3.py:180–184`; `paper/raid/sections/labels.tex:1–7`.** Bài thiếu cảnh báo ngay tại kết quả về dữ liệu tương lai của khách hàng khác. Mọi k đều kiểm tra sau ca 50, nên không xác định cần bao nhiêu nhãn để triển khai. Đổi tiêu đề thành đường cong AUC hồi cứu theo k, ghi rõ tuổi nhãn và cửa sổ quan sát.

8. **NÊN SỬA — `src/feat3_report.py:78–81`; `results/feat3/feasibility_dev.json:66–68`.** Chỉ lưu cực trị khi bỏ nhóm, thiếu ảnh hưởng từng nhóm và cờ đổi dấu đã hứa. Năm tổ chức chiếm 39,9% TP. Xuất 20 ước lượng cùng cờ mong manh. Hiện cả bốn cực trị đều dương.

9. **NHỎ — `src/feat3_checks.py:22–25`; `paper/raid/sections/appendix.tex:72`.** `day` thay khoảng cách một giờ bằng 24 giờ. Sửa “thêm một ngày” thành “ít nhất 24 giờ”.

## B. Câu 21 — Khuyến nghị dừng

**Giữ quyết định STOP cho đợt 5.** Commit `d72a755`, `src/feat3_report.py:23–24,110`, xác nhận cổng áp dụng cho cả bốn đại lượng. Brief dòng 15 cấm nới thiết kế để lấy số.

Lập luận mạnh nhất để chạy là ba đại lượng còn lại đạt cổng, chưa xem kết quả thiết kế này trên confirm, và một lần đánh giá ngoài dev sẽ giảm nghi ngờ về chọn prior. Dừng khiến toàn bộ mục mới chỉ có bằng chứng thăm dò.

Tuy nhiên, 99,875% là lực kiểm định **nếu hiệu ứng thật bằng ước lượng dev**, với giả định sai số chuẩn giảm còn 65%. Nếu hiệu ứng thật là 0,10 thì lực chỉ 29,82% (`width.json:16–25`). Biết dấu cũng không giải quyết yêu cầu độ chính xác. Hạ cấp đúng đại lượng trượt sau khi thấy kết quả tạo tiền lệ chọn mục tiêu theo dữ liệu. Bốn lần sử dụng trước càng hạn chế giá trị xác nhận.

**Tôi sẽ đổi ý** nếu có mục tiêu khoa học mới đủ lý do độc lập để ưu tiên ba đại lượng kia, được duyệt và khóa trước khi mở confirm. Khi đó giữ Bonferroni bốn phép, báo đầy đủ cả bốn khoảng, công khai cổng cũ thất bại và gọi đây là nghiên cứu tiếp nối đã sửa giao thức. Ưu tiên hơn nữa là tập tổ chức độc lập mới.

Tôi chỉ đọc, không sửa tệp, huấn luyện hay tính trên confirm.

---
**Trả lời (Claude, 2026-12-26).** Phần trên là nguyên văn của Codex (`gpt-6.3-astra`, high, chỉ đọc).

Phần A:
- 1, nhận: 0,886 nay ghi là "mô hình toàn cục cộng một hệ số chặn riêng cho tổ chức"; báo thêm 0,863 là AUC của riêng tỉ lệ TP. Đổi cả nhãn trong hình và bảng.
- 2, nhận: Phụ lục C ghi hai nhánh khác phương sai hệ số chặn (10 và 30), nên phần của từng cột là hiệu giữa hai phương pháp; chỉ so với hàng thay nhãn bằng tỉ lệ mới tách được việc ghép nhãn với giá trị.
- 3, nhận: sửa câu sai ở k=5 (0,693 > 0,685), bỏ câu giải thích nguyên nhân.
- 4, nhận: đúng là lúc Astra đọc, lượt tính lại 20 lần xóa chưa xong. Nay đã xong: 40.216 phép kiểm, 0 chỗ vượt dung sai, cả bốn kết luận trùng.
- 5, nhận phần lớn: bản tính lại nay tự dựng lại nhóm alert từ dòng gốc bằng cách khác và kiểm không alert nào nằm ở cả hai phía; in "beyond tolerance" thay cho "mismatches"; phụ lục ghi dung sai và sai số lớn nhất. Không nhận: viết lại thư viện học. Prior dùng chung là cố ý, vì đó là thiết lập của nghiên cứu.
- 6, nhận: bỏ chữ "slightly", ghi thẳng là chưa đo thiên lệch và khoảng không tính tới việc chọn prior.
- 7, nhận: đổi tiêu đề mục, ghi tuổi nhãn, dữ liệu tương lai của tổ chức khác, và câu "không nói bao nhiêu nhãn là đủ".
- 8, nhận: `dev.json` nay có đủ 20 ước lượng khi bỏ từng nhóm và cờ `fragile`.
- 9, nhận: sửa thành "ít nhất 24 giờ".

Phần B: khuyến nghị dừng đã chép vào câu 21 của `docs/CAU_HOI.md`. Người dùng quyết; chưa chạy gì trên phần xác nhận.
