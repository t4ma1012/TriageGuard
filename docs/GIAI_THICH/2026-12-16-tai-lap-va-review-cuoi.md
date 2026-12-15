# Tái lập và review cuối — 2026-12-16

## Tóm tắt (3 dòng)
- Đã làm: clone sạch repo, chạy `make all`; hai AI khác hãng (Codex gpt-6-luna, Gemini 4-hydrogen-xhigh) review; sửa các chỗ sai thật.
- Kết quả: `make all` thoát 0, 85 test đạt; số AIT trùng khớp; số baseline Rieger lệch ≤0.01 vì file cũ sinh bằng code cũ (đã sinh lại). Không ý review nào đổi kết luận chính.
- Bạn cần làm: đọc `reports/report.md`, luyện `reports/QA.md`, nộp.

## Đã làm gì, từng bước
1. Clone repo vào thư mục tạm, `uv sync`, `make all` (Claude chạy) — thoát 0, 85 test đạt.
2. So `results/SUMMARY.md` bản sạch với bản chính — chỉ lệch ở Rieger baseline (file `baseline_preds_rieger.parquet` bản chính từ 3/12). Sao lưu bản cũ vào `~/bak-20261215-2335`, dùng bản của clone, chạy lại `src.analysis`, cập nhật số trong report và QA.
3. Gemini review diff (Claude chạy `agy`) — 12 ý; Codex kiểm chứng 12 ý đó trên code — phần lớn đúng nhưng không đổi kết luận; ý nDCG Codex nêu thêm là báo động giả (công thức khớp discount chuẩn, chuẩn hoá cùng công thức).
4. Sửa: câu "H3a: có" gây hiểu nhầm trong `SUMMARY.md`; mô tả flood trong report; câu "khớp 89.64" quá mạnh trong QA; thêm mục hạn chế thống kê trong report §11.

## Vì sao làm vậy
- Chỉ sửa lỗi gây hiểu nhầm hoặc sai số; không đổi phương pháp sau khi đã thấy kết quả (tránh nghi ngờ chọn kết quả). Các ý thống kê còn lại ghi thành hạn chế.

## File thay đổi
| File | Thay đổi gì | Khi nào bạn cần đọc |
|---|---|---|
| src/analysis.py | đổi câu kết luận H3a thành chỉ chiều | khi hỏi H3a |
| reports/report.md | số Rieger baseline, mô tả flood, hạn chế §11 | luôn |
| reports/QA.md | sửa câu "khớp bài gốc" | khi luyện hỏi đáp |
| results/SUMMARY.md, results/uc1/rieger_metrics.csv | sinh lại | để đối chiếu |
| docs/critiques/review-cuoi-*.md, review-codex-lan2.md | kết quả review | khi cần trả lời phản biện |

## Tự kiểm tra lại
```bash
.venv/bin/python -m pytest -q
make all
```
Kết quả mong đợi: 85 passed; `results/SUMMARY.md` không đổi (trừ sai số làm tròn).

## Thuật ngữ
- McNemar: kiểm định so sánh hai phương pháp trên cùng các mẫu.
- Bootstrap CI: khoảng tin cậy lấy bằng cách lấy mẫu lặp.

## Còn thiếu / rủi ro
- DiD bootstrap (H3a) chưa sửa/chạy lại; có thể làm CI hơi lệch.
- Máy 2 (Windows, RTX 4050) do bạn của bạn chạy, tôi không kiểm lại trên Windows; hai máy khác nhau 1–2% nhãn dự đoán.
- Codex trong tài khoản này chỉ có `gpt-6-luna`, không có tầng mạnh hơn.
- Ablation `temp07` giống hệt tham chiếu (chưa giải thích), `no_rule` không làm giảm điểm (chưa giải thích).

## Câu hỏi cho bạn
- Không có câu hỏi mới.
