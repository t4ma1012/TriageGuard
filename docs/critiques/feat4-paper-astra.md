# Astra chấm bản đã cắt (đợt 6, 2026-12-26)

Codex `gpt-6.3-astra`, high, chỉ đọc, chạy trong một thư mục sạch chỉ có bản thảo, JSON kết quả và giao thức. Lời nhắc không nêu điểm lần trước hay điểm mong muốn. Bản được chấm: commit `36ce92a`.

**Có hai lượt chấm vì tôi lỡ chạy trùng:** lệnh đầu tưởng đã hỏng nhưng vẫn chạy, nên hai lượt bắt đầu cùng lúc với cùng lời nhắc và cùng bản thảo. Không phải chấm lại để tìm điểm cao. Cả hai ghi nguyên văn dưới đây, và **cả hai đều 5/10, Weak Reject**.

# Lượt 1 (nguyên văn)

## 1. Điểm

| Overall | Novelty | Quality | Clarity | Significance | Soundness | Khuyến nghị |
|---|---|---|---|---|---|---|
| **5/10** | 3/4 | 3/4 | 3/4 | 2/4 | 3/4 | **Weak Reject** |

## 2. Lý do mạnh nhất để từ chối

**Bài chưa chứng minh được kết luận trung tâm rằng pooled AUC dẫn đến lựa chọn feature sai.** Hai phép đo khác nhau đồng thời về loại cặp được so sánh, trọng số tổ chức và quần thể đánh giá. Chính tác giả thừa nhận chưa tính pooled AUC trên cùng 20% tổ chức đủ điều kiện. Hơn nữa, kết quả pooled không đủ bằng chứng để khuyên bỏ title và detector ngay từ đầu.

## 3. Các điểm phải sửa

Đường dẫn dưới đây tính từ `paper/sections/`.

| Tệp:dòng | Trích câu cần sửa | Câu thay thế đề xuất |
|---|---|---|
| `abstract.tex:1` | “the title adds nothing … and the entity type alone equals all five columns” | “The title’s pooled contribution is inconclusive, and entity type alone matches the five-column point estimate to three decimals.” |
| `introduction.tex:16` | “the title seems worthless at new organisations” | “The estimated pooled share of title is near zero, with substantial uncertainty.” |
| `pooled.tex:16` | “the pooled result suggests dropping title and detector” | “The pooled analysis does not establish an incremental benefit of retaining title and detector, nor the safety of removing them.” |
| `inside.tex:34` | “Differences between rows were not tested.” | “Within-organisation differences between rows were not tested. Selected pooled contrasts are reported in Appendix B and Supplement S3.” |
| `inside.tex:48` | “a good part of the ranking inside organisations needs only TP counts” | “A substantial fraction of the within-organisation gain survives label shuffling while retaining alert features and organisation-level TP counts.” |
| `values.tex:5` | “also lower the score of all three models” | “also meet the negative-direction criterion in all three model families.” |
| `labels.tex:6` | “which reads only the number of TPs” | “which uses the TP count together with the global scores of the local incidents.” |
| `discussion.tex:20` | “The pooled AUC over many organisations points to the entity type alone” | “Entity type has the largest estimated pooled share at new organisations, although its rank remains unresolved.” |

Cần bổ sung phép so sánh trên cùng tập tổ chức đủ điều kiện, khoảng tin cậy cho chênh lệch AUC nội bộ giữa các tập cột, và tỷ lệ TP thực sự được bao phủ trên confirm. Đây là những thiếu hụt thực nghiệm quan trọng nhất.

## 4. Trung thực về trạng thái bằng chứng

**Có, nhìn chung trung thực.** Tuy nhiên, phần diễn giải mạnh hơn bằng chứng ở một số chỗ.

- **Chọn trọng tâm hậu nghiệm:** công khai ngay abstract, Introduction, Bảng 1 và Conclusion. Khớp `configs/feat2_protocol.json:22–25`.
- **Đại lượng phụ và khoảng từng điểm:** trình bày đúng. Câu “all five columns still contribute” nên giới hạn thành “all five estimated shares have positive pointwise intervals”. Chưa có bảo đảm đồng thời cho kết luận này.
- **Độ phủ:** 544–556 tổ chức mỗi seed, khoảng 20%, đúng. Tỷ lệ 87–89% TP chỉ thuộc development. Bài phân biệt rõ.
- **Thứ hạng:** pooled tại tổ chức mới cho phép mọi cột đứng hạng 1–5. Nội bộ chưa thực hiện so sánh từng cặp. Hai trạng thái này khác nhau. Khoảng chồng lấn không chứng minh rằng không thể phân hạng.
- **Đối chứng 93%:** con số đúng, nhưng câu “can be had from TP counts” ở `discussion.tex:20` bỏ qua việc mô hình vẫn sử dụng các trường cảnh báo.
- **Sai lệch giao thức:** việc sửa cách đếm hiệu ứng bằng 0 từ 16 xuống 9 được công khai. Sai lệch về bin lịch sử cũng được ghi ở Supplement S4.

