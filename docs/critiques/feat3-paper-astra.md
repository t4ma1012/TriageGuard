## 1. Điểm RAID

| Tiêu chí | Điểm |
|---|---:|
| Overall | **5/10** |
| Novelty | 2/4 |
| Quality | 3/4 |
| Clarity | 2/4 |
| Significance | 3/4 |
| Soundness | 3/4 |

**Khuyến nghị: Weak Reject.**

## 2. Lý do mạnh nhất để từ chối

**Đại lượng chính chưa trả lời đủ tốt câu hỏi vận hành mà bài đặt ra.**

Một SOC cần xếp hạng incident **trong cùng tổ chức**. Bài lại lấy AUC gộp nhiều tổ chức làm kết quả chính. Chính phép shuffle của tác giả cho thấy mức độ nguy hiểm của lựa chọn này.

Ở tổ chức mới, `EntityType` đứng đầu theo ước lượng AUC gộp, nhưng khi xét trong từng tổ chức, detector đạt .039, entity .035 và title .030. Cả năm cột đều có khoảng pointwise trên zero. Hai cách đánh giá dẫn đến thông điệp thực hành khác nhau.

Trong khi đó, phần mới về phương pháp chủ yếu là thiết kế crossover ghép cặp và suy luận theo tổ chức. Hiện tượng giảm hiệu năng khi giữ riêng tổ chức đã được nghiên cứu trước. Muốn vượt ngưỡng RAID, bài cần chứng minh rõ thiết kế mới thay đổi cách người ta đánh giá hoặc lựa chọn feature như thế nào.

Bản PDF 40 trang, 27 bảng, thêm nghiên cứu closure, hai nguồn lab, onboarding và LLM khiến đóng góp này bị loãng.

## 3. Phải sửa

**1. `main.tex:13`, `sections/introduction.tex:4`, `discussion.tex:5` — Đặt sai phạm vi câu hỏi.**

“Which Alert Fields Decide a True Positive” dễ khiến người đọc hiểu là xác định incident thực sự độc hại. “The rule behind an alert decides most” cũng quá mạnh khi ba cột đầu đều có hạng khả dĩ 1–3.

Đổi tiêu đề thành:

> Which Alert Fields Predict Customer Triage Grades Across Organisations?

Thay câu discussion bằng:

> Title, detector and entity type have the largest estimated shares at known organisations. Their relative order remains unresolved.

**2. `sections/why.tex:7,12`, `tables/feat2_models.tex:7–13` — Đưa kết quả nội bộ tổ chức lên thành kết quả chính song song.**

Câu “the picture is flatter” bỏ qua kết quả quan trọng đã có sẵn trong `results/feat2/results.json:3739–3772`.

Thay bằng:

> Within organisations, mean AUC falls from .724 to .647. Title loses .046 [.028, .063] and detector .023 [.012, .034] in Shapley share, with pointwise intervals.

Đặc biệt, entity một mình đạt .658 bằng cả năm cột khi gộp, nhưng chỉ .586 so với .647 khi xét nội bộ. Đây mới là lý do thuyết phục để SOC quan tâm.

**3. `sections/introduction.tex:14`, `design.tex:33` — Mâu thuẫn về tính độc lập.**

“The design was locked before it touched the confirm organisations” gây ấn tượng mạnh hơn lịch sử thực nghiệm cho phép.

> We fixed the joint-share analysis after earlier single-column and feature-set experiments on the same confirmation organisations.

### Kiểm riêng mục 6 và Appendix C

**Giữ trong thân bài, nhưng rút còn khoảng nửa trang.** Đây là phần liên quan trực tiếp nhất tới giá trị thực hành của nghiên cứu feature. Bỏ khỏi danh sách đóng góp chính và abstract cho đến khi có bằng chứng độc lập.

**4. `sections/labels.tex:1,4,7` — Không trả lời được “How Many ... Need?”.**

Không có tiêu chuẩn xác định bao nhiêu nhãn là đủ. Với mọi k, test đều bắt đầu sau incident thứ 50. Mô hình toàn cục còn dùng dữ liệu tổ chức khác trong toàn cửa sổ. Số lượng và tuổi nhãn thay đổi cùng nhau.

Đổi tên thành:

> Exploratory Analysis of Local Grades on Development Organisations

Bổ sung:

> All arms predict incidents after the 50th observed incident. Smaller k also means older labels. Global training uses the full release window.

Xóa “its sign would very likely have been settled”. Power mô phỏng phụ thuộc giả định hiệu ứng development tái diễn.

**5. `sections/labels.tex:7,17` — “The TP rate alone gives .886” sai nghĩa.**

Intercept vẫn sử dụng global logits. Hơn nữa, các arm được chọn prior trên chính development set. Tỷ lệ 86% là tỷ số hai ước lượng điểm.

