# Hướng dẫn chấm audit nhãn AIT (T6b) — khoảng 60–90 phút

## Mục đích
Nhãn TP/FP của AIT-ADS do Claude **suy ra** từ khung thời gian tấn công + IP + độ "giàu" của rule (xem `data/DATA_CARD.md`).
Bạn kiểm tay 100 alert để đo xem nhãn đó đúng bao nhiêu phần trăm (precision của nhãn). Bạn **không thấy nhãn** khi chấm.

## Cách chạy
```bash
cd ~/projects/PPHM
uv run python -m src.tools.annotate --input results/data_audit/audit_input_v3.csv \
  --output results/data_audit/labels_audit_human_v3.csv --choices "TP,FP,?" --guide docs/HUONG_DAN_AUDIT.md
```
Gõ `TP`, `FP` hoặc `?` rồi Enter. Muốn ghi chú: `FP # TLS lỗi bình thường`. Gõ `q` để nghỉ, chạy lại lệnh sẽ làm tiếp đúng chỗ.

Trong lúc chấm, chỉ mở mẫu đầu vào và hướng dẫn. Sau khi hoàn thành, chuyển file nhãn người chấm cho người tổng hợp để đối chiếu theo ID. Báo số mẫu chưa chấm, số nhãn `?` và độ đồng thuận trên các mẫu có kết luận theo từng tầng lấy mẫu. Đây là kiểm tra bổ sung cho nhãn v3 đã được ba LLM chấm.

## Câu hỏi cho mỗi alert
**"Alert này có phải do hoạt động của attacker gây ra không?"**
- **TP**: alert phản ánh hoạt động tấn công. Ví dụ: quét (nmap, dirb, wpscan), truy cập URL lạ/bị cấm hàng loạt, lỗi 400/404 dồn dập từ IP attacker, đăng nhập/sudo/đổi UID bất thường trong lúc có pha leo thang đặc quyền, truy vấn DNS lạ trong pha tuồn dữ liệu (dnsteal).
- **FP**: hoạt động bình thường. Ví dụ: cập nhật ClamAV/APT, người dùng đăng nhập mail (Dovecot) thường ngày, lỗi TLS lặt vặt không liên quan IP attacker, alert xảy ra cách xa mọi pha tấn công.
- **?**: không đủ thông tin để quyết định (sẽ tính riêng, không tính vào precision).

## Gợi ý
- Dòng đầu cho biết thời điểm có nằm trong pha tấn công không, và token IP của attacker (dạng `ip-priv-xxxxxxxx`). So token này với `data.srcip`/`data.dest_ip` của alert.
- Nằm trong pha tấn công **không** tự động là TP: người dùng bình thường vẫn hoạt động cùng lúc.
- Đừng mất quá 1 phút cho một alert; phân vân thì chọn `?` và ghi chú.
