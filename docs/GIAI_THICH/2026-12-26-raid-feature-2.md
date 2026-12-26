# Feature nào quyết định kết luận "bị tấn công"? — 2026-12-26

## Tóm tắt (3 dòng)
- Đã làm: xếp hạng 5 cột của GUIDE khi mô hình đọc chúng *cùng lúc*, xem giá trị nào kéo điểm lên hay xuống, và so tổ chức đã gặp với tổ chức mới.
- Kết quả: ở tổ chức đã gặp, tên cảnh báo (`AlertTitle`) đóng góp nhiều nhất. Ở tổ chức mới, đóng góp của nó về khoảng 0, và chỉ `EntityType` (loại đối tượng liên quan) có đóng góp chứng minh được. Thứ tự các cột ở tổ chức mới thì chưa kết luận được.
- Bạn cần làm: đọc mục "Thầy có thể hỏi gì" bên dưới và trả lời câu 15–17 trong `docs/CAU_HOI.md`.

## Hiểu nhanh trong 5 phút

**"Quan trọng" nghĩa là gì ở đây?** Là mô hình dựa vào cột đó để đoán *nhãn mà khách hàng đã chấm*. Nó không có nghĩa là cột đó gây ra hay chứng minh có tấn công.

**Đo thế nào?** AUC là xác suất một ca tấn công thật (TP) được chấm điểm cao hơn một ca không phải TP; 0,50 là đoán mò. Tôi huấn luyện lại mô hình trên đủ 31 tổ hợp của 5 cột, rồi chia phần AUC vượt trên 0,50 cho từng cột (giá trị Shapley). Năm phần cộng lại đúng bằng AUC trừ 0,50.

**Đã gặp hay mới?** Mỗi ca kiểm tra được chấm hai lần: một lần bởi mô hình đã học các ca khác của chính công ty đó, một lần bởi mô hình chưa từng thấy công ty đó.

| Cột | Tổ chức đã gặp | Tổ chức mới | Mất đi | Đọc thế nào |
|---|---|---|---|---|
| AlertTitle | 0,127 | −0,003 [−0,066; 0,061] | **0,130** [0,064; 0,195] | Mất phần đóng góp, đã chứng minh |
| DetectorId | 0,096 | 0,021 [−0,047; 0,088] | 0,076 [−0,0004; 0,152] | Suýt chứng minh được, vẫn tính là chưa |
| EntityType | 0,086 | **0,083** [0,011; 0,154] | 0,003 [−0,048; 0,054] | Cột duy nhất có đóng góp chứng minh được ở nơi mới |
| Category | 0,047 | 0,040 [−0,015; 0,096] | 0,007 [−0,039; 0,053] | Chưa kết luận được |
| MitreTechniques | 0,023 | 0,017 [−0,023; 0,057] | 0,006 [−0,020; 0,031] | Chưa kết luận được |
| **AUC cả 5 cột** | **0,879** | **0,658** | | |

Trong ngoặc là khoảng tin cậy đồng thời 95% cho 10 con số. Nguồn: `results/feat2/results.json`.

**Thứ hạng.** Ở tổ chức đã gặp: title, detector, entity type nằm trong nhóm hạng 1–3 (chưa tách được ai nhất), category và technique hạng 4–5. Ở tổ chức mới: mọi cột đều có thể ở hạng 1 đến 5. Vì vậy **không được nói "thứ hạng đã đảo ngược"**, dù ước lượng điểm trông như thế.

### Vì sao title và detector mất tác dụng
1. **Phần lớn điểm ở tổ chức đã gặp chỉ cần biết công ty nào hay có TP.** Tôi xáo nhãn trong nội bộ từng công ty, giữ nguyên số TP của công ty đó, rồi học lại. AUC vẫn được 0,852 so với 0,879, tức 93% phần vượt trên đoán mò. Đây là chứng minh "chừng đó thông tin là đủ", chưa phải chứng minh mô hình gốc hoạt động đúng như vậy.
2. **Giá trị chưa từng gặp.** Khi dùng riêng từng cột, title mất 0,29 AUC: 0,17 được gán cho giá trị không có ở một trong hai phía, 0,10 cho mức TP của các công ty dùng giá trị đó, 0,02 cho phần còn lại.
3. **Cùng đầu vào, khác nhãn.** Hai ca giống hệt nhau với mô hình bị chấm khác nhau 5,3% nếu cùng công ty, 31,6% nếu khác công ty.

