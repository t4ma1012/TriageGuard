> Ghi chú của Claude: file nhãn chuyên gia ở "Hạng 5" mà Astra chưa chắc tải được thì đã có sẵn trên máy (`GUIDE_Test_Queue_Rankings.csv`, 9.980 ca, 499 tổ chức). File thật không có cột `Split`. Một từ lạc ngôn ngữ trong bản gốc đã được thay bằng "thôi".

# Kết luận thẳng

**Bản hiện tại khoảng 5–5,5/10. Với những dữ liệu đang có, tôi nghĩ trần hợp lý là 6–6,5/10.** Muốn lên khoảng 7/10, bài cần thêm bằng chứng về giá trị thực tế đối với người trực SOC, hoặc một nguồn kiểm chứng độc lập đủ thuyết phục.

Đây là đánh giá của tôi theo thang điểm hai lượt Astra đã sử dụng, không phải xác suất được nhận tại Computers & Security.

Tôi đã đọc bản chính, các phần liên quan trong tài liệu bổ sung, toàn bộ tài liệu bạn yêu cầu và đối chiếu một số nguồn dữ liệu bên ngoài. Tôi không sửa tệp, không chạy huấn luyện, không tính thêm bất kỳ số nào trên confirm.

## 1. Điều gì đang chặn bài?

Có bốn vấn đề, theo thứ tự quan trọng.

| Vấn đề | Mức độ | Khả năng khắc phục |
|---|---|---|
| Chưa chứng minh phát hiện giúp người trực SOC quyết định tốt hơn | Rất lớn | Có thể |
| Chỉ có một nguồn SOC nhiều tổ chức, đã khai thác nhiều lần | Rất lớn | Khó |
| So sánh AUC gộp và nội bộ chưa tách hết các nguyên nhân gây khác biệt | Lớn | Có thể |
| Trọng tâm chọn sau khi thấy kết quả, 8/10 đại lượng chính chưa kết luận được | Lớn | Chỉ giảm nhẹ được |

### Điểm yếu mà tôi cho rằng Astra chưa nhấn mạnh đủ

Bài đang trả lời câu hỏi:

> Nếu lấy ngẫu nhiên một ca TP và một ca khác trong cùng tổ chức, mô hình có xếp ca TP lên trước không?

Nhưng người trực SOC quan tâm đến câu hỏi:

> Nếu hôm nay tôi chỉ đủ sức mở 10 ca, giữ lại hai trường AlertTitle và DetectorId giúp tôi tìm thêm được bao nhiêu ca đáng xem?

Hai câu này có thể cho kết quả khác nhau đáng kể. AUC tăng 0,031 chưa cho biết mười ca đầu hàng đợi có thay đổi theo hướng hữu ích hay không.

Đây là khoảng trống có giá trị nhất để khai thác theo định hướng blue team của bạn.

### Những giới hạn đã kiểm trong bản thảo

- AUC nội bộ tại tổ chức mới chỉ đạt **0,647**.
- Chỉ 20% tổ chức được chấm đủ điều kiện tính AUC nội bộ.
- Bỏ riêng Title giảm 0,002, bỏ riêng Detector giảm 0,004, bỏ cả hai giảm 0,031. Hai trường có tính thay thế rất mạnh.
- Trên development, xáo nhãn vẫn đạt AUC nội bộ 0,610 so với 0,682 khi dùng nhãn thật.
- `AlertTitle` có đóng góp gộp lớn nhất trên development nhưng gần 0 trên confirm.
- GUIDE chứa nhãn do khách hàng đánh giá, không có xác minh độc lập về tấn công và không có thời điểm chính xác người phân tích ra quyết định.

Ngoài ra, hai lượt Astra 5/10 là hai lần chấm trùng cùng một bản. Bản hiện tại đã sửa nhiều câu nói quá và chưa được chấm lại. Tôi không coi hai lượt này là hai phản biện độc lập.

---

# 2. Năm thứ nên thêm, xếp theo lợi ích trên công sức

Thời gian dưới đây là **ước lượng của tôi**, tính cả triển khai, kiểm tra và viết kết quả cho một sinh viên. Tôi chưa chạy thử để đo thời gian.

