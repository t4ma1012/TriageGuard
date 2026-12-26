# Astra chấm bài sau đợt 7 (2026-12-26)

Codex `gpt-6.3-astra`, high, chỉ đọc, một lượt, chạy trong thư mục sạch chỉ có bản thảo, JSON kết quả và giao thức. Lời nhắc không nêu điểm cũ hay điểm mong muốn. Bản được chấm: commit `2fdd0a9`. **Điểm: 5/10, Weak Reject (RAID), Major Revision (Computers & Security).** Nguyên văn ở dưới; phần trả lời ở cuối là của Claude. Bản sửa CHƯA được chấm lại.

# Nguyên văn

# Phản biện độc lập

**Khuyến nghị: Weak Reject tại RAID, Major Revision tại Computers & Security.**

Bài có một đóng góp thực nghiệm đáng giữ lại, đặc biệt là thiết kế so sánh trên cùng sự cố và phân tích bốn cách lấy trung bình. Tuy nhiên, kết quả hấp dẫn nhất được đưa lên làm trọng tâm sau khi đã xem dữ liệu, còn phần nhãn chuyên gia có vấn đề về tính công bằng của phép so sánh và định nghĩa thước đo.

Tôi đã đọc hai PDF, đối chiếu nguồn LaTeX, bốn tệp giao thức và ba tệp JSON kết quả. Tôi cũng tính lại các đại lượng có thể kiểm tra từ số tổng hợp. Không sửa tệp, không huấn luyện và không sử dụng mạng.

## 1. Bảng điểm

| Tiêu chí | Điểm | Nhận xét |
|---|---:|---|
| Overall | **5/10** | Có giá trị công bố sau khi xử lý các vấn đề trọng yếu |
| Novelty | **2/4** | Thiết kế kết hợp có nét mới, các thành phần và hiện tượng cơ bản đã biết |
| Quality | **3/4** | Công phu, nhiều đối chứng, có kiểm soát thống kê |
| Clarity | **3/4** | Dễ đọc, minh bạch, một số định nghĩa và diễn giải chưa chuẩn |
| Significance | **3/4** | Đặt đúng vấn đề thực tế trong đánh giá SOC |
| Soundness | **2/4** | Bằng chứng hậu nghiệm, giới hạn suy rộng và so sánh chuyên gia chưa cân bằng |
| RAID | **Weak Reject** | Chưa đủ sức thuyết phục ở phiên bản hiện tại |
| Computers & Security | **Major Revision** | Có đường sửa khả thi và đóng góp đáng giữ |

Điểm novelty dựa trên tài liệu liên quan được trình bày trong bài. Tôi không xác minh độc lập các công trình bên ngoài theo yêu cầu không dùng mạng.

## 2. Tóm tắt trong ba câu

Bài nghiên cứu mức đóng góp của năm trường cảnh báo GUIDE vào khả năng xếp hạng sự cố trong từng tổ chức, so sánh trường hợp mô hình đã và chưa gặp tổ chức đó khi huấn luyện. Bằng cách huấn luyện lại ba họ mô hình trên mọi tập con đặc trưng và phân bổ AUC bằng Shapley, tác giả cho thấy AUC nội bộ giảm từ .724 xuống .647, trong khi đánh giá gộp có thể che khuất lợi ích của AlertTitle và DetectorId. Một phân tích thăm dò trên 154 hàng đợi có nhãn chuyên gia cho thấy mô hình học từ nhãn TP của khách hàng đạt P@10 thấp hơn đáng kể về mặt trị số so với mô hình học từ chuyên gia và quy tắc độ hiếm.

## 3. Điểm mạnh

1. **Câu hỏi nghiên cứu đúng với thực tế vận hành.** Một SOC cần xếp hạng sự cố của chính mình. AUC gộp nhiều khách hàng có thể phản ánh sự khác biệt giữa khách hàng nhiều hơn khả năng phân biệt sự cố.

2. **Thiết kế crossover tốt.** Cùng sự cố được chấm trong hai điều kiện known/new, hạn chế nhiễu do thay đổi tập kiểm tra. Việc giữ các sự cố dùng chung cảnh báo ở cùng phía của phép chia cũng hợp lý. Xem §3 và Bảng S2.

3. **Shapley trên các mô hình được huấn luyện lại đầy đủ.** Việc xét 31 tập con khác rỗng, ba họ mô hình, năm seed và cả hai chiều cho phép đánh giá sự chồng lấn thông tin đáng tin cậy hơn một bảng feature importance thông thường.

4. **Bảng 3 là đóng góp tốt nhất của bài.** Tách lần lượt quần thể, loại cặp so sánh và trọng số giúp người đọc hiểu vì sao cùng mô hình lại cho kết luận khác nhau.

5. **Đối chứng tráo nhãn có giá trị.** Kết quả .852 so với .879 đặc biệt đáng chú ý. Việc bổ sung đối chứng ngay cả trên AUC nội bộ làm bài mạnh hơn.

6. **Minh bạch về kết quả âm và quyết định hậu nghiệm.** Tác giả công khai 8/10 kết quả chính chưa ngã ngũ, thay đổi trọng tâm, lỗi đếm tác động bằng zero và việc dừng hai nghiên cứu phụ. Đây là điểm cộng thực sự.

