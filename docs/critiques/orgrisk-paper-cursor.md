**Working draft** — đánh giá nội bộ theo yêu cầu tác giả; chưa phải quyết định biên tập. Đã bỏ qua CI tạm trong bảng primary.

---

## Điểm

| Tiêu chí | Điểm |
|---|---|
| Originality | **3**/4 |
| Quality | **3**/4 |
| Clarity | **2**/4 |
| Significance | **3**/4 |
| Soundness | **2**/4 |
| **Overall** | **5**/10 |
| Confidence | **4**/5 |

---

## Tóm tắt phán xét

Bài hỏi đúng vấn đề vận hành (threshold đóng incident chuyển sang org mới), thiết kế nhiều arm + audit exact-risk khá nghiêm. Nhưng **claim trung tâm trên abstract/intro/conclusion là vượt ngân sách 4%→39%, trong khi family khóa chỉ kiểm P1 ≈ 0.5–1.0 pp trên mean risk** — mean gần budget ở cả hai arm. Đó là lệch claim–evidence nghiêm trọng. Bound hữu dụng (Prop. 1) dự báo hiếm khi chọn được level đóng; thực nghiệm lại chọn threshold thường xuyên và vượt budget — cầu nối logic chưa đủ rõ. Một corpus GUIDE (~3 tuần) + nguồn ngoài lệch đơn vị (rule/scenario) hạn chế ý nghĩa triển khai.

---

## Weaknesses (≤8)

**W1. Family khóa không kiểm chứng claim “headline”.**  
*Chỗ:* `design.tex` §Primary family; `abstract.tex`; `introduction.tex` ¶2; `results.tex` §Transfer; `discussion.tex` Conclusion.  
*Quan sát:* Locked family = P1/P3/P4/P5 (mean risk / closure). Exceedance được ghi rõ *“descriptive and outside the tested family”*, nhưng abstract/intro/conclusion bán câu chuyện 4% vs 39%. P1 chỉ ~0.5–1.0 pp; cả hai mean đều ~budget.  
*Sửa:* Đưa exceedance (hoặc chênh lệch tỷ lệ vượt) vào primary family *trước* confirm, hoặc hạ ngôn ngữ abstract/conclusion xuống mức “mean ổn định; vượt ngân sách là mô tả ngoài family”. Không được để reader hiểu exceedance là kết quả đã kiểm định.

**W2. Same vs new có thể bị nhiễu bởi kích thước / cấu trúc mẫu calibration.**  
*Chỗ:* `design.tex` §Evaluation arms; `tables/arms.tex`.  
*Quan sát:* New: ~30% org → cal, ~30% → test. Same: nửa incident ngẫu nhiên trong pool còn lại (cùng org hai phía). Số TP/org hiệu dụng, tương quan trong cụm, và độ chặt của RCPS khác nhau — không chỉ “org overlap”.  
*Sửa:* Báo cáo median/IQR số TP và số org có TP trên cal theo arm; thêm đối chứng khớp kích thước cal (hoặc subsample new về cùng ngân sách TP) rồi so lại exceedance. Nếu hiệu ứng biến mất khi khớp n, claim transfer phải thu hẹp.

**W3. Prop. 1 và thực nghiệm nói hai chế độ thất bại khác nhau.**  
*Chỗ:* `theory.tex` Prop.~\ref{prop:closing} + ¶cuối; `results.tex` §What the bound permits; audit `tables/audit.tex`.  
*Quan sát:* Bound: rule *valid for size B* chọn \(\hat k\ge0\) ≤ ~12% tại thang GUIDE. Thực nghiệm RCPS per-TP dưới org sampling: mean ~4.8%, draws >5% = 39% — tức hay chọn threshold và hay vượt, không phải “gần như không đóng”. Paper nói rule thực tế không phải distribution-free valid, nhưng chưa chỉ rõ bound giải thích *gì* trong bảng chính (từ chối đóng vs vượt budget).  
*Sửa:* Một đoạn nối: (i) bound giới hạn class promise không giả định homogeneity; (ii) RCPS per-TP trên GUIDE thuộc class khác (giả định exchangeability TP) → failure mode = vượt khi org-sampled; (iii) org-mean/capped là cách đổi promise để khớp sampling. Tránh để reader nghĩ Prop. 1 “giải thích” cột Splits >5%.

**W4. Đơn corpus + cửa sổ ngắn; nguồn ngoài không chuyển được kết luận org.**  
*Chỗ:* `discussion.tex` §Limits; `results.tex` §Sensitivity…exploratory; `tables/second.tex`.  
*Quan sát:* GUIDE ~3 tuần. SecAlertBench = rule clusters; AIT-ADS = ít scenario, cluster-CRC đóng 0%. Không cứu được ngoại suy “org mới”.  
*Sửa:* Thu claim về “trong GUIDE / triage-grade này”; hoặc thêm ≥1 nguồn có customer/tenant thật. Đừng để Table~\ref{tab:second} đứng cạnh contribution như bằng chứng transfer.