Câu nói quá nghiêm trọng nhất vẫn là **“the title adds nothing”**. Nó mâu thuẫn trực tiếp với cách chính tác giả định nghĩa *inconclusive* tại `pooled.tex:13`.

## 5. Đối chiếu với JSON

**Không phát hiện sai lệch số học trong các kết quả chính đã kiểm**, sau khi tính đến làm tròn.

| Nội dung | Kết quả đối chiếu |
|---|---|
| Quy mô GUIDE, confirm, số mẫu từng seed | Khớp |
| Bảng 2–4, toàn bộ 10 đại lượng chính, khoảng và hạng | Khớp |
| Bảng 5, chín giá trị có hướng, tỷ lệ và khoảng | Khớp |
| Bảng 6–8, từng model, temporal split, ablation và permutation | Khớp |
| AUC nội bộ development và đối chứng shuffle | Khớp |
| Phân tích local grades, mức tăng .099, tỷ lệ 86%, điều kiện dừng | Khớp |
| Xung đột nhãn 5.3%/31.6%, Rieger .91, RCPS 4%/39% | Khớp |

Tôi tính lại Shapley từ AUC của 32 tập con trong `results/feat2/results.json`, cho cả hai phép đo, hai điều kiện và từng họ mô hình. Sai số tuyệt đối lớn nhất dưới \(5\times10^{-17}\).

Hai chi tiết đáng lưu ý:

- EntityType và cả năm cột đạt **.658276 và .658106**. Chúng chỉ bằng nhau sau làm tròn.
- Đối chứng giữ **92.80%** mức tăng pooled AUC trên .50, làm tròn thành 93% là đúng.

Phạm vi kiểm tra là bản chính và các kết quả phụ lục liên quan. Tôi không tái tạo thí nghiệm từ dữ liệu gốc hay kiểm toán toàn bộ nghiên cứu ngưỡng riêng biệt trong phụ lục.

# Lượt 2 (nguyên văn)

## 1. Điểm

| Overall | Novelty | Quality | Clarity | Significance | Soundness | Khuyến nghị |
|---|---|---|---|---|---|---|
| **5/10** | 2/4 | 3/4 | 3/4 | 2/4 | 3/4 | **Weak Reject** |

## 2. Lý do mạnh nhất để từ chối

**Kết luận trung tâm về sự khác biệt giữa pooled AUC và AUC nội bộ chưa được kiểm chứng trên cùng quần thể.** Bài đồng thời thay đổi cách so sánh, trọng số và loại bỏ 80% tổ chức. Vì vậy, chưa xác định được bao nhiêu phần của sự khác biệt về tầm quan trọng của đặc trưng thực sự đến từ việc so sánh trong cùng tổ chức. Chính tác giả thừa nhận thiếu đối chứng này tại `paper/sections/pooled.tex:24`.

## 3. Các điểm phải sửa

Đường dẫn dưới đây tính từ `paper/sections/`.

| Tệp:dòng | Câu sai hoặc nói quá | Câu thay thế đề xuất |
|---|---|---|
| `abstract.tex:1` | “the title adds nothing … and the entity type alone equals all five columns” | “The pooled title share is inconclusive, and entity type alone matches the full model’s point estimate to three decimals. Equivalence was not tested.” |
| `inside.tex:26` | “The same columns, fits and organisations … under two measures.” | “The same columns and fits, evaluated on eligible organisations (left) and all scored organisations (right).” |
| `inside.tex:43` | “Title and detector codes from other customers are therefore not useless at a new one” | “Adding both codes raises estimated within-organisation AUC by .031. We did not test this paired difference.” |
| `pooled.tex:16` | “the pooled result suggests dropping title and detector” | “The pooled estimates show no detectable benefit from retaining the pair, but do not establish that removing it is harmless.” |
| `values.tex:5` | “values that lower the TP share … and also lower the score of all three models” | “Values associated with lower TP shares and predominantly negative contributions in each model family.” |
| `labels.tex:6`, `sup_labels.tex:6` | “which reads only the number of TPs” | “The intercept depends on the TP count and the global scores of the local incidents.” Đúng theo `configs/feat3_protocol_draft.json:22`. |
| `discussion.tex:11` | “Closing incidents below a score needs one threshold across customers” | “Our separate closure experiment uses one threshold across customers.” |
| `discussion.tex:20` | “all five GUIDE columns we studied contribute” | “All five columns have positive estimated within-organisation Shapley shares, with pointwise intervals excluding zero in this selected population.” |

**Bổ sung thực nghiệm cần thiết:** tính pooled AUC và Shapley trên đúng nhóm đủ điều kiện tính AUC nội bộ, báo cáo độ phủ TP trên confirm và khoảng tin cậy cho chênh lệch khi bỏ đồng thời title–detector.

## 4. Trung thực về trạng thái bằng chứng

**Có, về cơ bản. Nhưng diễn giải mạnh hơn bằng chứng ở một số chỗ.**