## 4. Điểm yếu theo mức nghiêm trọng

### M1 — Nghiêm trọng nhất: kết luận trung tâm chưa được xác nhận độc lập

**Vị trí:** §1, §3 Bảng 1, §4, §9–10; `sections/introduction.tex:10–15`, `sections/inside.tex:4–7`, `configs/feat2_protocol.json:3–7,15–27`.

Giao thức ban đầu đặt trọng tâm vào mười đại lượng AUC gộp. Chỉ hai đại lượng vượt qua hiệu chỉnh đa kiểm định. Sau khi xem kết quả, tác giả chuyển phân tích nội bộ lên thành đóng góp trung tâm.

Phân tích này đã được dự kiến là secondary, nên không thể gọi là một phân tích hoàn toàn phát sinh sau khi xem dữ liệu. Tuy nhiên:

- Việc chọn nó làm thông điệp trung tâm là hậu nghiệm.
- Các khoảng tin cậy của Bảng 2 là pointwise.
- Tập confirm đã được sử dụng trong các nghiên cứu trước.
- Chính giao thức ghi nhận trước rằng title và detector nhiều khả năng sẽ mất lợi thế.

**Lý do từ chối mạnh nhất:** đóng góp nổi bật nhất của bài hiện dựa trên một phân tích thứ cấp được lựa chọn sau khi biết kết quả, trên một nguồn dữ liệu đã được khai thác nhiều lần, trong khi thiết kế xác nhận ban đầu chưa giải quyết được phần lớn câu hỏi đặt ra.

Tôi không coi việc có 8/10 kết quả chưa ngã ngũ là lý do từ chối tự thân. Vấn đề nằm ở khoảng cách giữa bằng chứng xác nhận và trọng tâm công bố.

### M2 — Phần nhãn chuyên gia chưa chứng minh được nguyên nhân của chênh lệch

**Vị trí:** §6, Bảng 5, §9; `sections/experts.tex:19–26`, `sections/discussion.tex:5`.

Quy tắc độ hiếm được tiếp cận dữ liệu không nhãn của tổ chức đang chấm, còn mô hình học có giám sát không được tiếp cận dữ liệu tương ứng.

Bên cạnh đó, hai phương pháp khác nhau về biểu diễn, cách xử lý mã hiếm, nguồn dữ liệu và khả năng sử dụng thông tin tần suất. Khoảng cách .137 vì thế chưa cho phép kết luận độ hiếm là nguyên nhân tạo ra ưu thế.

Tôi phân tích riêng ở mục 6 dưới đây.

### M3 — Phát biểu khái quát quá rộng so với quần thể được đánh giá

**Vị trí:** §3–4, §9–10; `sections/design.tex:11–17`, `sections/discussion.tex:17–20`.

Chỉ khoảng 20% tổ chức được chấm có đủ năm TP và năm sự cố khác để tham gia phép đo nội bộ.

Việc nhóm này chứa 91% TP là thông tin quan trọng, nhưng không giải quyết được sai lệch lựa chọn theo tổ chức. Đặc biệt, các tổ chức nhỏ, ít TP hoặc có quy trình gán nhãn khác có thể chính là những khách hàng cần hỗ trợ nhiều nhất.

Ngoài ra, một tổ chức được gọi là *new* vẫn phải có sự cố ở phía huấn luyện của nửa tổ chức tương ứng mới được giữ lại để chấm.

Do đó, kết quả phản ánh **tổ chức chưa được mô hình nhìn thấy trong một quần thể có đủ dữ liệu**, chưa đại diện cho mọi khách hàng mới thực tế.

### M4 — Chưa kiểm định trực tiếp sự khác biệt giữa hai cách đánh giá

**Vị trí:** §4, Bảng 3, §5; `sections/inside.tex:41–45`, `sections/pooled.tex:15–16`.

Bài có nhiều bằng chứng rằng hai cách lấy AUC cho các ước lượng khác nhau. Tuy nhiên, chưa có khoảng tin cậy ghép cặp cho chính chênh lệch giữa các cách đánh giá.

Ví dụ tại tổ chức mới:

- Shapley title nội bộ là .02951.
- Shapley title gộp là −.00270.
- Chênh lệch là .03221.

Một khoảng tin cậy loại zero và một khoảng chứa zero chưa chứng minh chênh lệch giữa hai đại lượng có ý nghĩa thống kê.

Bảng 3 được ghi rõ là mô tả, nhưng câu *“The comparison across organisations hides their benefit, not the choice of organisations”* mạnh hơn những gì bảng đã chứng minh.

### M5 — Đối chứng tráo nhãn chưa định lượng được cơ chế của mô hình gốc

**Vị trí:** Abstract, §4–5, §9; `sections/inside.tex:39`, `sections/pooled.tex:19–21`, `sections/discussion.tex:8`.

Kết quả tráo nhãn là bằng chứng tốt rằng vẫn có thể đạt AUC cao khi phá vỡ liên hệ giữa từng sự cố và nhãn của nó trong tổ chức.

Tuy nhiên:

- Mỗi seed chỉ có một lần tráo.
- Khoảng dao động qua seed đồng thời chứa thay đổi phép chia dữ liệu.
- Tỷ lệ 93% không phải tỷ lệ đóng góp nhân quả của TP prevalence trong mô hình gốc.
- AUC nội bộ .608 sau tráo cho thấy các tương quan học ở cấp tổ chức vẫn có thể hữu ích ở cấp sự cố.

