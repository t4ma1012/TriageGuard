# RAID-paper: kết quả (cập nhật đợt 8, 2026-12-26)

## Đợt 8: hai cách đo có khác nhau thật không, và độ hiếm có giúp mô hình không
Tổng kết cả bài trong một trang: `docs/GIAI_THICH/2026-12-26-raid-tong-ket.md`. Hai việc này do Claude điều phối chọn, **bạn chưa duyệt** (câu 30 trong `docs/CAU_HOI.md`).

**Việc 1: AUC nội bộ trừ AUC gộp** (mô tả, danh sách khóa ở `5471f4f` khi đã biết ước lượng điểm; chỉ đọc lượt đã lưu; khoảng 95% từng điểm). Số ở `results/feat5/gap.json`.

| Nội bộ trừ gộp | Mới, xác nhận | Mới, phát triển | Đã gặp, xác nhận | Đã gặp, phát triển |
|---|---|---|---|---|
| Phần của AlertTitle | 0,032 [−0,015; 0,079] | 0,003 [−0,057; 0,063] | −0,052 [−0,075; −0,029] | −0,047 [−0,105; 0,011] |
| Phần của DetectorId | 0,018 [−0,027; 0,063] | 0,015 [−0,037; 0,067] | −0,035 [−0,051; −0,018] | −0,050 [−0,078; −0,021] |
| Cả hai phần | 0,050 [−0,006; 0,107] | 0,018 [−0,030; 0,066] | −0,086 [−0,118; −0,055] | −0,097 [−0,155; −0,038] |
| Năm cột trừ ba cột | 0,035 [−0,030; 0,100] | 0,001 [−0,085; 0,087] | 0,001 [−0,034; 0,035] | −0,029 [−0,098; 0,039] |

- **Bất lợi: ở tổ chức mới, cả bốn khoảng đều chứa 0,** và phần phát triển không lặp lại mẫu hình. Bài đã hạ mức khẳng định: không còn nói số gộp "che mất" ích lợi của Title.
- **Ở nơi đã gặp thì có khác:** số gộp cho Title và Detector nhiều hơn số nội bộ, thấy ở cả hai phần dữ liệu.
- **Không tính được:** khoảng cho các bước A→B, B→C, C→D. 20 lượt bỏ nhóm chỉ lưu A và D. Không chạy bù.

**Việc 2: độ hiếm làm feature** (thăm dò, 154 hàng đợi phát triển, một thiết kế ghi trước; nhãn của 345 tổ chức xác nhận vẫn đóng). Số ở `results/feat5/rarity.json`.

| Học nhãn chuyên gia, Precision@10 | Chỉ đếm ở tổ chức khác | Đếm thêm ca của chính tổ chức, không đọc nhãn |
|---|---|---|
| Năm cột (không có độ hiếm) | 0,576 | 0,576 |
| Năm cột và độ hiếm | 0,626, thêm 0,050 [−0,009; 0,108] | 0,659, thêm 0,082 [0,020; 0,145] |
| Chỉ độ hiếm | 0,628, thêm 0,052 [−0,022; 0,125] | 0,648, thêm 0,072 [0,004; 0,140] |
| Quy tắc hiếm, không học | 0,651 | 0,713 |

- **Thông tin ngang nhau: chưa kết luận được** độ hiếm có giúp không. Hiệu chỉnh cho năm phép so thì cả năm khoảng đều chứa 0.
- **Mô hình có độ hiếm vẫn không cao hơn quy tắc không học.**
- **Mã lạ** được coi là hiếm nhất. Lúc học, ca của một tổ chức không đếm chính tổ chức đó.
- 0,651 ở đây và 0,645 ở đợt 7 là cùng quy tắc; khác nhau vì giờ độ dài trung bình của ca cũng chỉ lấy từ tổ chức học, và chia fold ba lần thay vì một.

