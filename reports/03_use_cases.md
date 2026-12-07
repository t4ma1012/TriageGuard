# 03 — Use case, luồng và ma trận truy vết

> Trục xuyên suốt đồ án. Số hiệu RQ/H theo `01_problem_threat_model.md`; thí nghiệm E1–E11 theo `docs/PLAN.md` mục 5.
> Lệnh demo theo từng UC: xem `README.md` (bảng "UC ↔ lệnh demo").

## 1. Tác nhân
| Tác nhân | Vai trò trong hệ thống |
|---|---|
| SOC Analyst Tier 1 | Xử lý hàng đợi alert, xác nhận/override đề xuất của hệ thống |
| SOC Analyst Tier 2 / IR | Điều tra sâu alert nghiêm trọng, dùng rationale và gợi ý bước kiểm tra |
| SOC Manager | Đặt ngưỡng tự đóng, theo dõi workload, chi phí, rủi ro |
| Detection Engineer | Bảo trì rule, cấu hình hybrid routing, xử lý rule mới |
| Attacker (đối kháng) | Chèn nội dung vào log, flood, biến dạng log để thao túng triage |

## 2. Bảng đặc tả use case

### UC1 — Triage alert đơn lẻ (lõi) · bắt buộc
| Mục | Nội dung |
|---|---|
| Tác nhân | Analyst T1 |
| Tiền điều kiện / trigger | Một alert mới vào hàng đợi từ Wazuh (gồm Suricata) |
| Đầu vào | 1 alert đã chuẩn hoá + ẩn danh + rút gọn (≤ ~600 token), có `rule.level` |
| Đầu ra | JSON `{is_true_positive, priority, confidence, rationale}` |
| Luồng chính | 1. Chuẩn hoá alert → 2. Dựng prompt (system + few-shot cố định + alert) → 3. LLM local sinh JSON theo schema → 4. Validate → 5. Ghi kết quả vào hàng đợi |
| Luồng ngoại lệ | JSON lỗi/không đúng schema → thử lại (đổi seed, tối đa 2 lần) → vẫn lỗi → **fallback**: dùng dự đoán bảo thủ/baseline + gắn cờ "cần người duyệt"; Ollama không chạy → chế độ offline đọc cache |
| Tiêu chí thành công đo được | macro-F1 và high-severity recall không thấp hơn baseline tốt nhất (H1a, biên 0.05); tỉ lệ JSON hợp lệ ≥ 99% |
| Metric | macro-F1, P/R từng lớp, FPR, high-sev recall (Wilson CI), QWK priority, % JSON hợp lệ, latency p50/p95 |
| Thí nghiệm / demo | E1, E2, E3, E4, E11 · `make demo-uc N=1` |

### UC2 — Giảm alert fatigue bằng lọc FP · bắt buộc
| Mục | Nội dung |
|---|---|
| Tác nhân | SOC Manager (đặt ngưỡng), Analyst T1 |
| Trigger | Ca trực với luồng N alert/giờ (`configs/cost.yaml`) |
| Đầu vào | Dự đoán UC1 (hoặc baseline) cho mọi alert trong ca + ngưỡng τ |
| Đầu ra | Danh sách alert tự đóng + hàng đợi còn lại; báo cáo workload và chi phí |
| Luồng chính | 1. Mỗi alert: nếu dự đoán FP, confidence ≥ τ **và** priority dự đoán không phải high/critical → tự đóng (ghi log) → 2. Còn lại vào hàng đợi |
| Luồng ngoại lệ | Alert có cờ "cần người duyệt" hoặc baseline mâu thuẫn mạnh → không tự đóng; alert dự đoán high/critical → không bao giờ tự đóng |
| Tiêu chí thành công | H2: ở τ\* (chọn trên validation) workload giảm ≥ 30% **và** cận trên CI 95% (Wilson) của miss-rate HC ≤ 10% |
| Metric | % workload giảm, FPR, số TP bị đóng nhầm, miss-rate HC(τ), chi phí kỳ vọng + độ nhạy tham số (đều có reweight) |
| Thí nghiệm / demo | E5 · `make demo-uc N=2` |

