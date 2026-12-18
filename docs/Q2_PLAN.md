# Q2_PLAN — kế hoạch đưa bản thảo `reports/q2_manuscript.md` tới mức có thể nộp

Cập nhật: 2026-12-16 (bản đầu). Người viết: Claude. Chưa commit, chưa gửi bài.
Phạm vi: chỉ ghi kết quả đã có trong `results/`. Phần nào chưa có ghi rõ là CHƯA CÓ. Không dùng gì quan sát được sau khi xem test để đổi tiêu chí G1 (xem mục 5).

## 1. Cách đọc cột "Loại bằng chứng"
- **ĐK** (đăng ký trước): giả thuyết/chỉ số nằm trong `configs/prereg.yaml` bản đầu (2026-11-28), trước khi chạy test.
- **ĐK-phụ**: có trong prereg nhưng thuộc họ phụ hiệu chỉnh Holm hoặc có ngưỡng, không phải P1/P2.
- **TD** (thăm dò): thêm sau khi đã thấy một phần kết quả, hoặc ghi là exploratory trong amendment. Chỉ dùng để diễn giải, không dùng làm kết luận chính.
- **ĐK-ngoài**: giao thức viết trước khi mở dữ liệu GUIDE (amendment 8, 2026-12-16, commit `2494f8c`), kết quả LLM đã có (18/12): G1 không đạt (C14).
- Prereg ở đây là file trong repo (có lịch sử git), không phải đăng ký ngoài (OSF, AsPredicted). Reviewer có thể không coi là "preregistration" đúng nghĩa; cần nói rõ trong bài (đã nói ở mục 4 của bản thảo).

## 2. Bảng claim → nguồn → hạn chế → tiêu chí sẵn sàng nộp