**Codex Astra chấm một lượt: 5,5/10 cho RAID (Weak Reject), 6,5/10 cho Computers & Security (Major Revision).** Các bảng được đối chiếu khớp JSON. Lý do chính vẫn là trọng tâm chọn sau khi thấy số và chưa có xác nhận độc lập. Đã sửa các lỗi thật, bản sửa chưa chấm lại. `docs/critiques/feat6-paper-astra.md`
**Kiểm:** 179 test đạt, 1 bỏ qua. `scripts/recheck_feat5.py` tính lại 112 số của việc 1 và dựng lại độ hiếm từ dòng gốc cho việc 2, 0 chỗ vượt dung sai (mô hình lệch nhiều nhất 0,003). 349 phép đối chiếu số trong bài, 0 chỗ lệch. Bản tính lại do Claude viết: Codex từ chối viết mã theo `~/.codex/AGENTS.md`, nên Codex chỉ soi thiết kế và mã trước khi chạy (`docs/critiques/feat5-design-astra.md`). Thân bài vẫn kết thúc giữa trang 14; cả tệp 18 trang vì thêm hai bảng phụ lục.

## Đợt 7: cột nào đưa đúng ca chuyên gia muốn xem lên đầu
**Việc A chỉ là thăm dò trên 154 hàng đợi phát triển.** Cổng đặt trước đã trượt (nửa khoảng dự kiến 0,056, cho phép 0,05), nên tôi dừng. Nhãn chuyên gia của 345 tổ chức xác nhận chưa từng được so với cột hay điểm nào. Có mở hay không là câu 28 trong `docs/CAU_HOI.md`. Giải thích, ví dụ một hàng đợi và hỏi đáp: `docs/GIAI_THICH/2026-12-26-raid-nhan-chuyen-gia.md`.

| Cách xếp hàng đợi ở tổ chức chưa gặp | Precision@10 |
|---|---:|
| Đoán bừa | 0,071 |
| Học nhãn TP của khách hàng, năm cột | 0,148 |
| Học nhãn chuyên gia, chỉ EntityType | 0,379 |
| Học nhãn chuyên gia, ba cột | 0,547 |
| Học nhãn chuyên gia, năm cột | 0,576 |
| Quy tắc hiếm (detector + kỹ thuật), chỉ biết các tổ chức học | 0,546–0,645 |
| Quy tắc hiếm, được đếm cả ca chưa có nhãn của tổ chức đó | 0,713 |

- **Đọc là:** ca chuyên gia muốn mở trước khác với ca khách hàng chấm TP. Biết trước nhãn TP cũng chỉ đạt 0,108.
- **AlertTitle và DetectorId:** chưa kết luận được có giúp không, +0,029 [−0,030; 0,088].
- **Cẩn thận với quy tắc hiếm:** nhãn và quy tắc do cùng một nhóm làm, và lợi thế của nó cần dữ liệu của chính tổ chức đó.

**Việc B: bốn số thêm trên phần xác nhận** (mô tả, danh sách khóa trước khi tính, học lại khớp số cũ hoàn toàn):
- (a) 20% tổ chức đủ điều kiện chứa 91% số ca TP.
- (b) Phần Title và Detector thêm vào AUC ở tổ chức mới: −0,004 khi gộp mọi ca, −0,002 khi chỉ giữ tổ chức đủ điều kiện, 0,048 khi chỉ so ca cùng tổ chức, 0,031 khi mỗi tổ chức một phiếu. **Phần phát triển không lặp lại số 0 lúc gộp** (+0,042).
- (c) Bỏ cả hai cột: AUC nội bộ ở nơi mới giảm 0,031 [0,001; 0,061], ở nơi đã gặp giảm 0,082 [0,047; 0,117].
- (d) **Bất lợi:** xáo nhãn mà AUC nội bộ vẫn còn 0,631 (đã gặp) và 0,608 (mới), so với 0,724 và 0,647.
- Chia theo thời gian, phần phát triển: AUC nội bộ 0,723 (đã gặp) và 0,658 (mới).

**Codex Astra chấm: 5/10, Weak Reject.** Không thấy lỗi chép số. Lý do mạnh nhất: trọng tâm chọn sau khi thấy số. Đã sửa theo nhận xét, bản sửa chưa chấm lại. `docs/critiques/feat5-paper-astra.md`
**Kiểm:** bản tính lại độc lập không còn chỗ lệch (`scripts/recheck_feat4.py`, `scripts/recheck_inside.py`); toàn bộ 177 test đạt, 1 bỏ qua. Bài 17 trang, phần chính kết thúc giữa trang 14.