Tác giả đã tự giới hạn diễn giải tại §5, nhưng Abstract và khuyến nghị ở §9 vẫn có thể khiến người đọc hiểu quá mức.

### M6 — Giá trị vận hành và tính thời gian còn hạn chế

**Vị trí:** §3, §6, §8–9; `sections/design.tex:5,8`, `sections/sup_labels.tex:6`.

GUIDE không cho biết chính xác thời điểm gán nhãn hoặc điền trường. Phép chia chính trộn các thời điểm, còn nghiên cứu chuyên gia sử dụng toàn bộ bằng chứng của sự cố.

Câu *“columns that may have been written after the decision, are never read”* quá chắc chắn so với giới hạn dữ liệu mà chính tác giả thừa nhận.

Kiểm tra theo thời gian là hữu ích nhưng AUC nội bộ theo thời gian được báo cáo cho development. Chưa đủ cơ sở chứng minh khả năng ưu tiên theo thời gian thực trên tổ chức mới.

### M7 — Độ mới và phạm vi bài

**Vị trí:** §2, §7–9, Supplement S7–S19.

§2 thừa nhận các hiện tượng giảm hiệu năng khi giữ ngoài tổ chức và khả năng nhận diện tổ chức qua trường dữ liệu đã được quan sát trước đây.

Độ mới chủ yếu nằm ở thiết kế crossover kết hợp Shapley, hai cấp AUC và đối chứng. Đây là đóng góp hợp lý cho một nghiên cứu đo lường, nhưng bị phân tán bởi nhiều câu chuyện phụ về readable values, local adaptation, threshold calibration và các nguồn dữ liệu khác.

Tôi sẽ ưu tiên một bài tập trung hơn.

---

## 5. Kiểm toán số liệu

### 5.1. Bảng 1 — Trạng thái bằng chứng

Trong `main.pdf` hiện tại, Bảng 1 ở trang 5 là **Status of the evidence**. Bảng kết quả cốt lõi về AUC nội bộ là Bảng 2.

| Hàng Bảng 1 | Đối chiếu | Kết luận |
|---|---|---|
| Pooled shares, 10 đại lượng chính | `feat2_protocol.json:15–21` | Đúng |
| AUC và Shapley nội bộ là secondary | `feat2_protocol.json:22–26` | Cơ bản đúng |
| Pooled shuffled grades là control | `feat2_protocol.json:27` | Đúng |
| Readable values, exploratory | `feat2_protocol.json:31` | Đúng |
| Bốn cách trung bình và kiểm tra bổ sung | `feat2_added_protocol.json:2–12` | Đúng về trạng thái hậu nghiệm |
| Expert ranks, development only | `feat4_gate.json`, `feat4_dev.json:42–49` | Đúng, nhưng giao thức đầy đủ chưa khóa |
| Local grades, development only | Supplement S7–S8 | Nhất quán nội bộ, thiếu JSON gốc để xác minh độc lập |

**Hai điểm cần sửa:**

- `sections/design.tex:44` nói tất cả khoảng tin cậy sử dụng jackknife 20 nhóm với refit. §6 sử dụng công thức cộng hai thành phần phương sai, nên cần giới hạn phạm vi câu này.
- Giao thức bổ sung nói *“All numbers are reported”*. Bài chưa trình bày đầy đủ khoảng dao động sau tráo nhãn nội bộ, tất cả Shapley A–D và kết quả theo thời gian đã định trước. JSON chứa thêm nhiều số, nhưng cần chỉ rõ chúng được công bố ở đâu.

### 5.2. Bảng 2 — Shapley nội bộ

Tôi tính lại Shapley trực tiếp từ 31 AUC tập con trong `results/feat2_results.json`, với tập rỗng bằng .5.

| Trường | Known | New | Known − New |
|---|---:|---:|---:|
| AlertTitle | .075160 | .029506 | .045653 |
| DetectorId | .061623 | .038608 | .023015 |
| EntityType | .040400 | .035046 | .005354 |
| MitreTechniques | .028551 | .026201 | .002350 |
| Category | .018543 | .017725 | .000818 |
| **AUC − .5** | **.224276** | **.147086** | **.077190** |

**Khớp Bảng 2**, bao gồm các khoảng tin cậy được báo cáo.

Tổng các số đã làm tròn có thể lệch .001 so với hàng tổng. Đây là sai khác làm tròn hợp lệ.

Title và detector chiếm khoảng **88.96%** mức giảm ước lượng. Cụm *“almost entirely”* có cơ sở về mặt trị số, nhưng nên thay bằng con số cụ thể và ghi rõ đây là tỷ lệ của các ước lượng điểm.

**Một kiểm tra độ nhạy đáng bổ sung ngay:** dùng SE đã lưu và cùng phương pháp Bonferroni với 10 đại lượng, cận dưới của Category tại tổ chức mới giảm xuống khoảng −.00056, còn title khoảng +.00018. Nếu chỉ hiệu chỉnh năm share tại tổ chức mới, cả năm vẫn dương. Điều này cho thấy kết luận phụ thuộc phần nào vào cách xác định họ kiểm định.

