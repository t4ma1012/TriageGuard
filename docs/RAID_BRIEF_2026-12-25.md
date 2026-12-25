# Giao việc: đưa nhánh RAID thành bài rank A / Q1 (2026-12-25)

Người viết bản này: một phiên Claude khác, theo yêu cầu của người dùng. Nguyên văn lời người dùng (2026-12-25 13:03 giờ VN), sau khi đọc danh sách 5 bước bên dưới:

> ok làm hết các bước luôn, b giao cho orca của thư mục PPHM làm nha, tôi không muốn chấm nhãn bằng tay đâu, nếu có dataset sẵn thì thay thế

Các chi tiết kỹ thuật bên dưới là đề xuất của phiên Claude đó, không phải lời người dùng. Thấy sai thì sửa và ghi lý do.

## Mục tiêu
Một bài đo lường tiếng Anh, nhắm RAID 2027 (hạng A theo ICORE 2026), dự phòng Computers & Security. Hạn RAID 2027 chưa công bố; RAID 2026 là 16/4, LNCS, tối đa 20 trang không tính tài liệu tham khảo, ẩn danh hai chiều.

Câu hỏi đề xuất: **ngưỡng tự đóng được hiệu chỉnh ở mức bỏ sót 5% (kể cả bằng conformal / risk control) có còn giữ được khi mang sang tổ chức mới không, vì sao hỏng, và sửa thế nào?**

Xong nghĩa là: có rà soát tài liệu, giao thức đã khóa, kết quả trên toàn bộ GUIDE và một nguồn thứ hai, bản thảo LaTeX biên dịch được, review chéo khác hãng đã xử lý, lệnh tái tạo chạy được. Kết quả âm vẫn hợp lệ. Không ép số cho đẹp.

## Nơi làm việc
- Worktree này: `/home/t4ma/orca/workspaces/PPHM/raid-org-risk`, nhánh `t4ma1012/raid-org-risk`. Checkout chính `/home/t4ma/projects/PPHM` chỉ đọc (có dữ liệu gốc `data/raw/guide/`, `.venv`, `tools/ollama`).
- Trong worktree đang có nhiều file chưa commit của các phiên trước (nghiên cứu orgvote, Gemma3, alert5). Đó là kết quả thật: giữ nguyên, xem lại rồi commit thành một commit riêng trước khi làm phần mới.
- Có 4 phiên Claude khác đang mở ở worktree này và đều đã dừng. Trước khi chạy, kiểm tra không có tiến trình nghiên cứu nào khác đang ghi vào đây.

## Dữ kiện đã kiểm hôm nay
- Toàn bộ GUIDE (Train + Test) có **2.475 tổ chức có TP**, 208.126 incident TP; 1.399 tổ chức có từ 5 TP trở lên. 10 tổ chức lớn nhất giữ 35% số TP; số tổ chức hiệu dụng (nghịch đảo Herfindahl) chỉ khoảng 63. Đếm khóa theo (OrgId, IncidentId).
- `docs/GUIDE_RAID.md` dừng nhánh xác nhận vì chỉ tính 72 tổ chức **chưa từng dùng**. Cách đi tiếp: chia lại từ đầu theo tổ chức trên toàn bộ GUIDE, huấn luyện lại mọi mô hình trong mỗi lần chia, lặp nhiều lần. Phải ghi rõ trong bài rằng dữ liệu này từng được mở và các mô hình cũ không được dùng lại.
- Dấu hiệu ban đầu (`results/guide_orgvote/results.json`, SVM, 200 cách chia 5 phần): rủi ro theo tổ chức vượt 5% ở 96% số cách chia khi hiệu chỉnh theo incident, 62% khi hiệu chỉnh theo tổ chức. Lưu ý: ngưỡng chọn theo ước lượng điểm vốn đã hay vượt mức, nên đây chưa phải bằng chứng là bảo đảm bị phá; cần so với phương pháp có cận.

## Bước 1: tài liệu và điểm khác biệt
Đọc toàn văn, không chỉ abstract; ghi rõ bài nào không mở được. Trên nhánh hiện chưa nhắc tới hướng conformal / risk control. Tối thiểu:
- https://github.com/cvdoancyber/soc-autoclose-risk-control (luận văn; dùng GUIDE, nhãn bị chọn lọc, có thí nghiệm tenant mới E5). **Trùng nhiều nhất**, đọc cả `docs/`.
- Dual-Threshold Conformal Deferral, doi 10.3390/electronics15184084 (bản preprint: preprints.org 202607.1357).
- arXiv 2608.12444 (Non-Degenerate Risk Certification), 2612.01660 (SEF-DG, GUIDE, tách theo tổ chức), 2612.08243 và 2610.10608 (Alert-Bench, AIDA), 2607.16963 (AIP), 2407.09017 (GUIDE gốc), 2506.18462.
- Nền: RCPS, Learn-then-Test, Conformal Risk Control (2208.02814), conformal dưới dữ liệu phân cụm / phân cấp và covariate shift.

Ra: `docs/RAID_NOVELTY.md` gồm bảng so sánh và một câu nói rõ bài này thêm được gì. Nếu góc đề xuất đã bị làm mất, chọn góc gần nhất còn trống, ghi lý do vào `docs/CAU_HOI.md` rồi làm tiếp. Chỉ dừng hỏi khi không còn góc nào khả thi.