## Đợt 6: cắt gọn bài quanh việc xếp hạng trong một tổ chức
**Trọng tâm này chọn SAU khi thấy số.** AUC nội bộ là đại lượng phụ trong giao thức đợt 4, khoảng từng điểm, không hiệu chỉnh. Đây không phải kiểm định chính, cũng không phải xác nhận. Bạn chưa duyệt hướng này (câu 24 trong `docs/CAU_HOI.md`). Bản cũ còn nguyên ở nhánh `raid-draft-dot5`.

| Cột (phần đóng góp vào AUC nội bộ, 70% tổ chức xác nhận) | Đã gặp | Tổ chức mới | Mất đi |
|---|---|---|---|
| AlertTitle | 0,075 | 0,030 [0,010; 0,049] | **0,046** [0,028; 0,063] |
| DetectorId | 0,062 | 0,039 [0,026; 0,051] | **0,023** [0,012; 0,034] |
| EntityType | 0,040 | 0,035 [0,023; 0,048] | 0,005 [−0,001; 0,011] |
| MitreTechniques | 0,029 | 0,026 [0,012; 0,040] | 0,002 [−0,002; 0,007] |
| Category | 0,019 | 0,018 [0,006; 0,030] | 0,001 [−0,004; 0,006] |
| AUC nội bộ, cả 5 cột | 0,724 | 0,647 [0,611; 0,683] | 0,077 |

- **Đọc là:** trong một tổ chức mới, lấy một ca TP và một ca khác thì mô hình xếp đúng khoảng 65 trên 100 lần. Cả năm cột đều góp một ít. Chưa kiểm định cột nào đứng đầu.
- **Phạm vi:** chỉ tính được ở tổ chức có ít nhất 5 ca mỗi loại, tức 544–556 tổ chức mỗi lượt, 20% số được chấm. Phần TP của nhóm này trên phần xác nhận chưa từng được lưu; trên phần phát triển là 87–89%.
- **Lặp lại ở phần phát triển:** bốn trên năm cột. Category thì không (0,006 [−0,006; 0,018]).
- **Mười đại lượng chính (AUC gộp) vẫn báo đủ, 8 cái không kết luận được.** Hai cái kết luận được: AlertTitle mất phần đóng góp, EntityType có đóng góp ở nơi mới.
- **Vì sao số gộp dễ gây hiểu nhầm:** xáo nhãn trong từng tổ chức mà AUC gộp vẫn đạt 0,852 thay vì 0,879 ở nơi đã gặp.
- **Hai điểm bất lợi, bài đều ghi:** (a) số gộp không ổn định, ở phần phát triển AlertTitle lại đứng đầu ở nơi mới; (b) AUC nội bộ cũng không sạch hẳn, xáo nhãn vẫn còn 0,631 và 0,610 so với 0,743 và 0,682 (phần phát triển).
- **Codex Astra chấm bản đã cắt: 5/10, Weak Reject**, cả hai lượt (lỡ chạy trùng). Lý do mạnh nhất: hai cách đo khác nhau cả về nhóm tổ chức. Đã sửa theo nhận xét, chưa chấm lại. `docs/critiques/feat4-paper-astra.md`
- **Độ dài:** thân bài 12 trang, cả tệp 15 trang và 8 bảng (trước là 41 trang, 27 bảng). Phần chuyển ra nằm ở `paper/raid/supplement.tex`, 30 trang.
- **Kiểm:** 355 phép kiểm, 0 chỗ vượt dung sai (`scripts/recheck_inside.py control`); 174 test đạt; biên dịch bằng `paper/raid/build.sh`, không tham chiếu hỏng. Không tính gì mới trên phần xác nhận, chỉ đọc số đã lưu.
- **Sửa một câu sai của bản cũ:** "274 tổ chức" ở phân tích từng cột là trung bình cho mỗi nửa số tổ chức, không phải tổng.