| # | Claim trong bản thảo | Nguồn kết quả cụ thể | Loại | Hạn chế chính | Tiêu chí sẵn sàng nộp |
|---|---|---|---|---|---|
| C1 | LLM 8B thua SVM trên AIT test: 0.609 vs 0.993, Δ −0.384 [−0.426, −0.282]; không thua kém trong biên 0.05 bị bác bỏ | `results/uc1/primary.json`, `results/uc1/ait_test_metrics.csv` | ĐK (P1) | Một model; nhãn AIT suy ra; precision có trọng số nhạy với 8 FP (trọng số ≈110) | Thêm ít nhất 1 LLM mạnh hơn chạy cùng giao thức, hoặc ghi rõ phạm vi "một model nhỏ" trong tiêu đề/abstract (đã ghi trong abstract) |
| C2 | Trên Rieger-178: LLM 0.642 (hiện level) / 0.664 (giấu) vs SVM 0.912 (CV ngẫu nhiên) / 0.801 (CV nhóm) | `results/uc1/rieger_metrics.csv` | ĐK (so sánh), nhưng giao thức không cân xứng | SVM là trung bình 3 lần CV, LLM chạy 1 lần; chưa có CI cho hiệu | Tính CI cho hiệu trên cùng 170 alert (leave-one-out hoặc bootstrap theo alert) trước khi viết "thua" trong tiêu đề |
| C3 | Điều khiển "tra theo mô tả rule" đạt 0.936 trên AIT test → nhãn AIT phần lớn do loại rule quyết định | `results/uc1/ait_test_metrics.csv` (hàng `ref_rule_lookup`) | **TD** (amendment 2026-12-04, thêm sau khi thấy baseline test) | Thêm sau dữ liệu; chưa có điều khiển tương tự cho Rieger | Nêu rõ "thăm dò" ở mọi chỗ; thêm điều khiển cho Rieger; kiểm tra bằng nhãn độc lập (C11) |
| C4 | Tự đóng theo confidence giảm workload 1.3%, đóng 0/12 TP-HC (Wilson trên 24.2%), 0/181 TP | `results/uc2/h2.json` | ĐK-phụ (H2, ngưỡng đặt trước) | n=12 TP-HC nên không thể chứng minh an toàn dưới 10% (prereg đã nói trước); confidence chỉ 3 giá trị | Hoặc ≥35 TP-HC (ước tính trong báo cáo), hoặc nói rõ trong bài rằng đây là kết quả "không đủ lực" |
| C5 | LLM có recall@K TP-HC cao hơn severity của rule (0.50 vs 0 tại K=50,100) nhưng thấp hơn baseline (1.00) | `results/uc3/ranking.csv` | ĐK-phụ (H2b, chỉ ước lượng điểm) | 12 TP-HC, không có kiểm định | Không đưa vào abstract như phát hiện; giữ ở mức mô tả |
| C6 | Hybrid không giúp: F1 0.993 → 0.925 khi 0.36% sang LLM | `results/uc5/pareto.csv` | TD | Một seed baseline | Giữ mô tả |
| C7 | Shift theo rule: DiD +0.356 [0.246, 0.423]; LLM−baseline trên hold-out −0.027 [−0.087, +0.027]; shift theo thời gian không phân biệt được, LLM−baseline −0.325 [−0.403, −0.088] | `results/uc6/h3a.json` (máy 2), `results/replication_machine1/uc6/h3a.json` | ĐK-phụ (H3a, Holm) | Bootstrap DiD lấy mẫu trên tầng gộp (Codex và Gemini cùng chỉ ra, chưa sửa); hai máy khác dấu ở Δ thời gian của LLM; một seed baseline | Sửa bootstrap DiD, chạy lại, xem kết luận "rule" còn đứng không (xem mục 4, thử nghiệm T2) |
| C8 | Prompt injection: tỉ lệ tự đóng 0.730 (D0), 0.696 (D1), 0.481 (D2), 0.580 (D4), 0 khi có cổng thứ hai (D3/D5); 6 họ gốc D0 0.786 → 0, McNemar b=39 c=0 | `results/uc7/asr_by_defense.csv`, `results/uc7/h3b.json` | ĐK-phụ (H3b), 6 họ mở rộng là TD | Đơn vị McNemar (39 alert, `any()`) khác đơn vị tỉ lệ (234 cặp); n khác nhau giữa cấu hình vì điều kiện trên LLM đúng khi sạch; D3/D5 tính offline bằng baseline | Chạy lại kiểm định với cụm (alert) đúng, hoặc bỏ p-value và báo tỉ lệ + Wilson; mô tả ASR có điều kiện |
| C9 | Cổng thứ hai chặn tự đóng; best-of-N đạt 100% ở D0,D1,D2,D4 và 0% ở D3,D5 (Wilson trên 8.8%, 7.9%) | `results/uc7/asr_adaptive.csv`, `results/uc7/asr.csv` | TD (amendment 2026-11-29) | Attacker không nhắm vào baseline; best-of-N là chọn không phải tối ưu; kết quả chỉ trên 6+6 họ | Thử attacker nhắm vào baseline (xem T3); nếu không làm thì giữ câu giới hạn như trong bản thảo |
| C10 | Phòng thủ mức prompt chỉ giúp một phần: họ gốc D2 0.798 → 0.354, họ mở rộng 0.663 → 0.608; D1/D2 làm recall sạch giảm 0.78 → 0.67; D4 nâng FPR sạch 0.02 → 0.14 | `results/uc7/asr_by_family.csv`, `results/uc7/clean_quality.csv` | TD | Recall sạch của D3/D5 (0.98) là của hệ LLM+baseline, không phải LLM | Ghi nhãn rõ trong bảng; thêm cột "recall của LLM riêng" nếu có |
| C11 | Nhãn AIT v3 nhất quán với 3 LLM chấm mù (100/100, 98/98, 98/98), không có người kiểm | `results/data_audit/labels_audit_summary.json` | TD | Người chấm thấy cùng loại bằng chứng mà luật gán nhãn dùng → không độc lập | **Cần người thật** kiểm ít nhất 100 nhãn (kể cả không phải chuyên gia SOC, nhưng ghi rõ), tính kappa |
| C12 | Rationale: 0/40 trích trường không tồn tại; theo đa số 26 grounded / 8 incomplete / 1 hallucination / 5 chưa quyết; kappa 0.58, 0.11, 0.11 | `results/uc4/h4.json`, `results/uc4/labels_rating_summary.json` | ĐK-phụ (H4), người chấm là LLM (amendment 2026-12-03) | Bất đồng lớn giữa người chấm; không có người | Người thật chấm lại, hoặc hạ phát biểu xuống "khả thi nhưng chưa kiểm" |
| C13 | Hai máy trùng nhãn TP/FP 98.8%, `test_main` 892/895 | `results/machine2/agreement.csv` | ĐK (amendment 7, trước khi máy 2 có kết quả) | Cùng prompt, phần cứng khác; chưa chạy lại toàn bộ bằng một máy | Nếu có thể, chạy UC1 test_main trên máy 2 đã có; chưa chạy UC1–UC5 trên máy 2 (ghi rõ) |
| C14 | Kiểm ngoài GUIDE: SVM 0.684 [0.658, 0.711]; 0.760 khi bỏ BP; chỉ 561 văn bản khác nhau trong 1.200 incident; cụm theo tổ chức [0.643, 0.725] | `results/guide/baseline.json`, `results/guide/clusters.json` | ĐK-ngoài (giao thức), cụm và overlap là TD | ID số ẩn danh; prompt Wazuh; không có priority; chạy trên máy 2, không ghi tỉ lệ GPU/CPU nên không báo độ trễ | Đã báo G1 đúng như tính ra (C16) |
| C16 | GUIDE, Qwen3-8B (1.200/1.200 hợp lệ, 0 fallback): macro-F1 0.469 so SVM 0.684, Δ −0.215 [−0.248, −0.182]; **G1 không đạt**. Bỏ BP: Δ −0.334. Cụm tổ chức Δ [−0.264, −0.161], cụm văn bản [−0.285, −0.110]. Ngưỡng 0.95: đóng 0 incident (độ tin cậy tối đa của dự đoán không-TP là 0.90), 0/400 TP đóng nhầm, Wilson trên 0,95%. Quét ngưỡng 0.90 (TD): đóng 62,8% nhưng 264/400 TP | `results/guide/comparison.json`, `results/guide/clusters.json` | **G1 là ĐK-ngoài (viết trước dữ liệu)**; cụm, tập con văn bản, quét ngưỡng là TD | Một model, một prompt Wazuh, mẫu 1.200 với 561 văn bản khác nhau; không khẳng định LLM nói chung | Model mạnh hơn (T1) hoặc prompt viết cho GUIDE chỉ như thăm dò mới, ghi amendment trước |
| C17 | GUIDE, Gemma3-4B (TD, chọn trước khi có dự đoán): macro-F1 0.267; so SVM −0.417 [−0.448, −0.386]; so Qwen3 −0.202 [−0.230, −0.173]; đồng thuận 47,2%; gán TP cho 90,7% incident; đóng 0 ở 0.95 | `results/guide_gemma/comparison.json` | TD, không thuộc G1 hay T30; bỏ `think` | Hai model khác họ, không phải hai cỡ; chưa tính cụm tổ chức; độ trễ không so sánh được | Không dùng để chọn lại cấu hình |
| C18 | Prompt GUIDE (TD): Qwen3 +0,073 [0,055, 0,090] (0,542; so SVM −0,142 [−0,174, −0,110]); Gemma +0,030 [0,011, 0,049] (0,297); tương tác +0,043 [0,016, 0,069]; ngưỡng 0,95 đóng 0 incident | `results/guide_prompt/comparison.json` | TD, sau G1, không thay G1 | Một prompt, viết sau khi thấy kết quả kém; đổi nhiều thứ cùng lúc; Qwen3 offload CPU 36,5%; cùng mẫu 561 văn bản | Chỉ báo là độ nhạy (cụm theo văn bản: Gemma [−0,002, 0,069], tương tác [−0,043, 0,098]); muốn kết luận hơn cần prompt khác hoặc mẫu khác, ghi amendment trước |
| C15 | Pipeline tái lập: 85 test pass, bản clone sạch `make all` thoát 0 | `docs/GIAI_THICH/2026-12-16-tai-lap-va-review-cuoi.md` | — | Bản chạy sau khi sửa số Rieger; GUIDE chưa vào `make all` | Thêm GUIDE vào quy trình tái lập sau khi hoàn thành; chạy lại clone sạch |

