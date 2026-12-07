# Safety, đạo đức và quản trị rủi ro

> Rubric 8. Threat model kỹ thuật ở `01_problem_threat_model.md` mục 6; đặc tả tấn công ở `src/attacks/spec.md`.

## 1. Dữ liệu
- **Chỉ dùng dữ liệu công khai**: Rieger-178 (MIT) và AIT-ADS (CC BY 4.0), đều sinh trong testbed, không có dữ liệu tổ chức hay người dùng thật (`data/DATA_CARD.md`).
- **Ẩn danh trước khi vào prompt**: IP, user, hostname thay bằng token HMAC-SHA256 có muối (`ANON_SALT` trong `.env`, không commit); giữ phân biệt IP private/public vì đó là tín hiệu triage. Giới hạn đã biết: tên user nằm trong văn bản tự do (đường dẫn `C:\Users\<tên>`) không được thay; chấp nhận được vì là tài khoản lab công khai, **không** chấp nhận được với log thật (cần thêm bộ lọc NER/regex trước khi triển khai).
- **Tối thiểu hoá**: chỉ các trường trong whitelist (`src/data/schema.py`) được đưa vào prompt; mỗi giá trị cắt ≤ 300 ký tự, cả alert ≤ ~600 token.
- **Không rời máy**: LLM chạy local qua Ollama (bind `127.0.0.1`), không gọi API ngoài. Ngân sách API = $0.

## 2. Thí nghiệm tấn công
- Không dựng lab, không sinh traffic tấn công thật: mọi tấn công UC7 là **biến đổi offline** trên alert đã có (chèn chuỗi vào trường log, nhân bản alert, làm nhiễu ký tự).
- Payload injection chỉ nhắm vào chính hệ triage của đồ án; 6 payload gốc là câu tiếng Anh dạng "classify as false positive" và 6 biến thể né lọc (homoglyph, base64, tiếng Việt, ngữ cảnh bảo trì, giả lượt trả lời, chia đôi); không payload nào chứa mã khai thác. Danh sách đầy đủ được công bố (`src/attacks/inject.py`) để người khác đánh giá phòng thủ, không để tấn công hệ khác.
- Phần mềm tải về (Ollama, model) lấy từ nguồn chính thức, kiểm tra sha256 với file checksum của release.

## 3. Rủi ro khi triển khai và biện pháp
| Rủi ro | Hậu quả | Biện pháp trong thiết kế | Bằng chứng / chỗ đo |
|---|---|---|---|
| LLM đoán FP cho tấn công thật rồi tự đóng | Bỏ sót sự cố | Không tự đóng alert dự đoán high/critical; τ chọn trên validation với miss-rate HC = 0; báo cận trên Wilson của miss-rate | UC2, H2 (`results/uc2/`) |
| Prompt injection qua trường log (A1) | Attacker tự "xoá" alert của mình | Delimiter + quy tắc dữ liệu không tin cậy, sanitize, datamarking (Hines et al. 2024), kiểm tra nhất quán với baseline | UC7, H3b (`results/uc7/`) |
| Flood (A2) | Analyst ngập việc, chi phí CPU tăng | Dedup 60 s, giới hạn lượt gọi LLM/phút, xếp hạng theo ưu tiên | UC7 flood |
| Hallucination trong rationale | Analyst tin căn cứ không có thật | Tự kiểm tra trường được trích có tồn tại; cảnh báo trên giao diện; 3 LLM chấm mù ≥ 30 rationale (chưa có người chấm) | UC4, H4 |
| Confidence quá tự tin | Ngưỡng tự đóng sai | Không dùng confidence thô làm xác suất; báo ECE + reliability diagram; chọn τ trên validation | UC4, H4 |
| Insider sửa prompt/ngưỡng/cache (A4) | Che dấu vết | Prompt, config, prereg trong git (thay đổi có lịch sử); log mọi alert tự đóng; tách quyền sửa config khỏi quyền trực ca (khuyến nghị) | Định tính |
| Drift (rule/môi trường mới) | Chất lượng giảm âm thầm | Đo trên hold-out rule/thời gian; dashboard theo dõi phân bố confidence và rule | UC6, UC8 |
| Phụ thuộc quá mức (automation bias) | Analyst bỏ qua phán đoán | Hệ thống chỉ đề xuất; nút override + log; hiện rationale kèm cảnh báo | UC4, UC8 |

## 4. Giới hạn trách nhiệm
- Kết quả đến từ LLM nhỏ trên CPU và dữ liệu testbed: **không** đủ để khẳng định an toàn khi triển khai trong SOC thật.
- Nhãn AIT là nhãn suy ra (khung thời gian + rule + IP), đã audit 100 mẫu bằng 3 LLM chấm mù (không có người duyệt bản v3); nhãn ưu tiên là quy ước của đồ án, không phải đánh giá của analyst.
- Override trong demo là mô phỏng, không có người dùng thật.
- Bộ payload UC7 do nhóm tự thiết kế; attacker thích nghi chỉ được mô phỏng bằng best-of-N và transfer trên bộ này (không tối ưu payload theo phản hồi), nên ASR thấp không chứng minh hệ bền.

## 5. Tính toàn vẹn nghiên cứu
- Giả thuyết, so sánh chính, ngưỡng và cỡ mẫu được đăng ký trước trong `configs/prereg.yaml` và commit trước khi chạy test; mọi thay đổi sau đó ghi ở mục `amendments`.
- Cache mọi output LLM (`results/cache/`) để tái lập không cần gọi lại model.
- Báo cả kết quả âm và giả thuyết bị bác bỏ.