### 5.3. Bảng 3 — Bốn cách lấy trung bình

Nguồn `results/feat2_added.json:420–625`, bảng nguồn `tables/feat4_averages.tex:7–10`.

| Cách | Known 5 | Known Δ | New 5 | New Δ | Title | Detector | Entity |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | .879 | .081 | .658 | −.004 | −.003 | .021 | .083 |
| B | .863 | .085 | .628 | −.002 | −.009 | .016 | .079 |
| C | .801 | .137 | .626 | .048 | .053 | .011 | .048 |
| D | .724 | .082 | .647 | .031 | .030 | .039 | .035 |

**28/28 ô khớp sau làm tròn.** JSON cũng ghi sai khác bằng 0 trong kiểm tra 1.860 lượt chấm đối với pooled và within.

Những điểm cần lưu ý:

**Thứ nhất, diễn giải A–D.** Với tổ chức mới, lợi ích của năm so với ba cột lần lượt là:

| Chuyển đổi | Thay đổi Δ |
|---|---:|
| A → B, giới hạn tổ chức | +.00182 |
| B → C, bỏ cặp liên tổ chức | +.04987 |
| C → D, thay trọng số | −.01677 |

Số liệu ủng hộ mạnh diễn giải rằng bước B → C tạo ra thay đổi lớn nhất trong mẫu confirm. Tuy nhiên, ảnh hưởng của bước C → D cũng đáng kể.

**Thứ hai, tỷ lệ cặp nội bộ.** `feat2_added.json:623–624` ghi:

- Trên toàn bộ tổ chức: **0.54523%**.
- Trên các tổ chức đủ điều kiện: **1.09081%**.

Câu 0.5% tại `sections/inside.tex:42` đúng với A. Khi dùng để giải thích chuyển đổi từ B sang C, nên nêu thêm 1.1% của B.

**Thứ ba, kết quả development làm yếu tính khái quát của câu chuyện.** Cùng phép so sánh năm trừ ba cột ở tổ chức mới:

| Dữ liệu | A | B | C | D |
|---|---:|---:|---:|---:|
| Development | +.042 | +.056 | +.076 | +.043 |
| Confirm | −.004 | −.002 | +.048 | +.031 |

Nguồn `feat2_added.json:60–265,420–625`.

Development không tái hiện hiện tượng lợi ích biến mất ở A và B. Bài đã nói về sự đảo chiều của title ở §5, nhưng chưa trình bày đầy đủ sự khác biệt này. Đây là thiếu sót quan trọng nhất trong cách diễn giải Bảng 3.

### 5.4. Bảng 4 — Mười đại lượng chính

Đối chiếu `results/feat2_results.json:5–162`.

- Đúng **2/10** khoảng loại zero.
- EntityType mới: .082675, CI [.011325, .154024].
- Mức giảm AlertTitle: .129531, CI [.064410, .194651].
- Mức giảm DetectorId: .075596, CI [−.000359, .151550].
- Các khoảng thứ hạng đều khớp.

Đặc biệt, việc giữ bốn chữ số cho cận dưới −.0004 của detector là đúng và nên giữ.

EntityType đơn lẻ đạt .658276, còn năm trường đạt .658106. Hai ước lượng giống nhau sau làm tròn ba chữ số. Chưa có bằng chứng tương đương thống kê giữa hai phương pháp.

### 5.5. Bảng 5 — Nhãn chuyên gia

Nguồn `results/feat4_dev.json:51–160`, bảng nguồn `tables/feat4_experts.tex:6–17`.

| Phương pháp | P@5 | P@10 | P@20 | First tenth |
|---|---:|---:|---:|---:|
| Random | .035 | .071 | .142 | .103 |
| Alert count | .241 | .269 | .306 | .333 |
| Rarity detector + technique | .707 | .713 | .726 | .787 |
| Expert, entity | .316 | .379 | .443 | .467 |
| Expert, 3 cột | .492 | .547 | .600 | .634 |
| Expert, 5 cột | .505 | .576 | .629 | .696 |
| Grade, entity | .097 | .119 | .178 | .156 |
| Grade, 3 cột | .133 | .153 | .205 | .202 |
| Grade, 5 cột | .135 | .148 | .193 | .189 |
| Biết trước grade | .081 | .108 | .170 | .135 |

**40/40 ô khớp JSON sau làm tròn.**

Tuy vậy, có một vấn đề toán học đáng kể.

#### Cột “first tenth” không phù hợp với cách hiểu là precision

`sections/experts.tex:10` mô tả tỷ lệ sự cố chuyên gia chọn trong các sự cố được mở. Giao thức dự thảo dòng 6 giới hạn số mục tiêu chuyên gia ở \(\min(k,20)\).

Nếu mở \(k=\lceil n/10\rceil\) sự cố và tính precision thông thường, kỳ vọng ngẫu nhiên phải là

\[
E[P@k]=\frac{\min(k,20)}{n}.
\]

Từ phân nhóm kích thước hàng đợi trong `feat4_dev.json:451–485`, có thể tính được **cận trên khoảng .08605** cho trung bình ngẫu nhiên theo định nghĩa này.

JSON và bảng lại ghi **.103324**.

