# RAID đợt 6: cắt gọn bài quanh việc xếp hạng trong một tổ chức — 2026-12-26

## Tóm tắt (3 dòng)
- Đã làm: viết lại bài còn 15 trang (thân bài 12), chuyển phần còn lại sang tài liệu bổ sung 30 trang, không bỏ nội dung nào.
- Kết quả: AUC trong nội bộ tổ chức giảm từ 0,724 ở nơi đã gặp xuống 0,647 ở nơi mới; AlertTitle và DetectorId mất nhiều nhất (`results/feat2/results.json`). Astra vẫn chấm **5/10, Weak Reject**.
- Bạn cần làm: trả lời câu 24 đến 27 trong `docs/CAU_HOI.md`.

## Hiểu nhanh
Người trực SOC chỉ xếp hạng cảnh báo của một khách hàng. AUC gộp lại so cả ca của khách A với ca của khách B. Khách A có 90% TP, khách B có 5%, thì chỉ cần nhận ra khách là AUC gộp đã cao, dù không biết trong A nên mở ca nào trước.

Bằng chứng: xáo nhãn trong từng tổ chức, tức là chỉ giữ lại số TP của họ, mà AUC gộp vẫn 0,852 thay vì 0,879. Vì vậy bài chuyển sang AUC nội bộ: chỉ so các ca trong cùng một tổ chức, rồi lấy trung bình.

## Đã làm gì, từng bước
1. Tạo nhánh `raid-draft-dot5` giữ bản cũ — Claude.
2. Lập dàn ý `docs/RAID_DAN_Y_6.md`, viết lại thân bài, tách tài liệu bổ sung — Claude.
3. Tính lại mọi số mới bằng bản viết thứ hai: 355 phép kiểm, 0 chỗ vượt dung sai — Claude.
4. Chấm bản đã cắt trong thư mục sạch — Codex Astra (hai lượt vì lỡ chạy trùng, đều 5/10).
5. Sửa theo nhận xét, thêm phép tính trên phần phát triển — Claude.

## Vì sao làm vậy
- **Vì sao phải nói "chọn sau khi thấy số"?** AUC nội bộ vốn là đại lượng phụ. Đưa nó lên làm trục mà không nói thì người đọc sẽ tưởng đó là kiểm định đã định trước.
- **Vì sao không tính thêm trên phần xác nhận?** Brief cấm. Số nào thiếu thì ghi vào câu 25.

## Thầy có thể hỏi gì
**Vậy cột nào tốt nhất ở khách hàng mới?** Chưa kiểm định. DetectorId có ước lượng cao nhất (0,039), nhưng mô hình cây lại xếp EntityType đầu.

**Bỏ AlertTitle được không?** Bỏ riêng nó chỉ giảm 0,002 vì DetectorId nói gần cùng một điều. Bỏ cả hai thì giảm 0,031.

**0,647 có tốt không?** Không, đó là mức yếu: 0,5 là đoán mò.

**Kết quả có đúng cho mọi khách hàng không?** Không. Chỉ đo được ở 20% tổ chức, là nơi có ít nhất 5 ca TP và 5 ca khác.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| `paper/raid/main.pdf` | bản đã cắt | ngay |
| `paper/raid/supplement.pdf` | phần chuyển ra | khi cần chi tiết |
| `docs/critiques/feat4-paper-astra.md` | hai lượt chấm và trả lời | khi muốn biết điểm yếu |
| `scripts/feat2_inside.py`, `scripts/raid_tables_inside.py`, `scripts/recheck_inside.py` | số mới, bảng, bản tính lại | khi sửa mã |

## Tự kiểm tra lại
```bash
paper/raid/build.sh
PYTHONPATH=. OMP_NUM_THREADS=1 /home/t4ma/projects/PPHM/.venv/bin/python -W ignore scripts/recheck_inside.py control
```
Kết quả mong đợi: 15 và 30 trang, không có dòng `undefined`; dòng cuối `355 checks, 0 beyond tolerance` (dưới một phút).

## Thuật ngữ
- AUC gộp / nội bộ: so mọi ca của mọi tổ chức / chỉ so trong cùng một tổ chức rồi lấy trung bình.
- Phần đóng góp (Shapley): AUC tăng trung bình bao nhiêu khi thêm cột đó vào các cột khác.
- Khoảng từng điểm: khoảng tin cậy cho riêng một số, chưa trừ hao việc xem nhiều số cùng lúc.

## Còn thiếu / rủi ro
- Trọng tâm chưa được xác nhận trên tổ chức mới nào; GUIDE vẫn là nguồn nhiều khách hàng duy nhất.
- Bản sau khi sửa chưa được chấm lại.
- Số gộp không ổn định giữa hai phần dữ liệu; bài đã ghi.
