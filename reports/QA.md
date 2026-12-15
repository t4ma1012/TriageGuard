# Q&A phản biện (chuẩn bị bảo vệ)

> Số liệu trong câu trả lời lấy từ `results/` (đường dẫn ghi kèm).

**1. Vì sao không fine-tune LLM?**
Mục tiêu là đánh giá kịch bản SOC triển khai nhanh, không có GPU và không có dữ liệu gán nhãn lớn của chính tổ chức. Prompting (zero/few-shot) không cần huấn luyện lại khi có rule mới (UC6). Fine-tune nhỏ (LoRA) là hướng phát triển; với 527 TP train ở AIT thì rủi ro overfit theo kịch bản cao.

**2. Dữ liệu nhỏ (178 alert) thì kết luận được gì?**
178 alert chỉ dùng để đối chiếu với Rieger et al. Nguồn chính là AIT-ADS (184,874 alert sau dedup, 8 kịch bản, chia leave-scenario-out). Mọi tỉ lệ có CI 95%; P1/P2 được đăng ký trước để tránh "câu cá" kết quả.

**3. Có rò rỉ dữ liệu không?**
Đã chặn: chia theo kịch bản (cùng incident không ở cả train và test), hold-out theo rule và thời gian, dedup 60 s, few-shot chỉ lấy từ train và bị loại khỏi mọi tập đánh giá, các trường suy ra nhãn bị cấm. Khi kiểm tra baseline, chúng tôi phát hiện token ngày giờ và đường dẫn "AtomicRedTeam" có thể rò nhãn ở Rieger; ablation cho thấy F1 Linear SVM chỉ đổi 0.921 → 0.920 khi bỏ chúng (phân tích trong phiên, ghi ở `docs/PROGRESS.md`).

**4. `rule.level` chính là nhãn ưu tiên — đưa vào prompt có gian lận không?**
Ở Rieger, nhãn ưu tiên = ánh xạ `rule.level`, nên chúng tôi báo hai cấu hình: hiện `rule.level` (thực tế SIEM luôn hiển thị) và **giấu** (đo khả năng suy luận thật). Ở AIT, ưu tiên theo pha tấn công nên `rule.level` không phải nhãn. Trên Rieger (170 alert), LLM đạt macro-F1 TP/FP 0.642 khi hiện và 0.664 khi giấu `rule.level`; macro-F1 ưu tiên (chấm theo nhãn triage) giảm từ 0.309 xuống 0.146 khi giấu (`results/uc1/rieger_metrics.csv`).

**5. Vì sao dùng model 4B/8B, không dùng GPT/Claude?**
Ngân sách API $0 và nguyên tắc không gửi log ra ngoài. Kết luận vì thế chỉ áp dụng cho LLM mở cỡ nhỏ chạy local; chúng tôi ghi rõ giới hạn này.

**6. Kết quả có ý nghĩa thống kê không?**
P1 non-inferiority với CI bootstrap phân tầng, P2 McNemar trên TP-HC; các so sánh khác hiệu chỉnh Holm. P1: Δmacro-F1 có trọng số (LLM − Linear SVM) = −0.384, CI95 [−0.426, −0.282] → H1a bị bác bỏ. P2: trên 12 TP-HC hai bên không lệch ca nào (p = 1), quá ít mẫu để kết luận (`results/uc1/primary.json`).

**7. Baseline có đủ mạnh không?**
Bốn mô hình (LR, Linear SVM, RF, XGBoost), tuning CV, class weight. Trên Rieger, Linear SVM đạt F1(TP) 0.926 (random CV, `results/uc1/rieger_metrics.csv`), cùng cỡ với 89.64 của bài gốc nhưng cao hơn khoảng 3 điểm (giao thức CV có thể khác) → triển khai hợp lý, chưa chứng minh tái hiện chính xác.

**8. Chi phí thực tế là bao nhiêu?**
Baseline: khoảng 0.1 ms/alert. LLM 8B trên CPU: trung vị 10.4 s, p95 12.8 s (`results/uc1/ait_test_metrics.csv`), tức khoảng 340 alert/giờ trên một máy: đủ cho mức giả định 60 alert/giờ (`configs/cost.yaml`) nhưng không đủ khi bị flood (UC7). USD chỉ là quy đổi giả định theo giá API công khai, không phải chi phí đã trả. Hybrid (UC5) không cho chất lượng cao hơn baseline thuần (`results/uc5/pareto.csv`).

**9. Tự đóng alert có nguy hiểm không?**
Có, nên có luật cứng: không bao giờ tự đóng alert dự đoán high/critical; τ chọn trên validation với điều kiện không bỏ sót TP-HC; báo cận trên Wilson của miss-rate TP-HC trên test. Ở τ = 0.95 LLM chỉ giảm 1.3% workload, đóng nhầm 0/12 TP-HC nhưng cận trên Wilson 24.2% → H2 bị bác bỏ (`results/uc2/h2.json`). Với n = 12, dù không sót ca nào cận trên vẫn vượt 10% (cần ít nhất 35 TP-HC), nên điều kiện này không thể đạt trên tập test hiện có.

**10. Prompt injection có thật sự là mối đe doạ?**
Có: các trường như User-Agent, URI, command line do attacker điều khiển và đi thẳng vào prompt. Tỉ lệ bị tự đóng (12 payload): không phòng thủ 73.0%, delimiter 69.6%, thêm sanitize 48.1%, đánh dấu dữ liệu 58.0%, thêm kiểm tra chéo baseline 0% (`results/uc7/asr_by_defense.csv`, máy 2). Nhãn LLM vẫn bị lật 60.0% ở D3.