Giá trị đó phù hợp hơn với một thước đo dạng recall trên tập chuyên gia, với kỳ vọng \(k/n\). Không có mã tính metric trong thư mục nên tôi chưa thể xác định mẫu số thực sự được sử dụng.

**Đây là bất nhất giữa định nghĩa và số liệu, dù số trong PDF được chép đúng từ JSON.** Cần xác minh trước khi nộp.

### 5.6. Kiểm tra các số trong phần chữ

| Phát biểu | Số kiểm tra | Đánh giá |
|---|---|---|
| §3, số tổ chức đủ điều kiện | 544–556 | Khớp |
| §3, tỷ lệ tổ chức | 19.9277% | Khớp 20% |
| §3, tỷ lệ TP | 90.6870% | Khớp 91% |
| §3, tỷ lệ sự cố | 61.0536% | Khớp 61% |
| §3, đoán detector từ title | 97.4789% | Khớp 97% |
| §4, AUC nội bộ | .724276 → .647086 | Khớp |
| §4, bỏ title hoặc detector | .001549 và .004215 | Khớp .002 và .004 |
| §4, bỏ cả hai | .031256 [.001223, .061288] | Khớp |
| §4, development tương ứng | .043239 [.012627, .073851] | Khớp |
| §4, chín đặc trưng không nhãn | .56852 và .63903 khi thêm vào | Khớp |
| §4, tráo nhãn nội bộ | .630899 và .607893 | Khớp |
| §5, pooled | .878779 và .658106 | Khớp |
| §5, pooled sau tráo | .851521 và .645155 | Khớp |
| §5, tỷ lệ gain còn lại | 92.8036% | Khớp 93% |
| §5, Shapley gộp title–detector | .01083 [−.03802, .05967] | Khớp |
| §7, readable values | 192, 62, 9 âm, 0 dương, 53 mixed | Khớp |
| §9, AUC theo ba mô hình | .644, .646, .652 | Khớp |
| §9, kiểm tra thời gian development | .657612 và Δ .039452 | Khớp |

Bảng 6 cũng khớp cả chín hàng về số sự cố, số tổ chức, tỷ lệ TP, chênh lệch, khoảng tin cậy và tỷ lệ tổ chức có mức giảm. Tôi kiểm lại được chín giá trị âm theo tiêu chí của giao thức.

**Các điểm chưa thể xác minh từ `results/`:**

- Tổng số sự cố, tổ chức và TP trước phép chia; khoảng kích thước tập huấn luyện.
- Các CI Shapley development riêng từng cột, dù có macro trong `numbers_inside.tex`.
- Tỷ lệ sự cố trùng đầu vào 56%, xung đột 5.3% và 31.6%.
- Số lượng 16 giá trị có hướng trước khi sửa lỗi đếm zero.
- Các kết quả gốc của §8, nghiên cứu threshold và Rieger-178.

Những số này có thể đối chiếu một phần với nguồn và supplement, nhưng ba JSON được cung cấp không đủ cho kiểm toán độc lập toàn bộ. Tôi không xếp chúng vào lỗi số liệu.

### 5.7. Các câu mạnh hơn bằng chứng hoặc cần chỉnh thuật ngữ

| Vị trí | Vấn đề |
|---|---|
| `design.tex:8` | Không thể bảo đảm tuyệt đối trường nào đã được điền trước quyết định khi GUIDE thiếu timestamp tương ứng. |
| `inside.tex:19` | “TP comes first about 65 times in 100” cần nói rõ lấy trung bình đều theo tổ chức đủ điều kiện và tính hòa nửa điểm. |
| `inside.tex:34` | “a new customer still gains” nên giới hạn ở mức tăng trung bình trong quần thể đã xét. |
| `inside.tex:42` | “add nothing” quá mạnh khi A và B chỉ là ước lượng điểm. |
| `pooled.tex:21` | Sau tráo, EntityType còn .077 là ước lượng điểm. Chưa chứng minh share sau tráo khác zero. |
| `experts.tex:19` | “The limit lies in the labels more than in the columns” chưa được nhận diện bằng thiết kế đối chứng. |
| `experts.tex:23` | “A likely reason” về detector chưa biết mới là giả thuyết tương quan. |
| `experts.tex:26` | “rebuilt the 499 queues exactly” vượt quá bằng chứng kiểm tra khóa và tổ chức. |
| `values.tex:12` | Thiếu tiêu chí ít nhất 100 sự cố và ít nhất sáu fit hợp lệ trong mô tả quy tắc chính. |
| `values.tex:14` | “very bottom” thực tế là percentile khoảng 0.0028% trên nửa tổ chức; không phải nhất thiết hạng cuối tuyệt đối trong tổ chức. |
| `discussion.tex:5` | AUC gần nhau giữa ba mô hình dự đoán TP chưa đủ để so sánh tác động của lựa chọn nhãn với lựa chọn mô hình trong nhiệm vụ ưu tiên. |
| `discussion.tex:8` | “how much ... TP counts can explain” dễ bị hiểu là phân rã nguyên nhân. |
| `statements.tex:4–6` | Còn placeholder về AI và disclosure, cần hoàn thành trước khi nộp. |

---

## 6. Phản biện riêng phần nhãn chuyên gia

### 6.1. Cổng dừng có được tuân thủ không?

**Có, xét theo bằng chứng trong thư mục.**

