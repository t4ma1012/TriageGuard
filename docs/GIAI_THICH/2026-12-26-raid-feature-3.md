# RAID đợt 5: vài nhãn đầu tiên của một tổ chức mới giúp được gì — 2026-12-26

## Tóm tắt (3 dòng)
- Đã làm: đo xem khi một khách hàng mới đã có k ca được chấm (k = 0, 5, 10, 20, 50) thì xếp hạng các ca sau của họ tốt lên bao nhiêu, và phần nào chỉ là do biết khách đó hay có TP.
- Kết quả (**chưa xác nhận**, chỉ trên 30% tổ chức phát triển): AUC gộp tăng từ 0,602 lên 0,931 ở k = 20, nhưng khoảng 86% mức tăng là nhờ biết số TP. Trong nội bộ từng tổ chức, AUC tăng ít hơn: 0,685 lên 0,783. Nguồn: `results/feat3/dev.json`.
- Bạn cần làm: trả lời câu 21 trong `docs/CAU_HOI.md` (dừng, hay cho chạy 70% tổ chức xác nhận), và điền các chỗ trống ở câu 23.

## Hiểu nhanh trong 5 phút
Đợt 4 cho thấy mô hình kém đi khi gặp khách hàng lạ. Đợt 5 hỏi tiếp: nếu khách đó đã chấm vài ca thì sao?

Có hai cách để điểm tăng, và rất dễ nhầm:
1. **Biết khách này hay có TP.** Ví dụ khách A có 90% TP, khách B có 5%. Cứ xếp mọi ca của A lên trên B là AUC gộp đã cao, dù chưa phân biệt được ca nào trong A là TP.
2. **Biết giá trị nào của cột là TP ở khách này.** Ví dụ ở khách A, ca có Mailbox hay là TP. Đây mới là feature dùng lại được.

AUC gộp trộn cả hai. AUC trong nội bộ từng tổ chức chỉ đo cách 2. Vì vậy phải báo cả hai số.

### Bảng số chính (k = 20)
| Câu hỏi | Số | Khoảng đồng thời 95% | Kết luận trên phần phát triển |
|---|---|---|---|
| Chỉnh theo số TP giúp AUC gộp bao nhiêu? | +0,284 | [0,084; 0,483] | có tăng |
| Giá trị của cột thêm được bao nhiêu nữa? | +0,045 | [−0,011; 0,101] | không kết luận được |
| Riêng việc biết đúng ca nào là TP thêm bao nhiêu? | +0,044 | [−0,004; 0,092] | không kết luận được |
| AUC trong nội bộ tổ chức tăng bao nhiêu? | +0,099 | [0,062; 0,136] | có tăng |

### Một ví dụ cụ thể
Một tổ chức trong phần phát triển, chọn theo luật (mức tăng gần trung bình nhất, trong số có 5 đến 15 TP ở 20 ca đầu), với một lần chia và mô hình LR. Chạy lại bằng `scripts/feat3_example.py`.
- 20 ca đầu: 10 ca là TP. Trong đó 15 ca có Mailbox thì 9 là TP; 5 ca không có Mailbox thì chỉ 1.
- 31 ca về sau: 9 TP, 22 ca khác. 10 ca có Mailbox thì một nửa là TP, trong khi tính chung cả 31 ca là 29%.
- AUC trong nội bộ tổ chức này tăng từ 0,73 lên 0,84.
- Biết "10 trên 20 là TP" không đổi được thứ tự giữa 31 ca đó. Chỉ thông tin kiểu "có Mailbox thì hay là TP" mới đổi được.
- Không phải nơi nào cũng tốt lên: trong 118 tổ chức đủ số ca ở lần chia này, 23% bị kém đi.

## Đã làm gì, từng bước
1. Tìm bài liên quan (`docs/RAID_NOVELTY.md`) — Claude.
2. Đếm và mô phỏng độ rộng trên phần phát triển — Claude.
3. Viết nháp giao thức, Codex Astra phản biện 12 ý, nhận cả 12, chạy lại — Claude + Codex.
4. Đặt cổng: cả bốn đại lượng phải có nửa khoảng dự kiến ≤ 0,05. Ba đạt, một trượt (0,130). **Dừng**, không khóa giao thức, không chạy phần xác nhận.
5. Tính lại mọi số bằng bản viết thứ hai: 0 chỗ vượt dung sai.
6. Thêm mục 6 vào bài, rút các mục khác. Codex Astra phản biện kết quả và chấm bài: 5/10.