| Ưu tiên | Nên thêm | Công sức | Rủi ro kết quả âm | Giá trị |
|---|---|---:|---|---|
| 1 | So sánh công bằng giữa AUC gộp và nội bộ | 1–2 ngày | Trung bình | Gỡ lý do từ chối trực tiếp |
| 2 | Đo hiệu quả với ngân sách duyệt ca giới hạn | 3–5 ngày | Trung bình–cao | Tăng ý nghĩa thực tiễn |
| 3 | Kiểm tra AUC nội bộ theo thời gian | 0,5–2 ngày | Trung bình | Tăng độ tin cậy |
| 4 | Tìm điều kiện khiến Title và Detector còn hữu ích | 3–5 ngày | Trung bình | Tăng đóng góp về feature |
| 5 | Đối chiếu nhãn ưu tiên chuyên gia Microsoft AIP | 4–8 ngày nếu lấy được | Cao | Tiềm năng nâng trần bài lớn nhất |

## Hạng 1. Tách rõ ba nguyên nhân gây khác biệt giữa hai loại AUC

**Tôi coi đây là sửa điểm yếu bắt buộc trước khi nộp.**

Hiện tại khi chuyển từ AUC gộp sang nội bộ, bài đồng thời thay đổi ba thứ:

- Những tổ chức được đưa vào đánh giá.
- Những cặp incident được so sánh.
- Trọng số dành cho tổ chức lớn và nhỏ.

Bốn số ở câu 25 giải quyết được một phần. Tôi đề nghị tiến thêm một bước, lập bảng sau.

| Cách tính | Tổ chức được dùng | Cách so sánh |
|---|---|---|
| A | Toàn bộ | Gộp tất cả incident |
| B | Chỉ tổ chức đủ điều kiện | Gộp tất cả incident |
| C | Cùng nhóm với B | Chỉ so trong tổ chức, tính trọng số theo số cặp TP–không TP |
| D | Cùng nhóm với B | Chỉ so trong tổ chức, mỗi tổ chức một phiếu |

Từ đó:

- A → B cho biết ảnh hưởng của việc loại tổ chức.
- B → C cho biết ảnh hưởng của việc loại các cặp thuộc hai tổ chức khác nhau.
- C → D cho biết ảnh hưởng của việc thay đổi trọng số.

Có thể báo thêm tỷ lệ cặp so sánh trong AUC gộp thực sự thuộc cùng tổ chức.

Thực hiện cho cả mô hình năm cột và mô hình ba cột, tập trung vào chênh lệch khi bỏ Title–Detector. Nếu đủ điều kiện thì báo luôn Shapley của từng cột.

**Dữ liệu:** GUIDE có sẵn, có nhãn. Không cần dataset mới. Làm trước trên development. Việc mở rộng sang confirm cần quyết định riêng như mục 3 bên dưới.

**Gỡ điểm yếu:** Cả hai lượt Astra đều chỉ ra đúng vấn đề này.

**Rủi ro:** Có thể phần lớn chênh lệch xuất phát từ trọng số của vài tổ chức lớn.

**Nếu kết quả âm:** Vẫn dùng được. Khi đó bài phải kết luận rằng cách lấy trung bình ảnh hưởng đến đánh giá feature, đồng thời thu hẹp tuyên bố về việc so sánh giữa các tổ chức.

Đây vẫn là một phát hiện hữu ích cho người đánh giá mô hình SOC.

---

## Hạng 2. Đo số TP tìm được khi người trực chỉ mở được một phần hàng đợi

**Đây là thứ tôi ưu tiên nhất nếu muốn nâng giá trị khoa học của bài.**

### Thêm cụ thể

Trên development, với từng tổ chức mới, giả lập tình huống người trực chỉ có thể xem trước một phần số ca.

So sánh tối thiểu bốn phương án:

1. Xếp ngẫu nhiên.
2. Chỉ dùng `EntityType`.
3. Dùng `EntityType`, `Category`, `MitreTechniques`.
4. Dùng đủ năm cột.

Chọn trước một ngân sách chính, chẳng hạn **10% số ca**. Dùng 5% và 20% để kiểm tra độ nhạy.

Báo cáo:

