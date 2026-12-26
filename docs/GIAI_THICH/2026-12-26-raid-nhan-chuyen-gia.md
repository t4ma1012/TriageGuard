# RAID đợt 7: cột nào đưa đúng ca chuyên gia muốn xem lên đầu — 2026-12-26

## Tóm tắt (3 dòng)
- Đã làm: thử nhãn ưu tiên của chuyên gia trên 154 hàng đợi phát triển (việc A) và tính thêm bốn số mô tả trên phần xác nhận (việc B).
- Kết quả: việc A **dừng ở cổng đặt trước**, nên mới chỉ là thăm dò. Mô hình học nhãn TP tìm được 1,5 trên 10 ca chuyên gia chọn, mô hình học nhãn chuyên gia khoảng 6 trên 10. Quy tắc "detector và kỹ thuật hiếm" được 7 trên 10, nhưng chỉ 5,5 đến 6,5 khi không được xem ca của chính tổ chức đó. Số ở `results/feat4/dev.json`, `results/feat4/matched.json`, `results/feat2/added.json`.
- Bạn cần làm: quyết câu 28 trong `docs/CAU_HOI.md`.

## Ví dụ một hàng đợi
Tổ chức số 374 trong GUIDE_Test có 147 ca, 99 ca được khách hàng chấm TP. Tôi chọn nó vì nó gần mức trung bình nhất trong các hàng đợi 100–250 ca, không phải vì đẹp. Người trực chỉ mở được 10 ca:

| Cách xếp | Số ca trùng với 10 ca chuyên gia chọn |
|---|---:|
| Bốc bừa | 0,7 |
| Mô hình học nhãn TP của khách hàng khác | 1,0 |
| Mô hình học nhãn chuyên gia ở tổ chức khác | 5,6 |
| Quy tắc hiếm, không cần nhãn | 6,0 |

Trong 10 ca chuyên gia chọn, chỉ 3 ca là TP, dù cả hàng đợi có tới hai phần ba là TP. Vậy "nên mở trước" và "là TP" là hai chuyện khác nhau.

**Precision@10** là phần trùng đó chia cho 10, rồi lấy trung bình mọi hàng đợi, mỗi hàng đợi một phiếu. Điểm bằng nhau thì coi như xếp ngẫu nhiên trong nhóm bằng nhau. Các số lẻ trong bảng là trung bình của ba mô hình.

## Đã làm gì, từng bước
1. **Khóa cổng dừng và danh sách số việc B** trước khi tính (commit `e3ecb74`).
2. **Kiểm tệp nhãn, chỉ đếm:** 9.980 ca đều có trong GUIDE_Test, không ca nào ở GUIDE_Train. Lọc "ít nhất 50 ca và 10 detector" ra đúng 499 tổ chức của tác giả: 154 phát triển, 345 xác nhận.
3. **Đọc tiêu chí chấm:** gồm độ gấp, tác hại, dấu hiệu đang bị chiếm quyền, phạm vi, tài sản nhạy cảm. Không nhắc thẳng detector hay kỹ thuật.
4. **Chạy trên 154 hàng đợi.** Tổ chức được chấm không bao giờ nằm trong phần học.
5. **Tính cổng:** nửa khoảng dự kiến 0,056, mức cho phép 0,05. Trượt, nên dừng. Nhãn chuyên gia của 345 tổ chức chưa từng được so với cột hay điểm nào.
6. **Việc B, bản tính lại độc lập, đưa vào bài, Astra chấm.**

## Kết quả việc A (thăm dò, trung bình 154 hàng đợi)
| Cách xếp | P@5 | P@10 | P@20 | 10% đầu hàng đợi |
|---|---:|---:|---:|---:|
| Đoán bừa | 0,035 | 0,071 | 0,142 | 0,103 |
| Quy tắc hiếm (detector + kỹ thuật) | 0,707 | 0,713 | 0,726 | 0,787 |
| Quy tắc hiếm, chỉ biết các tổ chức học | 0,565–0,641 | 0,546–0,645 | 0,547–0,678 | chưa tính |
| Học nhãn chuyên gia: chỉ EntityType | 0,316 | 0,379 | 0,443 | 0,467 |
| Học nhãn chuyên gia: ba cột | 0,492 | 0,547 | 0,600 | 0,634 |
| Học nhãn chuyên gia: năm cột | 0,505 | 0,576 | 0,629 | 0,696 |
| Học nhãn TP: ba cột | 0,133 | 0,153 | 0,205 | 0,202 |
| Học nhãn TP: năm cột | 0,135 | 0,148 | 0,193 | 0,189 |

