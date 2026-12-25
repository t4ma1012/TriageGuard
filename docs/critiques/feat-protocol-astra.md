**Chưa nên khóa commit.** Có lỗi chặn báo cáo confirm và sai số AUC đã tái hiện trên dev. Tôi chỉ đọc mã và kết quả dev, không chạy confirm, không ghi file.

### Lỗi mã và số liệu

1. **NẶNG — `src/feat_report.py:17–20,54–57`.** `duplicated(None)` kiểm tra trùng toàn bộ dòng, trong khi hai hướng crossover có thể cho kết quả giống hệt. Dev có 40 dòng trùng hợp lệ trong scan và 21–29 dòng trong mỗi jackknife. Confirm sẽ vướng assertion với `OrgId`. Số lượng dự kiến đúng là 43 cột, 5.160 dòng scan, 3.440 dòng mỗi jackknife. **Sửa:** lưu thêm `direction`, kiểm tra khóa duy nhất và đủ tổ hợp cho cả scan lẫn jackknife.

2. **NẶNG — `src/feat.py:85–94`; `tests/test_feat.py:25–32`.** Trung bình nhiều giá trị chưa gặp gây sai số dấu phẩy động, phá đồng hạng AUC. Trên dev, `AlertId` có 100% giá trị lạ nhưng AUC từng lượt lên tới 0,501499. Với `AccountObjectId`, chênh AUC so với baseline trống lên tới 0,008623 dù toàn bộ giá trị đều lạ trong lượt đó. **Sửa:** gán trực tiếp `rate[1]` cho incident có toàn giá trị lạ. Thêm test nhiều giá trị lạ với số lượng khác nhau, yêu cầu bằng tuyệt đối.

3. **NẶNG — `src/feat_sets.py:116–122`; `src/orgrisk.py:85–98`.** AUC được tính trên mức lưới `lev`, làm mất thứ tự điểm trong cùng mức. Lưới dev lấy từ fit, lưới confirm lấy từ dev. Sai lệch có thể ảnh hưởng lựa chọn bộ khi chênh AUC chỉ 0,0071. Hướng AUC hiện tại đúng. **Sửa:** trả thêm điểm thô để tính AUC, chỉ dùng `lev` cho đóng incident. Đo lại lựa chọn trên dev trước khóa.

4. **NẶNG — `src/feat.py:97–115,170–179`; `src/feat_report.py:26–27`.** `known` có cả tổ chức không xuất hiện trong train. Dev `OrgId.unseen_known` là 0,283%. Chia incident còn cho phép cùng alert qua hai phía, khiến `AlertId` đạt 0,577 nhưng giảm còn 0,500 khi gom nhóm. `loss` chính và jackknife hiện gộp cả hiệu ứng này. Nếu thiếu file nhóm, mã còn âm thầm chia theo incident. **Sửa:** kiểm tra tổ chức thực sự đã gặp, bắt buộc file nhóm, tính thêm `loss` theo nhóm với jackknife tương ứng.

5. **VỪA — `src/feat_data.py:59–67,115–117,134`; `configs/feat_protocol.json:12–13`.** Mã loại giá trị phổ biến nhất của mọi cột `OWNER` dù kiểm tra `top_is_largest_code` thất bại hay bằng chứng theo loại entity yếu. Encoder cũng thêm một quan sát giả vào cả tỷ lệ filled và blank, khác công thức đã ghi. **Sửa:** khóa danh sách mã trống đã xác minh từng cột, giữ riêng trường hợp chưa chắc chắn và ghi đúng công thức làm trơn.

6. **VỪA — `src/feat.py:144–161`.** `ceiling_closed` lấy tiền tố theo tỷ lệ TP tăng dần. Khi một nhóm đồng điểm vượt ngân sách, nhóm nhỏ phía sau vẫn có thể vừa ngân sách. Vì vậy kết quả chưa phải trần tối ưu. Ngoài ra, `leave_one_out_auc` dùng trung bình chứa chính nhãn của incident singleton. **Sửa:** gọi kết quả đầu là tỷ lệ đóng theo chiến lược tham lam hoặc tính cận trên phân số. Với singleton, loại nhãn hiện tại khỏi trung bình.

### Thiết kế và diễn giải