## Vì sao làm vậy
- **Vì sao dừng dù hiệu ứng lớn?** Cổng đặt trước khi có khoảng tin cậy. Nới sau khi thấy số là chọn luật theo kết quả, và brief cấm.
- **Vì sao cùng một tập kiểm tra cho mọi k?** Nếu không, k lớn sẽ được chấm trên ca khác và không so được.
- **Vì sao có đối chứng "chỉ biết số TP"?** Không có nó, ta sẽ tưởng feature đã hồi phục.

## Thầy có thể hỏi gì
**Vậy tổ chức mới cần bao nhiêu nhãn?** Nghiên cứu này không trả lời được. Nó chỉ cho đường cong: phần lớn mức tăng của AUC gộp đã có ở k = 5. Chưa có tiêu chuẩn "đủ", và k nhỏ ở đây cũng có nghĩa là nhãn cũ hơn.

**0,931 là cao, sao không khoe?** Vì chỉ dùng tỉ lệ TP của 20 ca, không cần mô hình, đã được 0,863. Trong nội bộ tổ chức chỉ là 0,783.

**Cột nào hữu ích trở lại?** Chưa nói được. Trong nội bộ, ước lượng cao nhất là DetectorId (0,027), Category (0,023), EntityType (0,022), AlertTitle (0,019), nhưng cột nào cũng còn có thể đứng từ hạng 1 đến 5.

**Có cần mô hình học từ khách khác không?** Tính gộp thì gần như không thấy lợi (0,003). Trong nội bộ thì có lợi một ít (0,032 [0,015; 0,048], khoảng từng điểm).

**Số này áp dụng cho khách hàng nhỏ không?** Không. Chỉ đo được 26% tổ chức, đều là nơi có trên 50 ca.

**Có rò rỉ nhãn không?** Ca kiểm tra bắt đầu sau ca thứ 50 hơn một giờ và không chung alert với 50 ca đầu; bản viết thứ hai đã kiểm lại. Nhưng mô hình chung có học dữ liệu về sau của tổ chức khác, nên đây là so sánh hồi cứu.

**Sao không gọi là đã xác nhận?** Phần xác nhận chưa chạy. Cả cách chỉnh cũng được chọn trên chính các tổ chức này, nên số có thể lạc quan; chưa đo lạc quan bao nhiêu.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| `docs/CAU_HOI.md` | câu 20 đến 23 | ngay, cần bạn quyết |
| `paper/raid/sections/labels.tex` | mục 6 mới của bài | khi đọc bài |
| `docs/critiques/feat3-*.md` | ba lượt phản biện và trả lời | khi muốn biết điểm yếu |
| `configs/feat3_protocol_draft.json` | giao thức nháp, CHƯA khóa | nếu muốn chạy tiếp |
| `src/feat3*.py`, `scripts/recheck_feat3.py` | mã và bản tính lại | khi sửa mã |

## Tự kiểm tra lại
```bash
/home/t4ma/projects/PPHM/.venv/bin/python -m pytest -q tests/test_feat3.py
data/interim/feat3/run.sh -W ignore scripts/recheck_feat3.py dev
```
Kết quả mong đợi: 8 test đạt; dòng cuối `36450 checks, 0 beyond tolerance` (khoảng 10 phút).

## Thuật ngữ
- AUC: xác suất một ca TP được xếp trên một ca không phải TP. 0,5 là đoán mò.
- AUC gộp / nội bộ: so mọi ca của mọi tổ chức với nhau / chỉ so trong từng tổ chức rồi lấy trung bình.
- Hệ số chặn: một số cộng thêm cho mọi ca của một tổ chức; không đổi thứ tự bên trong tổ chức đó.
- Khoảng đồng thời: khoảng rộng hơn, để cả bốn kết luận cùng đúng với độ tin cậy 95%.
- Cổng khả thi: điều kiện đặt trước để quyết định có đáng chạy phần xác nhận không.

## Còn thiếu / rủi ro
- Mục 6 của bài chỉ là thăm dò. GUIDE vẫn là nguồn nhiều tổ chức duy nhất.
- Bài 5/10 theo Astra; bản sau khi sửa chưa được chấm lại. Bài còn dài (41 trang kể cả phụ lục).
- GUIDE không ghi lúc nào có nhãn, nên giả định "có nhãn ngay" không kiểm được.

## Câu hỏi cho bạn
- `docs/CAU_HOI.md`, câu 20 đến 23.
