# RAID-paper: kết quả (2026-12-25)

**Kết luận.** Ngưỡng tự đóng hiệu chỉnh ở mức bỏ sót 5% giữ gần đúng *trung bình* khi mang sang tổ chức mới, nhưng *tần suất vượt mức* tăng mạnh. Phần lớn chênh lệch tần suất biến mất khi giữ các incident dùng chung alert về một phía (so sánh mô tả, hậu kiểm). Lấy mẫu theo tổ chức cho độ phân tán gấp hơn hai lần lấy mẫu theo nhóm alert. Khoảng tin cậy của nhóm kiểm định chính quá rộng để kết luận về trung bình hay về cách sửa.

Bản thảo: `paper/raid/main.tex` (tiếng Anh, LNCS, ẩn danh).

## Số chính (mức 5%, RCPS theo TP, trung bình 3 mô hình)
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

## Nhóm kiểm định chính
| Đại lượng (điểm %) | SVM | LR | XGB |
|---|---|---|---|
| P1: bỏ sót, tổ chức mới − cùng tổ chức | 0,5 [-1,4; 2,5] | 0,6 [-1,3; 2,5] | 1,0 [-1,8; 3,8] |
| P3: bỏ sót, cách sửa − baseline | 0,3 [-3,1; 3,7] | 0,1 [-3,1; 3,3] | -1,8 [-9,1; 5,4] |
| P4: tỉ lệ đóng, cách sửa − baseline | 0,8 [-4,2; 5,7] | 0,6 [-3,8; 4,9] | -0,3 [-8,8; 8,2] |
| P5: bỏ sót của cách sửa | 5,1 [0,3; 10,0] | 5,1 [0,0; 10,2] | 4,4 [0,0; 8,8] |

Khoảng tin cậy đồng thời 95%. **Không kết luận được:** mọi khoảng của P1, P3, P4 đều chứa 0, và mọi cận trên của P5 đều vượt 5%. Tức là chưa chứng minh được trung bình có đổi hay không, cũng chưa chứng minh được cách sửa có ích hay vô ích.
Chênh lệch tần suất vượt mức khoảng 34–36 điểm, khoảng tin cậy từng mô hình đều trên 0 (thấp nhất 14), nhưng chỉ mang tính chỉ dẫn vì nằm ngoài nhóm kiểm định.

## LLM (phụ)
`qwen3:8b` chạy cục bộ, 600 mô tả phổ biến nhất, phủ 82% incident. AUC 0,44, kém hơn ngẫu nhiên, nên không dùng để đóng ca được (GUIDE che tên detector và tiêu đề alert). Khoảng cách vẫn lặp lại: vượt mức 2% ở cùng tổ chức, 41% ở tổ chức mới. Nguồn `llm.json`.

## Đạt chuẩn nộp chưa?
**Chưa.** Bản thảo đầy đủ, biên dịch được, và script tính lại độc lập khớp mọi số đã kiểm. Nhưng Cursor chấm vòng hai 4/10 (trước lần sửa cuối, chưa chấm lại). Còn thiếu:
1. Nhóm kiểm định chính không kết luận được, kết quả nổi bật nhất (tần suất, nhóm dùng chung alert) là mô tả hoặc hậu kiểm. Đây là điểm yếu lớn nhất.
2. Không có nguồn thứ hai có mã tổ chức. SecAlertBench và AIT-ADS chỉ là tham khảo.
3. Nhãn là của khách hàng, nhóm không kiểm lại.
4. Tác giả phải tự điền: tên, đơn vị, tài trợ, xung đột lợi ích, khai báo dùng AI.
5. RAID 2027 chưa công bố hạn và quy định, cần kiểm lại số trang.

*Đề xuất:* không tuyên bố mạnh hơn hiện tại. Muốn tăng cơ hội ở hạng A thì cần một bộ dữ liệu có mã tổ chức để kiểm định trước giả thuyết "nhóm dùng chung alert". Nếu không có, Computers & Security hợp hơn với một bài đo lường.

## Tái tạo
Lệnh ở `docs/GIAI_THICH/2026-12-25-raid-paper.md`. Dữ liệu trung gian trong `data/interim/orgrisk/` không commit; chạy lại từ đầu mất khoảng 3 giờ, chưa kể LLM khoảng 1 giờ.
