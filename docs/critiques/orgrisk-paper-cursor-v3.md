**Điểm:** Originality 2 · Quality 2 · Clarity 2 · Significance 2 · Soundness 3 · **Overall 4/10** · Confidence 4/5

*(Bản nháp hỗ trợ reviewer; người chịu trách nhiệm phải tự xác minh.)*

### Weaknesses
1. **Family chính (P1–P5) không đỡ headline.** Khoảng đồng thời chứa 0; không chứng minh đổi mean hay lợi ích repair. Luận điểm “vượt budget” là mô tả, ngoài family đã kiểm định.
2. **Diễn giải organisation-shift lung lay.** Check alert-sharing post-hoc (sau khi biết kết quả chính): same-org exceedance tăng tới mức gần new-org — phần lớn “khoảng cách transfer” có thể là phụ thuộc incident, không phải đổi tổ chức.
3. **Không phải preregistration trên dữ liệu chưa thấy.** Protocol khóa sau khi đã mở GUIDE và có hướng thăm dò; lock ≠ đăng ký trước.
4. **Nhãn TP = grade triage khách hàng, không re-check.** Khác biệt org có thể là khác chính sách gán nhãn; proxy 1 giờ không phải thời điểm quyết định thật.
5. **Suy luận vận hành mỏng.** CI quá rộng; GUIDE ~3 tuần; SecAlertBench/AIT-ADS exploratory; statements còn placeholder `[Authors: confirm…]`.

### Mâu thuẫn câu ↔ bảng/macro
**Có một chỗ:**

> «The descriptive difference in exceedance was `\ExcDiffSVM{}`, `\ExcDiffLR{}` and `\ExcDiffXGB{}` points…»  
> (`results.tex`; macro `\ExcDiffSVM` = **36**)

đối chiếu **Table `arms`**, SVM: Splits >5% new **39** − same **4** = **35** (không phải 36). LR (40−6=34) và XGB (38−2=36) khớp.

Không thấy mâu thuẫn số khác giữa prose (qua macro) và các bảng đã đọc.