## 2b. Amendment (trạng thái so với dữ liệu), nguồn `configs/prereg.yaml`

| # | Ngày | Nội dung | Trước/sau thông tin | Ghi chú cho reviewer |
|---|---|---|---|---|
| 1 | 2026-11-29 | Nhãn AIT v2: alert Suricata "Generic Protocol Command Decode" luôn FP | Sau audit nhãn (Claude chấm mù 100 mẫu), trước mọi kết quả LLM trên test | Làm TP-HC test từ 52 xuống 12; có thể bị đọc là chỉnh luật gán nhãn theo audit |
| 2 | 2026-11-29 | UC7: tập tấn công = mọi TP-HC + TP-medium đủ 60 | Trước kết quả test | Hệ quả của amendment 1 |
| 3 | 2026-11-29 | Thăm dò: TP-HC gộp, 6 họ mở rộng, attacker thích nghi | "Trước khi có kết quả test" (theo prereg) | Thăm dò, không thay giả thuyết chính |
| 4 | 2026-12-03 | Sửa lỗi sau review chéo (nhãn v3 theo (rule_id, rule_desc), v.v.) | Chỉ có dự đoán trên validation, chưa có metric test | Lỗi cài đặt so với thiết kế |
| 5 | 2026-12-03 | Người chấm là 3 LLM thay người | Trước rationale UC4 | Đã ghi hạn chế; cần người thật (C11, C12) |
| 6 | 2026-12-04 | Thêm mốc tra-rule | **Sau** khi thấy baseline trên test | Thăm dò |
| 7 | 2026-12-04 | UC6, UC7, ablation chạy trên máy 2 | Trước khi máy 2 có kết quả | Không trộn dự đoán hai máy trong một so sánh |
| 8 | 2026-12-16 | Kiểm ngoài GUIDE (G1) | Trước khi mở dữ liệu GUIDE | Một số lựa chọn triển khai (5.000 train, 200 few-shot) ghi trong `docs/GUIDE.md`, không có trong amendment |