- **Recall@10%** — tìm được bao nhiêu phần trăm tổng số TP khi chỉ mở 10% số ca.
- **Precision@10%** — trong những ca được mở, bao nhiêu phần trăm được khách hàng chấm TP.
- Số TP tìm thêm khi giữ Title và Detector so với chỉ dùng ba cột còn lại.
- Tỷ lệ tổ chức được lợi, bị thiệt và không thay đổi.
- Khoảng tin cậy cho chênh lệch ghép cặp theo tổ chức.

Nên giữ các tổ chức có ít TP nếu phép đo cho phép, báo riêng tổ chức không có TP và quy định trước cách xử lý điểm bằng nhau.

Một bảng kết quả người làm SOC có thể đọc ngay:

| Bộ feature | Số ca phải mở | TP tìm được | Tổ chức được lợi |
|---|---:|---:|---:|
| EntityType | 10% | Chưa tính | — |
| Ba cột | 10% | Chưa tính | — |
| Năm cột | 10% | Chưa tính | Chưa tính |

### Điều kiện quan trọng

GUIDE chỉ có khoảng ba tuần dữ liệu, timestamp bị thêm nhiễu, không ghi thời điểm hoàn tất triage. Vì vậy hãy gọi đây là **mô phỏng hồi cứu với ngân sách duyệt giới hạn**. Không tuyên bố tiết kiệm bao nhiêu giờ làm việc hoặc giảm thời gian phản ứng thực tế.

Nên kiểm tra trước liệu có đủ incident để tạo hàng đợi theo ngày. Nếu quá thưa, dùng cửa sổ đánh giá cố định và nói rõ giới hạn.

**Dữ liệu:** GUIDE development có thật và có nhãn sẵn. Có thể cần tạo lại điểm dự đoán từng incident vì các tệp kết quả tổng hợp chưa chắc lưu đủ.

**Gỡ điểm yếu:** Ý nghĩa thực tế đang bị chấm 2/4. Đây là cách trực tiếp nhất để trả lời người phản biện hỏi “SOC được lợi gì?”.

**Công sức:** 3–5 ngày. Không cần LLM, GPU hoặc mô hình mới. Có thể bắt đầu với hồi quy logistic.

**Rủi ro:** Trung bình đến cao. AUC tăng nhưng nhóm ca đầu hàng đợi có thể gần như không đổi.

**Nếu kết quả âm:** Vẫn đáng đưa vào bài. Phát hiện khi ấy là đóng góp feature theo AUC chưa chắc chuyển thành lợi ích với ngân sách duyệt giới hạn. Tuy nhiên phải có khoảng đủ hẹp mới kết luận được mức lợi ích nhỏ.

---

## Hạng 3. Kiểm tra kết quả nội bộ khi học từ quá khứ và chấm trên tương lai

Đây là phần còn thiếu khá rõ trong bản hiện tại.

**Đã kiểm trong tệp:** Bảng 7 có kết quả chia theo thời gian cho AUC gộp. Kết luận chính của bài lại dựa trên AUC nội bộ.

Tôi cũng kiểm tra `src/feat2.py`. Hàm đo có lưu cả `within` và `within_orgs` cho lượt chạy theo thời gian. Tệp `data/interim/feat2/later_dev.parquet` đang tồn tại. Tôi chưa đọc các giá trị bên trong.

### Thêm cụ thể

Một bảng nhỏ so sánh:

| Đại lượng | Chia hiện tại | Chia theo thời gian |
|---|---:|---:|
| AUC nội bộ ở tổ chức đã gặp | Có | Cần lấy |
| AUC nội bộ ở tổ chức mới | Có | Cần lấy |
| Đóng góp của Title–Detector | Có | Cần lấy |
| Mức giảm khi bỏ cả hai | Có | Cần lấy |
| Số tổ chức và tỷ lệ TP được bao phủ | Có một phần | Cần lấy |

**Dữ liệu:** GUIDE development, nhãn sẵn. Có khả năng tận dụng được kết quả đã lưu mà không phải học lại.

**Gỡ điểm yếu:** Mô hình hiện học trên cả các incident xảy ra sau incident kiểm tra. Người phản biện hoàn toàn có thể hỏi liệu kết luận có tồn tại khi triển khai theo thời gian hay không.

**Công sức:** Khoảng nửa ngày đến hai ngày nếu tệp đã lưu đủ thông tin.

**Rủi ro:** Số tổ chức đủ điều kiện có thể giảm mạnh, thứ hạng feature có thể thay đổi.

