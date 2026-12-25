# Câu hỏi chờ quyết (RAID-paper, 2026-12-25). Không câu nào chặn việc

1. **Mức bỏ sót α.** Chưa có SOC nào chọn mức. Đang quét 1/2/5/10%, lấy 5% làm mức chính. *Đề xuất:* giữ nguyên, ghi rõ trong bài.
2. **LLM lớn hơn 8B.** Máy 15 GB RAM, không GPU, các phiên khác đang chiếm khoảng 4 GB; mẫu lớn nhất có sẵn là `qwen3:8b`. *Đề xuất:* dùng qwen3:8b cho phần phụ. Muốn model lớn hơn thì cần máy có GPU.
3. **SecAlertBench không có LICENSE.** *Đề xuất:* chỉ công bố số gộp và mã, không phát tán dữ liệu; muốn hơn thế thì bạn phải tự xin phép tác giả.
4. **WitFoo Precinct 6** (Apache-2.0) bị loại khỏi phép đo bỏ sót: 5 tổ chức, tài liệu của họ ghi nhãn do engine sinh, không có nhãn analyst độc lập. *Đề xuất:* chỉ nhắc trong phần chọn dữ liệu.
5. **Codex hết hạn mức lúc 15:29, có lại 16:32** (25/12). Đã chạy lại lúc 16:33 và xử lý xong, không cần quyết gì.
6. **Phát hiện hậu kiểm làm đổi luận điểm chính.** 36% incident GUIDE dùng chung alert, nên đối chứng "cùng tổ chức" đã khóa bị lạc quan. *Đề xuất:* giữ số đã khóa, trình bày kiểm tra hậu kiểm ngay cạnh, ghi rõ là hậu kiểm (đã làm).
7. **Nộp ở đâu?** Nhóm kiểm định chính không kết luận được. *Đề xuất:* nhắm Computers & Security, hoặc tìm bộ dữ liệu có mã tổ chức trước khi nộp RAID 2027.