## Đợt 5: tổ chức mới có vài nhãn của chính mình thì sao
**Chưa xác nhận.** Mọi số ở mục này lấy từ 30% tổ chức phát triển. Cổng khả thi đặt trước đã trượt ở một trong bốn đại lượng, nên tôi dừng và không chạy 70% tổ chức xác nhận. Có chạy tiếp hay không là câu 21 trong `docs/CAU_HOI.md`; Codex Astra khuyên dừng. Số ở `results/feat3/dev.json`. Giải thích và hỏi đáp: `docs/GIAI_THICH/2026-12-26-raid-feature-3.md`.

| k = số ca đầu tiên đã có nhãn | 0 | 5 | 10 | 20 | 50 |
|---|---|---|---|---|---|
| **AUC gộp mọi ca**, mô hình + nhãn riêng | 0,602 | 0,870 | 0,900 | 0,931 | 0,947 |
| AUC gộp, mô hình + chỉ số lượng TP trong k ca | 0,602 | 0,828 | 0,847 | 0,886 | 0,909 |
| **AUC trong nội bộ tổ chức**, mô hình + nhãn riêng | 0,685 | 0,745 | 0,764 | 0,783 | 0,803 |
| AUC nội bộ, mô hình + chỉ số lượng TP | 0,685 | 0,685 | 0,685 | 0,685 | 0,685 |

| Bốn đại lượng chính, k = 20 | Ước lượng | Khoảng đồng thời 95% | Đọc là |
|---|---|---|---|
| Phần tăng nhờ chỉnh theo số TP (gộp) | 0,284 | [0,084; 0,483] | tăng |
| Giá trị của cột thêm vào đó (gộp) | 0,045 | [−0,011; 0,101] | không kết luận được |
| Riêng việc ghép nhãn với giá trị (gộp) | 0,044 | [−0,004; 0,092] | không kết luận được |
| Phần tăng trong nội bộ tổ chức | 0,099 | [0,062; 0,136] | tăng |

- **Ý chính:** khoảng 86% mức tăng của AUC gộp đến từ việc biết tổ chức nào hay có TP. Đó **không phải** là feature hồi phục. Chỉ tỉ lệ TP của 20 ca, không cần mô hình, đã đạt 0,863.
- **Trong nội bộ tổ chức** thì giá trị của cột có giúp, nhưng chưa xếp hạng được cột nào giúp nhiều nhất.
- **Chỉ học từ 20 nhãn của chính nó** gần như ngang mô hình toàn cục khi tính gộp (chênh 0,003 [−0,007; 0,014]) và kém hơn trong nội bộ (0,032 [0,015; 0,048]).
- **Lệch mẫu:** chỉ đo được 460 trên 1.797 tổ chức (26%), là các tổ chức lớn: trung vị 171 ca so với 8. Năm tổ chức giữ 40% số TP.
- **Không trả lời được "cần bao nhiêu nhãn":** k nhỏ cũng là nhãn cũ hơn, mô hình học cả dữ liệu tương lai của tổ chức khác, và giả định có nhãn ngay.
- **Tính lại bằng bản viết thứ hai:** hai lượt trên phần phát triển, 36.450 và 40.216 phép kiểm, 0 chỗ vượt dung sai, có học lại đủ 20 lần bỏ nhóm cho bốn đại lượng chính. Dung sai của từng lượt học tuyến tính đã nới từ 0,01 lên 0,02 sau khi thấy 4 lượt SVM lệch 0,011 đến 0,013 (do bộ giải dừng sớm); số trung bình lệch dưới 0,001. Chi tiết `results/feat3/provenance.json`
- **Codex Astra chấm cả bài: 5/10, Weak Reject** (dưới mốc 6/10). Người chấm khác đợt 4 (Sol, 6/10) nên hai điểm không so trực tiếp được. Đã sửa theo nhận xét, chưa chấm lại. `docs/critiques/feat3-paper-astra.md`

