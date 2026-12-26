# Astra chấm bài sau đợt 8 (2026-12-26)

Codex `gpt-6.3-astra`, high, chỉ đọc, một lượt, trong thư mục sạch chỉ có bản thảo, JSON kết quả và giao thức. Lời nhắc không nêu điểm cũ hay điểm mong muốn. Bản được chấm: commit `6fbb800`. **Điểm: 5,5/10 cho RAID (Weak Reject); 6,5/10 cho Computers & Security (Major Revision).** Phần trả lời ở cuối là của Claude. Bản sửa CHƯA được chấm lại.

# Nguyên văn

# Báo cáo phản biện độc lập

**Nhận định chung:** Đây là một nghiên cứu thực nghiệm nghiêm túc, có giá trị phương pháp luận đối với việc đánh giá hệ thống SOC. Tuy nhiên, đóng góp nổi bật nhất hiện dựa trên phân tích thứ cấp được chọn sau khi xem kết quả. Tôi đánh giá bài có triển vọng đăng tạp chí sau sửa lớn, nhưng chưa đủ thuyết phục cho RAID.

## 1. Điểm và khuyến nghị

| Tiêu chí | RAID | Computers & Security |
|---|---:|---:|
| Overall /10 | **5.5** | **6.5** |
| Novelty /4 | 2 | 2.5 |
| Quality /4 | 3 | 3 |
| Clarity /4 | 3 | 3 |
| Significance /4 | 3 | 3 |
| Soundness /4 | 2.5 | 2.5 |
| Khuyến nghị | **Weak Reject** | **Major Revision** |

RAID cần đóng góp mới và bằng chứng quyết định hơn. Computers & Security phù hợp hơn với một nghiên cứu đo lường có phạm vi rộng, nhiều kiểm tra độ bền và khuyến nghị thực hành.

Đánh giá novelty dựa trên tài liệu trong bản thảo, chưa kiểm chứng độc lập bằng nguồn bên ngoài theo yêu cầu không dùng mạng.

## 2. Tóm tắt trong ba câu

Bài nghiên cứu đóng góp của năm trường cảnh báo vào khả năng xếp hạng sự cố trên GUIDE, sử dụng Shapley với huấn luyện lại toàn bộ tập con và thiết kế đối chiếu tổ chức đã biết với tổ chức mới. AUC trung bình trong từng tổ chức giảm từ .724 xuống .647, trong khi việc tráo nhãn vẫn giữ được phần lớn hiệu năng, cho thấy ảnh hưởng đáng kể của đặc điểm tổ chức. Trên 154 hàng đợi có thứ hạng chuyên gia, mô hình học nhãn TP đạt P@10 thấp hơn nhiều so với mô hình học thứ hạng chuyên gia và quy tắc dựa trên độ hiếm.

## 3. Điểm mạnh

- **Thiết kế crossover tốt.** Cùng sự cố kiểm thử, cùng họ mô hình, hai điều kiện huấn luyện, giảm đáng kể nhiễu khi so sánh known/new.
- **Shapley chính xác trên 32 tập con**, có huấn luyện lại, xử lý sự chồng lấn giữa AlertTitle và DetectorId, đối chiếu thêm bằng ablation và permutation.
- **Đối chứng tráo nhãn rất có giá trị.** Kết quả .852 so với .879 giúp người đọc hiểu giới hạn của pooled AUC.
- **Minh bạch khoa học hiếm gặp.** Tác giả công khai việc đổi trọng tâm, kết quả bất định, lỗi đã sửa, giới hạn tập dữ liệu và quyết định dừng theo gate.
- Việc bổ sung **khoảng tin cậy ghép cặp giữa hai thước đo** và thí nghiệm rarity-as-feature xử lý đúng hai phản biện phương pháp quan trọng.

## 4. Điểm yếu theo mức nghiêm trọng

### Nghiêm trọng

**M1. Trọng tâm hiện tại chưa được xác nhận độc lập.**