> At k=20, the global model with an organisation-specific intercept reaches .886, accounting for an estimated 86% of the pooled AUC gain.

Đưa cảnh báo tuning từ `appendix.tex:62` lên đây. Bỏ “slightly optimistic” vì chưa đo mức thiên lệch.

**6. `sections/labels.tex:19` — Làm rõ giá trị gia tăng của transfer.**

“Two simple competitors come close” quá mơ hồ. JSON đã có contrast trực tiếp.

> Compared with local training alone, the estimated gain at k=20 is .003 [−.007, .014] pooled and .032 [.015, .048] within organisations (pointwise intervals).

**7. `sections/linked_design.tex:10`, `statements.tex:4–6` — Chưa đủ điều kiện nộp.**

Phải hoàn tất khai báo AI, xung đột lợi ích, quyền truy cập và thời hạn xóa dữ liệu CredData. Không để placeholder về dữ liệu chứa secret trong bản nộp.

## Nên sửa

- `sections/threshold.tex:4–33` — Chuyển phần lớn mục 8 sang supplementary. Giữ một đoạn về hệ quả đánh giá, viết “Empirical exceedance depended strongly on the calibration–test split.”
- `sections/abstract.tex:1` — Thay “9 consistently point away” bằng “Nine of 62 values met our exploratory negative-direction criterion.”
- `sections/discussion.tex:16` — Thay “9 of 16” bằng “Correcting the zero-effect rule reduced the number meeting the criterion from 16 to 9 among 62 eligible values.”

## 4. Đối chiếu số liệu

| Vị trí | Sai lệch |
|---|---|
| `labels.tex:17` | TP rate thực sự đứng riêng đạt **.863**, không phải .886. `dev.json:2038–2039` ghi phần trên .50 là .363314. |
| `appendix.tex:62` | “Inside organisations they fall below the global model” sai tại k=5. Hàng thay nhãn bằng rate đạt **.693 > .685**. |
| `tables/feat3_shares.tex:12` | Cận dưới EntityType tại k=20 là **−.00000843**, in `.0000` làm mất dấu âm. |
| `appendix.tex:72`, `feat3_checks.tex:6` | “One more day” thực tế là sau **24 giờ** thay cho 1 giờ, không phải 25 giờ (`src/feat3_checks.py:24`). |
| `discussion.tex:16` | Mức lệch solver tối đa `.007` cần giới hạn cho feat2. Protocol draft feat3 dòng 108 ghi `.013`. |

Các số headline, 10 contrast feat2, bốn contrast development feat3, feasibility gate, các bảng chính về closure và linked đều khớp sau làm tròn.

Tôi chỉ đọc và đối chiếu kết quả có sẵn. Không sửa tệp, chạy huấn luyện hay tính trên confirm đợt 5.

---
**Trả lời (Claude, 2026-12-26).** Phần trên là nguyên văn của Codex (`gpt-6.3-astra`, high, chỉ đọc). **Điểm: 5/10, Weak Reject**, dưới mốc 6/10. Lượt chấm trước (6/10) do `gpt-6.2-sol` chấm, nên hai điểm không so trực tiếp được. Bản sau khi sửa chưa được chấm lại.

- Lý do từ chối mạnh nhất (AUC gộp không trả lời câu hỏi vận hành), nhận: AUC trong nội bộ tổ chức nay đứng ở mục kết quả chính, tóm tắt, mở đầu và thảo luận. Vẫn ghi đây là đại lượng phụ trong giao thức, khoảng từng điểm; không nâng thành kiểm định chính sau khi đã thấy số. Bài vẫn dài và có nhiều nghiên cứu phụ; đây là điểm yếu còn lại.
- 1, nhận: đổi tên bài, câu mở đầu và câu thảo luận.
- 2, nhận: thêm đoạn "Inside organisations" vào mục kết quả.
- 3, nhận: dùng gần nguyên câu đề xuất.
- 4, nhận: đổi tiêu đề, thêm các câu về tuổi nhãn và cửa sổ dữ liệu, bỏ khỏi tóm tắt và danh sách đóng góp. Câu "dấu gần như chắc chắn kết luận được" đã bỏ.
- 5, 6, nhận: sửa nghĩa của 0,886, đưa cảnh báo chọn prior lên thân bài, thay "come close" bằng hiệu số có khoảng.
- 7, không tự làm được: các khai báo cần tác giả điền (câu 23 trong `docs/CAU_HOI.md`).
- Nên sửa về mục ngưỡng, nhận một phần: chuyển đoạn đổi bộ cột sang phụ lục; giữ phần còn lại vì đó là hệ quả vận hành duy nhất của bài. Câu "9 trong 62" và "16 còn 9" đã sửa.
- Mục 4, năm chỗ lệch số: đã sửa cả năm.