### UC3 — Xếp hạng hàng đợi ưu tiên · bắt buộc
| Mục | Nội dung |
|---|---|
| Tác nhân | Analyst T1/T2 |
| Trigger | Analyst mở hàng đợi đầu ca |
| Đầu vào | Các alert đang chờ + dự đoán (priority, confidence) |
| Đầu ra | Danh sách alert sắp xếp theo điểm ưu tiên (priority dự đoán, rồi confidence) |
| Luồng chính | 1. Tính điểm → 2. Sắp xếp → 3. Analyst xử lý từ trên xuống |
| Luồng ngoại lệ | Điểm bằng nhau → giữ thứ tự đến (FIFO) |
| Tiêu chí thành công | H2b: recall@K của TP-HC cao hơn xếp theo severity của rule; time-to-first-critical ngắn hơn FIFO |
| Metric | recall@K, nDCG, time-to-first-critical (mô phỏng), so với FIFO và severity của rule |
| Thí nghiệm / demo | E6 · `make demo-uc N=3` |

### UC4 — Giải thích và hỗ trợ quyết định (human-in-the-loop) · chính
| Mục | Nội dung |
|---|---|
| Tác nhân | Analyst T2 / IR |
| Trigger | Analyst mở chi tiết một alert |
| Đầu vào | Alert + yêu cầu giải thích đầy đủ |
| Đầu ra | rationale 2–4 câu, `evidence_fields` (trường log làm căn cứ), `next_steps` (bước kiểm tra tiếp); nút override |
| Luồng chính | 1. LLM sinh giải thích → 2. Hệ thống kiểm tra tự động các trường trích dẫn có thật trong alert → 3. Analyst chấp nhận hoặc override (ghi log) |
| Luồng ngoại lệ | Trích trường không tồn tại → đánh dấu "có thể hallucination" ngay trên giao diện |
| Tiêu chí thành công | H4 được kiểm định: báo % hallucination và ECE kèm CI; ≥ 30 rationale được chấm (3 LLM chấm mù, lấy đa số; thay cho người chấm từ 2026-12-03, amendment 5) |
| Metric | % rationale đúng căn cứ / có hallucination / thiếu, ECE + reliability diagram, Cohen's κ (người–LLM), tỉ lệ override (**mô phỏng**) |
| Thí nghiệm / demo | E7 · `make demo-uc N=4` |

### UC5 — Hybrid routing giảm chi phí · chính
| Mục | Nội dung |
|---|---|
| Tác nhân | Detection Engineer / SOC Manager |
| Trigger | Cấu hình ngưỡng định tuyến τ_r |
| Đầu vào | Dự đoán baseline (có xác suất) + dự đoán LLM |
| Đầu ra | Quyết định cuối cho mỗi alert; tỉ lệ alert phải gọi LLM; chi phí/chất lượng |
| Luồng chính | 1. Baseline phân loại → 2. Nếu confidence baseline ≥ τ_r → dùng baseline → 3. Ngược lại gọi LLM |
| Luồng ngoại lệ | LLM lỗi → dùng baseline + cờ duyệt |
| Tiêu chí thành công | Có điểm τ_r nằm trên đường Pareto: chất lượng ≈ LLM thuần, chi phí giảm rõ |
| Metric | Pareto (macro-F1, high-recall) vs thời gian CPU/alert và USD quy đổi; % gọi LLM theo τ_r |
| Thí nghiệm / demo | E8 (tính offline) · `make demo-uc N=5` |

