# RAID: tổng kết cả bài (sau đợt 8) — 2026-12-26

**Một câu:** ở khách hàng mới, xếp hạng cảnh báo trong nội bộ yếu đi (AUC 0,724 → 0,647), AlertTitle và DetectorId mất nhiều nhất. Bài mới có một bộ dữ liệu nhiều khách hàng (GUIDE), và trọng tâm này được chọn sau khi thấy số.

**Hai cách đo.** AUC *gộp* so mọi ca của mọi tổ chức. AUC *nội bộ* chỉ so các ca trong cùng một tổ chức, rồi mỗi tổ chức một phiếu.

## Kết luận được
| Điều | Số | Mức chắc |
|---|---|---|
| Tính gộp, AlertTitle mất phần đóng góp ở tổ chức mới | mất 0,130 [0,064; 0,195] | Kiểm định chính, khóa trước |
| Tính gộp, EntityType có đóng góp ở tổ chức mới | 0,083 [0,011; 0,154] | Kiểm định chính, khóa trước |
| Nội bộ, AlertTitle và DetectorId mất một phần | 0,046 và 0,023, khoảng không chứa 0 | Đại lượng phụ, khoảng từng điểm |
| AUC gộp cao chưa chứng tỏ biết xếp ca trong một khách | xáo nhãn trong từng tổ chức vẫn đạt 0,852, so với 0,879 | Đối chứng khóa trước, ở nơi đã gặp |
| Ở nơi đã gặp, số gộp cho Title và Detector nhiều hơn số nội bộ | nội bộ trừ gộp −0,086 [−0,118; −0,055]; phần phát triển −0,097 [−0,155; −0,038] | Mô tả, tính sau |

## Chưa kết luận được
- **Ở tổ chức mới, hai cách đo có khác nhau không.** Nội bộ trừ gộp cho Title là 0,032 [−0,015; 0,079], cho cả hai cột là 0,050 [−0,006; 0,107]. Phần phát triển cũng không lặp lại mẫu hình này: chênh ích lợi năm trừ ba cột là 0,001, so với 0,035 ở phần xác nhận.
- **Cột nào tốt nhất ở tổ chức mới.** 8 trong 10 đại lượng chính không ngã ngũ.
- **Độ hiếm có giúp mô hình không, khi thông tin ngang nhau.** Precision@10 từ 0,576 lên 0,626, thêm 0,050 [−0,009; 0,108]. Nếu được đếm cả ca cũ của chính tổ chức thì thêm 0,082 [0,020; 0,145], nhưng hiệu chỉnh cho năm phép so thì khoảng lại chứa 0. Đây là thăm dò trên 154 hàng đợi.
- **Tổ chức ít TP.** AUC nội bộ chỉ đo được ở 20% tổ chức, tuy nhóm này giữ 91% số TP.
- **Có đúng ngoài GUIDE không.** Chưa có bộ thứ hai để thử.

## Thầy có thể hỏi
- **Vậy đóng góp là gì, nếu ở nơi mới hai cách đo chưa khác nhau rõ?** Là phép đo cùng một ca ở hai điều kiện đã gặp và mới, cùng đối chứng xáo nhãn. Bài không còn nói số gộp "che mất" ích lợi của Title ở nơi mới.
- **Một khoảng chứa 0, một khoảng không, sao chưa đủ để nói khác nhau?** Phải tính khoảng cho chính hiệu của hai số. Đợt 8 đã làm, và khoảng đó chứa 0.
- **Vì sao không có khoảng cho từng bước B→C, C→D?** 20 lượt bỏ nhóm chỉ lưu hai đầu A và D. Muốn có thì phải học lại trên phần xác nhận, nên tôi không làm.
- **0,647 dùng được chưa?** Đó là mức yếu: 0,5 là đoán bừa. Xáo nhãn vẫn còn 0,608.
- **Sao không dùng luôn quy tắc hiếm?** Nó đạt 0,713, cao hơn mọi mô hình đã thử. Nhưng nhãn và quy tắc do cùng một nhóm làm, và chỉ biết các tổ chức khác thì nó còn 0,651.
- **Mã lạ xử lý thế nào?** Mã chưa từng thấy được coi là hiếm nhất. Khi học, ca của một tổ chức không được đếm chính tổ chức đó, để lúc học và lúc chấm cùng một nghĩa.
- **Có mở 345 hàng đợi còn lại không?** Không. Cổng đặt trước đã trượt.

**Astra chấm:** 5,5/10 cho RAID (Weak Reject), 6,5/10 cho Computers & Security (Major Revision). Bản sửa sau đó chưa chấm lại.

## Tự kiểm tra và đọc thêm
```bash
export PYTHONPATH=.
for x in gap models; do data/interim/feat4/run.sh -m scripts.recheck_feat5 $x; done
```
Kết quả mong đợi: mỗi lệnh kết thúc bằng `beyond tolerance: 0 []`, tổng cộng khoảng một phút.

Số: `results/feat2/results.json`, `results/feat5/gap.json`, `results/feat5/rarity.json`. Bài: `paper/raid/main.pdf`. Từng đợt: `docs/RAID_KET_QUA.md`. Việc chờ bạn: `docs/CAU_HOI.md`.