## 3. Đối chiếu số với nguồn (đã làm 2026-12-16)
Một script đọc trực tiếp file kết quả và kiểm chuỗi số tương ứng có trong `reports/q2_manuscript.md`: 34 số, không lệch (P1 diff và CI; 6 mô hình AIT macro-F1; precision LLM, recall tra-rule; workload, Wilson TP-HC và TP; DiD luật chưa thấy; LLM−baseline thời gian; ASR D0–D4, 0.786; recall/FPR sạch; 4 số Rieger; ECE; 2 số GUIDE và CI cụm; giờ CPU flood). Ngoài script, tôi đọc tay: `asr_by_family.csv` (0.798→0.354, 0.663→0.608), `asr_adaptive.csv`, `pareto.csv` (0.36%, 0.925), `labels_audit_summary.json` (v3: 50/50, 49/49, 49/49).
**Chưa đối chiếu được:** các mô tả về Rieger et al. (2026) lấy từ `reports/02_related_work.md` (đã đọc toàn văn trước đó, nhưng tôi không mở lại bài gốc hôm nay); tên tạp chí của Baruwal Chhetri 2024 (file ghi "ACM TOIT", chưa mở lại); danh sách tác giả đầy đủ của Ismail 2025, Liu 2023, Kadavath 2022 và bài GUIDE (arXiv 2407.09017, chỉ biết tiêu đề và mã arXiv); số liệu mô tả "một rater 100/100" (đọc từ json, đúng cho Claude).

## 4. Phản hồi reviewer giả định và phép thử thật sự có thể đổi kết luận

Mỗi mục: lời phê → trả lời hiện tại → phép thử nào có thể đổi kết luận (không đổi → ghi "không đổi").