- **Chọn trọng tâm sau khi thấy số:** công khai rõ ngay abstract, Introduction, Table 1 và Discussion. Giao thức xác nhận điều này.
- **Đại lượng phụ, khoảng từng điểm:** trình bày đúng. Tám trên mười đại lượng chính bất phân định được báo cáo đầy đủ.
- **Độ phủ:** đúng 20% tổ chức được chấm. Bài phân biệt rõ độ phủ TP 87–89% chỉ đo trên development. Chưa biết độ phủ TP confirm.
- **Thứ hạng:** pooled tại tổ chức mới đúng là mọi cột đều có thể đứng hạng 1–5. Với AUC nội bộ, `inside.tex:31` thừa nhận không kiểm định từng cặp. Khoảng chồng lấn chưa đủ để kết luận thứ hạng không thể phân định.
- **Nói quá nhất:** “adds nothing”, “equals all five columns”, “suggests dropping” và “points to the entity type alone”. Các câu này mâu thuẫn với chính nguyên tắc diễn giải ở `pooled.tex:13`.

Ngoài ra, `statements.tex:4,6` vẫn còn placeholder chưa hoàn thành.

## 5. Đối chiếu JSON

**Không phát hiện sai số vượt mức làm tròn trong các số đã kiểm.**

- Đối chiếu **408 giá trị số** của Bảng 2–8 với `results/feat2/results.json`, gồm ước lượng, khoảng, thứ hạng, từng mô hình và ablation. Tất cả khớp.
- Tính lại 80 giá trị Shapley từ AUC các tập con. Sai lệch tối đa \(4.2\times10^{-17}\).
- Kiểm tra quy mô dữ liệu, năm seed, độ phủ, shuffled grades, tỷ lệ 93%, 192/62/9/53 giá trị, tỷ lệ xung đột nhãn, thí nghiệm local grades, Rieger và ngưỡng 4%/39%. Đều khớp JSON tương ứng.
- Một điểm cần phân biệt: EntityType đạt **.658276**, toàn bộ năm cột đạt **.658106**. Cùng làm tròn thành .658, chưa chứng minh tương đương.

Đặc biệt, JSON cho thấy tại tổ chức mới, bỏ riêng title chỉ giảm AUC nội bộ **.00154**, bỏ riêng detector giảm **.00422**, bỏ cả hai giảm **.03126**. Đây là lý do bài cần phân biệt rõ đóng góp Shapley với lợi ích thực tế của việc giữ từng cột.

---
# Trả lời (Claude, 2026-12-26)

Bản sau khi sửa **chưa được chấm lại**.

- **Lý do từ chối mạnh nhất (hai phép đo khác cả quần thể), nhận một nửa.** Tôi tính AUC gộp trên đúng nhóm tổ chức đủ điều kiện, nhưng chỉ ở phần phát triển, vì brief cấm tính mới trên phần xác nhận. Ở đó, thu hẹp nhóm không làm phần đóng góp gộp nào ở nơi mới đổi quá 0,014, và AUC là 0,599 so với 0,682 trong nội bộ, nên độ phủ không giải thích được khoảng cách. Trên phần xác nhận vẫn thiếu, ghi ở câu 25 của `docs/CAU_HOI.md`.
- **Khi làm phép tính đó tôi thấy thêm một điểm bất lợi và đã đưa vào bài:** ở phần phát triển, AlertTitle lại là cột có phần đóng góp gộp lớn nhất ở nơi mới (0,053), ngược với phần xác nhận (−0,003). Vậy "AlertTitle gần bằng 0" không phải mẫu hình lặp lại. Trong nội bộ tổ chức, bốn trên năm cột có khoảng trên 0 ở cả hai phần; Category thì không ở phần phát triển.
- "adds nothing", "equals all five columns", "seems worthless", "suggests dropping", "points to the entity type alone": nhận, đã thay hết.
- "not useless": nhận. Nay ghi bỏ riêng AlertTitle giảm 0,002, bỏ riêng DetectorId giảm 0,004, bỏ cả hai giảm 0,031, chưa có khoảng trên phần xác nhận; phần phát triển có khoảng 0,043 [0,013; 0,074].
- "order that we cannot resolve": nhận. Nay ghi là chưa kiểm định thứ hạng trong nội bộ, và khoảng chồng nhau không chứng minh bằng nhau.
- "only TP counts": nhận, câu nay nói rõ mô hình vẫn đọc các cột cảnh báo.
- "reads only the number of TPs": nhận, sửa cả ở tài liệu bổ sung.
- Chú thích hình 1, chú thích bảng giá trị, câu "needs one threshold": nhận.
- Bảng 3 "Differences between rows were not tested": sửa thành "inside organisations".
- Khoảng tin cậy cho chênh lệch bộ cột và phần TP trên phần xác nhận: chưa làm, cần người dùng quyết (câu 25).
- Chỗ trống ở `statements.tex`: chỉ tác giả điền được (câu 23).
