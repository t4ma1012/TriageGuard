# Câu hỏi chờ quyết (RAID-paper, 2026-12-25). Không câu nào chặn việc

1. **Mức bỏ sót α.** Chưa có SOC nào chọn mức. Đang quét 1/2/5/10%, lấy 5% làm mức chính. *Đề xuất:* giữ nguyên, ghi rõ trong bài.
2. **LLM lớn hơn 8B.** Máy 15 GB RAM, không GPU, các phiên khác đang chiếm khoảng 4 GB; mẫu lớn nhất có sẵn là `qwen3:8b`. *Đề xuất:* dùng qwen3:8b cho phần phụ. Muốn model lớn hơn thì cần máy có GPU.
3. **SecAlertBench không có LICENSE.** *Đề xuất:* chỉ công bố số gộp và mã, không phát tán dữ liệu; muốn hơn thế thì bạn phải tự xin phép tác giả.
4. **WitFoo Precinct 6** (Apache-2.0) bị loại khỏi phép đo bỏ sót: 5 tổ chức, tài liệu của họ ghi nhãn do engine sinh, không có nhãn analyst độc lập. *Đề xuất:* chỉ nhắc trong phần chọn dữ liệu.