**11. Phòng thủ nào hiệu quả nhất?**
Tỉ lệ bị tự đóng (12 payload): D1 delimiter 69.6%, D2 thêm sanitize 48.1%, D3 thêm kiểm tra chéo baseline 0%. H3b (D3 giảm ASR ≥ 50% tương đối, trên 6 payload gốc) được ủng hộ: 78.6% → 0% (McNemar p ≈ 4e-12). D3 chặn được nhờ baseline chứ không nhờ LLM, và attacker thử cả 12 payload vẫn đạt 100% ở D0, D1, D2, D4 (`results/uc7/h3b.json`).

**12. Bộ payload do nhóm tự viết thì ASR có ý nghĩa không?**
ASR phụ thuộc bộ payload; con số là cận dưới của rủi ro với attacker thích nghi. Chúng tôi công bố đủ 12 payload (6 gốc + 6 né lọc) để người khác kiểm lại.

**13. Tính tổng quát sang SOC thật?**
Hạn chế: cả hai bộ dữ liệu từ testbed, nhãn AIT suy ra. UC6: với rule chưa thấy hiệu-của-hiệu +0.356 (p < 0.001), với chia theo thời gian thì không có ý nghĩa (p Holm 0.319) và LLM kém baseline 0.32 (`results/uc6/h3a.json`, máy 2). Không khẳng định hiệu năng ở SOC thật.

**14. Nhãn AIT suy ra có tin được không?**
Quy tắc 3 điều kiện (khung tấn công, rule giàu trong khung, IP attacker) và audit 100 mẫu: nhãn v3: 3 LLM chấm mù (Claude 100/100; GPT và Gemini 98/98, 2 ca không chắc), không có người duyệt bản v3 — chỉ là kiểm tra nhất quán, không phải kiểm chứng bằng con người (`results/data_audit/labels_audit_summary.json`).

**15. Use case có thực tế không?**
UC1–UC3 là công việc hằng ngày của Tier 1; UC2 tương ứng "auto-close" trong SOAR; UC5 là cách giảm chi phí khi LLM đắt/chậm; UC7 xuất phát từ việc log chứa dữ liệu attacker điều khiển. Tiêu chí thành công đo được ghi trong `reports/03_use_cases.md`.

**16. Confidence của LLM có dùng làm xác suất được không?**
Confidence tự báo thường quá tự tin (Xiong et al., 2023). ECE có trọng số 0.104 (không trọng số 0.045), và LLM chỉ trả ba giá trị 0.85 / 0.90 / 0.95 nên gần như không dùng được để xếp hạng độ chắc (`results/uc4/reliability.png`). Vì vậy τ được chọn trên validation, không dùng confidence thô.

**17. Rationale có hallucination không?**
Kiểm tự động trường được trích có tồn tại trong alert + 3 LLM chấm mù ≥ 30 rationale (lấy đa số, không có người chấm) theo thang grounded / hallucination / incomplete (`docs/HUONG_DAN_UC4.md`) Kiểm tự động: 0/40 trích trường không tồn tại. Đa số 3 người chấm: 26 grounded, 8 incomplete, 1 hallucination, 5 chia ba ý. Nhưng đồng thuận thấp (kappa 0.11–0.58): riêng GPT chấm 24/40 là hallucination vì tính cả phán đoán ý đồ không được log chứng minh. H4 không được ủng hộ theo đa số, kết luận phụ thuộc người chấm (`results/uc4/`).

**18. Vì sao không dựng lab Wazuh/Suricata?**
Máy không có Docker và quyết định ưu tiên hai bộ dữ liệu công khai có nhãn (PLAN D1). Hệ quả: không sinh traffic mới; UC7 dùng biến đổi offline. Ghi trong hạn chế.

**19. Few-shot có tốt hơn zero-shot?**
Trên 195 alert validation, 8B đạt macro-F1 0.898 (k = 4) so với 0.668 (k = 0), Δ = +0.230 nhưng CI95 [−0.053, +0.342], McNemar p = 0.286 → chưa xác nhận. Với 4B gần như không khác (0.464 so với 0.462) (`results/uc1/selection_metrics.csv`).

**20. Kết quả có lặp lại được không?**
Seed cố định, temperature 0, cache mọi phản hồi LLM theo hash (model, messages, schema, options), `make all` chạy lại từ cache; ba hoán vị few-shot trên 262 alert cho macro-F1 0.595 / 0.591 / 0.652, tức thứ tự ví dụ làm kết quả dao động đáng kể (`results/uc1/few_shot_order.csv`).

**21. Đạo đức và dual-use?**
Dữ liệu công khai có license; ẩn danh; LLM local. Payload UC7 là câu đơn giản, công bố kèm phòng thủ; không xây công cụ tối ưu payload (`reports/safety.md`).

**22. Nếu LLM thua baseline thì đồ án còn giá trị gì?**
Kết quả âm vẫn có giá trị: nó lượng hoá khoảng cách, chi phí và rủi ro, và chỉ ra chỗ LLM có ích (giải thích, rule mới, hybrid). Chúng tôi báo trung thực mọi giả thuyết bị bác bỏ.