`configs/feat4_gate.json:4–8` quy định đại lượng chính là P@10 của mô hình chuyên gia năm cột trừ ba cột, với nửa độ rộng khoảng đồng thời dự kiến tối đa .05.

Đối chiếu `results/feat4_dev.json:4–49`:

| Đại lượng | Ước lượng | CI đồng thời | Nửa độ rộng dự kiến |
|---|---:|---:|---:|
| Expert 5 − 3 | .028698 | [−.030440, .087836] | **.056324** |
| Grade 5 − random | .076932 | [.025007, .128856] | .045221 |
| Rarity − expert 5 | .137268 | [.079815, .194721] | .045831 |

Đại lượng chính trượt cổng. Quyết định dừng đúng.

Tôi tính lại được:

\[
2.625106\sqrt{
0.0092293^2\frac{154}{345}
+0.0205506^2
}
=0.056324.
\]

Điểm quan trọng chưa được bài khai thác là **83.2% phương sai ước lượng của đại lượng chính đến từ thành phần huấn luyện**.

Theo công thức hiện tại, ngay cả khi số hàng đợi kiểm tra tiến tới vô hạn và thành phần huấn luyện giữ nguyên, nửa độ rộng vẫn khoảng .05395, lớn hơn .05.

Vì vậy, chỉ tăng số hàng đợi kiểm tra sẽ không giải quyết được vấn đề nếu không giảm bất định do huấn luyện.

Một lưu ý khác: tệp gate cố định mục tiêu và điều kiện dừng, nhưng không mô tả đầy đủ họ ba phép so sánh cùng mọi chi tiết của phương pháp CI. Những chi tiết đó nằm trong `feat4_protocol_draft.json`, được ghi rõ là **DRAFT, never locked**. Bài cần phân biệt mức độ cố định của hai tài liệu.

### 6.2. Thiết kế development có hợp lý không?

**Hợp lý cho thăm dò, chưa đủ cho xác nhận.**

Giao thức dự thảo dòng 4–8 cho biết:

- Năm fold theo tổ chức.
- Ba seed chia fold cho expert10.
- Chọn giữa top 10 và top 20.
- Chọn có hoặc không trọng số hàng đợi.
- Chọn toàn bộ bằng chứng thay vì một giờ đầu.
- Dùng cùng development để lựa chọn và báo cáo.

Cross-fitting theo tổ chức giúp ngăn mô hình có giám sát học trực tiếp từ tổ chức đang được chấm. Tuy nhiên, lựa chọn cấu hình trên toàn bộ development vẫn có thể tạo lạc quan trong ước lượng cuối.

Khoảng tin cậy không bao phủ đầy đủ quá trình lựa chọn đó. Công thức cộng phương sai giữa hàng đợi và phương sai jackknife huấn luyện cũng cần giải thích rõ hơn vì các fold huấn luyện chồng lấn.

Đáng khen là bài đã sử dụng khoảng có thành phần huấn luyện cho so sánh chính. Trong JSON còn có khoảng [.00938, .04802] khi chỉ xét biến động giữa hàng đợi (`feat4_dev.json:241–247`). Khoảng này loại zero nhưng bỏ qua bất định huấn luyện. Tác giả đã không chọn nó để tuyên bố thành công.

### 6.3. So sánh với quy tắc độ hiếm có công bằng không?

**Chưa công bằng nếu mục tiêu là kết luận phương pháp nào tốt hơn trong cùng điều kiện thông tin.**

| Điều kiện | Mô hình chuyên gia | Quy tắc độ hiếm |
|---|---|---|
| Dữ liệu từ tổ chức được chấm | Không học từ tổ chức đó | Có sử dụng dữ liệu không nhãn của tổ chức đó |
| Nguồn thống kê | Các tổ chức huấn luyện | GUIDE_Train |
| Mã hiếm hoặc ngoài từ vựng | Có thể bị loại khỏi biểu diễn | Vẫn có thể mang tín hiệu độ hiếm |
| Biểu diễn | Đếm theo giá trị | Tần suất nghịch đảo và chuẩn hóa riêng |
| Liên hệ với bên tạo nhãn | Học từ thứ hạng công bố | Quy tắc xuất phát từ cùng nhóm công bố thứ hạng |

Điều này không chứng minh rò rỉ nhãn. Nó tạo ra sự bất cân xứng về thông tin và khiến việc quy nguyên nhân khó khăn.

Đặc biệt, JSON đã có kết quả hữu ích mà Bảng 5 không đưa vào:

| Quy tắc | P@10 |
|---|---:|
| Rarest detector | .401 |
| Rarity detector | .521 |
| Rarity ba cột | .526 |
| Rarity năm cột | .592 |
| Rarity detector + technique | **.713** |
| Expert năm cột | .576 |

Nguồn `feat4_dev.json:64–105,124–129`.

Khi cùng sử dụng năm trường, chênh lệch điểm giữa rarity và expert chỉ còn **.016**, so với .137 của cấu hình được nhấn mạnh.

Điều này chưa giải quyết bất cân xứng dữ liệu. Tuy nhiên, nó cho thấy lựa chọn tập trường và cách kết hợp có vai trò lớn. Cần báo cáo để tránh tạo ấn tượng rằng mọi quy tắc độ hiếm đều áp đảo mô hình học.