## Đợt 4: feature nào quyết định, và còn quyết định ở tổ chức mới không
Bài đã viết lại quanh câu hỏi này; phần ngưỡng tự đóng của các đợt trước thành một mục riêng và phụ lục. Kế hoạch `configs/feat2_protocol.json`, khóa ở commit `93d998e` trước khi chạy trên 70% tổ chức xác nhận (GUIDE và các tổ chức này đã dùng ở đợt trước, nên không gọi là dữ liệu chưa thấy). Số ở `results/feat2/`. Giải thích và hỏi đáp: `docs/GIAI_THICH/2026-12-26-raid-feature-2.md`.

| Cột (phần AUC trên 0,50, giá trị Shapley) | Đã gặp (hạng có thể) | Tổ chức mới (hạng có thể) | Mất đi |
|---|---|---|---|
| AlertTitle | 0,127 (1–3) | −0,003 [−0,066; 0,061] (1–5) | **0,130** [0,064; 0,195] |
| DetectorId | 0,096 (1–3) | 0,021 [−0,047; 0,088] (1–5) | 0,076 [−0,0004; 0,152] |
| EntityType | 0,086 (1–3) | **0,083** [0,011; 0,154] (1–5) | 0,003 [−0,048; 0,054] |
| Category | 0,047 (4–5) | 0,040 [−0,015; 0,096] (1–5) | 0,007 [−0,039; 0,053] |
| MitreTechniques | 0,023 (4–5) | 0,017 [−0,023; 0,057] (1–5) | 0,006 [−0,020; 0,031] |
| AUC cả 5 cột | 0,879 | 0,658 | 0,221 |

- **Kết luận được:** AlertTitle mất phần đóng góp; EntityType là cột duy nhất có đóng góp chứng minh được ở nơi mới. **Không kết luận được:** 8 trong 10 con số chính, và thứ tự các cột ở nơi mới. Không được nói "thứ hạng đảo ngược".
- **Vì sao:** xáo nhãn trong nội bộ từng tổ chức vẫn cho AUC 0,852 ở nơi đã gặp. Nghĩa là số TP của từng khách hàng đủ để tái tạo 93% phần vượt trên đoán mò.
- **Hướng của giá trị (khám phá):** trong 62 giá trị so được, 9 kéo ra xa TP (rõ nhất là CloudLogonSession, −27 điểm), 0 kéo về TP, 53 lẫn lộn.
- **9 feature dựng lại không cần nhãn:** không thấy lợi ích ở nơi mới khi thêm vào 5 cột (−0,028 [−0,095; 0,039]).
- **Hai bộ có chữ:** ở Rieger-178, giờ và thứ xếp hạng tốt nhất (AUC 0,91), có thể do lịch chạy thử; ở AIT-ADS, rule đạt 1,00 vì nhãn suy ra từ rule.
- **Sửa sau khi khóa, bài đều ghi:** (a) mã đếm hiệu ứng bằng 0 là âm, sửa thì 16 giá trị có hướng còn 9; (b) `past_alerts` thiếu ngăn riêng cho tổ chức chưa có lịch sử, chỉ động tới 0,5% số ca, AUC không đổi (`results/feat2/post_lock.json`).
- **Tính lại bằng bản viết thứ hai:** 24.977 phép kiểm trên tổ chức xác nhận, 0 chỗ lệch. Có tính lại một trong 20 nhóm bỏ-tổ-chức; 19 nhóm kia chỉ kiểm phần cộng gộp. Kết quả từng lượt ở `results/feat2/provenance.json`
- **Codex Sol chấm bản thảo:** lượt 1 5/10 (Weak Reject), lượt 2 sau khi sửa 6/10 (nghiêng về nhận). Các sửa sau lượt 2 chỉ là câu chữ và chưa chấm lại. Chi tiết `docs/critiques/feat2-paper-sol.md`.