**W5. Repair “không mang sang confirm” bị thổi / lệch model.**  
*Chỗ:* `results.tex` §The development-selected repair; `numbers.tex` P3/AbleTP; abstract câu cuối về repair.  
*Quan sát:* Dev 7.1%→3.3%; confirm FixInc 4.9 vs BaseInc 5.4. P3: SVM +0.3, LR +0.1, **XGB −1.8**. Eligible local chỉ `AbleTP`=32% post-onboarding TP — selection mạnh. “Negative result” đúng hướng nhưng không đồng nhất.  
*Sửa:* Báo cáo theo model + tỷ lệ org đủ điều kiện local; tách đóng góp weighting / onboarding / local; tránh câu abstract như thể composite repair thất bại đều trên mọi model.

**W6. Nhãn TP = triage grade khách hàng, không ground truth; cửa sổ 1 giờ là proxy.**  
*Chỗ:* `design.tex` §Incidents; `discussion.tex` §Limits.  
*Quan sát:* Missed-TP budget đo “đóng incident đã gắn TruePositive”, không phải tấn bỏ sót đã xác minh. Policy review / detector khác nhau theo org có thể tạo “organisation-dependent scores” giả.  
*Sửa:* Đổi thuật ngữ vận hành (missed *graded-TP* / triage-positive) ở abstract+title nếu cần; thêm sensitivity đã có vào diễn giải chính (không chỉ bảng phụ); nêu rõ budget không phải missed-attack forensic.

**W7. Originality claim yếu vì related work tự hạ.**  
*Chỗ:* `related.tex` ¶cuối; so với autoclose repo + hierarchical/CRC org.  
*Quan sát:* “We found no prior measurement… The search was not systematic.” Repo gần nhất đã *chỉ định* held-out-org experiment. Novelty thật là đo + audit + bound usefulness — cần nói đúng vậy.  
*Sửa:* Viết contribution hẹp, có đối chiếu từng điểm với autoclose/SEF-DG/CRC hierarchical; bỏ hoặc thay “no prior” bằng phạm vi tìm kiếm cụ thể.

**W8. Bản thảo chưa sẵn nộp: artifact / consistency nhỏ.**  
*Chỗ:* `statements.tex` placeholder AI/COI; `results.tex` `% LLM-PARAGRAPH` và caption “provisional…jackknife”; `tables/arms.tex` LR new−same = 4.7−4.2 = 0.5 nhưng `\PALR{}`=0.6.  
*Sửa:* Hoàn statements; xóa comment/caption tạm; đối chiếu P1 với cùng công thức aggregating như bảng arms (làm tròn / mean-of-splits vs diff-of-means).

---

## Questions

1. Trước lock, exceedance (hoặc Δ exceedance new−same) có từng là ứng viên primary không? Nếu có rồi bị loại, ghi rõ trong protocol; nếu không, vì sao mean P1 được chọn trong khi narrative xoay quanh exceedance?  
2. Phân phối số TP calibration (median, p10–p90) của arm same vs new trên 200 seed là gì? Có đối chứng khớp n đã chạy trên development không?  
3. Khi không level nào pass criterion, toàn bộ gửi review — tỷ lệ split “đóng 0%” theo arm? Có giải thích một phần chênh closure / exceedance không?  
4. Prop. 1 dùng \(B=\ConfLargest{}=12887\). Nếu hạ \(B\) về percentile vận hành (ví dụ p99 TP/org), bound và khuyến nghị org-mean/capped đổi thế nào?  
5. Onboarding: trong 32% TP “eligible”, risk local vs transferred tách riêng ra sao? XGB P3=−1.8 đến từ nhánh nào?  
6. Label: có ước lượng noise / disagreement grade theo org không? Nếu không, vì sao organisation-dependent scores không thể là organisation-dependent *labeling*?

---

## Ghi chú scoring (ngắn)

- **Originality 3:** ghép transfer + exact-risk audit + bound usefulness đáng kể; không phải bài method thuần mới.  
- **Quality 3:** protocol lock, paired same-model, audit, permutation/thinning — tốt; primary lệch headline và artifact nộp làm tụt.  
- **Clarity 2:** dày, nhiều target song song, bound vs bảng chính dễ đọc sai.  
- **Significance 3:** câu hỏi SOC thật; GUIDE-only + nhãn triage giới hạn impact.  
- **Soundness 2:** thiết kế cẩn nhưng suy luận vượt family + nhiễu thiết kế same/new + khoảng cách theory–empirics.  
- **Overall 5:** nội dung đáng sửa lớn, chưa đạt ngưỡng chấp nhận chắc tại venue chọn lọc kiểu LNCS/top ML–security nếu giữ framing hiện tại.  
- **Confidence 4:** đã đọc full `.tex`/bảng/`numbers.tex`; chưa tái chạy code hay xác minh jackknife.