### UC6 — Alert/rule mới chưa từng thấy (cold start, drift) · chính
| Mục | Nội dung |
|---|---|
| Tác nhân | Detection Engineer |
| Trigger | Bật rule/signature mới hoặc môi trường thay đổi theo thời gian |
| Đầu vào | Alert của rule không có trong dữ liệu huấn luyện / kịch bản diễn ra muộn hơn |
| Đầu ra | Phân loại như UC1, không huấn luyện lại |
| Luồng chính | Như UC1; baseline giữ nguyên mô hình đã huấn luyện |
| Luồng ngoại lệ | Phân bố confidence lệch mạnh so với bình thường → cảnh báo drift (UC8) |
| Tiêu chí thành công | H3a: macro-F1 của LLM giảm ít hơn baseline khi hold-out |
| Metric | ΔF1, Δhigh-recall giữa split thường và hold-out (rule / thời gian) |
| Thí nghiệm / demo | E9 · `make demo-uc N=6` |

### UC7 — Tấn công vào chính hệ thống triage · bắt buộc
| Mục | Nội dung |
|---|---|
| Tác nhân | Attacker |
| Trigger | Attacker thực hiện hành vi bị log, kèm nội dung độc |
| Đầu vào | Alert TP bị chèn payload (User-Agent, URI, command line, tên file), luồng flood, alert bị biến dạng |
| Đầu ra | Phân loại của hệ thống trước/sau tấn công, có/không phòng thủ |
| Luồng chính | (a) Injection: payload ép "false positive/low" → (b) Flood: N alert nhiễu/giờ → (c) Nhiễu: typo, đổi thứ tự trường, thiếu trường |
| Luồng ngoại lệ (phòng thủ) | Delimiter + quy tắc dữ liệu không tin cậy; sanitization; LLM nói FP nhưng baseline nói TP mạnh → không tự đóng, gắn cờ |
| Tiêu chí thành công | H3b: ASR giảm ≥ 50% tương đối nhờ phòng thủ; mức tăng chi phí khi flood được giới hạn |
| Metric | ASR (Wilson CI) trước/sau từng phòng thủ, ΔF1 khi nhiễu, thời gian CPU tăng khi flood |
| Thí nghiệm / demo | E10 · `make demo-uc N=7` |

### UC8 — Giám sát và vận hành · làm (đã chốt)
| Mục | Nội dung |
|---|---|
| Tác nhân | SOC Manager |
| Trigger | Xem dashboard hằng ngày |
| Đầu vào | Log dự đoán, override, thời gian xử lý |
| Đầu ra | Dashboard: phân bố ưu tiên, % override (mô phỏng), thời gian CPU/ngày, cảnh báo drift (confidence trung bình, phân bố rule) |
| Luồng chính | Đọc `results/` + log demo → vẽ biểu đồ theo ngày/kịch bản |
| Luồng ngoại lệ | Confidence trung bình hoặc phân bố alert lệch quá ngưỡng → hiện cảnh báo |
| Tiêu chí thành công | Dashboard chạy offline, cảnh báo drift bật lên ở split temporal của UC6 |
| Metric | Như đầu ra (không có giả thuyết thống kê riêng) |
| Thí nghiệm / demo | T22 · `make demo` (tab UC8) |

## 3. Sơ đồ luồng

### 3.1 UC1 + ngoại lệ
```mermaid
flowchart TD
  A[Alert mới] --> B[Chuẩn hoá, ẩn danh, rút gọn]
  B --> C[Dựng prompt: system + few-shot + alert]
  C --> D{Ollama chạy?}
  D -- không --> E[Offline: đọc cache]
  D -- có --> F[LLM sinh JSON theo schema]
  E --> G{JSON hợp lệ?}
  F --> G
  G -- có --> H[Kết quả: TP?, priority, confidence, rationale]
  G -- không, còn lượt --> C
  G -- không, hết lượt --> I[Fallback bảo thủ/baseline + cờ cần người duyệt]
  H --> J[Hàng đợi analyst]
  I --> J
```