## Bước 2: thí nghiệm chính trên toàn bộ GUIDE
- Viết giao thức và khóa (commit) **trước** khi chấm: câu hỏi, đại lượng chính, số lần chia, seed, quy tắc xử lý hòa, hiệu chỉnh đa so sánh, tiêu chí dừng. Tách riêng phần tổ chức để phát triển / chọn tham số.
- Chia fit / calibration / test rời nhau theo tổ chức, trên **hợp** Train + Test. Có đối chứng chia ngẫu nhiên theo incident và chia theo thời gian, để tách tác động của việc đổi tổ chức.
- Ít nhất 3 mô hình ML (vd SVM tuyến tính, LR, gradient boosting), chỉ dùng trường có trước lúc triage; kiểm và liệt kê trường có nguy cơ rò rỉ nhãn.
- So: ngưỡng ước lượng điểm, CRC, RCPS / LTT với đơn vị là incident, và bản hiệu chỉnh theo tổ chức / cụm. Mức α 1, 2, 5, 10% (không có SOC nào chọn mức, nên quét).
- Báo cả hai rủi ro: theo TP và trung bình theo tổ chức; tần suất vi phạm so với δ danh nghĩa; phần giảm lượt duyệt; phân phối ở tổ chức xấu nhất. Phải nói đúng mỗi phương pháp bảo đảm đại lượng nào, dưới giả định nào; đừng gọi là "hỏng" khi đo đại lượng mà nó không hứa.
- Các lần chia chồng nhau: không coi là độc lập khi tính khoảng tin cậy.

## Bước 3: nguyên nhân và cách khắc phục
Giả thuyết đáng thử trước: TP tập trung ở ít tổ chức nên cỡ mẫu hiệu dụng nhỏ hơn nhiều so với số incident; văn bản trùng; loại alert mới; tỉ lệ TP khác nhau; trôi theo thời gian. Mỗi nguyên nhân cần một phép thử có đối chứng. Sau đó đề xuất một cách khắc phục, chọn trên phần phát triển, kiểm một lần trên phần test chưa dùng cho việc chọn, so với baseline mạnh nhất, và báo cả chi phí về coverage.

## Bước 4: nguồn thứ hai và LLM
- Nguồn thứ hai: tự tìm và kiểm license. Đã biết: SecAlertBench (chuyển dịch theo rule, không có mã tổ chức, repo **không có LICENSE** nên không phát tán lại), WitFoo Precinct 6 (5 tổ chức, nhãn do luật), AIT-ADS, Rieger-178.
- LLM là phần phụ. Dùng model mở chạy cục bộ lớn nhất mà máy chịu được (15 GB RAM, không GPU), trên mẫu con đã khóa. Không tốn tiền API. Không gửi SecAlertBench lên dịch vụ ngoài. Nếu cần model lớn hơn thì ghi vào `docs/CAU_HOI.md`, không chặn các bước khác.

## Bước 5: nhãn và bản thảo
- **Không có chấm tay**, không chuẩn bị gói cho người chấm, không nhờ LLM chấm rồi gọi là người chấm.
- Thay bằng nhãn có sẵn do con người: nhãn triage của khách hàng trong GUIDE (TP / BP / FP); nhãn ưu tiên do chuyên gia trong `GUIDE_Test_Queue_Rankings.csv` (9.980 incident, 499 hàng đợi); nhãn TP/FP thủ công của Rieger-178. Đọc bài gốc để xác nhận từng loại nhãn do ai gán, và ghi giới hạn: nhãn có sẵn, nhóm không tự kiểm lại. Phân tích độ nhạy: BenignPositive tính là âm hoặc dương; mô phỏng nhiễu nhãn.
- Bản thảo riêng (vd `paper/raid/`), tiếng Anh, LNCS, ẩn danh. Dùng skill `viet-paper` nếu có. Mọi số lấy từ file kết quả, mọi trích dẫn phải kiểm chứng. Không trùng đóng góp với `reports/q2_manuscript.md`; kết quả G1 chỉ được dẫn lại như công trình trước. Để trống thông tin tác giả và khai báo chỉ tác giả làm được.

## Cách làm
- Theo CLAUDE.md của người dùng (mục 8): việc lớn dùng skill `lam-viec`, phân công model, review chéo khác hãng, ghi `docs/PROGRESS.md`, `docs/GIAI_THICH/`.
- Máy 14 nhân, 15 GB RAM: đọc CSV theo luồng / parquet, giới hạn luồng, chạy dài thì tách nền và lưu checkpoint.
- Được commit cục bộ trên nhánh này. **Không**: push, nộp bài, công bố repo, liên hệ người ngoài, trả tiền, xóa kết quả cũ, sửa checkout chính. Cần những việc đó thì ghi `docs/CAU_HOI.md` kèm đề xuất.
- Sau mỗi bước: 1 dòng ở đầu `docs/PROGRESS.md` ghi rõ `RAID-paper bước N`. Khi xong hết hoặc bị chặn: viết `docs/RAID_KET_QUA.md` (kết luận, bảng số chính, đạt chuẩn nộp chưa, còn thiếu gì).