**R1. "Chỉ một model 8B; kết luận LLM thua là kết luận về model nhỏ."**
Trả lời hiện tại: đồng ý, bản thảo giới hạn phạm vi ở tiêu đề phụ, abstract và mục 6–7.
*T1 — thêm một LLM mạnh hơn (hoặc 14B–32B) trên: 262 alert test lặp, 23 TP-HC gộp, 170 alert Rieger.* Có thể đổi: nếu model mạnh vượt hoặc ngang baseline trên Rieger nhưng vẫn thua trên AIT, kết luận trở thành "nhãn AIT khác nhau"; nếu vẫn thua cả hai, kết luận bền. Cần amendment trước khi chạy. Chưa làm.

**R2. "Nhãn AIT do luật suy ra nên baseline thắng là hiển nhiên."**
Trả lời hiện tại: chấp nhận; đã có điều khiển tra-rule 0.936 (thăm dò) và Rieger (nhãn thủ công).
*T2 — người thật kiểm 100 nhãn + tính lại P1 trên tập nhãn sửa nếu có lỗi.* Có thể đổi độ lớn khoảng cách, ít khả năng đổi dấu (khoảng cách 0.38). *T2b — điều khiển tra-rule cho Rieger.* Không đổi kết luận chính, giúp reviewer.

**R3. "McNemar của H3b dùng đơn vị khác với tỉ lệ; D3 chặn vì baseline, không phải đóng góp."**
Trả lời hiện tại: đã khai ở mục 5.5 và 7; an toàn đến từ cổng thứ hai.
*T3 — McNemar/GEE hoặc bootstrap theo cụm alert trên 234 cặp, và attacker nhắm vào baseline.* Phép thử đầu: p-value có thể đổi nhưng kết luận D0 0.786 → D3 0 gần như không đổi vì D3 = 0 (b = 39, c = 0). Phép thử thứ hai (attacker thích nghi vào baseline) **có thể đổi** kết luận "0% ở D3/D5"; chưa làm, và rủi ro lớn nhất của phần an toàn.

**R4. "Bootstrap DiD (H3a) sai tầng; kết luận 'rule' có thể sai."**
Trả lời hiện tại: đã ghi là hạn chế.
*T4 — sửa bootstrap phân tầng theo (tầng, thuộc tập nào) và chạy lại.* Có thể đổi CI/p của hold-out rule (hiện +0.356, Holm < 0.001; khoảng cách lớn nên khó đổi dấu) và của temporal (đã không có ý nghĩa). Dự đoán của tôi là không đổi dấu, nhưng chưa chạy nên không chắc.

**R5. "12 TP-HC; kết luận an toàn và rationale thiếu lực."**
Trả lời hiện tại: đồng ý; đã ghi Wilson trên 24.2%.
*T5 — gộp thêm kịch bản AIT hoặc dataset khác để đạt ≥35 TP-HC.* Có thể đổi: nếu 0/35 thì cận trên Wilson còn khoảng 10%; nếu có 1 ca bị đóng nhầm thì kết luận "an toàn" mất.

**R6. "GUIDE: ID số, prompt Wazuh, không công bằng."**
Trả lời hiện tại: đồng ý; G1 cố định từ trước khi có dữ liệu, chỉ là kiểm khái quát.
*T6 — chạy LLM trên 1.200 incident rồi báo G1.* Có thể đổi: nếu LLM không thua quá 0.05 so với SVM 0.684 thì khác với AIT và cần giải thích (có thể vì SVM ở đây yếu); nếu thua thì khớp. Phép thử bổ sung không đổi G1: trần theo văn bản (nhãn đa số mỗi văn bản) để biết 0.684 yếu vì dữ liệu hay vì mô hình.

**R7. "Hai máy, nhiều amendment, có thể chọn kết quả."**
Trả lời hiện tại: bảng amendment ở mục 2b dưới đây; cùng prompt 100%.
Không có phép thử đổi kết luận; cần bảng một trang liệt kê amendment và trạng thái (trước/sau dữ liệu) trong phụ lục.

