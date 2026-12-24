# Sàng lọc nguồn SOC độc lập cho thí nghiệm RAID

**Quyết định.** Trong các nguồn công khai đã kiểm, chưa xác minh được bộ nào đủ để chạy nhánh xác nhận. Đã kiểm tài liệu chính chủ và bài công bố, chưa tải corpus hay chấm điểm mô hình.

## Tiêu chí đối chiếu

Cần incident đã được phân xử TP hoặc không-TP, mã tổ chức ổn định, ID incident, đặc trưng có sẵn trước quyết định và quần thể đủ rõ để ước tính tỷ lệ lượt duyệt được giảm. Tổ chức calibration và test phải rời nhau và tách khỏi dữ liệu phát triển. Giao thức hiện tại xét ba chính sách, mục tiêu tạm đặt 1%, cận trên một phía 95% có hiệu chỉnh ba so sánh. Riêng test cần ít nhất 408 tổ chức **mỗi tổ chức có ít nhất một TP** ngay cả khi không đóng nhầm ca nào; mốc 5% tương ứng cần 80. Đây là điều kiện cần trong trường hợp thuận lợi nhất. Giao thức trong worktree còn dành một nhóm tổ chức khác để hiệu chỉnh. [Giao thức](GUIDE_RAID.md) · [Cấu hình](../configs/raid_policy.json)

| Nguồn | Đã xác minh ở bản công khai | Quyết định theo giao thức |
|---|---|---|
| WitFoo Precinct 6 v2.1.0 | Bản lớn có mã tổ chức, 5 tổ chức đóng góp và hơn 114 triệu sự kiện trực tiếp. Nhãn benign/suspicious/malicious ở cấp sự kiện do luật sinh. Có cờ analyst đánh dấu FP cho incident cha; giá trị false của cờ này tự nó chưa xác nhận TP. [Nhà phát hành](https://www.witfoo.com/research/precinct-6-dataset/) · [Schema](https://huggingface.co/datasets/witfoo/precinct6-cybersecurity-100m) | Có thể khảo sát tính tương thích trường trên dữ liệu nhà cung cấp khác. Năm tổ chức không đủ lực cho phép thử đã chốt. |
| SecAlertBench | 8.322 alert thật từ 3 doanh nghiệp, gồm 2.496 Attack và 5.826 Non-Attack. Bản xử lý đã bỏ timestamp và thay IP; ví dụ thô được tách theo doanh nghiệp. [Artifact tác giả](https://github.com/Dxsssu/SecAlertBench) | Đơn vị công bố là alert. Ngay cả có mã doanh nghiệp trên mọi hàng cũng chỉ có tối đa 3 tổ chức. |
| Microsoft AIP | Bản công khai thêm nhãn ưu tiên cho 9.980 incident thuộc 499 hàng đợi chọn từ GUIDE Test. Lượt đánh giá nội bộ 1.000 tổ chức là một thí nghiệm khác. [Bài của tác giả, mục public benchmark](https://arxiv.org/abs/2607.16963) | Phù hợp nghiên cứu xếp hàng đợi. Không phải đoàn hệ ngoài GUIDE. |
| VERIS Community Database | Có trường victim_id tùy chọn. Bản công khai thu thập sự cố rò rỉ dữ liệu đã được công bố, dựa trên các báo cáo sau sự cố. [VCDB](https://verisframework.org/vcdb) · [Schema nạn nhân](https://verisframework.org/victim-demo.html) | Thiếu tổng thể các incident được đưa đi triage (gồm FP/BP) và đầu vào lúc ra quyết định. Không ước lượng được coverage của chính sách. |
| SALAD | Alert được xây từ CIC-IDS2017 và UNSW-NB15. [Repo tác giả](https://github.com/nutthakorn7/SALAD-SOC) | Không xác minh được đoàn hệ tổ chức thật có nhãn analyst. |
| Orange Cyberdefense CyberSOC | Báo cáo của nhà cung cấp sử dụng dữ liệu dịch vụ SOC đa khách hàng. Nhà cung cấp mô tả nguồn CyberSOC là độc quyền. [Mô tả nguồn](https://www.orangecyberdefense.com/uk/insights/news/research/orange-cyberdefense-releases-security-navigator-2024) | Đầu mối nếu tiếp cận được đối tác. Chưa xác minh quyền truy cập cấp incident, số tổ chức có TP hoặc tương thích schema. |

## Bước khả thi trước khi xin log từ đối tác

Xin thống kê gộp trước: khoảng thời gian và đơn vị lấy mẫu; số tổ chức có ít nhất một incident TP được analyst xác nhận ở từng phần calibration/test; số incident TP/FP/BP và chưa xử lý; tỉ lệ có nhãn; trường sẵn có tại thời điểm triage. Cần biết có thể tách tổ chức nhất quán và áp dụng policy/SVM đã đóng băng trên biểu diễn tương thích hay không. Có thể chạy ngay trong môi trường đối tác và chỉ nhận kết quả gộp. Chưa liên hệ đơn vị ngoài và chưa đổi ngưỡng rủi ro.