### Giá trị nào kéo điểm, theo hướng nào
Chỉ đọc được Category, EntityType, MitreTechniques, vì GUIDE che tên title và detector. Có 62 giá trị đủ số tổ chức để so. **9 giá trị kéo ra xa TP, không giá trị nào kéo về TP một cách nhất quán, 53 lẫn lộn.** Đây là phân tích khám phá.

| Giá trị | TP khi có | TP khi không | Chênh trong nội bộ tổ chức | Tổ chức cùng hướng |
|---|---|---|---|---|
| Entity CloudLogonSession | 6% | 23% | −27 điểm | 85% |
| Technique T1078 (tài khoản hợp lệ) | 12% | 22% | −15 điểm | 78% |
| Category Exfiltration | 3% | 24% | −14 điểm | 84% |
| Category LateralMovement | 6% | 21% | −14 điểm | 85% |
| Category Persistence | 3% | 21% | −12 điểm | 85% |

Bốn giá trị còn lại: Discovery, PrivilegeEscalation, T1210, T1003. Đây là nhãn dán của cảnh báo và cách khách hàng chấm. Nó **không** có nghĩa là đánh cắp dữ liệu thì vô hại.

### Một ví dụ cụ thể
Một ca **tấn công thật** thuộc loại Exfiltration, ở một công ty có 83% ca là TP:

| Mô hình XGB | Detector | Category | Cột khác và điểm gốc | Điểm | Vị trí |
|---|---|---|---|---|---|
| Đã gặp công ty này | **+3,1** (thấy detector này 50 lần) | 0,0 | −1,3 | 1,9 | cao hơn 97% số ca |
| Chưa gặp | −0,7 (chưa thấy bao giờ) | **−2,7** | −2,6 | −6,0 | gần chót bảng |

Cùng một ca, cùng dữ liệu. Mất detector quen thuộc thì mô hình chỉ còn bám vào chữ "Exfiltration", mà ở các công ty khác loại này thường không phải TP. Ca này được chọn theo quy tắc (ca TP bị chấm thấp nhất), nên là trường hợp cực đoan, không phải trường hợp điển hình.

### Bộ có chữ đọc được
- **Rieger-178** (tác giả chấm tay): nhóm mạnh nhất là *giờ và thứ trong tuần* (AUC 0,91 khi dùng riêng). 25 cảnh báo lúc 8–10 giờ UTC: 0 TP. 26 cảnh báo lúc 20–21 giờ: 25 TP. Nhiều khả năng đó là lịch chạy thử tấn công trong phòng lab, nhưng dữ liệu không xác nhận được.
- **AIT-ADS**: nhãn được suy ra từ rule, nên nhóm rule đạt AUC 1,00 là đương nhiên, không phải phát hiện.
- Hai bộ này không gộp với nhau và không có nhiều tổ chức thật.

## Thầy có thể hỏi gì

**1. Tóm lại feature nào quan trọng nhất?**
Tùy mô hình đã gặp công ty đó chưa. Đã gặp: tên cảnh báo, detector và loại entity. Chưa gặp: chỉ loại entity là chứng minh được.

**2. Sao không dùng SHAP như người ta hay làm?**
SHAP giải thích *một mô hình đã học xong*: nó dựa vào cột nào. Em cần biết *mất cột đó thì xếp hạng kém đi bao nhiêu*, nên phải học lại trên từng tổ hợp cột. Em vẫn dùng TreeSHAP cho ví dụ từng ca, và trọng số cho LR và SVM.

**3. Title và detector gần như trùng nhau, vậy xếp hạng riêng có đúng không?**
Đúng là trùng: 97% title chỉ đi với một detector. Vì thế em báo cả hai như một nhóm: 0,182 ở nơi cũ, 0,011 [−0,038; 0,060] ở nơi mới. Nếu chỉ bỏ detector rồi học lại thì AUC chỉ giảm 0,005, trông như vô dụng, thật ra là title gánh thay.

**4. Các cách đo khác có cho cùng kết quả không?**
Với title và detector thì có. Với Category thì không: xáo cột này làm giảm 0,092 ở tổ chức mới (ngang EntityType), nhưng bỏ hẳn rồi học lại chỉ giảm 0,016. Bài nói rõ chỗ khác nhau này. Hai cách trả lời hai câu hỏi khác nhau.

**5. EntityType giữ nguyên đóng góp, vậy nó chuyển được sang công ty mới?**
Không hẳn. Dùng một mình, nó tụt từ 0,768 xuống 0,658. Phần đóng góp trông không đổi vì ở nơi cũ title và detector đã nói thay nhiều thứ. Và khi xáo nhãn trong từng công ty, đóng góp ở nơi mới vẫn còn 0,077 trên 0,083, nên nó có thể chủ yếu phản ánh *kiểu công ty*, không phải từng ca.