## Các đợt trước
**Kết luận của các đợt 1–3 (ngưỡng tự đóng).** Chia ngẫu nhiên theo từng mục làm ngưỡng tự đóng trông an toàn hơn thực tế ở cả ba nguồn: tần suất vượt mức bỏ sót 5% tăng từ 4% lên 39% trên GUIDE, 13% lên 45% trên CredData, 8% lên 23% trên HackerOne khi chuyển sang tổ chức mới. Giả thuyết "do các mục liên quan bị tách" chỉ lặp lại ở CredData, không lặp lại ở HackerOne. Đối chứng xáo trộn cho thấy trên GUIDE và CredData, chỉ cần *cả khối lớn của một tổ chức nằm về một phía* là tần suất đã tăng gần như vậy, không cần liên kết thật. Điều này sửa lại cách giải thích của đợt 1.

Bản thảo: `paper/raid/main.tex` (tiếng Anh, LNCS, ẩn danh).

## Đợt 3: soi feature của GUIDE
Kế hoạch `configs/feat_protocol.json`, khóa ở commit `fc7cac9` trước khi chạy trên 70% tổ chức xác nhận (GUIDE đã mở từ trước, nên không phải đăng ký trước trên dữ liệu mới). Số ở `results/feat/results.json`; tính lại độc lập 0 chỗ lệch. Giải thích và hỏi đáp: `docs/GIAI_THICH/2026-12-26-raid-feature-guide.md`.

| Cột (AUC) | Tổ chức đã gặp | Tổ chức mới | Mất đi | Giá trị thêm ở tổ chức mới, so với chỉ biết có/trống |
|---|---|---|---|---|
| AlertTitle | 0,84 | 0,55 | **0,29** [0,13; 0,46] | 0,05 [−0,09; 0,20] |
| DetectorId | 0,82 | 0,57 | **0,25** [0,04; 0,46] | 0,07 [−0,13; 0,28] |
| EntityType | 0,70 | 0,57 | 0,13 [−0,001; 0,27] | 0,07 [−0,08; 0,22] |
| Category | 0,68 | 0,59 | 0,09 [−0,05; 0,23] | 0,09 [−0,09; 0,28] |
| MitreTechniques | 0,59 | 0,56 | 0,03 [−0,04; 0,10] | 0,05 [−0,14; 0,24] |

- **Cùng đầu vào, khác nhãn:** 5,3% khi so trong cùng tổ chức, 31,6% khi so với tổ chức khác (trên 56% số ca so được cả hai phía).
- **Bỏ detector (phép so ngưỡng duy nhất được kiểm định): không kết luận được.** Vượt ngân sách +0,3 điểm [−10,9; 11,5], đóng ca +1,3 điểm [−1,4; 4,0], AUC +0,006 [−0,019; 0,030].
- **Đủ 18 bộ cột:** tổ chức mới vượt ngân sách ở 22–44% số lần chia, tổ chức cũ cao nhất 8%. Xáo điểm TP giữa các tổ chức thì ở tổ chức mới còn 1–6%.
- **Thêm OrgId:** đóng ca 44% → 69% khi chia ngẫu nhiên, nhưng vẫn khoảng 15% ở tổ chức mới.
- **Phiếu cột:** 24 cột có mã thay ô trống (suy luận từ dữ liệu, tác giả GUIDE không ghi). Mã số xếp theo độ phổ biến.
- **HackerOne:** câu chữ định nghĩa liên kết đã khóa không ghi bộ lọc từ mà mã dùng; bộ lọc đó chỉ đổi nhóm của 16 trong 9.255 báo cáo (`results/linked/h1_definition.json`). Bài đã nói rõ.

## Đợt 2: kiểm định khóa trước trên hai nguồn mới
Giao thức `configs/linked_protocol.json`, khóa ở commit `218dd72` trước khi chấm. Số ở `results/linked/results.json`; tính lại độc lập không lệch chỗ nào.

| Điểm %, trung bình 3 mô hình, khoảng đồng thời 95% | CredData | HackerOne |
|---|---|---|
| Giữ nhóm liên quan − tách từng mục | **+29,9** [13,6; 46,2]: lặp lại | +3,6 [−2,3; 9,4]: không lặp lại |
| Tổ chức mới − giữ nhóm | +2,1 [−2,0; 6,2]: không kết luận được | **+11,4** [6,4; 16,3]: lặp lại, nhưng kém chắc |
| Tổng hai bước (không khóa, khoảng 95% riêng lẻ) | +32,0 [17,6; 46,4] | +14,9 [8,2; 21,6] |

