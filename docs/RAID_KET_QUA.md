# RAID-paper: kết quả (cập nhật đợt 3, 2026-12-26)

**Kết luận.** Chia ngẫu nhiên theo từng mục làm ngưỡng tự đóng trông an toàn hơn thực tế ở cả ba nguồn: tần suất vượt mức bỏ sót 5% tăng từ 4% lên 39% trên GUIDE, 13% lên 45% trên CredData, 8% lên 23% trên HackerOne khi chuyển sang tổ chức mới. Giả thuyết "do các mục liên quan bị tách" chỉ lặp lại ở CredData, không lặp lại ở HackerOne. Đối chứng xáo trộn cho thấy trên GUIDE và CredData, chỉ cần *cả khối lớn của một tổ chức nằm về một phía* là tần suất đã tăng gần như vậy, không cần liên kết thật. Điều này sửa lại cách giải thích của đợt 1.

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
**Chưa cho hạng A.** Codex Sol chấm 6/10, nghiêng về từ chối, sau khi có mục feature (hai vòng của đợt 2 là 5/10). Các ý đã được sửa nhưng chưa chấm lại. Cursor hết hạn mức tuần, nên vẫn chỉ có một bên review bản thảo.

Còn thiếu:
1. Dữ liệu SOC có nhiều khách hàng ngoài GUIDE. Đây là điểm yếu lớn nhất, và không tìm được bộ công khai nào.
2. Nhóm kiểm định chính của GUIDE (trung bình, cách sửa) vẫn không kết luận được.
3. Nhãn của cả ba nguồn do người khác gán, nhóm không kiểm lại.
4. Nội dung chính vừa 20 trang, nhờ chuyển bảng phụ xuống phụ lục. Cần kiểm xem RAID 2027 có tính phụ lục vào giới hạn không.
5. Tác giả tự điền: tên, đơn vị, tài trợ, xung đột lợi ích, khai báo dùng AI.

*Đề xuất:* nhắm Computers & Security. Bài giờ có một thông điệp rõ và kiểm được: phải để riêng cả tổ chức khi đánh giá ngưỡng, gom nhóm liên quan không thay thế được.

## Tái tạo
Lệnh ở `docs/GIAI_THICH/2026-12-25-raid-paper.md`. Dữ liệu trung gian trong `data/interim/orgrisk/` không commit; chạy lại từ đầu mất khoảng 3 giờ, chưa kể LLM khoảng 1 giờ.

Đợt 2: lệnh ở `docs/GIAI_THICH/2026-12-25-raid-kiem-dinh-lai.md`, mất khoảng 2,5 giờ với 3 tiến trình.
