# Mục tiêu — Đồ án T30: LLM-based SOC Alert Classification and Prioritisation

## Mục tiêu (3 câu)
Xây pipeline tái lập được để phân loại alert SOC (true/false positive) và gán mức ưu tiên (low/medium/high/critical) bằng LLM (zero-shot, few-shot, output JSON có schema), so với baseline ML cổ điển (SVM, Random Forest, LogReg/XGBoost).
Đánh giá theo use case SOC thực tế: triage (UC1), giảm alert fatigue (UC2), xếp hàng đợi (UC3), giải thích (UC4), hybrid giảm chi phí (UC5), alert mới (UC6), tấn công vào chính hệ thống (UC7).
Nộp đồ án chấm theo rubric 100 điểm (8 tiêu chí — xem đề bài, không được thay đổi rubric).

## Phạm vi
- Dữ liệu: alert IDS/SIEM công khai có license rõ (chốt ở Pha 0, xem docs/PLAN.md) + (tuỳ chọn) alert tự sinh trong sandbox.
- LLM chạy local bằng Ollama trên CPU (ngân sách API = $0, chốt 2026-11-28), cache mọi phản hồi.
- Demo CLI/Streamlit có chế độ offline (đọc cache).

## KHÔNG làm
- Không fine-tune LLM (chỉ prompting) — lý do ghi trong báo cáo.
- Không sinh traffic tấn công ra ngoài sandbox; không dùng dữ liệu thật của tổ chức nào.
- Không bịa số liệu/trích dẫn; số nào cũng sinh từ code và nằm trong `results/`.

## Tiêu chí hoàn thành đo được
1. `make all` tái tạo toàn bộ bảng/hình từ dữ liệu thô hoặc từ cache (không cần API key).
2. `pytest -q` pass.
3. UC1–UC8 mỗi UC có ≥1 thí nghiệm + bảng/hình trong `results/` và mục trong `reports/report.md`.
4. Có `reports/{01_problem_threat_model,02_related_work,03_use_cases,safety,report,slides,QA}.md`, `RUBRIC_CHECKLIST.md`.
5. QA.md ≥ 20 câu; UC4 chấm ≥ 30 rationale.

## Hạn chót
- Không giới hạn cứng (bạn chốt 2026-11-28).

## Ràng buộc
- Máy: WSL2, 14 nhân CPU, 15 GB RAM, không GPU, không Docker (kiểm tra 2026-11-28).
- Python hệ thống 3.14; dùng `uv` tạo venv 3.12 để có wheel ổn định.
- Ngân sách API: $0. Chạy pilot ≤20 mẫu để đo tốc độ trước khi chạy lớn.