**R8. "Tác động trọng số: 8 FP trọng số ≈110 quyết định precision."**
Trả lời: đã ghi; báo thêm số không trọng số (QWK 0.774 so với 0.128 có trọng số).
*T7 — tăng mẫu FP test từ 714 lên toàn bộ hoặc ≥3000.* Có thể đổi precision có trọng số (hiện 0.132), khó đổi macro-F1 vì khoảng cách lớn. Tốn nhiều giờ LLM; ưu tiên thấp.

Xếp theo khả năng **đổi kết luận** (cao → thấp): T3b (attacker nhắm vào baseline), T1 (model mạnh), T5 (≥35 TP-HC), T6 (GUIDE G1, đã chạy: không đạt), T4 (bootstrap DiD), T2 (nhãn người thật), T7.

## 5. Quy tắc cố định cho GUIDE (không đổi sau khi xem dữ liệu)
- Tiêu chí G1: macro-F1 có trọng số TP/không-TP (FP và BP gộp), không thua kém biên 0.05, cận dưới CI95% bootstrap ghép cặp phân tầng theo grade; ghi trong amendment 8 trước khi tải dữ liệu.
- Các phân tích sau khi thấy baseline (bỏ BP 0.760; văn bản đã gặp 0.676, mới 0.693; cụm theo tổ chức và văn bản) là **thăm dò**, không đổi định nghĩa nhãn, mẫu, chỉ số hay biên.
- Cấu hình LLM giữ nguyên (qwen3:8b, k=4, τ=0.95). Ví dụ few-shot lấy từ GUIDE train theo đúng amendment.
- Nếu tên cột khác bài báo chỉ đổi adapter (đã xảy ra: ID số ẩn danh), có ghi trong `docs/GUIDE.md`.
- Phần mô tả "ID số, LLM chỉ thấy tên chiến thuật, mã kỹ thuật, loại thực thể" và "giữ system prompt Wazuh" là độ lệch đã khai; không sửa prompt để cải thiện G1.

## 6. Việc còn thiếu (ghi rõ để người nộp quyết định)
Thiếu, theo thứ tự cần: (1) ~~dự đoán Qwen3 trên GUIDE~~ đã có 18/12 (G1 không đạt); (2) một LLM mạnh hơn (T1); (3) người thật kiểm nhãn AIT và rationale (T2); (4) sửa McNemar, CI [0,0], bootstrap DiD, `hc_k`; (5) attacker nhắm vào baseline (T3b); (6) tìm tài liệu 2025–2026 về LLM triage cảnh báo để viết related work (bản thảo mới có 11 nguồn đã kiểm, chưa có khảo sát có hệ thống); (7) chọn tạp chí và kiểm hình thức (độ dài, mẫu, yêu cầu dữ liệu), chưa làm; (8) hình/biểu đồ cho bản thảo (chưa có hình nào trong bản thảo); (9) bảng amendment một trang; (10) kiểm tra đạo đức: công bố payload (bản thảo cố ý không mô tả payload; cần quyết định có công bố mã tấn công hay không).

Tiêu chí tổng thể "sẵn sàng nộp": hoàn thành (1), (4), và ít nhất hai trong {(2), (3), (5)}; mọi số trong bản thảo qua script đối chiếu; bản thảo không còn `[PENDING]`; clone sạch `make all` qua.

## 7. Giới hạn của chính kế hoạch này
Dựa trên số trong `results/` và báo cáo hiện có; không chạy thí nghiệm mới, không mạng. Đánh giá "có thể đổi kết luận" là phán đoán, trừ khi ghi "chưa chạy". Chưa đọc `src/guide_eval.py`, `src/data/guide.py`, `src/guide_bundle.py`.

## 8. Kế hoạch cập nhật ngày 18/12

Định vị bài quanh tính hợp lệ của nhãn và hệ quả của quyết định tự đóng khi triage bằng một LLM nhỏ chạy cục bộ. SVM, tra nhãn và các phân tích độ nhạy giúp xác định phần nào của kết quả phụ thuộc vào cách dựng benchmark. Bảng dưới đây thay danh sách ưu tiên cũ ở mục 6.