- **AlertTitle và DetectorId có giúp ở tổ chức mới không?** Chưa kết luận được: +0,029 [−0,030; 0,088]. 58% hàng đợi được lợi, 38% bị thiệt.
- **Phần của từng cột khi học nhãn chuyên gia** (Shapley trên P@10): Category 0,141, MitreTechniques 0,126, EntityType 0,100, DetectorId 0,081, AlertTitle 0,056.
- **Quy tắc hiếm có thắng thật không?** Chỉ khi nó được đếm cả các ca chưa có nhãn của chính tổ chức đang xét. Cho nó biết đúng bằng mô hình thì hai bên ngang nhau: 0,546 nếu bỏ mã lạ, 0,645 nếu coi mã lạ là hiếm nhất, mô hình 0,576. Tôi làm phép kiểm này sau khi Astra chỉ ra so sánh chưa công bằng.
- **Mã lạ quan trọng:** 42% ca chuyên gia chọn chỉ có detector mà mô hình chưa học được, ở các ca còn lại là 10%.

## Kết quả việc B (phần xác nhận, mô tả thêm sau khi đã thấy kết quả)
| Cách lấy trung bình, tổ chức mới | AUC năm cột | Thêm được nhờ Title và Detector |
|---|---:|---:|
| A. Mọi tổ chức, mọi cặp ca | 0,658 | −0,004 |
| B. Chỉ tổ chức đủ điều kiện, mọi cặp | 0,628 | −0,002 |
| C. Như B, chỉ cặp cùng tổ chức | 0,626 | 0,048 |
| D. Như C, mỗi tổ chức một phiếu | 0,647 | 0,031 [0,001; 0,061] |

- Từ A sang B gần như không đổi, từ B sang C mới đổi. Trên phần xác nhận, việc so ca giữa hai tổ chức khác nhau làm ích lợi của hai cột biến mất.
- **Nhưng phần phát triển không lặp lại điều đó:** ở đó cách A đã cho +0,042. Vì vậy đừng nói đây là quy luật chung.
- 20% tổ chức đủ điều kiện chứa 91% số ca TP.
- **Bất lợi:** xáo nhãn trong từng tổ chức mà AUC nội bộ ở nơi mới vẫn 0,608 (nhãn thật 0,647). Khoảng ba phần tư mức hơn đoán bừa không cần biết ca nào là TP.
- Chia theo thời gian (phần phát triển): AUC nội bộ ở nơi mới 0,658, hai cột thêm 0,039. Gần giống cách chia chính.

## Câu thầy có thể hỏi
- **Sao không chạy 345 tổ chức còn lại?** Vì cổng đặt trước đã trượt. Nới sau khi thấy số thì cổng không còn ý nghĩa.
- **Vì sao khoảng rộng vậy?** Phần lớn do chỉ có 154 hàng đợi để học. 83% phương sai đến từ đó. Thêm hàng đợi để chấm cũng không đủ: nửa khoảng vẫn khoảng 0,054.
- **Quy tắc hiếm có thật sự giỏi không?** Chưa chắc. Nhãn và quy tắc do cùng một nhóm Microsoft làm, nên cách chấm có thể vốn nghiêng về ca hiếm. Và khi hai bên biết như nhau thì nó không hơn rõ mô hình.
- **Có khớp số của tác giả không?** Khớp 499 hàng đợi. Không khớp hai số: đoán bừa của họ là 0,109, của tôi 0,073 trên cả 499 hàng đợi; BM25 của họ 0,963, bản dựng lại của tôi khoảng 0,71. Tôi chưa biết vì sao; có thể tập ca trong hàng đợi của họ khác.
- **Đây có phải bộ dữ liệu thứ hai không?** Không. Vẫn là GUIDE, tổ chức và cột đã dùng nhiều lần; chỉ nhãn đầu ra là mới.

## File thay đổi
| File | Là gì | Khi nào cần đọc |
|---|---|---|
| `configs/feat4_gate.json`, `configs/feat4_protocol_draft.json` | Cổng dừng, bản nháp chưa khóa | Khi quyết câu 28 |
| `src/feat4.py`, `src/feat4_report.py` | Mã việc A | Khi muốn sửa cách đo |
| `scripts/feat2_added.py` | Mã việc B | Khi hỏi về bốn số |
| `scripts/feat4_matched.py` | Phép kiểm quy tắc hiếm với thông tin ngang nhau | Khi hỏi về quy tắc hiếm |
| `docs/critiques/feat5-paper-astra.md` | Astra chấm, kèm trả lời | Trước khi sửa tiếp |
| `paper/raid/sections/experts.tex` | Mục mới trong bài | Trước khi nộp |

## Tự kiểm tra lại
```bash
export PYTHONPATH=.
for x in gate rule models added; do data/interim/feat4/run.sh -m scripts.recheck_feat4 $x; done
```
Kết quả mong đợi: mỗi lệnh kết thúc bằng `beyond tolerance: 0 []`.

## Còn thiếu / rủi ro
- Việc A chưa có xác nhận. Bản nháp giao thức không qua Astra phản biện riêng, vì đã dừng trước bước khóa; Astra chỉ đọc nó khi chấm bài.