**6. Có 760.055 ca mà sao khoảng tin cậy rộng thế?**
Vì đơn vị thật là công ty. 10 công ty giữ 44% số TP; tính theo TP, dữ liệu chỉ tương đương khoảng 41 công ty đều nhau.

**7. Có feature nào khác tốt hơn không?**
Em dựng 9 feature không cần nhãn. Dùng riêng ở tổ chức mới, số loại entity (0,64) và số dòng bằng chứng (0,63) có điểm ước lượng cao nhất. Nhưng thêm cả 9 vào 5 cột thì không có lợi ở nơi mới: −0,028 [−0,095; 0,039]. Độ hiếm của cảnh báo chỉ được 0,52–0,54.

**8. Phần này có gì mới?**
Xếp hạng feature trên GUIDE và SHAP cho triage đã có người làm. Của mình là so đóng góp của cùng các cột, trên cùng các ca, giữa mô hình đã gặp và chưa gặp tổ chức, có khoảng tin cậy theo tổ chức. Dựa trên 8 truy vấn web, không phải tổng quan hệ thống.

**9. Có chọn kết quả đẹp không?**
Cách đo khóa ở commit `93d998e` trước khi chạy trên 70% tổ chức xác nhận. Nhưng GUIDE đã mở từ trước và các tổ chức này đã dùng ở đợt trước, nên không được gọi là dữ liệu chưa thấy. 8 trong 10 con số chính không kết luận được, và bài ghi đúng như vậy.

**10. Sau khi khóa có sửa gì không?**
Có hai chỗ, bài đều ghi. (a) Codex phát hiện mã đếm "XGB không dùng giá trị này" thành "kéo xuống"; sửa cho đúng quy tắc đã khóa thì từ 16 giá trị còn 9. (b) Một trong 9 feature dựng lại thiếu ngăn riêng cho công ty chưa có lịch sử; chỉ động tới 0,5% số ca, kết quả không đổi.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| `configs/feat2_protocol.json` | Kế hoạch đo đã khóa | Khi bị hỏi "có chọn kết quả không" |
| `src/feat2*.py` | Huấn luyện 31 tổ hợp, hướng của giá trị, hai bộ có chữ, tổng hợp | Khi bị hỏi cách tính |
| `scripts/recheck_feat2.py` | Bản viết thứ hai, tính lại từ dòng gốc | Khi muốn kiểm |
| `results/feat2/` | Kết quả, phiên bản thư viện, mã băm | Khi cần số |
| `paper/raid/sections/{design,shares,why,readable,threshold}.tex` | Bài viết lại quanh feature | Trước khi nộp |
| `docs/critiques/feat2-*.md` | Phản biện của Codex và trả lời | Khi muốn biết điểm yếu |

## Tự kiểm tra lại
```bash
W=data/interim/feat2          # run.sh đặt trần RAM 5,8 GB cho mọi lượt cộng lại
$W/run.sh -m pytest -q tests/test_feat2.py
for s in fits rest more later base post labs; do $W/run.sh -W ignore scripts/recheck_feat2.py confirm $s | tail -1; done
```
Kết quả mong đợi: 13 test đạt, mỗi dòng `mismatches: 0`. Khoảng 25 phút. Chạy lại từ đầu: `$W/confirm.sh`, khoảng 75 phút.

## Thuật ngữ
- **Shapley**: phần AUC mà một cột thêm vào, lấy trung bình trên mọi thứ tự thêm cột.
- **Khoảng tin cậy đồng thời**: đủ rộng để cả 10 con số cùng đúng với xác suất khoảng 95%.
- **Tổ chức xác nhận**: 70% tổ chức để dành, chỉ chạy sau khi khóa kế hoạch.
- **TP**: ca được khách hàng chấm là tấn công thật.

## Còn thiếu / rủi ro
- Chỉ có một bộ dữ liệu nhiều tổ chức. Hai bộ có chữ thì nhỏ và lấy từ phòng lab.
- Không biết title và detector nghĩa là gì, vì GUIDE che tên.
- Codex Sol chấm bản thảo 5/10 ở lượt 1, 6/10 ở lượt 2 (nghiêng về nhận). Các sửa sau lượt 2 chưa được chấm lại.
- Không kiểm lại nhãn của khách hàng.
- GUIDE không ghi thời điểm từng trường được điền.