### 6.4. Không tái lập được mức random của nghiên cứu gốc

`configs/feat4_gate.json:10–18` ghi:

| Chỉ số | 154 development | 499 hàng đợi dựng lại | Bài AIP theo hồ sơ |
|---|---:|---:|---:|
| P@5 random | .03546 | .0366 | .054 |
| P@10 random | .07091 | .0732 | .109 |
| P@20 random | .14182 | .1464 | .217 |

§6 dùng .071 để so với .109. Hai số đang có quần thể khác nhau.

Nên báo cáo **.0732 trên 499 hàng đợi** khi nói về khả năng tái dựng benchmark, đồng thời giữ .07091 cho thí nghiệm development.

Quan trọng hơn, tái tạo đủ 9.980 khóa và đúng 499 tổ chức chưa chứng minh đã tái tạo đúng tập ứng viên của từng hàng đợi. Sai khác random lớn là dấu hiệu cần kiểm tra định nghĩa candidate set, lọc sự cố, mẫu số và quy tắc tổng hợp.

Tương tự, .713 so với .963 còn khác về mẫu đánh giá và biến thể quy tắc đã bỏ cap. Chưa thể gọi là phép tái lập trực tiếp.

### 6.5. Các phát biểu về nhãn và độ hiếm có vượt bằng chứng không?

**Có.**

Các số sau đều đúng:

- Grade 5: .147844, random .070912.
- Expert 5: .576157.
- Rarity: .713425.
- TP trong nhóm chuyên gia chọn: 23.51%, còn lại 21.23%.
- Detector mới trong nhóm được chọn: 41.75%, còn lại 9.87%.
- Tăng ở 57.79% hàng đợi, giảm ở 38.31%.

Nhưng chúng chưa chứng minh nhãn là giới hạn lớn hơn đặc trưng, hoặc detector mới là nguyên nhân giải thích ưu thế của rarity.

Hai kết quả khác nên được đưa vào phần chính:

**Ảnh hưởng của cửa sổ thời gian**

| P@10 | Toàn bộ bằng chứng | Một giờ đầu |
|---|---:|---:|
| Grade 5 | .148 | .118 |
| Expert 5 | .576 | .519 |
| Rarity | .713 | .569 |
| Rarity − expert | .137 | **.050** |

Ưu thế điểm của rarity giảm khoảng 64%. Chưa có CI ghép cặp cho chênh lệch một giờ đầu.

**Ảnh hưởng kích thước hàng đợi**

| Nhóm | Số hàng đợi | Expert 5 − 3 |
|---|---:|---:|
| Nhỏ | 52 | +.0690 |
| Vừa | 51 | +.0052 |
| Lớn | 51 | +.0111 |

Nguồn `feat4_dev.json:451–485`.

Khoảng 81% tổng mức tăng trung bình .0287 đến từ nhóm hàng đợi nhỏ. Đây là phát hiện mô tả đáng báo cáo, nhất là khi động lực ứng dụng của bài liên quan đến SOC quá tải.

**Đánh giá chung §6:** có giá trị như một nghiên cứu thăm dò về sự khác biệt giữa mục tiêu gán nhãn TP và mục tiêu ưu tiên. Ở trạng thái hiện tại, tôi chưa xem đây là bằng chứng xác nhận cho ưu thế của quy tắc độ hiếm.

## 7. Những sửa đổi cần thực hiện

### A. Có thể làm ngay, không cần thí nghiệm mới

| Ưu tiên | Sửa đổi |
|---|---|
| P0 | Xác minh định nghĩa và mẫu số của “first tenth”. Nếu chưa xác minh được, bỏ cột này. |
| P0 | Sửa tuyên bố tái dựng chính xác 499 hàng đợi. Phân biệt .071 trên development và .0732 trên toàn bộ benchmark. |
| P0 | Nêu rõ bất cân xứng nguồn dữ liệu của rarity ngay cạnh Bảng 5 và trong Abstract nếu vẫn giữ kết quả .713. |
| P0 | Hạ mức khẳng định về nguyên nhân nhãn, detector chưa biết và khả năng tổng quát hóa. |
| P1 | Thêm hàng development cho Bảng 3 để thể hiện sự khác biệt A–D giữa hai quần thể. |
| P1 | Báo cáo kiểm tra độ nhạy đa kiểm định cho Bảng 2 từ SE có sẵn, ghi rõ hậu nghiệm. |
| P1 | Thêm rarity ba cột, năm cột, kết quả một giờ và phân nhóm kích thước hàng đợi. |
| P1 | Công khai công thức cổng dừng, hai thành phần SE và lựa chọn cấu hình trên development. |
| P1 | Báo cáo khoảng dao động AUC nội bộ sau tráo, known [.623,.638], new [.593,.619]. |
| P2 | Làm rõ tiêu chuẩn chọn readable values, trường hợp hòa điểm và đơn vị percentile của Bảng S3. |
| P2 | Thu gọn các nghiên cứu phụ và hoàn thiện phần khai báo cuối bài. |

Tôi đề nghị sửa trực tiếp ba câu sau trong bản tiếng Anh.

**§4 — Diễn giải Bảng 3**

> In the confirm sample, restricting comparisons to incidents of the same organisation produced the largest change in the estimated gain from title and detector. The corresponding pooled gain was positive in development.

