# Trạng thái bàn giao RAID-paper (2026-12-25, context phiên trước đầy)

Chế độ: **tự động**. Đọc `docs/RAID_BRIEF_2026-12-25.md` rồi file này. Người dùng đã duyệt cả 5 bước, chỉ commit cục bộ.

## Xong
- Bước 1: `docs/RAID_NOVELTY.md`. Phải trích 2606.20115 và 2612.23665 (gần nhất về phương pháp), Şahin & Mert (gần nhất về SOC).
- Việc của các phiên trước: commit 290afb8. Giao thức khóa: commit 6a0a1e9 (Codex Astra đã phản biện, nhận 11/11 ý).
- Bước 4 (nguồn thứ hai): `src/orgrisk_second.py` -> `results/orgrisk/second.json`. **Thăm dò, không nằm trong giao thức khóa.** RCPS mức alert, α=5%, tần suất vượt: rule mới 25–31%, cùng rule 5–11% (SecAlertBench). AIT-ADS: 2–3% so với dưới 1%, vẫn giữ; bảo đảm theo kịch bản không thể đóng gì vì chỉ có 3 cụm hiệu chỉnh.

## Đang chạy nền (cập nhật 14:22, sau khi WSL khởi động lại)
`setsid nohup sh data/interim/orgrisk/resume.sh >> data/interim/orgrisk/run.log 2>&1 &`: jack 0..19 rồi chấm và đánh giá LLM. Chạy lại được bất cứ lúc nào, tự bỏ qua phần đã có; kiểm `pgrep -af orgrisk` trước để khỏi chạy trùng. main, novel, sens_*, audit đã xong.
Đã xong thêm: mệnh đề (`paper/raid/sections/theory.tex`, Astra đã soát), rò rỉ (`leak.json`), AUC (`auc.json`), `scripts/recheck_orgrisk.py`, `scripts/raid_tables.py`, refs.bib, `docs/paper/outline.md`, giao thức LLM `configs/orgrisk_llm.json`. Mục 2, 3 bên dưới đã xong.
**Phát hiện hậu kiểm (15:02):** 36% incident dùng chung alert; giữ nhóm về một phía thì cùng tổ chức vượt mức 5% -> 30% (tổ chức mới 38%). File `checks.json`, `group_audit.json`; bài đã viết lại theo đó. Bản nháp đủ section đã biên dịch được; review Codex Sol + Cursor đã xử lý (docs/critiques/orgrisk-*).
Còn: đủ jack thì chạy orgrisk_report -> raid_tables -> recheck; viết các section còn lại; review chéo; RAID_KET_QUA.md.

## Việc tiếp theo
1. Đủ file: `OMP_NUM_THREADS=1 /home/t4ma/projects/PPHM/.venv/bin/python -m src.orgrisk_report` -> `results/orgrisk/results.json` (script này chưa chạy thử lần nào). Đọc P1, P3, P4, P5; `max_jump` cho biết một nhóm tổ chức có chi phối không.
2. Viết mệnh đề về mức tập trung TP, kèm chứng minh. Trộn thêm tỉ lệ ε tổ chức có M TP đều bị bỏ sót: mẫu J tổ chức không thấy chúng với xác suất (1-ε)^J, nên bảo đảm theo TP vừa hợp lệ vừa đóng được ca đòi hỏi khoảng M/(tổng TP hiệu chỉnh) ≤ α/((1-α)·ln(1/δ)). Đây là phác thảo, chưa chứng minh chặt. Chỉ nói về chính sách có đóng ca, vì không đóng gì luôn đạt.
3. Kiểm rò rỉ: `data/interim/orgrisk/leak_1h.parquet` (EvidenceRole, SuspicionLevel, LastVerdict): AUC tổ chức mới khi có và không có các trường này.
4. LLM (phụ): qwen3:8b qua Ollama trả được logprobs (đã thử), nhưng rất chậm khi CPU bận, nên chạy sau chuỗi nền. Khóa mẫu trước: khoảng 1.000 TP + 1.000 không TP ngẫu nhiên từ tổ chức xác nhận, chấm theo văn bản khác nhau, điểm = P(yes), rồi chia lại new_org / same_org.
5. Độ nhạy còn thiếu: thứ hạng chuyên gia `GUIDE_Test_Queue_Rankings.csv` (nhãn ưu tiên, dùng toàn bộ ngữ cảnh, không phải nhãn triage; nguồn 2607.16963 §5.5). Rieger-178 chỉ có 104 TP ở 1 lab, không đủ cụm.
6. `scripts/recheck_orgrisk.py` (tính lại độc lập), hình, bản thảo `paper/raid/` (LNCS, ẩn danh, skill viet-paper), review chéo Codex Sol + Cursor trên diff, `docs/GIAI_THICH/`, `docs/RAID_KET_QUA.md`.

## Số của phần phát triển (không phải kết quả)
α=5%, 60 lần chia, trung bình 3 mô hình, sau shadow 3 ngày: bỏ sót theo TP 7,1% -> 3,3%, coverage 10,6% -> 12,2%.

## Cách diễn đạt bắt buộc
RCPS/CRC mức incident không hứa gì khi đổi tổ chức: viết "giả định không thỏa, hậu quả đo được", không viết "bảo đảm bị phá". GUIDE đã từng được mở, đây không phải đăng ký trước. Bước hiệu chỉnh cục bộ không có bảo đảm hữu hạn mẫu chung cho cả tổ hợp.