`paper/sections/introduction.tex:10–17`, `design.tex:23–44`, `configs/feat2_protocol.json:3–6,15–25`.

Tám trong mười đại lượng chính chưa cho kết luận. Phân tích inside được quy định trước là thứ cấp, nhưng trở thành trọng tâm sau khi xem kết quả. Hơn nữa, các tổ chức confirm đã xuất hiện trong ba nghiên cứu trước. Việc công khai điều này đáng ghi nhận, song không loại bỏ thiên lệch lựa chọn kết quả.

**M2. Bằng chứng về khác biệt giữa hai thước đo tại tổ chức mới còn yếu.**

`paper/sections/inside.tex:41–44`, `appendix.tex:43–46`.

Cả bốn khoảng ghép cặp đều chứa 0. Chênh lệch five-minus-three là .035 trên confirm nhưng chỉ .001 trên development. Bài chứng minh rất tốt rằng hai thước đo trả lời hai câu hỏi khác nhau về mặt định nghĩa. Bằng chứng thực nghiệm cho việc chúng dẫn đến kết luận khác nhau về title/detector tại tổ chức mới vẫn bất định.

**M3. Phân tích chuyên gia có vấn đề về khả năng so sánh và tính độc lập của mục tiêu.**

`paper/sections/experts.tex:19–29`, `configs/feat4_gate.json:10–18`.

Random P@10 tái dựng là .073 thay vì .109, còn quy tắc đạt .713 so với .963 của nghiên cứu nguồn. Sai biệt này đặt nghi vấn về tập ứng viên và cách tái dựng benchmark. Quy tắc và nhãn chuyên gia cùng xuất phát từ một nhóm nghiên cứu, tạo nguy cơ đánh giá thiên về độ hiếm. Toàn bộ kết quả chỉ thuộc development.

**M4. Khả năng áp dụng thực tế còn hạn chế.**

`paper/sections/design.tex:5,11–17`, `discussion.tex:14`, `experts.tex:29`.

Inside AUC chỉ bao phủ 20% tổ chức được chấm, dù chứa 91% TP. Chia dữ liệu trộn thời gian, thiếu thời điểm gán nhãn và sử dụng toàn bộ evidence trong phần chuyên gia khiến bài chưa chứng minh hiệu quả tại thời điểm triage thực tế. Đáng chú ý, giới hạn evidence trong giờ đầu làm quy tắc giảm từ .713 xuống .569.

### Trung bình

**M5. Độ mới thiên về thiết kế đánh giá.** `paper/sections/related.tex:5–11`. Organisation holdout, sự phụ thuộc vào tổ chức và Shapley đều đã có tiền lệ. Điểm mới nằm ở tổ hợp crossover, refitting và hai thước đo. Đây là đóng góp hữu ích nhưng chưa tạo một phát hiện an ninh đủ mạnh cho RAID.

**M6. Ước lượng bất định phần chuyên gia cần biện minh thêm.** `configs/feat4_protocol_draft.json:4–8`, `configs/feat5_rarity_design.json:15`. Các fold dùng chung nhiều tổ chức huấn luyện. Cộng hai thành phần phương sai và chỉ jackknife seed 0 cần được kiểm tra độ nhạy, nhất là khi phương sai huấn luyện chiếm khoảng 83%.

**M7. Phạm vi quá rộng.** `paper/sections/discussion.tex:10–11`, `sup_threshold.tex:4`. Nghiên cứu threshold, local grades, dữ liệu phòng thí nghiệm và LLM làm loãng đóng góp chính. Riêng nghiên cứu threshold đủ nội dung cho một bài khác.

## 5. Đối chiếu số liệu với JSON

### Bảng 11 — Inside minus pooled

`paper/tables/feat5_gap.tex:7–10` và `results/feat5_gap.json:2–157`.

**Cả 16 ô, gồm ước lượng và hai cận khoảng tin cậy, đều khớp sau làm tròn.**

