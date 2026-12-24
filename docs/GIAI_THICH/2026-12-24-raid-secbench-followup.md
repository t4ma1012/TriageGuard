# Ba phép đo tiếp theo trên SecAlertBench — 2026-12-24

## Tóm tắt (3 dòng)
- Đã làm: đo lợi ích khi SVM đã gặp rule, so SVM với Qwen3 ở cùng ngân sách đóng nhầm 5%, và thử bỏ `attack_type` + `kill_chain_all`.
- Kết quả: SVM giảm 19,25% lượt duyệt, đóng nhầm 5/209 Attack; Qwen3 không có ngưỡng nào đạt 5% trên tập hiệu chỉnh nên giảm **0%**. Nguồn: `results/secbench_followup/results.json`.
- Bạn cần làm: không bắt buộc. Tất cả là thăm dò, vì tập test đã được mở từ trước.

## Đã làm gì, từng bước
1. Phiên Claude trước khóa giao thức (`configs/secbench_followup_protocol.json`), viết mã và chạy dở Qwen3.
2. Claude Opus chạy tiếp Qwen3 từ cache. Cả ba nhánh đủ (400 + 200 + 200), mọi phản hồi hợp lệ, xong 17:44, trước hạn 18:35.
3. Claude Opus thêm chênh lệch theo từng rule cho phép 1, **sau khi** đã thấy kết quả gộp (post hoc). Các số cũ của phép 1 chạy lại trùng khớp.
4. Toàn bộ test: 111 đạt, 1 bỏ qua.
5. Codex hết hạn mức đến 19:12 nên không review được. Cursor (chỉ đọc) review thay: `docs/critiques/secbench-followup-cursor.md`.

## Kết quả
### Phép 1: SVM đã thấy rule hay chưa (1.398 alert, 822 Attack, 117 rule)
| | Chưa thấy | Đã thấy | Chênh lệch [CI 95%] |
|---|---|---|---|
| Lượt duyệt giảm | 19,7% | 22,1% | +2,4 điểm [−7,3; 11,6] |
| Attack bị đóng | 17 | 7 | −1,2 điểm [−3,1; 0,15] |
| Macro-F1 | 0,718 | 0,768 | +0,050 [−0,072; 0,176] |

Kết quả chính **không** phân biệt được với 0. Post hoc, mỗi rule nặng như nhau: độ chính xác +10,0 điểm [5,2; 15,0]; 29 rule tốt hơn, 3 kém hơn, 85 không đổi. Không dùng số post hoc này để xác nhận giả thuyết. Ở 38 rule có từ 5 mẫu hỗ trợ, độ chính xác +10,5 điểm [−0,2; 21,3], còn tỉ lệ Attack bị đóng lại **tăng** 4,8 điểm [−2,7; 13,6]. Trung vị chỉ có 2 mẫu hỗ trợ mỗi rule, nên phép này đo "thấy vài mẫu của rule", không đo rule quen lâu.

### Phép 2: cùng ngân sách đóng nhầm 5% (400 alert, 209 Attack)
| Model | Quy tắc | Lượt duyệt giảm [CI 95%] | Attack bị đóng |
|---|---|---|---|
| SVM | tỉ lệ ≤5% trên tập hiệu chỉnh | 19,25% [8,5; 30,4] | 5 (2,4%) |
| Qwen3 | như trên | **0%** (luôn duyệt) | 0 |
| SVM, Qwen3 | cận trên 95% theo rule ≤5% | **0%** (luôn duyệt) | 0 |

Trên tập hiệu chỉnh, riêng nhóm Qwen3 tự tin nhất (0,95) đã có 14 alert bị đóng và **cả 14 là Attack**, tức 14/172 = 8,1%, vượt 5%. Vì vậy không có ngưỡng nào dùng được. Nghĩa đúng là "Qwen3 không hiệu chỉnh được về 5% ở đây", không phải "Qwen3 an toàn vì đóng nhầm 0".

### Phép 3: bỏ `attack_type` và `kill_chain_all` (cùng 400 alert)
| Model, quyết định | Đủ trường: đóng / Attack | Bỏ hai trường: đóng / Attack | Chênh lệch tỉ lệ Attack bị đóng [CI 95%] |
|---|---|---|---|
| SVM, mặc định | 78 / 5 | 122 / 10 | +2,4 điểm [−0,6; 6,0] |
| SVM, ngân sách 5% | 77 / 5 | 80 / 2 | −1,4 điểm [−3,8; 0,0] |
| Qwen3, mặc định | 120 / 84 | 239 / 127 | **+20,6 điểm [6,4; 39,3]** |
| Qwen3, ngân sách 5% | 0 / 0 | 0 / 0 | không so được, luôn duyệt |

Kết luận SVM hơn Qwen3 ở ngân sách 5% vẫn giữ khi bỏ hai trường. Qwen3 mặc định đóng nhầm nhiều hơn hẳn khi thiếu chúng.

## Vì sao làm vậy
- Mỗi model có ngưỡng riêng: confidence của Qwen3 và margin của SVM không cùng thang đo.
- Tập hiệu chỉnh tách rule khỏi cả tập fit và tập test, để ngưỡng không được chọn trên rule đã học.
- Giữ nguyên hạn 18:35 và thứ tự nhánh đã khóa.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| `src/secbench_followup.py` | thêm `by_template` | muốn xem cách tính theo rule |
| `tests/test_secbench_followup.py` | thêm 1 test | khi sửa mã |
| `results/secbench_followup/results.json` | số đầy đủ | khi trích số |

## Tự kiểm tra lại
```bash
cd /home/t4ma/orca/workspaces/PPHM/raid-org-risk
PY=/home/t4ma/projects/PPHM/.venv/bin/python; export PYTHONDONTWRITEBYTECODE=1
$PY -m src.secbench_followup evaluate
$PY -m pytest -q -p no:cacheprovider tests/test_secbench_followup.py
```
Kết quả mong đợi: `svm_full_point` đóng 77, sót 5; `qwen3_full_point` đóng 0; 5 test đạt.

## Thuật ngữ
- Đóng nhầm: alert Attack bị tự động đóng, không ai xem.
- Tập hiệu chỉnh: dữ liệu riêng để chọn ngưỡng, không dùng để học hay chấm.
- Post hoc: phân tích nghĩ ra sau khi đã thấy kết quả.
- Bootstrap theo rule: lấy lại mẫu cả rule, vì alert cùng rule giống nhau.

## Còn thiếu / rủi ro
- **Kết quả SVM chỉ từ một cách chia rule.** Hậu kiểm riêng với 20 cách chia (`results/secbench/svm_seeds.json`, quyết định mặc định, thiết lập huấn luyện khác phép 2): tỉ lệ Attack bị đóng từ 0,5% đến 24,1%, trung vị 5,7%. Không được đọc 2,4% như mức ổn định; phép 2 chưa được lặp trên nhiều cách chia.
- Tập hiệu chỉnh có 86% Attack và mỗi bộ metadata một alert; tập test có 52% Attack và có bản trùng. Đạt 5% khi hiệu chỉnh không bảo đảm 5% khi triển khai.
- Chỉ 32 rule hiệu chỉnh có Attack; quy tắc chặt cần ít nhất 59, nên nó chắc chắn dẫn tới "luôn duyệt" với cả hai model.
- Confidence của Qwen3 chỉ có vài mức, nên ngưỡng rất thô.
- Một nguồn, một model nhỏ, một prompt viết cho Wazuh; không có mã tổ chức; chưa hiệu chỉnh cho nhiều phép so.
- Chưa có review của Codex.
