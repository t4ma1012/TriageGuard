# RAID-paper: kết quả (2026-12-25)

**Kết luận.** Ngưỡng tự đóng hiệu chỉnh ở mức bỏ sót 5% giữ gần đúng *trung bình* khi mang sang tổ chức mới, nhưng *tần suất vượt mức* tăng mạnh. Phần lớn mức tăng tần suất đến từ các incident dùng chung alert bị coi là độc lập. Đổi tổ chức chủ yếu làm sai số lớn hơn. Cách sửa chọn trên phần phát triển không lặp lại được.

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
- **Cách sửa (kết quả âm):** bỏ sót 4,9% so với 5,4% của baseline; vượt mức 44% so với 41% số lần chia. Chỉ XGB bỏ sót ít hơn.

## Nhóm kiểm định chính
@@PRIMARY@@

## LLM (phụ)
@@LLM@@

## Đạt chuẩn nộp chưa?
@@READY@@