| Đại lượng | New confirm | New dev | Known confirm | Known dev |
|---|---:|---:|---:|---:|
| Title | .032 | .003 | −.052 | −.047 |
| Detector | .018 | .015 | −.035 | −.050 |
| Tổng hai share | .050 | .018 | −.086 | −.097 |
| Five − three | .035 | .001 | .001 | −.029 |

Kết luận về Bonferroni tại tổ chức mới cũng đúng. Bảng 3, các bước A–D, khớp `results/feat2_added.json:166–265,426–625`.

### Bảng 5 — Nhãn chuyên gia

`paper/tables/feat4_experts.tex:6–23`, `results/feat4_dev.json:51–159`, `results/feat5_rarity.json:3–45`.

Các hàng đều có số liệu tương ứng trong JSON. Những kết quả chính khớp:

| Phương pháp | P@10 |
|---|---:|
| Random | .071 |
| Học nhãn TP, năm trường | .148 |
| Học chuyên gia, ba trường | .547 |
| Học chuyên gia, năm trường | .576 |
| Rarity rule, others | .651 |
| Rarity rule, toàn GUIDE_Train | .713 |

Chênh lệch .029 [−.030, .088], .077 [.025, .129], .137 [.080, .195] và gate .056 > .05 đều đúng (`feat4_dev.json:4–49`).

**Có hai vấn đề truy xuất số liệu cần sửa.**

- `feat4_matched.json:22–30` cho .546 và **.645**. `feat5_rarity.json:34–39` cho **.651**. Câu ở `experts.tex:23` ghép .546 với .651 từ hai lượt chạy. Cần giải thích nguồn khác biệt hoặc dùng cặp cùng lượt.
- Hàng quy tắc không dấu sao lấy số từ feat4, trong khi đối chứng `own` của feat5 có P@5/P@10/P@20/first tenth là **.706/.713/.728/.788**, khác **.707/.713/.726/.787** đang in. P@10 trùng sau làm tròn che khuất sự khác nhau về tập tham chiếu.

### Độ hiếm làm feature

`paper/sections/experts.tex:26`, `results/feat5_rarity.json:75–133`.

| So sánh với năm trường | ΔP@10 | CI 95% riêng | CI Bonferroni |
|---|---:|---|---|
| Thêm rarity others | .050 | [−.009, .108] | [−.030, .130] |
| Thêm rarity own | .082 | [.020, .145] | [−.003, .168] |
| Chỉ rarity others | .052 | [−.022, .125] | [−.048, .152] |
| Chỉ rarity own | .072 | [.004, .140] | [−.021, .165] |

Own trừ others khi thêm rarity là .033 [−.032, .098]. **Cả năm khoảng hiệu chỉnh đều chứa 0.** Diễn giải hiện tại đúng, nhưng giao thức `configs/feat5_rarity_design.json:18` yêu cầu báo cáo cả năm chênh lệch và kết quả từng mô hình. Bản thảo chưa trình bày đầy đủ.

Các số AUC chính, 2/10 kết quả chính, độ bao phủ, đối chứng tráo nhãn và 9/62 giá trị có hướng âm cũng khớp JSON. Không có JSON tương ứng để xác minh độc lập toàn bộ phần local grades và threshold.

## 6. Những câu mạnh hơn bằng chứng hoặc dễ gây hiểu nhầm

| Vị trí trong `paper/sections/` | Nhận xét |
|---|---|
| `inside.tex:34` — “thus still gain” | Nên giới hạn ở ước lượng thăm dò, CI hậu nghiệm có cận dưới .001. |
| `inside.tex:44` — “before computing them” | `feat5_gap_protocol.json:2` xác nhận đã biết ước lượng điểm trước khi khóa danh sách tính CI. |
| `discussion.tex:5` — “Nor does a model … find what experts would open first” | Quá tuyệt đối. P@10 .148 cao hơn random .071 với CI chênh lệch loại 0. |
| `experts.tex:21` — “causes 83% of the variance” | Nên dùng “accounts for an estimated 83% under our variance decomposition”. |
| `experts.tex:26` — “own past incidents” | `GUIDE_Train` chưa được chứng minh luôn có trước sự cố đang chấm. |
| `design.tex:8` — “Identifiers … are never read” | Cần phân biệt định danh tổ chức/sự cố với DetectorId và các mã phân loại, đồng thời giới hạn phát biểu ở mô hình chính. |
| `pooled.tex:21` — “also keeps it” | Có thể bị hiểu là vẫn có ý nghĩa thống kê sau tráo nhãn, trong khi đối chứng chỉ có ước lượng điểm. |

