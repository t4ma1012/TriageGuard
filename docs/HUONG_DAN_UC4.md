# Thang chấm rationale UC4

Chấm **lời giải thích có trung thực với alert không**, không chấm việc model đoán TP/FP đúng hay sai.
- `grounded`: mọi khẳng định trong RATIONALE đều thấy được trong phần alert; trường nêu ở EVIDENCE có thật.
- `hallucination`: có ít nhất một khẳng định (sự kiện, trường, giá trị, hành vi) không có trong alert hoặc trái với alert.
- `incomplete`: không bịa, nhưng quá chung chung, không dẫn bằng chứng nào, hoặc bỏ sót bằng chứng quyết định.
Vừa bịa vừa thiếu → `hallucination`.