"Kém chắc": sai số tính được (1,8 điểm) nhỏ hơn mức mô phỏng trước khi khóa (3,6 và 4,4). Nếu dùng hai mức đó thì cận dưới là 1,3 hoặc −0,7.

**Đối chứng xáo trộn liên kết trong từng tổ chức, giữ kích cỡ nhóm** (tần suất vượt mức):
| | Liên kết thật | Liên kết giả |
|---|---|---|
| GUIDE (hậu kiểm, `results/orgrisk/scramble.json`) | 30% | 30% |
| CredData | 42% | 41% |
| HackerOne | 13% | 10% |

**Lực kiểm định ghi trước khi chạy** (nếu phụ thuộc giống GUIDE): CredData liên kết 78–95%, HackerOne liên kết 10–32%, hai phép so tổ chức 0% và 5–35%.

**Giới hạn của hai nguồn:**
- Không nguồn nào là cảnh báo SOC đa khách hàng.
- CredData: một chủ repo (`openssl`) giữ 34% số dương, số chủ hiệu dụng khoảng 8. Nhãn T theo quy tắc của nhóm Samsung, README không nói số người chấm hay độ đồng thuận. Trung bình bỏ sót ở chủ mới là 6,6%, vượt mức 5%.
- HackerOne: chỉ gồm báo cáo được công khai, 87% hợp lệ. Mô hình gần như vô dụng (đóng được 4,2%), nên chỉ chứng minh cơ chế thống kê. Văn bản có thể đã sửa trước khi công khai.
- Giao thức đã khóa ghi "không ghi bí mật nào ra đĩa" là sai: bước tải có lưu file gốc trong thư mục tạm. Bài đã nói rõ.
- Script tải của CredData chỉ xáo giá trị của dòng nhãn T, nên dữ liệu nó sinh ra làm lộ nhãn. Tôi không dùng script đó, mà đọc dòng gốc.

**Dữ liệu mới có giúp bài không?** Có, nhưng chưa đủ để đổi hạng.
- Được: có kiểm định khóa trước cho đúng đại lượng của tiêu đề, và phát hiện rồi sửa được một cách giải thích sai.
- Không được: bằng chứng về chuyển giao giữa các khách hàng SOC vẫn chỉ từ GUIDE, và hai giả thuyết không cùng lặp lại trên một nguồn.

## Đợt 1: GUIDE
### Số chính (mức 5%, RCPS theo TP, trung bình 3 mô hình)
| Phép đo | Cùng tổ chức | Tổ chức mới | Nguồn |
|---|---|---|---|
| Bỏ sót TP trung bình | 4,1% | 4,8% | `results.json` (200 lần chia) |
| Lần chia vượt 5% | 4% | 39% | như trên, mô tả, ngoài nhóm kiểm định |
| Như trên, 100 lần chia đầu | 5% | 38% | `checks.json`, hậu kiểm |
| Như trên, giữ nhóm dùng chung alert về một phía | **30%** | 38% (không đổi) | `checks.json`, hậu kiểm |
| Incident được đóng | 14,3% | 14,8% | `results.json`; chia ngẫu nhiên cho 43,6% |

Rủi ro biết chính xác (`group_audit.json`, hậu kiểm):
| Đơn vị lấy mẫu | Vượt 5% | Độ lệch chuẩn của rủi ro |
|---|---|---|
| TP đơn lẻ | 2% | 0,1 điểm |
| Nhóm dùng chung alert | 28% | 1,0 điểm |
| Tổ chức | 39% | 2,4 điểm |

- **Mệnh đề 1:** ở cỡ GUIDE (509 tổ chức hiệu chỉnh, lớn nhất 12.887 TP), quy tắc hợp lệ theo TP cho mọi hỗn hợp tổ chức cỡ đó chỉ chọn được ngưỡng ở nhiều nhất 12,2% số lần hiệu chỉnh.
- **Cách sửa (không thấy lợi ích rõ; trên phần phát triển là 7,9% xuống 3,4%):** bỏ sót 4,9% so với 5,4% của baseline; vượt mức 44% so với 41% số lần chia. Chỉ XGB bỏ sót ít hơn.