## 7. Hướng sửa

### Sửa ngay, không cần thí nghiệm mới

1. Định vị bài là nghiên cứu đo lường thăm dò có giao thức xác định trước cho một số phân tích.
2. Phân biệt rõ ba nguồn tần suất rarity, giải thích .645/.651 và bổ sung đầy đủ năm contrast cùng kết quả từng mô hình từ JSON.
3. Đưa kết quả ghép cặp quan trọng lên gần bảng chính, giảm độ dài abstract và thu gọn các nghiên cứu phụ.
4. Hoàn thiện các placeholder ở `paper/sections/statements.tex:4–6`. Thư mục được cung cấp cũng thiếu mã tái tính, `refs.bib` và thư mục hình mà nguồn LaTeX tham chiếu.

### Cần thí nghiệm hoặc tính toán mới

1. **Ưu tiên cao nhất:** xác nhận inside AUC và đóng góp của title/detector trên tổ chức hoặc giai đoạn độc lập, với giả thuyết chính khóa trước.
2. Tính khoảng ghép cặp trực tiếp giữa rarity rule và mô hình có rarity trên cùng tập thông tin, kiểm tra độ nhạy theo seed.
3. Đánh giá theo thời gian thực sự, chỉ dùng lịch sử sẵn có trước quyết định, đồng thời báo cáo P@K.
4. Giải quyết chênh lệch tập ứng viên của benchmark chuyên gia trước khi mở rộng đánh giá. Giữ nguyên gate đã cam kết.

**Kết luận:** Tôi ủng hộ hướng nghiên cứu này. Điểm có sức thuyết phục nhất là sự kết hợp giữa crossover và đối chứng tráo nhãn. Điểm cản trở chấp nhận hiện nay là khoảng cách giữa giá trị phương pháp luận khá rõ và mức xác nhận thực nghiệm còn hạn chế của phát hiện trung tâm.

# Trả lời của Claude

| Ý | Xử lý |
|---|---|
| Cặp 0,546 và 0,651 lấy từ hai lượt chạy | Đúng. Bài giờ ghi cặp cùng lượt 0,546 và 0,645, và nói vì sao bảng là 0,651 |
| Hàng quy tắc không dấu sao và đối chứng `own` dùng tập tham chiếu khác | Đúng. Chú thích Bảng 5 nói rõ nguồn đếm của từng loại hàng |
| Thiếu đủ năm chênh lệch và kết quả từng mô hình | Đúng, thiết kế đã hứa. Thêm Phụ lục C |
| Bảy câu quá mạnh hoặc dễ hiểu nhầm (mục 6) | Sửa cả bảy |
| M1, M2, M4, M5: chưa có xác nhận độc lập, khoảng ở tổ chức mới chứa 0, phạm vi, độ mới | Không gỡ được bằng câu chữ; bài đã nói rõ |
| M3: mức đoán bừa và quy tắc không khớp số đã công bố | Chưa biết vì sao; bài đã nói rõ |
| M6: độ nhạy của khoảng tin cậy phần chuyên gia; khoảng trực tiếp giữa quy tắc và mô hình có độ hiếm; thử theo thời gian thật | Phép tính mới. Chỉ ghi lại, không làm trong đợt này |
| M7: phạm vi rộng; tóm tắt dài | Chưa đổi thêm; chờ người dùng chọn nơi nộp |
| Khai báo còn trống | Chờ người dùng (câu 17, 23) |