**Nếu kết quả âm:** Bài còn dùng được dưới dạng nghiên cứu về độ ổn định của feature. Phải giới hạn khuyến nghị triển khai. Ngay cả khi kết quả tốt, ba tuần GUIDE vẫn quá ngắn để kết luận về sự thay đổi dài hạn.

---

## Hạng 4. Tìm điều kiện khiến Title và Detector còn hữu ích tại khách hàng mới

Đây là hướng tôi nghĩ giảng viên chú trọng dataset và feature sẽ quan tâm nhất.

### Điểm xuất phát đã có

Bản thảo cho biết:

- 98% giá trị Title và 92% giá trị Detector chỉ xuất hiện trong một tổ chức.
- Có thể đoán đúng Detector từ Title ở 97% cảnh báo.
- Trong thí nghiệm từng cột ở phụ lục, tại tổ chức mới, 37% incident có Title hoàn toàn chưa gặp và 27% có Detector hoàn toàn chưa gặp.

Phụ lục S3 đã phân tích một phần nguyên nhân mất AUC gộp bằng mô hình tra tỷ lệ đơn giản. Làm lại đúng phân tích đó sẽ ít giá trị.

### Thêm cụ thể

Chuyển sang câu hỏi thực hành:

> Khi nhận một khách hàng mới, có thể nhìn vào mức độ trùng lặp của các mã cảnh báo để biết mô hình có khả năng dùng được hay không?

Với từng tổ chức mới, tính tỷ lệ incident có Title hoặc Detector đã xuất hiện đủ nhiều trong dữ liệu huấn luyện để thực sự được mô hình sử dụng.

Chia theo mức độ bao phủ thấp, vừa, cao bằng quy tắc xác định trước, không dựa vào nhãn TP.

Trong từng nhóm, báo:

- AUC nội bộ của ba cột và năm cột.
- Lợi ích khi giữ Title–Detector.
- Recall với ngân sách duyệt cố định nếu đã làm hạng 2.
- Số tổ chức, số incident, số TP.

Có thể bổ sung một biểu đồ thể hiện mức độ bao phủ mã cảnh báo và mức cải thiện tại từng tổ chức.

**Dữ liệu:** GUIDE development, có nhãn sẵn. Thông tin về mã đã gặp có thể tính từ feature huấn luyện. Không cần hiểu nội dung thực của mã ẩn danh.

**Gỡ điểm yếu:** Bài hiện chủ yếu cho biết trung bình mất bao nhiêu. Phân tích này tìm điều kiện để người vận hành biết khi nào nên thận trọng.

**Công sức:** 3–5 ngày.

**Rủi ro:** Trung bình. Mức độ trùng mã có thể không dự đoán được lợi ích vì hai khách hàng có cách chấm cùng một cảnh báo khác nhau.

**Nếu kết quả âm:** Vẫn có giá trị nếu đủ dữ liệu. Khi đó, chỉ kiểm tra độ trùng của mã cảnh báo chưa đủ để đánh giá khả năng chuyển giao. Không suy diễn quan hệ nhân quả.

---

## Hạng 5. Dùng nhãn ưu tiên chuyên gia của Microsoft AIP

Đây là hướng có tiềm năng nâng trần bài nhiều nhất, nhưng tôi không đặt lên đầu vì chưa xác minh được khả năng tải tệp thực tế.

### Điều đã xác minh bên ngoài

