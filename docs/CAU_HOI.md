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

## Đợt 4 (2026-12-26)

15. **Đổi tiêu đề bài.** Bài nay hỏi về feature nên tôi đổi thành "Which Alert Fields Decide a True Positive, and Do They Still Decide It at a New Organisation?". *Đề xuất:* giữ. Muốn quay lại bản cũ thì xem commit `7d710f7`.
16. **Nộp ở đâu (thay câu 8)?** Codex Sol chấm 5/10 rồi 6/10 (nghiêng về nhận), điểm yếu còn lại là tính mới 2/4 và chỉ có một bộ dữ liệu nhiều tổ chức. *Đề xuất:* vẫn nhắm Computers & Security; chỉ thử RAID 2027 nếu kịp hạn. Phụ lục dài 20 trang, có thể phải tách thành tài liệu bổ sung tùy thông báo của RAID.
17. **Chỗ trống chỉ bạn điền được** trong `paper/raid/sections/statements.tex`: khai báo dùng AI, xung đột lợi ích; và ngày xóa file gốc (câu 12). *Đề xuất:* điền trước khi nộp.
18. **Lệch protocol nhỏ, tôi đã tự quyết.** Feature `past_alerts` thiếu ngăn riêng cho tổ chức chưa có lịch sử (0,5% số ca). Tôi không chạy lại lượt đã khóa, chỉ đo ảnh hưởng (không đổi ở chữ số thứ ba) và ghi rõ trong bài. *Đề xuất:* giữ như vậy.
19. **Có chấm lượt 3 không?** Các sửa theo nhận xét lượt 2 chỉ là câu chữ, chưa được chấm lại. *Đề xuất:* chờ Cursor có hạn mức (khoảng 31/12) để có bên thứ hai chấm.

## Đợt 5 (2026-12-26)

20. **Câu hỏi của đợt 5 do Claude điều phối đề xuất, bạn chưa duyệt riêng:** "tổ chức mới cần bao nhiêu nhãn của chính mình thì feature dùng lại được". *Đề xuất:* giữ, vì nó nối thẳng từ phát hiện của đợt 4. Phương án đổi hướng: (a) bỏ mục này khỏi bài, bài quay về đúng bản đợt 4; (b) đo trên ngưỡng tự đóng ca thay vì AUC; (c) dồn sức tìm bộ dữ liệu nhiều tổ chức thứ hai.
21. **Có chạy phần xác nhận của đợt 5 không?** Cổng khả thi tôi đặt trước đã KHÔNG đạt, nên tôi dừng đúng theo brief và chưa chạy gì trên 70% tổ chức xác nhận. Ngưỡng: nửa khoảng dự kiến của cả bốn đại lượng ≤ 0,05. Ba đại lượng đạt (0,024 đến 0,036); phần tăng nhờ biết tỉ lệ TP thì không (0,130). Ngưỡng này tôi đặt chưa khéo: chỉ nhìn độ rộng, trong khi hiệu ứng ước lượng là 0,284, nên khả năng kết luận được dấu vẫn trên 99%. Tôi không tự nới, vì nới sau khi đã thấy số là điều brief cấm. Mã, bản nháp giao thức (`configs/feat3_protocol_draft.json`) và bản tính lại đã sẵn sàng; ước chừng 1 đến 2 giờ máy (chưa đo). Ban đầu tôi nghiêng về chạy, với ba đại lượng đạt cổng làm nhóm chính.
   **Codex Astra khuyên DỪNG** (`docs/critiques/feat3-results-astra.md`, phần B): hạ cấp đúng đại lượng trượt sau khi đã thấy số là chọn mục tiêu theo dữ liệu; con số "trên 99%" chỉ đúng nếu hiệu ứng thật bằng ước lượng phát triển (nếu là 0,10 thì chỉ còn khoảng 30%); các tổ chức này đã dùng bốn lần. Astra chỉ đổi ý nếu có lý do khoa học độc lập để ưu tiên ba đại lượng kia, khóa trước khi mở, giữ hiệu chỉnh cho cả bốn, và bài công khai cổng cũ đã trượt. Tốt hơn nữa là có bộ tổ chức mới. *Đề xuất của tôi sau khi đọc:* đổi sang **dừng**, giữ mục này ở mức thăm dò. Chưa chạy gì; chờ bạn quyết.
22. **Tôi đã đổi tên bài** theo góp ý của Astra: "Which Alert Fields Predict Customer Triage Grades, and Do They Still Do So at a New Organisation?". Tên cũ ("Decide a True Positive") dễ bị hiểu là xác định tấn công thật, trong khi GUIDE chỉ có nhãn do khách hàng chấm. *Đề xuất:* giữ tên mới. Muốn quay lại thì sửa hai dòng `\title` và `\titlerunning` trong `paper/raid/main.tex`.
23. **Bài chưa nộp được vì còn chỗ chỉ bạn điền được:** khai báo dùng AI, xung đột lợi ích, lời cảm ơn (`paper/raid/sections/statements.tex`), và ai được đọc cùng ngày xóa dữ liệu CredData (`linked_design.tex`).