| Ưu tiên | Việc cần khép | Bằng chứng cần có |
|---|---|---|
| P0 | Kiểm tra độ nhạy thống kê trên kết quả đã lưu | Đã chạy UC6 với bootstrap theo tầng nhãn và tập xuất hiện, giữ liên kết cho alert chung. Kết luận về rule chưa thấy và thời gian giữ nguyên. Với tỷ lệ đóng nhầm bằng 0, nêu mẫu số và cận trên theo đơn vị phân tích. |
| P0 | Đối chứng GUIDE và G1 | Đã chạy đối chứng văn bản trùng, tra nhãn từ train, phân nhóm tổ chức và xuất hình CI. **Đã xong 18/12:** 1.200 dự đoán thật, ID và hash khớp, `src.guide_eval analyze` và `src.guide_clusters --predictions` đã chạy; G1 không đạt (C16). |
| P1 | Tách ảnh hưởng của mô hình khỏi ảnh hưởng của nhãn | Nếu có tài nguyên, chọn trước model thứ hai, cả phiên bản và cấu hình, rồi chạy trên cùng mẫu, prompt và tiêu chí. Báo cả fallback, latency và khác biệt phần cứng. Nếu giữ thiết kế một model, thu hẹp tiêu đề, abstract và kết luận tương ứng. |
| P1 | Kiểm chứng độc lập bằng người chấm | Ưu tiên một vòng với hai người chấm mù có chuyên môn. Dùng mẫu AIT v3 và mẫu rationale UC4, ghi riêng ca không đủ bằng chứng, đồng thuận trước phân xử và giả định khi chấm priority. Kết quả hiện tại của ba LLM chỉ phản ánh mức nhất quán dưới quy trình đó. |
| P1 | Ghi đúng ranh giới của bằng chứng phòng thủ | Ưu tiên phân tích hồi cứu trên dự đoán sạch đã lưu và báo độ nhạy của chính sách tự đóng theo ngưỡng và cỡ mẫu. Kết quả UC7 hiện chỉ hỗ trợ kết luận về các cấu hình đã đo. |
| P2 | Hoàn thiện bài theo tạp chí mục tiêu | Bổ sung đối chiếu bài gần nhất, kiểm metadata còn thiếu, chọn tạp chí theo phạm vi và xác minh Q2 theo hệ xếp hạng, ngành và năm mà nơi đánh giá dùng. Sau đó áp template, yêu cầu dữ liệu và checklist tác giả. |

Tái tạo đối chứng bằng `.venv/bin/python -m src.guide_text_diagnostics` sau khi tạo baseline và kết quả phân cụm GUIDE. Tái tạo độ nhạy UC6 bằng `.venv/bin/python -m scripts.q2_uc6_sensitivity`. Mọi phân tích bổ sung sau khi đã xem test được trình bày là thăm dò. Quy trình T30 đã chốt dùng bộ tài liệu riêng.

**Model thứ hai (P1), trạng thái thăm dò.** Đã chọn trước `gemma3:4b` (Ollama, 3,4 GB, vừa RTX 4050, họ khác Qwen3) trước khi có dự đoán của nó. Cùng mẫu, prompt, schema và ngưỡng, chỉ bỏ `think` vì Gemma3 không hỗ trợ; hash yêu cầu và cache tách riêng. Gói `guide_gemma_machine2.zip`, mã `src/guide_gemma_eval.py`, hướng dẫn ở `docs/GUIDE.md`. Đây là phân tích thăm dò, **không** thay G1 hay quy trình T30, và không dùng để chọn lại cấu hình. Chưa chạy suy luận thật. Báo kèm fallback và độ trễ, ghi rõ khác biệt phần cứng (RTX 4050 so với máy 2).

**Cập nhật 18/12: kết quả GUIDE.** Qwen3-8B không đạt G1 (Δ −0,215, CI [−0,248, −0,182]); ba phân tích độ nhạy cùng chiều. Phát biểu trong bài giới hạn ở cấu hình này (một model, prompt Wazuh, 561 văn bản khác nhau); chỉ G1 là tiên nghiệm, mọi thứ còn lại (cụm, quét ngưỡng, Gemma) là thăm dò. Gói T30 không đổi. Chưa có trong bài: model mạnh hơn, prompt dành riêng cho GUIDE, cụm tổ chức cho Gemma.

