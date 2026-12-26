## CHẶN KHÓA

1. **`src/feat3.py:193–200,226`; `feat3_protocol_draft.json:24,49` — Đối chứng `local` vẫn dùng nhãn khách hàng khác.** Offset là logit tỉ lệ TP của tập huấn luyện toàn cục. Nó đi vào phương trình ước lượng hệ số, nên dù là hằng số vẫn có thể thay đổi thứ hạng. Bản tính lại lặp đúng lỗi này (`scripts/recheck_feat3.py:114–116`). Chuyển offset thành 0 ở cả hai bản, chọn lại prior `local` trên dev.

2. **`src/feat3.py:81–89,211–215`; `feat3_protocol_draft.json:22,38–40` — Chưa tách sạch thông tin ghép nhãn với giá trị cột.** `level` phụ thuộc cả phân bố logit của k ca đầu. `full` còn thay đổi prior intercept và có thể khai thác tần suất giá trị ngay cả khi mọi nhãn giống nhau. `full − level` vì vậy đo lợi ích của hai cách thích nghi khác nhau. Thêm đối chứng giữ nguyên `full`, thay từng nhãn bằng tỉ lệ TP của k ca, giữ nguyên prior. Dùng chênh lệch này nếu muốn kết luận về thông tin ghép nhãn. Giữ `level` làm đối chứng vận hành.

3. **`src/feat3_report.py:50–61`; `feat3_protocol_draft.json:32,38–40` — Hai phép phân rã trả lời hai câu hỏi khác nhau.** Trên dev tại k=20, tổng tăng Shapley gộp xấp xỉ −0,034, trong khi `full − level` là +0,045 (`dev_estimates.txt:14,29–36`). Không thể dùng từng phần tăng Shapley để giải thích +0,045. Nếu cần phân bổ lợi ích thích nghi theo cột, tính Shapley của hàm chênh lệch `full(S) − level(S)` trên mọi tập con, giá trị rỗng bằng 0. Hoặc giới hạn diễn giải rõ ràng.

4. **`docs/RAID_BRIEF_5_2026-12-26.md:15,17`; `feat3_protocol_draft.json:34–44,70–90` — Chưa qua cổng khả thi theo yêu cầu.** Nháp thiếu độ rộng khoảng dự kiến, tiêu chí đủ lực và quyết định tiếp tục/dừng. `src/feat3_report.py:97–105` có mô phỏng nhưng lấy hiệu ứng dev làm sự thật. Khóa mức hiệu ứng đáng quan tâm, độ rộng chấp nhận được và kết quả mô phỏng theo từng kịch bản trước khi tiếp tục.

5. **`feat3_protocol_draft.json:45–51` — Luật âm suy diễn tương đương từ thiếu bằng chứng.** Khoảng chứa 0 vẫn có thể chứa lợi ích lớn. Không thắng một trong hai phép tra cứu cũng chưa chứng minh tra cứu đủ dùng. Đổi thành “chưa chứng minh được lợi ích tăng thêm”, tách riêng trường hợp kém hơn có bằng chứng. Muốn nói “đủ” phải khóa biên không thua kém và hiệu chỉnh các so sánh liên quan.

## NÊN SỬA

6. **`feat3_protocol_draft.json:51`; `src/feat3_report.py:78–85` — Hạng tại k=20 không xác định cột hữu ích sớm nhất.** Dev cho thấy EntityType tăng nhiều nhất trong nội bộ tại k=5, DetectorId tại k=20 (`dev_estimates.txt:65–69`). Hạng nhất còn có thể là mức giảm ít nhất. Bỏ chữ “first”, chỉ báo hạng mức tăng tại 20. Ghi rõ Bonferroni 20 cặp thuộc họ riêng.

7. **`src/feat3_report.py:45–46,70–77`; `results/feat3/feasibility_dev.json:65–68` — Trọng số và độ tin cậy chưa rõ.** Trung bình đều hai nửa khiến tổ chức ở nửa ít tổ chức đủ chuẩn có trọng số lớn hơn. Năm tổ chức chiếm 39,9% TP dev, nên jackknife 20 nhóm có thể rất nhạy. Khóa cách lấy trung bình, báo ảnh hưởng từng nhóm và đánh dấu kết luận đổi dấu khi bỏ một nhóm.

8. **`scripts/recheck_feat3.py:135–136,180–208`; `feat3_protocol_draft.json:55` — “0 lệch” dễ gây hiểu sai.** Hoán vị khác, dung sai từng AUC nội bộ đến 0,06. Khoảng và verdict dùng lại các lần xóa nhóm của bản chính. Khóa cùng hoán vị, báo sai số tối đa thực tế, tính lại độc lập đủ 20 lần xóa cho ba đại lượng chính.

9. **`src/feat3.py:96–112`; `scripts/recheck_feat3.py:49–59` — Hai bộ giải có thể trả nghiệm chưa hội tụ.** Hết vòng hoặc bước quá nhỏ vẫn trả hệ số. Kiểm tra phần dư cuối, dừng và ghi trường hợp lỗi nếu vượt ngưỡng.

10. **`feat3_protocol_draft.json:12–15`; `src/feat3.py:178–182` — Có nhìn trước thời gian ở khách hàng khác.** Không thấy đường truyền trực tiếp nhãn kiểm tra cục bộ vào `full`. Tuy nhiên tập huấn luyện chứa ca tương lai, nên không thể diễn giải thành hiệu năng triển khai sau hai ngày. Gọi đây là đánh giá hồi cứu, giữ giả định thời điểm có nhãn ngay cạnh kết luận.

## NHỎ

11. **`src/feat3.py:158`; `feat3_protocol_draft.json:25–26`** — Tra cứu dùng tỉ lệ làm trơn `(TP+0,5)/(k+1)`, có thể phá hòa với nhãn 0 hoặc 1. Ghi đúng công thức.

12. **`feat3_protocol_draft.json:17`; `results/feat3/feasibility_dev.json:59–63`** — 82% là 204.774/250.273 tổng ca dev. Sửa mẫu số trong câu mô tả lựa chọn mẫu.

---
**Trả lời (Claude, 2026-12-26), trước khi khóa.** Nhận cả 12 ý. Đã sửa mã và chạy lại toàn bộ phần phát triển.
- 1: `local` nay có offset 0, chọn lại phương sai trên phần phát triển.
- 2: thêm đối chứng `rate` (thay từng nhãn bằng tỉ lệ TP của k ca, giữ nguyên prior). `full − rate` vào nhóm kiểm định; `level` giữ làm đối chứng vận hành.
- 3: phần của từng cột nay là Shapley của `full(S) − level(S)`, cộng lại đúng bằng `full − level`. Shapley của AUC tại từng k chỉ nằm trong file kết quả.
- 4: đặt cổng trước khi tính bất kỳ khoảng nào của thiết kế này: độ rộng nửa khoảng dự kiến của cả bốn đại lượng phải ≤ 0,05. Có lực kiểm định cho hiệu ứng 0,02, 0,05, 0,10.
- 5, 6, 10, 11, 12: sửa câu chữ. Bỏ chữ "cột có ích trước"; không suy "đủ dùng" từ khoảng chứa 0; gọi là so sánh hồi cứu.
- 7: ghi cách lấy trung bình; báo ước lượng nhỏ nhất và lớn nhất khi bỏ một nhóm; đổi dấu thì gọi là mong manh.
- 8: bản tính lại dùng cùng phép xáo, dung sai chặt hơn, và học lại đủ 20 lần bỏ nhóm cho nhóm kiểm định.
- 9: cả hai bộ giải dừng với lỗi nếu chưa hội tụ.