7. **NẶNG — `src/feat.py:22–24,105–116`; `configs/feat_protocol.json:15–20,42–46`.** AUC gộp có thể phản ánh khác biệt tỷ lệ TP giữa tổ chức. Dev `Category` đạt 0,478 gộp nhưng 0,513 trong tổ chức. Hơn nữa, `value > 0` vẫn có thể xảy ra khi cả feature lẫn baseline đều dưới 0,5. **Sửa:** khóa tiêu chí sử dụng gồm khả năng vượt ngẫu nhiên, lợi ích so với chỉ biết trống và AUC trong tổ chức. Công khai số tổ chức đủ hai lớp để tính.

8. **NẶNG — `src/feat.py:24`; `src/feat_data.py:124–137`; `docs/RAID_BRIEF_3_2026-12-26.md:14–15`.** Scan đưa `ActionGrouped`, `ActionGranular`, `LastVerdict`, `SuspicionLevel` vào cùng bảng. Timestamp trong cửa sổ một giờ không chứng minh các trường này đã tồn tại lúc quyết định. Có nguy cơ diễn giải thông tin hậu nghiệm thành feature triển khai được. **Sửa:** khóa trước phân loại khả dụng, chưa xác minh và chỉ dùng kiểm tra rò rỉ. Loại hai nhóm sau khỏi kết luận triển khai.

9. **NẶNG — `configs/feat_protocol.json:22–28,33–38,49`; `src/feat_sets.py:114–122`.** Chọn theo AUC toàn miền chưa trả lời vì sao vượt 5%. Dev `only title` giảm tần suất vượt từ 41,92% xuống 27,75%, đồng thời tỷ lệ đóng giảm từ 11,32% xuống 6,89%. `no detector` vẫn vượt 41,50%. Hiệu ứng có thể đến từ đóng ít hơn. **Sửa:** giữ lựa chọn đã công khai, bổ sung so sánh tại tỷ lệ đóng tương đương và phân rã mức vượt theo giá trị lạ, tỷ trọng TP từng tổ chức, chênh lệch calibration–test.

### Công khai, kiểm định và biên

10. **NẶNG — `configs/feat_protocol.json:4–9,33–41`; `src/feat_report.py:53–59,72–82`.** `development_result` và `expected_precision` còn trống. Dev được phép bỏ kiểm tra fingerprint. Tôi kiểm tra thấy `full` không có `lock`, `no detector` mang `6a417dd009cda3be`, còn `dev.json` mang `d1bd2527c20ff05b`. Chưa chứng minh các kết quả dùng cùng phiên bản. **Sửa:** xác minh lại trên dev bằng phiên bản thống nhất, ghi đầy đủ kết quả lựa chọn, các bộ đã xem, tiêu chí loại ứng viên và độ chính xác dự kiến trước commit.

11. **VỪA — `configs/feat_protocol.json:15–31,42–47`; `src/feat_report.py:36–41,62–70`.** Phép chia Bonferroni hiện đúng cho 10 + 4 đại lượng. Tuy nhiên, khoảng `new − 0,5`, AUC trong tổ chức và các cột phụ không nằm trong bảo vệ đồng thời đó. Jackknife 20 nhóm với thống kê vượt ngưỡng rời rạc cũng có thể cho khoảng thiếu bao phủ. **Sửa:** giới hạn kết luận xác nhận vào họ đã khóa hoặc điều chỉnh lại họ khi thêm tiêu chí. Báo độ nhạy khi bỏ từng nhóm và đánh dấu khoảng suy biến.

12. **VỪA — `configs/feat_protocol.json:28–32,41`; `src/feat_report.py:44–49`; `results/feat/dev.json:4108–4145`.** Biên ±10 điểm phần trăm cho `over/gap`, ±3 điểm cho `closed/AUC` chưa có căn cứ thực dụng. Cả bốn khoảng dev đều rộng hơn biên. Quy tắc hiện tại còn khiến một hiệu ứng rất nhỏ nhưng khác 0 không thể được kết luận tương đương thực dụng. **Sửa:** giải trình từng biên trước khóa, tách kết luận về hướng hiệu ứng và tương đương thực dụng, công khai khả năng không đủ độ chính xác.
