**Điểm:** Originality 3 · Quality 2 · Clarity 2 · Significance 2 · Soundness 2 · Overall 4/10 · Confidence 4/5

### Weaknesses (≤6)
1. **`results.tex` repair:** “This gain did not reproduce” rồi ngay sau đó `\FixInc{}`=4.9 vs `\BaseInc{}`=5.4 (repair tốt hơn trên trung bình). Sửa: nói rõ gain lớn (7.1→3.3) không còn; confirm chỉ XGB cải thiện (P3), SVM/LR xấu hơn; trung bình vẫn −0.5pp.
2. **P1 LR lệch bảng:** `primary` = 0.6; `arms` 4.7−4.2 = 0.5. Đồng bộ làm tròn/`numbers.tex` hoặc ghi “from unrounded means”.
3. **P5 vs ngân sách 5%:** SVM/LR = 5.1 trong `primary` vượt budget; văn bản chỉ liệt kê số, không nói fail tiêu chí P5 đã khóa. Thêm một câu theo đúng định nghĩa P5 trong `design.tex`.
4. **Hai mẫu exceedance:** `\ExcSameOrg{}`/`\ExcNewOrg{}`=4/39 (200 splits) vs `\CkSameExc{}`/`\CkNewExc{}`=5/38 (100 splits). Intro/abstract kể “the gap” rồi nhảy sang Ck mà không nhắc khác n. Gắn nhãn “100-split check” mỗi lần dùng Ck.
5. **`statements.tex`:** placeholder AI / COI / ack — hoàn thiện hoặc xóa trước nộp.
6. **7.1% / 3.3% development** hard-code, không có trong `numbers.tex`. Đưa vào macro hoặc chỉ rõ nguồn aggregate.

### Câu mâu thuẫn với bảng
- “This gain did not reproduce on confirm organisations. The repair missed `\FixInc{}`% … versus `\BaseInc{}`%” — trái `FixInc`&lt;`BaseInc` và trung bình P3 âm nhờ XGB.
- Hiệu P1 suy từ `arms` (LR 0.5) ≠ `primary` (0.6).
