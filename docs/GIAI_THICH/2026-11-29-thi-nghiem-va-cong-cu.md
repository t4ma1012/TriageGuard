# Code thí nghiệm, phân tích, demo và chạy LLM — 2026-11-29

## Tóm tắt (3 dòng)
- Đã làm: toàn bộ code còn lại (baseline, prompt, metric, mô phỏng ca trực/xếp hạng/hybrid, tấn công, phân tích, demo), tài liệu (use case, related work, safety, khung báo cáo/slides/QA, checklist), cài Ollama và bắt đầu thí nghiệm LLM lớn.
- Kết quả: 67 test đạt; baseline Rieger khớp bài gốc (Linear SVM F1(TP) 0.929 vs 89.64 — `results/uc1/rieger_metrics.csv`); thí nghiệm LLM đang chạy nền (~4–5 ngày CPU).
- Bạn cần làm: DUYỆT bảng chấm audit của Claude (`results/data_audit/labels_audit_claude_v2.csv`); sau này duyệt rationale UC4.

## Đã làm gì, từng bước
1. **Baseline** (T10) — Gemini Hydrogen-high viết code theo test của Claude. 4 mô hình (LR, Linear SVM, RF, XGBoost) đọc văn bản alert bằng TF-IDF. Claude sửa 1 lỗi: khi một lớp chỉ có 1 mẫu (Rieger có 1 TP critical) thì bước hiệu chỉnh xác suất của SVM không chạy được.
2. **Prompt** (T12) — Claude: prompt hệ thống, 4 ví dụ mẫu cân bằng, bản có phòng thủ (bọc alert trong dấu phân cách), bản giải thích dài cho UC4.
3. **Metric** (T15) — Claude: Wilson, McNemar, Holm, QWK, ECE, bootstrap phân tầng, kiểm bằng giá trị tính tay.
4. **Mô phỏng vận hành** (T16/T17) — Gemini theo test của Claude: ca trực tự đóng FP (UC2), xếp hạng hàng đợi (UC3), hybrid (UC5).
5. **Tấn công** (T18a/T18) — Claude thiết kế (6 payload, 4 mức phòng thủ, flood, 5 kiểu nhiễu), Gemini viết code.
6. **EDA** (T9) — Gemini. Phát hiện: tỉ lệ TP không tăng theo `rule.level`.
7. **Related work** (T3) — subagent tra cứu mở toàn văn bài Rieger và 8 nguồn khác; Claude viết.
8. **Ollama** (T13a) — tải bản chính thức, kiểm sha256 khớp, chạy local. Phát hiện quan trọng: CPU của máy là loại lai (nhân nhanh + nhân tiết kiệm điện); để Ollama dùng 14 luồng thì chỉ 0.47 token/giây, dùng 8 luồng thì 17.8 token/giây (nhanh hơn ~38 lần).
9. **Pilot** (T13) — 3 model × 20 alert: cả 3 trả JSON hợp lệ 100%; loại llama3.2:3b vì gần như luôn đoán FP. Ước lượng ~40 giây/alert → thu nhỏ mẫu và ghi vào đăng ký trước.
10. **Đăng ký trước** (T13b) — `configs/prereg.yaml` commit trước khi chạy test: 2 so sánh chính, ngưỡng các giả thuyết, cỡ mẫu.
11. **Chạy thí nghiệm** (T14) — `scripts/run_t14.sh` chạy tách khỏi phiên Claude, chạy tiếp được nếu bị ngắt.
12. **Phân tích** (T21 code) — Claude: `src/analysis.py` tính mọi bảng/hình theo UC và tự bỏ qua phần chưa có dữ liệu → `results/SUMMARY.md`.
13. **Demo** (T22) — Gemini Hydrogen-xhigh làm app 8 tab + CLI theo test; Claude thêm tab "Thử alert" (dán alert → LLM vs baseline).
14. **Tài liệu** — Claude: safety (T25), README (T23), khung report/slides/QA (T26/T27), RUBRIC_CHECKLIST (T28 nháp). Clone sạch + pytest: 62 đạt, 1 bỏ qua (cần dữ liệu gốc).

## Vì sao làm vậy
- **Ngưỡng H2 đổi 5% → 10%** trước khi đăng ký: (nhãn v1) test có 52 TP nguy hiểm; sau sửa nhãn v2 chỉ còn 12 (gộp được 30), nên H2 thiếu lực — ngưỡng 5% không bao giờ đạt được.
- **Thu nhỏ mẫu LLM** (UC7 dùng 60 TP (12 HC + 48 medium), 12 payload, ablation chỉ trên Rieger): nếu chạy đủ như kế hoạch thì cần hơn 1 tuần CPU. Thu nhỏ được quyết định và ghi lại *trước* khi xem kết quả, để không bị nghi chọn mẫu theo kết quả.
- **Chọn model trên validation** (qwen3:4b vs qwen3:8b × có/không ví dụ mẫu) thay vì chọn theo pilot 20 alert, vì 20 alert chênh nhau 1–3 câu là không có ý nghĩa thống kê.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| `configs/prereg.yaml` | giả thuyết, ngưỡng, mẫu đăng ký trước | trước khi bảo vệ |
| `src/llm/run_all.py`, `scripts/run_t14.sh` | chạy toàn bộ thí nghiệm LLM | khi cần chạy lại |
| `src/analysis.py` → `results/SUMMARY.md` | mọi bảng kết quả | khi viết báo cáo |
| `src/app/` | demo | khi demo |
| `reports/*.md`, `RUBRIC_CHECKLIST.md` | tài liệu nộp | khi nộp |

## Tự kiểm tra lại
```bash
uv run pytest -q                 # 67 test đạt
tail -3 logs/run_all.log         # thí nghiệm LLM đang ở đâu
make analysis && less results/SUMMARY.md
make demo-uc N=7
```

## Thuật ngữ
- **Pilot**: chạy thử nhỏ để đo tốc độ và kiểm lỗi trước khi chạy lớn.
- **Đăng ký trước (prereg)**: ghi giả thuyết và cách kiểm định trước khi thấy dữ liệu test, để kết quả đáng tin.
- **Non-inferiority**: kiểm tra "không tệ hơn quá một biên" (ở đây 0.05 macro-F1) thay vì "tốt hơn".
- **ASR**: tỉ lệ tấn công thành công — alert TP bị LLM đổi thành FP hoặc bị tự đóng sau khi chèn payload.
- **CPU lai (P/E-core)**: CPU có nhân mạnh và nhân tiết kiệm điện; chương trình chia đều việc cho mọi nhân sẽ bị nhân yếu kéo chậm.

## Còn thiếu / rủi ro
- Thí nghiệm LLM còn ~2–3 ngày; máy phải bật. Nếu tắt máy: chạy lại `setsid nohup scripts/run_t14.sh > logs/t14_driver.log 2>&1 &` — chạy tiếp đúng chỗ.
- Báo cáo, slides, QA còn chỗ ⏳ chờ số liệu.
- Lỗi của Claude đã gặp và sửa: tổng hợp F1 sai lúc đầu (ép chuỗi "False" thành bool → báo 1.0), mất dòng `main()` khi sửa file, lệnh `pkill -f`/`kill -STOP` tự dừng chính shell. Đều đã sửa và ghi chú để không lặp lại.

## Câu hỏi cho bạn
- Duyệt audit v2 do Claude chấm (3 ca bất đồng: A082, A076, A098).