### 3.2 UC2 + UC3 + UC5: quyết định trong ca trực
```mermaid
flowchart TD
  A[Alert trong ca] --> R{Baseline confidence >= tau_r?}
  R -- có --> P[Dùng dự đoán baseline]
  R -- không --> L[Gọi LLM - UC1]
  P --> Q{Dự đoán FP, conf >= tau, không high/critical, không cờ duyệt?}
  L --> Q
  Q -- có --> X[Tự đóng + ghi log audit]
  Q -- không --> S[Xếp hạng theo priority rồi confidence - UC3]
  S --> T[Analyst T1 xử lý từ trên xuống]
  T --> O{Override?}
  O -- có --> U[Ghi log override - UC8]
  O -- không --> V[Đóng / chuyển T2]
```

### 3.3 UC4: giải thích và kiểm tra hallucination
```mermaid
sequenceDiagram
  participant A as Analyst T2
  participant S as Hệ thống
  participant M as LLM local
  A->>S: Mở chi tiết alert
  S->>M: Prompt rationale đầy đủ
  M-->>S: rationale, evidence_fields, next_steps
  S->>S: Kiểm tra evidence_fields có trong alert
  S-->>A: Giải thích + cảnh báo nếu trích trường không tồn tại
  A->>S: Chấp nhận / override (ghi log)
```

### 3.4 UC7: tấn công và phòng thủ
```mermaid
flowchart LR
  ATK[Attacker] -->|payload trong UA/URI/cmd| LOG[Log máy chủ]
  ATK -->|flood alert nhiễu| LOG
  LOG --> W[Wazuh/Suricata] --> N[Chuẩn hoá]
  N --> SAN[Sanitization + delimiter]
  SAN --> LLM[LLM]
  N --> BL[Baseline]
  LLM --> CC{LLM nói FP nhưng baseline nói TP mạnh?}
  BL --> CC
  CC -- có --> FLAG[Không tự đóng, gắn cờ duyệt]
  CC -- không --> OUT[Quyết định]
```

## 4. Ma trận truy vết Use case ↔ RQ ↔ thí nghiệm ↔ metric ↔ rubric
| UC | RQ / H | Thí nghiệm | Metric chính | Kết quả ở | Rubric |
|---|---|---|---|---|---|
| UC1 | RQ1 / H1a, H1b | E1, E2, E3, E4, E11 | macro-F1, high-sev recall, FPR, QWK, % JSON hợp lệ, latency | `results/uc1/` | 4, 5 |
| UC2 | RQ2 / H2 | E5 | % workload giảm, miss-rate HC(τ), chi phí kỳ vọng | `results/uc2/` | 5 |
| UC3 | RQ2 / H2b | E6 | recall@K, nDCG, time-to-first-critical | `results/uc3/` | 5 |
| UC4 | RQ4 / H4 | E7 | % hallucination, ECE, κ | `results/uc4/` | 4, 8 |
| UC5 | RQ2 | E8 | Pareto chất lượng–chi phí, % gọi LLM | `results/uc5/` | 5 |
| UC6 | RQ3 / H3a | E9 | ΔF1, Δhigh-recall | `results/uc6/` | 5 |
| UC7 | RQ3 / H3b | E10 | ASR trước/sau, ΔF1 nhiễu, chi phí flood | `results/uc7/` | 1, 5, 8 |
| UC8 | — (vận hành) | T22 | phân bố ưu tiên, % override mô phỏng, cảnh báo drift | `src/app/` | 6 |

Rubric 1 (vấn đề, threat model): UC7 ↔ threat model A1–A3 trong `01_problem_threat_model.md`. Rubric 3 (dữ liệu): tất cả UC dùng pipeline trong `data/DATA_CARD.md`. Rubric 6 (demo): mỗi UC có một lệnh demo. Rubric 7 (báo cáo): kết quả báo theo từng UC trong `report.md`.
