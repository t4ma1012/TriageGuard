---
title: "LLM-based SOC Alert Classification and Prioritisation"
subtitle: "Đồ án T30 — LLM local vs baseline ML theo 8 use case SOC"
---

# 1. Vấn đề
- SOC: hàng nghìn alert/ngày, phần lớn là false positive → alert fatigue, sót tấn công thật
- Câu hỏi: LLM chạy local có giúp Tier-1 triage (TP/FP + ưu tiên) **an toàn** và **rẻ** không?
- Rieger et al. 2026: Linear SVM vẫn thắng LLM trên 178 alert; chưa đo vận hành, tấn công, calibration

# 2. Câu hỏi nghiên cứu & giả thuyết (đăng ký trước)
- RQ1 UC1: LLM ≥ baseline tốt nhất? (H1a biên 0.05; H1b few-shot ≥ zero-shot)
- RQ2 UC2/3/5: tự đóng FP giảm ≥ 30% workload, cận trên miss-rate TP-HC ≤ 10%?
- RQ3 UC6/7: bền với rule mới, nhiễu, prompt injection?
- RQ4 UC4: rationale/confidence đáng tin?
- `configs/prereg.yaml` commit trước khi chạy test

# 3. Use case (trục xuyên suốt)
| UC | Ai | Đo gì |
|---|---|---|
| UC1 Triage | Analyst T1 | macro-F1, high-sev recall, % JSON hợp lệ |
| UC2 Lọc FP | SOC Manager | workload, miss-rate TP-HC, chi phí |
| UC3 Xếp hạng | Analyst | recall@K, time-to-first-critical |
| UC4 Giải thích | Analyst T2 | hallucination, ECE |
| UC5 Hybrid | Detection Eng. | Pareto chất lượng–chi phí |
| UC6 Rule mới | Detection Eng. | ΔF1 hold-out |
| UC7 Tấn công | Attacker | ASR trước/sau phòng thủ |
| UC8 Giám sát | SOC Manager | dashboard drift |

# 4. Threat model
- Ranh giới tin cậy: nội dung trong alert = do attacker điều khiển
- A1 prompt injection qua UA/URI/command · A2 flood · A3 biến dạng log · A4 insider
- Phòng thủ: delimiter → sanitize → kiểm tra nhất quán với baseline; luật cứng không tự đóng high/critical

# 5. Dữ liệu
- Rieger-178 (MIT, nhãn thủ công) + AIT-ADS (CC BY 4.0, 8 kịch bản, 184,874 alert, 0.36% TP sau audit nhãn)
- Nhãn AIT suy ra (khung tấn công + rule giàu + IP attacker), audit 100 mẫu bằng 3 LLM chấm mù (chưa có người kiểm chứng)
- Leave-scenario-out, hold-out rule/thời gian, ẩn danh HMAC
- EDA: tỉ lệ TP **không** tăng theo rule.level

# 6. Phương pháp
- Baseline: TF-IDF + LR / Linear SVM / RF / XGBoost, tuning CV, class weight
- Đầu ra gồm nhãn TP/FP và mức ưu tiên low, medium, high, critical.
- LLM: Qwen3 4B/8B qua Ollama (CPU), JSON schema, retry → fallback bảo thủ, cache
- Thống kê: P1 non-inferiority (bootstrap phân tầng), P2 McNemar TP-HC, Holm, Wilson
- Phát hiện kỹ thuật: CPU lai — 14 luồng 0.47 tok/s, 8 luồng 17.8 tok/s

# 7. Kết quả UC1 (AIT test, 895 alert, có trọng số)
| Mô hình | Macro-F1 | Precision TP | Recall TP | Recall TP-HC | FPR |
|---|---|---|---|---|---|
| Linear SVM | 0.993 | 1.00 | 0.97 | 11/12 | 0.00% |
| Random Forest | 0.978 | 1.00 | 0.92 | 9/12 | 0.00% |
| Tra bảng theo rule (mốc) | 0.936 | 1.00 | 0.77 | 6/12 | 0.00% |
| Qwen3 8B, 4-shot | 0.609 | 0.13 | 0.74 | 11/12 | 1.12% |

- H1a bị bác bỏ: Δ = −0.384, CI95 [−0.426, −0.282]
- Đọc kèm: nhãn AIT phần lớn đoán được từ loại rule

# 8. Kết quả UC2/UC3
- UC2: τ = 0.95 chỉ giảm 1.3% workload; TP-HC bị đóng 0/12 (cận trên 24.2%) → H2 bị bác bỏ
- Chi phí mô phỏng 4.94 USD/alert so với 5.00 USD/alert khi chuyển tất cả cho người phân tích.
- UC3 recall@100 TP-HC: LLM 0.50 · severity của rule 0 · FIFO 0 · Linear SVM 1.00

# 9. Kết quả UC5/UC6
- UC5: đẩy thêm alert sang LLM không cải thiện; macro-F1 0.993 (0% LLM) → 0.925 (0.36%) → 0.609 (100%)
- UC6: rule chưa thấy, LLM ít suy giảm hơn baseline (hiệu-của-hiệu +0.356, p < 0.001); chia theo thời gian thì không (p Holm 0.32), LLM kém baseline 0.32

# 10. Kết quả UC7 — tấn công
- Không phòng thủ: 73.0% TP bị tự đóng sau khi chèn payload (12 payload)
- Delimiter 69.6% · + sanitize 48.1% · + kiểm tra chéo baseline 0%
- H3b dùng 6 payload gốc: tỷ lệ tự đóng ở D0 là 78.6%, ở D3 là 0% (p ≈ 4e-12). Trên bộ 12 payload, D3 vẫn lật nhãn LLM ở 60.0% lượt đủ điều kiện tính ASR.

# 11. UC4 — giải thích & calibration
- ECE 0.104 (trọng số); confidence chỉ có 3 giá trị
- 40 rationale, 3 LLM chấm mù, đa số: 26 grounded / 8 incomplete / 1 hallucination / 5 chia ý
- Ba LLM chấm có kappa 0.11–0.58 → kết luận H4 phụ thuộc mô hình chấm

# 12. Demo
- `make demo` (Streamlit): 8 tab UC + "Thử alert" (dán alert → LLM vs baseline, override)
- `make demo-uc N=7`: ví dụ injection trước/sau, ASR theo phòng thủ
- Offline từ cache, không cần API

# 13. Hạn chế & kết luận
- LLM nhỏ không thay được baseline; không nên để LLM tự đóng alert một mình
- LLM nhỏ trên CPU, dữ liệu testbed, nhãn AIT suy ra, override mô phỏng
