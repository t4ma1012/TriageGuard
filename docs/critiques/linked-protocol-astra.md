1. **Jackknife chưa được chứng minh có độ phủ đúng.** `src/linked_report.py:36-40`, `src/linked_power.py:71-107`, `results/linked/data_cred.json:7-19`. Công thức `(G−1)/G` đúng dạng chuẩn, nhưng CredData chỉ có 7,84 tổ chức hiệu dụng, một chủ chiếm 33,8% số dương. Chia thành 20 nhóm băm không bảo đảm ảnh hưởng cân bằng. Mô phỏng chưa đo độ phủ thực tế của khoảng. **Sửa:** mô phỏng độ phủ và sai số loại I với cấu trúc tập trung hiện tại, kiểm tra ảnh hưởng từng nhóm, hạ xuống mô tả nếu khoảng không đáng tin.

2. **Mô phỏng power khác phép kiểm định sẽ chạy.** `src/linked_power.py:36-43,52-68,75-92`, `src/orgrisk.py:75-98`. Mô phỏng dùng một bộ điểm liên tục cố định, không huấn luyện lại khi xóa nhóm, không có ties, không dùng lưới 500 mức hay trung bình ba mô hình. Khóa chia tổ chức và nhóm cũng khác mã chính. **Sửa:** dùng cùng hàm chia và chọn ngưỡng, mô phỏng cả độ biến động khi refit, ties và tương quan giữa mô hình. Tăng số lần mô phỏng từ 30 lên ít nhất 1.000 cho các kịch bản quyết định.

3. **Cả bốn tương phản hiện chưa đủ căn cứ để gọi là confirmatory.** `results/linked/power_h1.json:21-58`, `src/linked_power.py:96-108`, `configs/linked_protocol.json:62-70`.

   | Tương phản | Power trong hai kịch bản gần GUIDE | Đề nghị |
   |---|---:|---|
   | H1 link | 33,3% / 10,0% | Thăm dò |
   | H1 org | 3,3% / 36,7% | Thăm dò |
   | Cred link | Thiếu `power_cred.json` | Chưa khóa |
   | Cred org | Thiếu `power_cred.json` | Chưa khóa |

   **Sửa:** đặt trước ngưỡng power chấp nhận được, chẳng hạn 80% tại hiệu ứng có ý nghĩa khoa học. Chốt lại họ kiểm định trước khi chấm điểm thật. Power thấp không tự làm phép kiểm định vô hiệu, nhưng hạn chế nghiêm trọng khả năng kết luận.

4. **HackerOne có nguy cơ rò rỉ thông tin sau quyết định.** `src/linked_data.py:8-11,63-65,116-123`, `configs/linked_protocol.json:23-26`. Tiêu đề và nội dung công khai có thể đã được sửa sau xử lý. Xóa ký hiệu redaction không phục hồi nội dung ban đầu. Những chỉnh sửa này còn tác động đến liên kết theo văn bản. **Sửa:** dùng phiên bản lúc nộp nếu có, hoặc giới hạn tuyên bố vào văn bản đã công khai và bổ sung phân tích chỉ liên kết theo reporter. Không khẳng định mọi đặc trưng đều có trước quyết định.

5. **Kiểm định hoán vị thiếu giả thuyết exchangeability đủ mạnh.** `src/linked.py:63-72,119-126`, `src/linked_report.py:45-48`, `configs/linked_protocol.json:79`. Các nhóm được tạo từ chính nội dung dùng để dự đoán hoặc danh tính reporter. Không thể mặc nhiên coi các mục dương trong cùng tổ chức có thể hoán đổi tự do. Việc giữ kích thước nhóm chưa đủ. **Sửa:** phát biểu rõ giả thuyết không về tính hoán đổi đồng thời của các vector điểm theo nhóm trong từng tổ chức. Nếu không bảo vệ được giả định này, gọi đây là đối chứng xáo trộn mô tả và bỏ suy luận bằng p-value. Cách tính hạng và Holm hiện đúng về số học.

6. **Các nhánh chưa cô lập hoàn toàn tác động của liên kết.** `src/linked.py:50-60,91-103`, `docs/RAID_BRIEF_2_2026-12-25.md:6`. Các nhánh dùng chung mô hình và tập ngoài huấn luyện, nhưng giữ nguyên nhóm làm thay đổi số dương mỗi phía và mức chồng lặp tổ chức. Tổ chức chỉ có một nhóm sẽ nằm hoàn toàn về một phía ngay trong `same_group`. **Sửa:** báo cáo phân phối cỡ mẫu, số tổ chức chung và tỷ lệ dương thuộc tổ chức chung cho cả ba nhánh. Giới hạn kết luận vào hiệu ứng của quy tắc chia, bổ sung đối chứng ghép theo kích thước nếu muốn quy nguyên nhân cho liên kết.

