**Chưa nên khóa giao thức.** Có 4 điểm chặn. Phản biện chỉ đọc, dựa trên `dev.log` đến dòng 134, khi jackknife chưa chạy xong.

### Chặn

1. **`src/feat2.py:175–181` — Hoán vị tạo đầu vào mâu thuẫn.** Đảo title kéo theo `dt` nhưng giữ detector gốc, khiến cặp detector–title không khớp. AUC giảm có thể do dữ liệu bất khả thi. Bỏ hoán vị riêng `t`, `d`, giữ hoán vị nhóm `td` và dùng LOCO cho từng cột.

2. **`src/feat2_report.py:106–107`, `protocol_draft.py:18` — Thiếu hiệu chỉnh khi kết luận đổi hạng.** Hai bộ 10 khoảng riêng không bảo đảm đồng thời 95% khi so cũ với mới. Dùng Bonferroni trên 20 cặp. Khoảng chồng nhau chỉ cho phép kết luận chưa xác định được thay đổi.

3. **`src/feat2_values.py:102–131,179–206` — Chưa trả lời đầy đủ câu hỏi chính.** Shapley AUC đo khả năng phân hạng toàn tập. Phân tích từng ca chỉ có XGB, thiếu LR/SVM. Bổ sung tổng \(w_jx_j\) theo cột cho cùng các ca ở cả hai phía, kiểm tra tổng đóng góp cộng intercept khớp điểm.

4. **`src/feat2_values.py:169–176,243–246`, `values_dev.json:995–1010` — Luật chọn hướng cho phép dấu thiếu ổn định.** T1087.002 được gọi là kéo xa TP dù `fits_agree=0,5`. Yêu cầu từng mô hình có đủ lượt hợp lệ và ít nhất 2/3 lượt đồng dấu với kết luận. Hiệu chỉnh đa kiểm định hoặc ghi rõ mọi hướng chỉ mang tính khám phá.

### Nên sửa

5. **`src/feat2.py:67–91,141–145`, `src/feat.py:98–103` — Rò tương lai nếu diễn giải như dự báo.** Lịch sử được cắt trước `t0`, nhưng train ngẫu nhiên vẫn chứa ca xảy ra sau test. Các giá trị truy vấn lấy trong cả giờ đầu. Ghi rõ thời điểm chấm là `t0+1h`, bổ sung đối chứng chia theo thời gian có khoảng cách một giờ.

6. **`src/feat2.py:87–100`, `results/feat2/own_bins.json:56–97` — Mất trạng thái chưa có lịch sử.** Mã `-1` bị gộp với độ hiếm bằng 0 hoặc khoảng cách rất ngắn. Title chưa từng gặp bị gộp với title lâu không gặp. Tách bin riêng cho hai trạng thái này trước khi tính phân vị.

7. **`src/feat2.py:119`, `src/feat.py:33–40` — Khóa jackknife khác nghiên cứu cũ.** `self.orgs` là chỉ số sau mã hóa, trong khi đợt trước băm OrgId gốc. Khi hai mã khác nhau, nhóm bị đổi. Băm OrgId gốc và thêm test đối chiếu nhóm từng tổ chức.

8. **`src/feat2.py:176–181`, `src/feat2_report.py:34–39` — Jackknife hoán vị lẫn nhiễu ngẫu nhiên.** Xóa một nhóm làm đổi độ dài và thứ tự toàn bộ phép hoán vị. SE có thể bị đội lên. Dùng nhiều hoán vị với khóa ngẫu nhiên ổn định theo incident, hoặc chỉ báo ước lượng điểm cho phép đo này.

9. **`src/feat2.py:153–166`, `protocol_draft.py:23,29` — Diễn giải quá mạnh sau xáo nhãn.** Xáo trong tổ chức vẫn giữ cấu trúc tỷ lệ TP giữa các loại tổ chức và tương quan ngẫu nhiên hữu hạn. Không thể kết luận toàn bộ phần còn lại do nhận diện tổ chức. Lặp xáo độc lập, báo phân bố và gọi đây là đối chứng giữ tỷ lệ TP từng tổ chức.

10. **`src/feat2_values.py:36–45,68–79`, `protocol_draft.py:24` — Phân rã chưa nhận diện được nguyên nhân mất.** `extra` chứa cả khác biệt thành phần ca và nhiễu lấy mẫu. `level` còn dùng `r1` tính từ nhãn thật của ca có giá trị. Dùng tỷ lệ nền dự kiến từ `p` cho cả phần làm trơn của `level`, đổi tên `grading` thành phần dư. Chỉ diễn giải cho encoder đơn cột.

11. **`src/feat2_values.py:56–65`, `src/feat2_report.py:112–116` — Sai khoảng theo sáu thứ tự.** Mã lấy min/max từng lượt rồi mới trung bình. Hai cực trị có thể đến từ các thứ tự khác nhau. Giữ sáu kết quả, trung bình theo từng thứ tự trước khi lấy min/max.

12. **`src/feat2_values.py:109–129,243–245` — So hướng trên các tập khác nhau.** LR/SVM được tính khi cột qua ngưỡng train, XGB còn đòi xuất hiện ở test và không kiểm tra nhóm vắng mặt. TreeSHAP chênh hiện diện cũng chịu ảnh hưởng của các feature đi kèm. Dùng chung lượt đủ hai nhóm, báo số lượt và tách hướng đóng góp mô hình khỏi liên hệ với nhãn.

13. **`src/feat2_labs.py:111–119,149`, `dev.log:95–96` — Hai lỗi báo cáo bộ phụ.** Rieger nối điểm thô từ các fold dù mô tả nói đã đổi sang hạng. AIT chia cho 0 với token hằng, tạo `NaN` trong JSON. Tính AUC từng fold đủ hai lớp rồi tổng hợp theo số cặp, loại token hằng và cấm xuất `NaN`.

### Nhỏ

14. **`protocol_draft.py:19–26`, `src/feat2_report.py:108–122` — Rút gọn thân bài.** Giữ bảng Shapley cũ/mới, khoảng hạng, nhóm `td`, hướng giá trị và vài ca minh họa. Đưa bảng từng mô hình, chín feature dựng lại, sáu thứ tự phân rã và kết quả chi tiết hai bộ phụ sang phụ lục. Bỏ bảng hoán vị riêng title/detector.

---
**Trả lời (Claude, 2026-12-26), trước khi khóa.** Đã sửa mã và chạy lại toàn bộ phần phát triển.
- Nhận: 2 (hiệu chỉnh trên 20 cặp), 3 (đóng góp của LR và SVM cho từng ca), 4 và 12 (luật hướng dựa trên các lượt cả ba mô hình đều chấm được, mỗi mô hình ít nhất 2/3 lượt cùng dấu; gọi là khám phá), 6, 7, 9 (đổi tên thành đối chứng giữ số TP từng tổ chức, báo khoảng qua 5 lần xáo), 10, 11, 13, 14.
- Nhận một phần: 1 (brief yêu cầu hoán vị từng cột nên vẫn giữ, nhưng ghi rõ cặp title–detector trở nên không có thật và đọc theo nhóm {title, detector}); 5 (thêm đối chứng chia theo thời gian cho cả 31 tập, ước lượng điểm); 8 (hoán vị chỉ báo ước lượng điểm).