### Nhóm kiểm định chính
| Đại lượng (điểm %) | SVM | LR | XGB |
|---|---|---|---|
| P1: bỏ sót, tổ chức mới − cùng tổ chức | 0,5 [-1,4; 2,5] | 0,6 [-1,3; 2,5] | 1,0 [-1,8; 3,8] |
| P3: bỏ sót, cách sửa − baseline | 0,3 [-3,1; 3,7] | 0,1 [-3,1; 3,3] | -1,8 [-9,1; 5,4] |
| P4: tỉ lệ đóng, cách sửa − baseline | 0,8 [-4,2; 5,7] | 0,6 [-3,8; 4,9] | -0,3 [-8,8; 8,2] |
| P5: bỏ sót của cách sửa | 5,1 [0,3; 10,0] | 5,1 [0,0; 10,2] | 4,4 [0,0; 8,8] |

Khoảng tin cậy đồng thời 95%. **Không kết luận được:** mọi khoảng của P1, P3, P4 đều chứa 0, và mọi cận trên của P5 đều vượt 5%. Tức là chưa chứng minh được trung bình có đổi hay không, cũng chưa chứng minh được cách sửa có ích hay vô ích.
Chênh lệch tần suất vượt mức khoảng 34–36 điểm, khoảng tin cậy từng mô hình đều trên 0 (thấp nhất 14), nhưng chỉ mang tính chỉ dẫn vì nằm ngoài nhóm kiểm định.

### LLM (phụ)
`qwen3:8b` chạy cục bộ, 600 mô tả phổ biến nhất, phủ 82% incident. AUC 0,44, kém hơn ngẫu nhiên, nên không dùng để đóng ca được (GUIDE che tên detector và tiêu đề alert). Khoảng cách vẫn lặp lại: vượt mức 2% ở cùng tổ chức, 41% ở tổ chức mới. Nguồn `llm.json`.

## Đạt chuẩn nộp chưa?
**Chưa.** Bản đợt 6 được Codex Astra chấm 5/10 (Weak Reject). Trước đó Codex Sol chấm bản đợt 4 5/10, rồi 6/10 sau khi sửa. Mới có một bên review bản thảo (Cursor hết hạn mức tuần), và đây là điểm của model, không phải của hội đồng.

Còn thiếu:
1. Dữ liệu SOC có nhiều khách hàng ngoài GUIDE. Đây là điểm yếu lớn nhất, và không tìm được bộ công khai nào.
2. Tính mới bị chấm 2/4: cái mới là thiết kế so sánh, không phải phương pháp.
3. 8 trong 10 con số chính không kết luận được, vì ít tổ chức giữ phần lớn TP.
4. Nhãn của mọi nguồn do người khác gán, nhóm không kiểm lại.
5. Tác giả tự điền: tên, đơn vị, tài trợ, xung đột lợi ích, khai báo dùng AI.

Độ dài (đợt 6): thân bài 12 trang, cả phụ lục 15 trang, tài liệu bổ sung 30 trang.

*Đề xuất:* vẫn nhắm Computers & Security; RAID 2027 là lựa chọn thử nếu kịp hạn (câu 16 trong `docs/CAU_HOI.md`).

## Tái tạo
Lệnh ở `docs/GIAI_THICH/2026-12-25-raid-paper.md`. Dữ liệu trung gian trong `data/interim/orgrisk/` không commit; chạy lại từ đầu mất khoảng 3 giờ, chưa kể LLM khoảng 1 giờ.

Đợt 2: lệnh ở `docs/GIAI_THICH/2026-12-25-raid-kiem-dinh-lai.md`, mất khoảng 2,5 giờ với 3 tiến trình.

Đợt 4: lệnh ở `docs/GIAI_THICH/2026-12-26-raid-feature-2.md`, chạy lại từ đầu khoảng 75 phút, mọi lượt có trần RAM chung 5,8 GB.