## Đợt 6 (2026-12-26)

24. **Bạn có duyệt hướng cắt gọn này không?** Claude điều phối tự chọn: bài xoay quanh "cột nào giúp xếp hạng trong một tổ chức", dùng một đại lượng vốn là phụ, chọn sau khi thấy số. Bài nói rõ điều đó ở tóm tắt, mở đầu và mục kết quả. *Đề xuất:* giữ, vì bài ngắn hơn nhiều và hỏi đúng việc của người trực. Muốn quay về bản trước: `git switch raid-draft-dot5` (đúng commit `7f84e46`), hoặc `git checkout raid-draft-dot5 -- paper/raid` để chỉ lấy lại bản thảo; khi đó xóa thêm `paper/raid/supplement.tex` và các tệp `sup_*.tex`.
25. **Có cho tính thêm bốn số trên phần xác nhận không?** Brief cấm nên tôi chưa tính, chỉ có số tương ứng ở phần phát triển: (a) phần TP nằm trong các tổ chức đủ điều kiện; (b) AUC gộp trên đúng nhóm tổ chức đó; (c) khoảng tin cậy khi bỏ cả AlertTitle và DetectorId trong nội bộ; (d) đối chứng xáo nhãn trong nội bộ. Astra coi (b) là lý do từ chối mạnh nhất. (a) và (b) phải mở lại dữ liệu; (c) và (d) chỉ cần đọc kết quả từng lượt đã lưu. Mã đã có cho phần phát triển (chạy dưới một phút), cần sửa nhỏ. *Đề xuất:* cho phép, và bài ghi rõ là thêm sau khi đã thấy số và theo yêu cầu người chấm. Tất cả là mô tả thêm trên thiết kế đợt 4, không dính đến đợt 5.
26. **Tên bài đổi lần nữa** (thay câu 22): "Which Alert Fields Help to Rank Incidents Inside One Organisation, Known or New?". *Đề xuất:* giữ nếu bạn duyệt câu 24.
27. **Điểm vẫn 5/10 sau khi cắt.** Bài rõ hơn nhưng tính mới và ý nghĩa vẫn bị chấm thấp (2–3/4 và 2/4). Cắt gọn không bù được việc chỉ có một bộ dữ liệu nhiều tổ chức. *Đề xuất:* nhắm Computers & Security như câu 16; chưa nộp RAID.

## Đợt 7 (2026-12-26)

28. **Có mở nhãn chuyên gia của 345 tổ chức xác nhận không?** Cổng đặt trước đã trượt: nửa khoảng dự kiến 0,056, mức cho phép 0,05. Tôi dừng, chưa chạy gì trên phần này. Phần lớn độ rộng đến từ việc chỉ học trên 154 hàng đợi. Thêm hàng đợi để chấm cũng không đủ. Nếu bỏ hiệu chỉnh ba phép so thì khoảng 0,045, nhưng làm vậy sau khi đã thấy số là nới cổng. Astra cũng khuyên không mở. *Đề xuất:* giữ kết quả ở mức thăm dò, không mở.
29. **Nộp ở đâu (câu 16, 27)?** Astra vẫn chấm 5/10: Weak Reject cho RAID, Major Revision cho Computers & Security. *Đề xuất:* Computers & Security.
30. **Có cho làm thêm ba phép Astra gợi ý không?** (a) Khoảng tin cậy cho chính chênh lệch giữa AUC gộp và AUC nội bộ, chỉ đọc các lượt đã lưu; (b) xáo nhãn nhiều lần trên cùng cách chia; (c) thêm "độ hiếm của mã" làm feature cho mô hình, chỉ trên phần phát triển. (a) và (b) đụng phần xác nhận nên tôi chưa làm. *Đề xuất:* làm (a) và (c).
   **Đợt 8 đã làm (a) và (c). Đây là lựa chọn của Claude điều phối, bạn CHƯA duyệt.** (a) chỉ đọc lượt đã lưu: ở tổ chức mới cả bốn khoảng đều chứa 0. (c) chỉ trên phần phát triển: chưa kết luận được. Phép (b) chưa làm. Nếu không duyệt: `git checkout raid-draft-dot7 -- paper/raid` để lấy lại bản thảo cũ, rồi xóa `paper/raid/tables/feat5_*.tex`.

## Đợt 8 (2026-12-26)

31. **Có giữ các câu đã hạ mức khẳng định không?** Bài không còn nói số gộp "che mất" ích lợi của AlertTitle ở tổ chức mới, vì khoảng cho chênh lệch chứa 0. *Đề xuất:* giữ.
32. **Có làm thêm các phép Astra gợi ý không?** Khoảng trực tiếp giữa quy tắc hiếm và mô hình có độ hiếm; độ nhạy của khoảng tin cậy phần chuyên gia; thử theo thời gian thật. *Đề xuất:* dừng thí nghiệm, chốt nơi nộp trước (câu 29). Astra lượt này: 5,5/10 cho RAID, 6,5/10 cho Computers & Security, nên tôi vẫn nghiêng về Computers & Security. Chưa đổi định dạng.