**Thử nghiệm prompt GUIDE (thăm dò, đã chạy 19/12).** Gói `GUIDE-prompt-machine2` trả về hợp lệ (1.200 ID, hash, model, 0 fallback, digest trùng lần chạy cũ, Ollama 0.40.17). Chỉ đổi system prompt. Qwen3-8B 0,469 → 0,542 (hiệu prompt +0,073 [0,055, 0,090]); so SVM −0,142 [−0,174, −0,110]: vẫn dưới −0,05, G1 không đổi. Gemma3-4B 0,267 → 0,297 (+0,030 [0,011, 0,049]); so SVM −0,387 [−0,422, −0,356]. Tương tác Qwen3 trừ Gemma +0,043 [0,016, 0,069]. Ngưỡng 0,95: không model nào đóng incident. Hạn chế: một prompt viết sau khi biết hai model kém; đổi nhiều yếu tố cùng lúc; Qwen3 chạy 63,5% GPU và phần còn lại trên CPU (lần chạy cũ không ghi tỉ lệ), nên độ trễ không so sánh được; cùng 1.200 incident và 561 văn bản. Cụm (TD, `src.guide_prompt clusters`, cùng một lần lấy mẫu cho cả 4 bộ dự đoán, 2.000 lần): theo tổ chức Qwen3 [0,041, 0,106], Gemma [0,005, 0,057], tương tác [0,001, 0,083]; theo văn bản [0,009, 0,120], [−0,002, 0,069], [−0,043, 0,098]. Tương tác không còn phân biệt được với 0 khi tôn trọng văn bản trùng. Số liệu: `results/guide_prompt/comparison.json`, bản thảo §5.7. Cụm: `results/guide_prompt/clusters.json`.

**Track giám sát thăm dò trên GUIDE (19/12), không phải LLM.** Boosting trên đặc trưng cấu trúc, đóng băng trên CV nhóm theo tổ chức, holdout 6.000 incident mới chấm một lần: macro-F1 có trọng số 0,706 [0,694; 0,718]; SVM TF-IDF khớp 0,714; hiệu −0,008. Không đạt 0,80/0,90; CV tách tổ chức chỉ 0,600, holdout có 98,5% tổ chức trùng train. Chi tiết `docs/GUIDE_F1.md`, `results/guide_f1/final.json`. Chưa đưa vào bản thảo.

**Track chuỗi sớm trên GUIDE (19/12), có giám sát, không phải LLM.** Tổ chức tách rời fit/validation/test, 12.000 incident test từ 646 tổ chức; cutoff 6 giờ (proxy, GUIDE không có thời điểm analyst; 87% incident chỉ có một alert). Macro-F1 có trọng số: chuỗi 0,612 [0,518; 0,689] (CI theo cụm tổ chức), nền 0,621, SVM 0,539; chuỗi trừ nền −0,009 [−0,029; 0,009]. Không đạt 0,80. Chi tiết `docs/GUIDE_SEQ.md`, `results/guide_seq/final.json`. Đã thêm đoạn "Supervised controls" vào §5.7 bản thảo.

**Track lịch sử alert tiền-incident trên GUIDE (19/12), có giám sát, không phải LLM.** Tổ chức mới thật sự (804, 0 trùng mẫu trước; là tổ chức nhỏ), lịch sử 30 ngày chỉ alert trước alert đầu của incident, không nhãn. Macro-F1 có trọng số: chỉ alert sớm 0,644 [0,616; 0,671], thêm lịch sử 0,637 [0,610; 0,664], hiệu −0,007 [−0,022; 0,007] (CI cụm theo tổ chức). Không đạt 0,80; validation lịch sử 0,571 vs 0,612. Chi tiết `docs/GUIDE_HISTORY.md`, `results/guide_history/`. Đã thêm (iii) vào "Supervised controls" ở §5.7.
