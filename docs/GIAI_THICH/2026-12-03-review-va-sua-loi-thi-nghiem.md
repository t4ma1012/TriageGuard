# Review chéo và sửa lỗi thí nghiệm — 2026-12-03

## Tóm tắt (3 dòng)
- Đã làm: cho Codex và Gemini review code thí nghiệm (2 vòng), sửa lỗi, dựng lại dữ liệu, chạy lại thí nghiệm.
- Kết quả: 82 test đạt; dữ liệu mới có 659 TP, 33 TP nguy hiểm (`results/data_audit/ait_label_summary.csv`). Pha 4 CHƯA xong, chưa có kết quả test nào.
- Bạn cần làm: để máy bật; duyệt audit nhãn mới (Q8 trong `docs/CAU_HOI.md`).

## Đã làm gì, từng bước
1. Chạy tiếp thí nghiệm, rồi nhờ Codex (gpt-6.1-sol) và Gemini (Hydrogen) review code trong lúc chờ.
2. Hai bên tìm ra lỗi nặng. Claude kiểm lại trên dữ liệu thật và dừng thí nghiệm:
   - Gán nhãn AIT: mọi alert Suricata dùng chung `rule.id` 86601, nên tỉ lệ "rule này có nổi bật trong lúc bị tấn công không" bị lấy từ một loại cảnh báo ngẫu nhiên.
   - Ví dụ mẫu cho LLM: cấu hình 4 ví dụ không có ví dụ TP mức trung bình nào.
   - Bước UC4 sẽ sập (lấy 20 mẫu trong khi chỉ có 12); UC6 và phần gộp TP nguy hiểm bị lộ ví dụ.
3. Claude sửa phần dữ liệu và thiết kế thí nghiệm; Codex (gpt-6.1-terra) sửa phần phân tích và phần gọi model ở nhánh riêng.
4. Dựng lại dữ liệu. Claude chấm mù 100 nhãn mới: khớp 100/100 (chờ bạn duyệt).
5. Chạy thử toàn bộ thí nghiệm bằng một LLM giả: mọi bước chạy hết.
6. Review vòng 2, sửa tiếp: bước `rieger_hidden` dạy model một loại priority nhưng chấm loại khác (Claude); các lỗi thống kê khi phân tích (Codex).
7. Phát hiện 3 tiến trình nặng chạy cùng lúc làm model chậm hơn nhiều lần → cho baseline chạy trước, LLM tự chạy sau.

## Vì sao làm vậy
- Dừng và chạy lại ngay: lúc đó mới có 265 dự đoán ở bước chọn model, mất rất ít; để chạy xong rồi sửa thì mất vài ngày.
- Không chọn model riêng cho UC6 (dù tập chọn model có vài rule mà UC6 coi là "chưa thấy"): tốn thêm nhiều lượt gọi. Ghi là hạn chế.
- Mọi thay đổi thiết kế được ghi ở amendment 4 trong `configs/prereg.yaml`, trước khi có kết quả test.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| `src/data/ait.py` | tra tỉ lệ theo (rule_id, mô tả rule) | khi bị hỏi cách gán nhãn |
| `src/llm/prompts.py`, `run_all.py`, `experiment.py` | ví dụ mẫu xen kẽ loại; UC4/UC6/hc_pool/rieger_hidden | khi cần hiểu thí nghiệm |
| `src/llm/runner.py`, `cache.py` | thử lại khi Ollama lỗi, chặn trộn kết quả cũ | khi chạy bị lỗi |
| `src/analysis.py`, `src/eval/`, `src/attacks/flood.py` | sửa cách tính số liệu | khi viết báo cáo |
| `scripts/run_llm_after_baselines.sh` | chạy LLM sau khi baseline xong | khi khởi động lại |
| `docs/critiques/review*.md` | nguyên văn 4 bản review | khi muốn xem lỗi gốc |

## Tự kiểm tra lại
```bash
uv run pytest -q                       # 82 test đạt
command tail -n 3 logs/chain.log logs/baseline_ait.log logs/loso.log logs/run_all.log
wc -l results/llm/ait/*.jsonl          # LLM chạy tới đâu
```
Nếu tắt máy giữa chừng: chạy lại baseline và LOSO (lệnh trong `docs/PROGRESS.md`/`Makefile`: `make baselines`), rồi `setsid nohup scripts/run_llm_after_baselines.sh > logs/chain.log 2>&1 &` (script này chờ dòng `EXIT=` trong hai log baseline; nếu baseline đã xong thì chạy thẳng `scripts/run_t14.sh`).

## Thuật ngữ
- Enrichment (độ nổi bật): rule xuất hiện dày hơn bao nhiêu lần trong lúc bị tấn công so với lúc bình thường.
- Few-shot: vài ví dụ có đáp án đặt trước câu hỏi cho LLM.
- Leakage (rò rỉ): thông tin của tập kiểm tra lọt vào lúc huấn luyện hoặc chọn cấu hình, làm điểm đẹp giả.

## Còn thiếu / rủi ro
- Chưa có kết quả test; code phân tích mới chỉ chạy trên dự đoán giả.
- Chỉ 33 TP nguy hiểm: kiểm định trên nhóm này thiếu lực.
- Audit nhãn do Claude chấm, người chấm biết luật gán nhãn: không phải kiểm chứng độc lập.
- Còn giữ: 20 alert pilot nằm trong 170 alert Rieger; UC2/UC3/UC5 chỉ dùng 1 seed baseline.

## Câu hỏi cho bạn
- Q8 (duyệt audit nhãn v3) trong `docs/CAU_HOI.md`.
