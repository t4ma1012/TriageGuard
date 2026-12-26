# Dàn ý bản cắt gọn (đợt 6, 2026-12-26)

Lập trước khi sửa bài. Bản cũ: nhánh cục bộ `raid-draft-dot5` (commit `7f84e46`).

**Trục:** người trực xếp hạng cảnh báo trong MỘT tổ chức. Cột nào giúp việc đó, ở nơi mô hình đã gặp và ở nơi mới? Vì sao số gộp nhiều tổ chức trả lời sai câu này?

**Trạng thái bằng chứng, phải nói ở tóm tắt, mở đầu và mục kết quả:** trọng tâm này chọn SAU khi thấy số. AUC trong nội bộ là đại lượng phụ trong giao thức đợt 4, khoảng từng điểm, không hiệu chỉnh. Mười đại lượng chính (AUC gộp) vẫn báo đủ, 8 cái không kết luận được.

| Mục | Câu phải trả lời | Giữ trong thân bài | Phụ lục | Tài liệu bổ sung |
|---|---|---|---|---|
| 1 Mở đầu | Vì sao phải hỏi trong một tổ chức? | bài toán, ba kết quả, câu "chọn sau khi thấy số" | | |
| 2 Liên quan | Ai làm gần nhất, ta thêm gì? | feature importance, đánh giá theo tổ chức | | hiệu chỉnh ngưỡng |
| 3 Dữ liệu, cách đo | Đo thế nào, cái gì khóa trước? | 5 cột, đã gặp/mới, hai loại AUC, bao nhiêu tổ chức đủ điều kiện, bảng trạng thái bằng chứng | | thẻ 45 cột |
| 4 Kết quả nội bộ | Cột nào giúp xếp hạng trong một tổ chức? | bảng phần đóng góp đã gặp/mới/mất, bảng bộ cột gộp so với nội bộ, hình | theo từng mô hình | |
| 5 Vì sao số gộp gây hiểu nhầm | Số gộp đo cái gì? | bảng 10 đại lượng đã khóa, đối chứng xáo nhãn | các cách đo khác | chia phần mất, ví dụ ba ca, tách theo thời gian |
| 6 Giá trị nào đẩy điểm | Hướng của giá trị trong nội bộ tổ chức? | bảng 9 giá trị, cùng đầu vào khác nhãn, feature không cần nhãn | | bảng đủ giá trị, bảng 14 feature |
| 7 Vài nhãn của chính nơi đó | Có đáng nghiên cứu tiếp không? | tối đa nửa trang, thăm dò, chỉ phần phát triển | | mọi nhánh, hình |
| 8 Thảo luận | Người làm SOC và người viết bài nên làm gì? | khuyến nghị, một đoạn ngưỡng đóng ca, ba câu về Rieger, giới hạn | | mục ngưỡng, CredData, HackerOne, AIT-ADS, mệnh đề |

**Bỏ hẳn:** không có. Mọi nội dung rời thân bài đều nằm trong `paper/raid/supplement.tex`.

**Mục tiêu độ dài:** thân bài khoảng 12 trang, phụ lục khoảng 2 trang.

**Số còn thiếu, không tính trên phần xác nhận:** phần TP nằm trong các tổ chức đủ điều kiện; đối chứng xáo nhãn trong nội bộ. Hai số này chỉ báo trên phần phát triển, xem `docs/CAU_HOI.md`.