Tôi đã mở và đọc mục 5.5 của [Adaptive Incident Prioritization for Security Operations at Scale](https://arxiv.org/pdf/2607.16963).

Tác giả công bố một bộ nhãn bổ sung gồm:

- 499 hàng đợi theo tổ chức.
- 9.980 incident được chuyên gia xếp ưu tiên.
- 20 incident ưu tiên nhất trên mỗi hàng đợi.
- Các trường `OrgId`, `IncidentId`, `Rank`, `Split`.
- Chia tập theo tổ chức.

Bài báo nói nhãn được phát hành trên Kaggle. Tôi **chưa xác minh được tệp nhãn thực sự đang tải được** từ [trang GUIDE trên Kaggle](https://www.kaggle.com/datasets/microsoft/microsoft-security-incident-prediction). Tôi chưa tải dữ liệu.

### Câu hỏi nghiên cứu đáng làm

> Những feature giúp dự đoán nhãn TP của khách hàng có đồng thời giúp tìm các incident mà chuyên gia cho rằng cần mở trước không?

So sánh bộ ba cột và bộ năm cột bằng mức trùng khớp giữa top 10 của mô hình với top 10 của chuyên gia.

Cần giữ nguyên tập ứng viên của hàng đợi theo thiết kế AIP, tránh chỉ xếp hạng lại 20 ca đã được chuyên gia chọn. Phải bảo đảm tổ chức đánh giá không xuất hiện trong tập huấn luyện và không tự ý sử dụng tổ chức thuộc confirm của dự án.

**Dữ liệu:** Có bằng chứng công bố về nhãn sẵn. Khả năng lấy tệp, ghép khóa và số tổ chức khả dụng sau khi loại confirm còn chưa chắc.

**Gỡ điểm yếu:** Nối được nhãn khách hàng với ưu tiên điều tra thực tế hơn. Đây là một biến kết quả khác, dù vẫn xuất phát từ GUIDE.

**Công sức:** 4–8 ngày sau khi có dữ liệu.

**Rủi ro:** Cao. Có thể không lấy được tệp, không dựng lại hàng đợi đúng cách hoặc mô hình dự đoán TP không khớp ưu tiên chuyên gia.

**Nếu kết quả âm:** Có thể rất đáng công bố. Nó cho thấy tối ưu dự đoán TP và tối ưu ưu tiên điều tra có thể dẫn đến lựa chọn feature khác nhau. Nhưng cần phân biệt thất bại do mô hình với thất bại do ghép dữ liệu sai.

**Lưu ý:** AIP không giải quyết vấn đề thiếu dataset SOC độc lập.

---

# 3. Bốn số trên confirm ở câu 25 có nên tính không?

**Có. Tôi khuyên cho phép tính cả bốn trong một lượt bổ sung được ghi rõ là hậu nghiệm.** Phiên làm việc này vẫn giữ nguyên lệnh cấm của bạn.

| Số | Quyết định | Mức cần thiết | Lý do |
|---|---|---|---|
| (a) Tỷ lệ TP thuộc tổ chức đủ điều kiện | Tính | Bắt buộc | 20% tổ chức có thể bao phủ phần lớn hoặc chỉ một phần nhỏ TP |
| (b) AUC gộp trên đúng nhóm tổ chức đủ điều kiện | Tính | Bắt buộc | Gỡ phản biện mạnh nhất của Astra |
| (c) Khoảng tin cậy khi bỏ đồng thời Title và Detector | Tính | Bắt buộc | Kiểm tra mức giảm 0,031 có đáng tin hay không |
| (d) Đối chứng xáo nhãn trong nội bộ | Tính | Rất nên | Kiểm tra chính tín hiệu mà bài đặt làm trọng tâm |

### Một chi tiết kỹ thuật cần lưu ý

Tôi đã đọc `scripts/feat2_inside.py`.

- (a) cần đọc dữ liệu incident.
- (c), (d) có thể dựa vào kết quả từng lượt đã lưu nếu các tệp confirm còn đầy đủ.
- **(b) trong cách triển khai development hiện tại có gọi `f.fit()` để học lại mô hình.** Vì vậy không nên mặc định rằng cả bốn đều chỉ là đọc số đã lưu.

Nếu sau này bạn cho phép thực hiện, nên phân biệt rõ quyền tính thống kê từ kết quả cũ với quyền tái tạo mô hình theo đúng cấu hình cũ.

### Điều kiện phải ghi trong bài

1. Khóa danh sách phép tính bổ sung trước khi mở lại dữ liệu.
2. Giữ nguyên cách chia, seed, mô hình, feature, ngưỡng đủ năm ca mỗi loại và phương pháp tổng hợp.
3. Báo cáo toàn bộ bốn kết quả dù chúng bất lợi.
4. Phép so (b) nên bao gồm cả đóng góp từng feature trên cùng nhóm tổ chức. Một con AUC tổng chưa giải quyết hết phản biện.
5. Phép so (c) dùng khoảng cho **chênh lệch ghép cặp**, theo nhóm tổ chức.
6. Khoảng hậu nghiệm chỉ mang tính mô tả, không khôi phục tính xác nhận.
7. Không thay đổi mười đại lượng chính ban đầu. Không mở lại thí nghiệm đợt 5.

Tôi đề xuất đoạn tiếng Anh có thể đưa vào bài sau khi thực hiện:

> After inspecting the results and receiving feedback on an earlier draft, we specified four additional descriptive analyses on the previously used confirmation organisations. We retained the original splits, model specifications, feature definitions and eligibility criteria. We report all four analyses, including adverse findings. Their intervals are exploratory and do not account for the selection of the research question after observing the results. These analyses provide no independent confirmation of our findings.

Đồng thời cập nhật Bảng 1 về trạng thái bằng chứng, phần phương pháp, kết quả và hạn chế.

**Việc tính thêm bốn số này có thể nâng độ chặt chẽ của bài. Nó gần như không tăng tính mới.**

---

# 4. Những thứ KHÔNG nên thêm

| Ý tưởng | Vì sao nên bỏ |
|---|---|
| Thêm Random Forest, CatBoost, LightGBM, Transformer | Ba họ mô hình hiện có đã cho AUC nội bộ tại tổ chức mới rất gần nhau, từ 0,644 đến 0,652 |
| Thêm LLM 8B hoặc thử prompt khác | GUIDE che hai trường quan trọng. Thử nghiệm Qwen cũ đạt AUC 0,44. Công sức cao, khó trả lời câu hỏi chính |
| Dùng LLM tự chấm lại TP | Tạo thêm nguồn nhãn chưa được kiểm chứng, trái mục tiêu chỉ dùng nhãn sẵn |
| Thêm hàng chục feature thủ công | Chín feature không cần nhãn đã được thử và chưa cho thấy lợi ích ở tổ chức mới |
| Thêm SHAP, LIME và nhiều biểu đồ giải thích | Bài đã có Shapley học lại, TreeSHAP, ablation và permutation |
| Chạy confirm đợt 5 sau khi nới cổng | Cổng đặt trước đã trượt. Thay đổi tiêu chí sau khi thấy số làm yếu tính thuyết phục |
| Đưa nghiên cứu ngưỡng tự đóng trở lại làm trọng tâm | Tạo thêm câu hỏi khoa học riêng, trong khi bài hiện đã có 30 trang bổ sung |
| Đưa CIC-IDS2017, UNSW-NB15, NSL-KDD vào để tăng số dataset | Khác đơn vị dữ liệu, khác nhãn và khác bài toán SOC nhiều khách hàng |
| Dùng CredData, HackerOne làm xác nhận cho kết luận feature SOC | Không có cùng ý nghĩa trường dữ liệu và quy trình chấm nhãn |
| Chia GUIDE thêm nhiều lần rồi gọi một phần là dữ liệu mới | Không khôi phục được tính độc lập đã mất |
| Thêm lý thuyết toán và chứng minh mới | Không giải quyết khoảng trống về tính hữu ích vận hành |

### Có nên tìm dataset thứ hai?

Có, nhưng chỉ nên dành thời gian sàng lọc có giới hạn.

Tôi lưu ý rằng `RAID_DATASET_SCREEN.md` ban đầu được viết để tìm dữ liệu cho **ngưỡng tự đóng có bảo đảm rủi ro**. Điều kiện 408 tổ chức có TP của giao thức đó không nên áp nguyên cho nghiên cứu feature hiện tại.

Dù vậy, các nguồn đã biết vẫn có vấn đề thực sự:

- [SecAlertBench](https://github.com/Dxsssu/SecAlertBench) có 8.322 alert, nhãn Attack/Non-Attack từ ba doanh nghiệp. Bản xử lý công khai không cung cấp đủ thông tin tổ chức để tái tạo thiết kế hiện tại.
- [WitFoo Precinct6](https://huggingface.co/datasets/witfoo/precinct6-cybersecurity-100m) có dữ liệu nhiều tổ chức, nhưng cần phân biệt nhãn tự động với quyết định thực sự của analyst. Không được mặc định mọi incident chưa bị đánh dấu FP đều là TP.
- Rieger-178 và AIT-ADS đã được sử dụng trong phụ lục. Không nguồn nào xác nhận được khả năng chuyển giao giữa khách hàng SOC.
- AIP có nhãn ưu tiên khác nhưng vẫn dựa trên GUIDE.

Tôi chưa xác minh được nguồn công khai thứ hai đủ tương thích để đề nghị bạn đầu tư hai tuần triển khai.

---

# 5. Nếu chỉ được làm MỘT thứ trong hai tuần

## Tôi chọn thí nghiệm ngân sách duyệt incident ở hạng 2.

Lý do là hạng 1 giúp tránh bị từ chối vì thiết kế chưa chặt, còn hạng 2 có khả năng thay đổi đánh giá về đóng góp của bài.

Câu hỏi duy nhất nên tập trung:

> **Ở một khách hàng SOC mới, nếu analyst chỉ mở được 10% số incident, giữ lại AlertTitle và DetectorId có giúp tìm được thêm TP hay không?**

### Bước đầu tiên

Chưa viết mô hình mới.

Dùng **development thôi** để kiểm tra tính khả thi của việc dựng hàng đợi. Lập bảng thống kê:

- Số incident mỗi tổ chức và mỗi ngày.
- Số tổ chức có ít nhất 20, 50 và 100 incident trong cửa sổ đánh giá.
- Số TP và tỷ lệ TP trong từng nhóm.
- Số hàng đợi có cả hai loại nhãn.
- Khả năng tái sử dụng điểm dự đoán của ba và năm cột.

Viết trước một trang giao thức, chốt thước đo và điều kiện dừng trước khi xem chênh lệch hiệu quả.

### Kế hoạch hai tuần

| Thời gian | Việc làm |
|---|---|
| Ngày 1–2 | Kiểm tra dataset, khả năng dựng hàng đợi, khóa câu hỏi |
| Ngày 3–5 | So sánh ba cột và năm cột bằng LR trên development |
| Ngày 6–8 | Kiểm tra độ bất định, tổ chức được lợi và bị thiệt |
| Ngày 9–10 | Kiểm tra độ ổn định với mô hình còn lại và cách chia thời gian |
| Ngày 11–12 | Phân tích nguyên nhân từ feature và các trường hợp thất bại |
| Ngày 13–14 | Viết lại kết quả, hình, thảo luận và giới hạn |

### Dấu hiệu nên bỏ sớm

Tôi đề xuất các điều kiện dừng thực dụng sau, cần chốt trước khi xem hiệu quả mô hình:

- Không thể tạo được hàng đợi có ý nghĩa do dữ liệu quá thưa hoặc timestamp quá nhiễu.
- Sau khi lọc chỉ còn vài chục tổ chức và phần lớn TP tập trung ở một vài khách hàng.
- Khoảng bất định dự kiến quá rộng để phân biệt một mức cải thiện có ý nghĩa vận hành, chẳng hạn 5 điểm phần trăm Recall@10%.
- Không thể xác định feature nào có khả năng tồn tại tại thời điểm xếp hàng.

Đây là tiêu chí tôi đề xuất để quản lý hai tuần nghiên cứu, chưa phải tiêu chuẩn thống kê đã được chứng minh.

**Không bỏ chỉ vì mô hình năm cột thua hoặc không thắng mô hình ba cột.** Nếu phép đo đủ tin cậy, đó là kết quả cần công bố.

---

## Phán quyết cuối cùng

Tôi sẽ giữ hướng cắt gọn của đợt 6, giữ đợt 5 ở mức thăm dò, hoàn thành bốn phép mô tả ở câu 25 khi được phép, và dành phần nghiên cứu mới cho ngân sách duyệt incident.

| Phiên bản | Điểm tôi ước lượng |
|---|---:|
| Bản hiện tại | 5–5,5/10 |
| Hoàn thiện câu 25 và tách nguyên nhân chênh lệch AUC | 5,5–6/10 |
| Thêm kết quả theo ngân sách SOC và kiểm tra thời gian thuyết phục | 6–6,5/10 |
| Có thêm kiểm chứng bằng nhãn ưu tiên chuyên gia hoặc nguồn SOC độc lập đủ mạnh | Có cơ sở để kỳ vọng 7/10 |

Tôi sẽ nhắm **Computers & Security** trước một hội nghị hạng A thiên về phương pháp mới.

Nếu phải chọn giữa thêm một thuật toán và thêm một thí nghiệm cho biết người trực SOC tìm được bao nhiêu ca đáng xem, tôi chọn thí nghiệm thứ hai. Đó là phần bài hiện còn thiếu nhất.