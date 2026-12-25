# Câu hỏi chờ quyết (RAID-paper, 2026-12-25). Không câu nào chặn việc

1. **Mức bỏ sót α.** Chưa có SOC nào chọn mức. Đang quét 1/2/5/10%, lấy 5% làm mức chính. *Đề xuất:* giữ nguyên, ghi rõ trong bài.
2. **LLM lớn hơn 8B.** Máy 15 GB RAM, không GPU, các phiên khác đang chiếm khoảng 4 GB; mẫu lớn nhất có sẵn là `qwen3:8b`. *Đề xuất:* dùng qwen3:8b cho phần phụ. Muốn model lớn hơn thì cần máy có GPU.
3. **SecAlertBench không có LICENSE.** *Đề xuất:* chỉ công bố số gộp và mã, không phát tán dữ liệu; muốn hơn thế thì bạn phải tự xin phép tác giả.
4. **WitFoo Precinct 6** (Apache-2.0) bị loại khỏi phép đo bỏ sót: 5 tổ chức, tài liệu của họ ghi nhãn do engine sinh, không có nhãn analyst độc lập. *Đề xuất:* chỉ nhắc trong phần chọn dữ liệu.
5. **Codex hết hạn mức lúc 15:29, có lại 16:32** (25/12). Đã chạy lại lúc 16:33 và xử lý xong, không cần quyết gì.
6. **Phát hiện hậu kiểm làm đổi luận điểm chính.** 36% incident GUIDE dùng chung alert, nên đối chứng "cùng tổ chức" đã khóa bị lạc quan. *Đề xuất:* giữ số đã khóa, trình bày kiểm tra hậu kiểm ngay cạnh, ghi rõ là hậu kiểm (đã làm).
7. **Nộp ở đâu?** Nhóm kiểm định chính không kết luận được. *Đề xuất:* nhắm Computers & Security, hoặc tìm bộ dữ liệu có mã tổ chức trước khi nộp RAID 2027.

## Đợt 2 (2026-12-25)

8. **Nộp ở đâu (thay câu 7)?** Kiểm định khóa trước đã có, nhưng trên dữ liệu không phải SOC, và điểm chấm vẫn 5/10. *Đề xuất:* Computers & Security.
9. **HackerOne theo Điều khoản dịch vụ.** Brief ghi trang dữ liệu không nêu giấy phép, nhưng thẻ dữ liệu có ghi "available under HackerOne's Terms of Service". Phần điều khoản đã đọc không nói về nghiên cứu hay phát tán lại. *Đề xuất:* chỉ công bố số gộp như hiện tại; trước khi nộp, bạn tự quyết có cần hỏi HackerOne không.
10. **Cursor hết hạn mức tuần** (có lại sau 6 ngày, khoảng 31/12). *Đề xuất:* nhờ Cursor chấm lại bản này khi có hạn mức, vì đợt 2 mới có một bên review bản thảo.
11. **Dọn thư mục tạm.** File gốc của CredData (có bí mật thật từ repo công khai) và file HackerOne (có tên người báo cáo) còn trong thư mục tạm của phiên. Một vòng chờ cũ cũng còn chạy, vô hại. Lệnh có `rm`/`kill` của tôi bị từ chối một lần nên tôi không tự dọn. *Đề xuất:* bạn chạy lệnh ở cuối báo cáo của phiên này.

## Đợt 3 (2026-12-26)

12. **File gốc CredData và HackerOne giữ đến bao giờ?** Bài đang ghi "mọi file cục bộ nằm trên một máy, chỉ tác giả đọc được" kèm chỗ trống **[Authors: confirm access and give the deletion date]**. *Đề xuất:* xóa file gốc ngay khi bài được nhận hoặc bị từ chối, rồi điền ngày. Tôi chưa xóa gì (xem câu 11).
13. **Có người đã soi feature của GUIDE trước một tháng.** Kho `soc-triage-audit` (24/11/2026) đã chấm từng cột trên cách chia có sẵn và giữ riêng tổ chức cho 4 bộ cột; tên bài có trong kho nhưng tôi chưa tìm được bài. *Đề xuất:* giữ trích dẫn như hiện tại, tìm lại bài đó ngay trước khi nộp để so phần trùng.
14. **Phần chính vừa đúng 20 trang nhờ chuyển bảng phụ xuống phụ lục.** *Đề xuất:* khi RAID 2027 ra thông báo, kiểm lại phụ lục có tính vào giới hạn trang không.