**§6 — Diễn giải nhãn**

> On development queues, models trained on customer grades recovered fewer expert-selected incidents than models trained on expert selections. The comparison does not isolate the contribution of the training target from other design differences.

**§6 — Diễn giải rarity**

> The rarity rule achieved the highest development P@10 under its available information, which included unlabelled incidents from the evaluated organisations. Its advantage under matched information remains unknown.

### B. Cần phân tích lại dữ liệu hoặc thí nghiệm mới

| Ưu tiên | Công việc | Mục đích |
|---|---|---|
| 1 | Xác nhận các giả thuyết nội bộ trên tập tổ chức độc lập, với giao thức khóa trước | Khắc phục điểm yếu trung tâm |
| 2 | Tính CI ghép cặp cho chênh lệch pooled–within và B–C, C–D | Kiểm định trực tiếp đóng góp phương pháp |
| 3 | So sánh rarity và supervised dưới cùng quyền truy cập dữ liệu | Xác định ưu thế khi điều kiện thông tin tương đương |
| 4 | Thêm đặc trưng rarity cho mô hình có giám sát và kiểm soát mã ngoài từ vựng | Kiểm tra giả thuyết về detector chưa biết |
| 5 | Lặp tráo nhãn nhiều lần trên cùng phép chia | Tách bất định do tráo khỏi bất định do split |
| 6 | Đánh giá thời gian tiến về phía trước, với dữ liệu thực sự có sẵn tại thời điểm chấm | Tăng giá trị vận hành |
| 7 | Xác minh benchmark chuyên gia với định nghĩa hàng đợi và metric gốc | Giải quyết chênh lệch random và .963 |

Việc tính CI ghép cặp có thể chỉ cần hậu xử lý các refit đã lưu, nếu còn đủ dữ liệu jackknife. Không nhất thiết phải huấn luyện lại toàn bộ.

**Không nên mở 345 hàng đợi confirm của nghiên cứu chuyên gia để cứu kết quả hiện tại.** Giao thức đã quy định dừng khi trượt cổng. Một nghiên cứu tiếp theo cần thiết kế riêng, đặc biệt chú ý giảm bất định từ lựa chọn tập huấn luyện.

---

## Kết luận của phản biện

Tôi không phát hiện lỗi chép số trong những bảng kết quả trọng tâm được yêu cầu kiểm tra. Vấn đề lớn nhất là **sức mạnh của suy luận khoa học**, cùng với bất nhất có thể kiểm chứng ở định nghĩa “first tenth”.

Nếu tôi là tác giả, tôi sẽ giữ crossover, Shapley, Bảng 3 và đối chứng tráo nhãn làm trục chính. Tôi sẽ thu gọn §6 thành một nghiên cứu thăm dò có giới hạn rõ ràng cho đến khi có phép so sánh công bằng hơn.

**Bài có tiềm năng thành một nghiên cứu thực nghiệm tốt về phương pháp đánh giá SOC. Phiên bản hiện tại chưa đạt mức tôi sẵn sàng khuyến nghị nhận tại RAID.**

# Trả lời của Claude

| Ý | Xử lý |
|---|---|
| Quy tắc hiếm được thấy nhiều thông tin hơn (M2, 6.3) | Đúng. Tính lại trên phần phát triển với tần suất chỉ từ tổ chức học: P@10 còn 0,546 (bỏ mã lạ) hoặc 0,645 (coi mã lạ là hiếm nhất), so với 0,576 của mô hình. `scripts/feat4_matched.py`. Đã sửa tóm tắt, mở đầu, mục 6, chú thích bảng |
| Phần phát triển không lặp lại số 0 ở A và B (5.3) | Đúng, và tôi đã bỏ sót. Thêm cột phần phát triển vào bảng, viết lại câu diễn giải |
| Cột "first tenth" không khớp định nghĩa (5.5) | Số đúng, câu chữ sai: mẫu số là min(k, 20), nên mức đoán bừa là k/n. Đã ghi rõ trong chú thích |
| 499 hàng đợi "dựng lại đúng", 0,071 so với 0,109 (6.4) | Sửa: khớp tập tổ chức và khóa, chưa chắc khớp tập ca; dùng 0,073 trên cả 499 |
| "Giới hạn nằm ở nhãn" (6.5) | Bỏ câu |
| Hiệu chỉnh 10 phép so cho Bảng 2 (5.2) | Thêm: Category sẽ chứa 0 |
| Khoảng khi xáo nhãn, hàng đợi nhỏ, tỉ trọng phương sai do phần học (6.1, 6.5) | Đã thêm |
| Jackknife 20 nhóm không áp dụng cho mục 6; cột "ghi sau quyết định" (5.1, 5.7) | Đã sửa |
| Khoảng cho chênh lệch giữa hai cách đo (M4), xáo nhãn nhiều lần (M5), mô hình có thêm độ hiếm | Chưa làm: ngoài phạm vi được duyệt của đợt này. Ghi ở câu 30 trong `docs/CAU_HOI.md` |
| Trọng tâm chọn sau khi thấy số, một nguồn dữ liệu (M1, M3, M7) | Không gỡ được bằng câu chữ; bài đã nói rõ |
| Khai báo còn trống trong `statements.tex` | Chờ người dùng (câu 17, 23) |