7. **Tần suất vượt trên test hữu hạn khác xác suất rủi ro thật vượt ngân sách.** `src/linked.py:75-79,130-149`, `results/linked/power_h1.json:3-9`, `configs/linked_protocol.json:61-65`. Ngay khi cả hai tương quan bằng 0, mô phỏng H1 cho 16,75–17,11% lần vượt, dù `delta=10%`. Nhiễu đo trên test có thể tạo ra vượt mức. **Sửa:** gọi đại lượng chính là *tần suất vượt quan sát được trên tập test*. Tách rõ khỏi vi phạm bảo đảm RCPS và báo cáo audit rủi ro quần thể hữu hạn riêng.

8. **Định nghĩa liên kết thực thi khác mô tả.** `src/linked_data.py:30,58-60,106-112,120-123`, `configs/linked_protocol.json:13,23`. H1 so chuỗi token đã chuẩn hóa, yêu cầu ít nhất năm token và lấy thành phần liên thông. CredData chỉ tìm chuỗi trong 2.000 ký tự đầu, có thể trùng mã định danh thay vì credential. Không thấy dùng trực tiếp nhãn để tạo nhóm chính. **Sửa:** khóa chính xác regex, giới hạn, xử lý đồng hạng, token, reporter thiếu và tính bắc cầu. Thêm kiểm thử cho từng trường hợp và kiểm tra liên kết không đổi khi đảo nhãn.

9. **CredData có nguy cơ học quy tắc gán nhãn và diễn giải quá mức.** `configs/linked_protocol.json:10-15`, `src/linked_data.py:51-55,96-109`, `src/linked_fetch.py:46-55`. Đọc blob gốc và loại trường phụ thuộc nhãn là đúng. Tuy nhiên, từ khóa thư mục `test/example` liên quan trực tiếp đến quy tắc gán nhãn. Chưa xác minh các scope trong metadata luôn tái tạo được từ đường dẫn gốc. **Sửa:** đối chiếu scope với đường dẫn gốc, thêm sensitivity bỏ scope, xác định mục tiêu là nhãn T của CredData, tránh suy rộng thành credential thực sự còn hiệu lực.

10. **Quy tắc kết luận trộn hai mục tiêu khác nhau.** `configs/linked_protocol.json:64-76`, `src/linked_report.py:23-41`, `src/linked_power.py:103-105`. Khoảng `[1%, 3%]` được gọi là replicated, trong khi `[-1%, 9%]` được gọi là not replicated. Ngưỡng 10 điểm còn lớn hơn hiệu ứng GUIDE của `org` là 8 điểm. `below10` trong power cũng không tương đương verdict `not replicated`. **Sửa:** tách bằng chứng về chiều hiệu ứng khỏi việc loại trừ hiệu ứng có ý nghĩa thực tế, đặt biên riêng cho từng tương phản, mô phỏng đúng cả bốn verdict. Bonferroni hiện đúng cho bốn tương phản chính.

11. **Thiếu kiểm tra tính toàn vẹn của lần chạy đã khóa.** `src/linked.py:159-168`, `src/linked_report.py:16-20,31-48`, `tests/test_linked.py:26-79`. Mã bỏ qua kết quả đã tồn tại và lấy trung bình mà không xác nhận đủ seed, mô hình, nhánh, hoán vị hay cùng phiên bản giao thức. **Sửa:** lưu fingerprint của giao thức, mã và dữ liệu đầu vào. Từ chối kết quả thiếu, trùng hoặc khác fingerprint. Bổ sung kiểm thử bằng dữ liệu giả cho jackknife, Holm, các biên verdict và trường hợp test không có mục dương.

12. **Tùy chọn — làm rõ sensitivity đang thay đổi nhiều yếu tố.** `configs/linked_protocol.json:81-104`, `src/linked.py:34-47`, `src/linked_data.py:111-112,123,143`. `repo_as_org` đồng thời đổi tổ chức và bỏ liên kết theo giá trị. Khi bỏ X hoặc informative, các thành phần liên thông cũ vẫn được giữ, kể cả khi mục làm cầu nối đã bị loại. **Sửa:** tính lại nhóm sau lọc hoặc tuyên bố rõ giữ đồ thị ban đầu. Đối chiếu `repo_as_org` với `file_links_only` để tách tác động đổi tổ chức.

Chỉ rà soát tĩnh các tệp được yêu cầu. Không truy cập `data/`, `/tmp`, không dùng mạng, không sửa tệp và không chấm điểm nhãn thật.

**FIX FIRST**