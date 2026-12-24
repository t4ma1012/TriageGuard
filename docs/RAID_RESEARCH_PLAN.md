# Hướng bài hội nghị — đánh giá quyết định tự đóng incident khi đổi tổ chức

**Quyết định điều phối.** Nhắm RAID theo hướng nghiên cứu đo lường. Đây là đề xuất cho thí nghiệm kế tiếp, chưa đăng ký trước, chưa có kết quả xác nhận. G1 giữ nguyên. Bảng xếp hạng ICORE 2026 xếp RAID hạng A. Kỳ 2026 khuyến khích measurement studies và artifact công khai. Trang 2027 hiện ghi CFP sẽ được công bố sau. [ICORE 2026](https://portal.core.edu.au/conf-ranks/?by=all&page=2&search=&sort=arank&source=ICORE2026) · [CFP 2026](https://raid2026.org/call.html) · [RAID 2027](https://raid2027.org/)

## Khoảng trống cụ thể

Rieger và cộng sự đã so tám LLM với Logistic Regression, Random Forest và Linear SVM trên 178 alert gán nhãn thủ công, gồm F1, recall, thời gian và chi phí. Việc SVM vượt LLM trên một benchmark nữa chỉ bổ sung bằng chứng cho kết quả đó. Câu hỏi đáng kiểm chứng của nhóm là một chính sách tự đóng được chọn ở tổ chức cũ có giữ được giới hạn bỏ sót khi chuyển sang tổ chức mới, và bỏ bớt được bao nhiêu lượt duyệt. Đây là khác biệt so với thiết kế của Rieger. Cần so tiếp với nghiên cứu về selective classification, SOC alert suppression và đánh giá xuyên tổ chức trước khi tuyên bố tính mới của cả lĩnh vực. [Bài của Rieger et al.](https://doi.org/10.1016/j.eswa.2026.133194)

## Bằng chứng đang có

| Thí nghiệm | Kết quả | Cách dùng trong bài |
|---|---|---|
| G1, 1.200 incident GUIDE | Macro-F1 có trọng số 0,469 cho Qwen3 và 0,684 cho SVM. Chênh lệch −0,215, CI 95% [−0,248; −0,182]. | Đối chứng định trước. |
| Đổi system prompt trên cùng incident | Qwen3 lên 0,542, Gemma lên 0,297 từ 0,267. Theo cụm văn bản, CI mức tăng của Qwen3 vẫn dương, của Gemma chứa 0. | Bằng chứng thăm dò về độ nhạy với cách mô tả dữ liệu. |
| Qwen3 với prompt GUIDE, quyết định tự đóng | Ngưỡng 0,95 đóng 0 ca. Ở 0,90, khối lượng đóng có trọng số là 73,9% và đóng nhầm 274/400 TP quan sát được. | Hai mẫu số khác nhau. Minh họa vì sao cần đánh giá quyết định vận hành, chưa chọn ngưỡng để triển khai. |
| Chuỗi alert sớm và lịch sử trước incident | Trên tập 646 tổ chức, chuỗi đạt 0,612 so với 0,621 của mô hình nền. Trên tập khác gồm 804 tổ chức mới, có lịch sử đạt 0,637 so với 0,644 chỉ dùng alert sớm. | Các đối chứng có giám sát. Chỉ so trong từng cặp vì hai quần thể khác nhau. |

Nguồn kiểm số trong repo gồm `results/guide/comparison.json`, `results/guide_prompt/{comparison,clusters}.json`, `results/guide_seq/final.json` và `results/guide_history/{sample,final}.json`.

## Thứ tự thực hiện và điểm dừng

1. **Khả thi dữ liệu, trước mọi lượt suy luận.** Lập danh sách hợp các OrgId đã dùng cho train, few-shot, calibration và mọi holdout đã mở. Kiểm số tổ chức, TP và mức tập trung TP của nguồn độc lập có thể cấp theo thiết kế lấy mẫu định trước. Lần nghiên cứu lịch sử đã lấy gần hết TP trong quần thể mới khi đó. Phép trừ số tổ chức còn lại không bảo đảm có đủ TP. Nếu thiếu, dùng một nguồn hoặc giai đoạn độc lập được phép truy cập. Trước khi có nguồn ấy, chỉ báo kết quả hồi cứu.
2. **Chốt giao thức trên development.** Đơn vị GUIDE là incident. So chính sách luôn chuyển người duyệt, SVM, Qwen3 và chính sách chỉ đóng khi cả hai đồng ý. Giới hạn đầu vào ở trường khả dụng lúc quyết định, kiểm lại riêng rò rỉ nhãn và thời điểm. Chọn ngưỡng trên tổ chức calibration theo cùng ngân sách bỏ sót. Khóa tiêu chí, mẫu, ngưỡng, mã và cách xử lý tie/fallback trước khi xem test. Nếu ngưỡng chỉ đạt ngân sách bằng cách giữ lại mọi ca, báo coverage bằng 0.
3. **Đo một lần trên test độc lập.** Hai đại lượng chính là tỷ lệ TP bị đóng trên toàn bộ TP và tỷ lệ incident có thể bỏ qua lượt duyệt trên tổng số incident. Kèm số đếm, trọng số lấy mẫu, so sánh ghép cặp và độ bất định theo tổ chức. Kiểm độ nhạy với văn bản trùng. Định trước cách đặt cận trên khi có 0 ca lỗi và khi có ít cụm mang TP. Chỉ công nhận mức giảm duyệt khi cận rủi ro đạt ngân sách. Nếu mọi chính sách đều thất bại, báo phạm vi và độ chính xác của kết luận đó. Lưu manifest và lệnh tái tạo từ dữ liệu được cấp phép.
4. **Analyst.** Trước test, nhờ SOC xác định một mức bỏ sót có ý nghĩa và loại sự cố cần chuyển người. Với mẫu phân tầng được ẩn dự đoán, hai analyst chấm độc lập TP, đủ bằng chứng để đóng hay chưa và trường nào chỉ xuất hiện sau triage. Cho phép câu trả lời “thiếu ngữ cảnh”, báo đồng thuận trước phân xử. Nếu muốn tuyên bố giảm thời gian làm việc, cần đo thời gian xử lý với/không hỗ trợ trên ca được phân bổ ngẫu nhiên và cân bằng thứ tự. Số lượt duyệt là đại lượng có thể đo ngay bằng máy.

**Điều kiện quyết định nộp.** Ưu tiên một kết quả độc lập có đủ TP, một so sánh chính sách tại cùng ngân sách rủi ro, đối chiếu trực tiếp với các bài gần nhất và artifact tái lập được. Nếu chưa có analyst, giới hạn kết luận ở nhãn benchmark và lượt duyệt mô phỏng. Việc đạt F1 0,80 không phải tiêu chí thành công của thiết kế này.
