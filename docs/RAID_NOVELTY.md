# RAID: rà soát tài liệu và điểm khác biệt (bước 1, 2026-12-25)

**Kết luận.** Góc đề xuất còn trống, nhưng hẹp hơn dự kiến. Ngưỡng tự đóng có bảo đảm bỏ sót cho triage **đã có người làm**; tách tổ chức trên GUIDE **đã có người làm**; coi cụm là đơn vị trao đổi được **đã có trong thống kê**. Chưa thấy bài nào đo ngưỡng đó khi mang sang tổ chức mới trên dữ liệu an ninh nhiều tổ chức.

**Bài này thêm gì (một câu).** *Trên dữ liệu triage thật của 5.719 tổ chức, chúng tôi đo mức bỏ sót TP của các ngưỡng tự đóng đã hiệu chỉnh khi mang sang tổ chức chưa thấy, tách riêng phần do đổi tổ chức bằng đối chứng giữ nguyên mô hình, chỉ ra điều kiện về mức tập trung TP mà một bảo đảm "theo TP" cho tổ chức mới cần có để vừa hợp lệ vừa đóng được ca nào, và đo chi phí coverage của các bảo đảm thay thế theo tổ chức.*

## Bảng so sánh

| Bài | Dữ liệu | Đơn vị / cách chia | Bảo đảm | Tổ chức mới? | Đã lấy mất gì |
|---|---|---|---|---|---|
| [soc-autoclose-risk-control](https://github.com/cvdoancyber/soc-autoclose-risk-control) (mã luận văn, commit d7f5263) | GUIDE + tổng hợp | incident; theo thời gian, giữ lại 20% tổ chức (E5) | P(FNR ≤ β) ≥ 1−δ, giả định incident i.i.d. trong window (A1) | Có thiết kế E5 (nhóm khối lượng + 1 nhóm tenant mới, ngưỡng bảo thủ nhất). **Repo không công bố kết quả nào** | FNR + RCPS + fixed-sequence cho auto-close trên GUIDE; nhãn chọn lọc |
| Şahin & Mert, [10.3390/electronics15184084](https://doi.org/10.3390/electronics15184084) | CIC-IDS2017/2018, UNSW-NB15 (SOC mô phỏng) | flow; chia ngẫu nhiên, theo seed huấn luyện, liên dataset | Split conformal theo lớp: Pr(đóng \| threat) ≤ β, cần trao đổi được trong lớp | Không. §9 chỉ nêu "a particular customer's traffic" là hạn chế | Ngưỡng bỏ sót hữu hạn mẫu cho triage; tần suất vượt khi hết trao đổi được (Bảng 5) |
| Li, [2608.12444](https://arxiv.org/abs/2608.12444) | CIC-IDS-2018, HIKARI, RT-IoT | 200 mẫu hiệu chỉnh, 5 seed | P(tự động và sai) ≤ α | Không | "Không làm gì cũng đạt bảo đảm" nên phải báo coverage |
| SEF-DG, [2612.01660](https://arxiv.org/abs/2612.01660) | GUIDE, 1.043 tổ chức giữ lại | rời tổ chức | Không hiệu chỉnh ngưỡng | Có (xếp hạng) | Đánh giá rời tổ chức trên GUIDE |
| AIP, [2607.16963](https://arxiv.org/abs/2607.16963) | GUIDE, 499 hàng đợi | theo tổ chức | Không | Xếp hạng | Nhãn ưu tiên chuyên gia |
| GUIDE, [2407.09017](https://arxiv.org/abs/2407.09017) | GUIDE | phân tầng theo grade, OrgId, detector | Ngưỡng precision 0,9, không có cận | Không | — |
| Alert-Bench [2612.08243](https://arxiv.org/abs/2612.08243), AIDA [2610.10608](https://arxiv.org/abs/2610.10608) | AIT-ADS | kịch bản | Không | Không | — |
| L2DHF [2506.18462](https://arxiv.org/abs/2506.18462) | UNSW-NB15, CICIDS2017 | ngẫu nhiên | Không | Không | — |
| Shahid, [2606.20115](https://arxiv.org/abs/2606.20115) | FeTS-2022, 20 bệnh viện | mỗi viện có dữ liệu hiệu chỉnh riêng | CRC gộp; vi phạm ở 8/20 viện | Không (viện đã có dữ liệu hiệu chỉnh) | **"Trọng số gộp quyết định ai được bảo vệ"** (theo ca / theo viện) |
| ConformalEDA, [2612.23665](https://arxiv.org/abs/2612.23665) | thiết kế chip | cụm trùng, họ thiết kế | CRC theo cụm; họ mới ≤ K/(K+1) | Có, K = 4–5 họ | **Cụm là đơn vị CRC**, tác hại của bản trùng |
| Dunn và cs. [1809.07441](https://arxiv.org/abs/1809.07441); Lee, Barber, Willett [2306.06342](https://arxiv.org/abs/2306.06342) | — | nhóm trao đổi được | Coverage cận biên cho điểm thuộc nhóm mới (HCP) | Có (lý thuyết) | **Phương pháp hiệu chỉnh theo cụm** |
| CRC [2208.02814](https://arxiv.org/abs/2208.02814), RCPS [2101.02703](https://arxiv.org/abs/2101.02703), LTT [2110.01052](https://arxiv.org/abs/2110.01052) | — | đơn vị trao đổi được / i.i.d. | Kỳ vọng ≤ α / xác suất ≥ 1−δ | Chỉ khi tổ chức là đơn vị | Nền |

## Không được tuyên bố
- "Đầu tiên" cho ngưỡng conformal trong triage, cho đánh giá rời tổ chức trên GUIDE, hay cho CRC theo cụm.
- CRC/HCP theo tổ chức là phương pháp mới của nhóm: đó là áp dụng thẳng CRC với đơn vị là tổ chức.
- "Bảo đảm bị phá": phương pháp mức incident không hứa gì khi tổ chức đổi. Đúng phải nói "giả định không thỏa, và đây là hậu quả đo được".

## Phạm vi tìm và phần chưa đọc
- Đọc toàn văn (subagent, phiên này kiểm lại trích dẫn chính của GUIDE và Bảng 5 của Şahin & Mert): 8 bài SOC, Dunn, Lee, CRC, RCPS, LTT, [1904.06019](https://arxiv.org/abs/1904.06019), [2202.13415](https://arxiv.org/abs/2202.13415). Phiên này đọc: toàn bộ docs của repo luận văn, 2606.20115; các đoạn về cụm của 2612.23665.
- Chỉ tìm từ khóa trong toàn văn, không thấy phần nhóm mới: [2611.10472](https://arxiv.org/abs/2611.10472), [2610.35035](https://arxiv.org/abs/2610.35035), [2607.24562](https://arxiv.org/abs/2607.24562), [2601.02998](https://arxiv.org/abs/2601.02998), [2612.31686](https://arxiv.org/abs/2612.31686), [2609.19241](https://arxiv.org/abs/2609.19241).
- Không mở được: bản preprint 202607.1357 (preprints.org trả 403; đã đọc bản MDPI chính thức); Springer 10.1007/s44564-026-00033-y (503), nên không trích.
- Tìm bằng khoảng 11 truy vấn web, không phải tổng quan hệ thống. "Chưa thấy" không có nghĩa là không tồn tại.

## Bổ sung đợt 3: soi feature của GUIDE (2026-12-26)

**Bài gốc GUIDE** ([2407.09017](https://arxiv.org/abs/2407.09017), đọc phụ lục A–C) mô tả mỗi cột bằng một cụm từ (Bảng 4). Ẩn danh: băm SHA1, rồi thay bằng "randomly generated IDs", và thêm nhiễu vào thời gian. Chia 70/30 phân tầng theo nhãn, OrgId, DetectorId. Hệ thống gốc của họ dùng OrgId làm feature (bước T3, "SOC-specific tendencies"). Bài và trang Kaggle **không nói** ô trống được mã hóa thế nào.

| Đã có người làm | Nguồn | Còn lại cho mình |
|---|---|---|
| Chấm từng cột trên cách chia có sẵn (OrgId ROC 0,986 theo dòng), giá trị dùng chung giữa tổ chức, giữ riêng tổ chức cho 4 **bộ** cột (nội dung 0,82 → 0,60), 75% số dòng thuộc tổ chức chấm gần như một chiều | [soc-triage-audit](https://github.com/moh1984/soc-triage-audit), 24/11/2026, mã và log của "What Do SOC Triage Models Learn?"; chưa tìm được bài | Từng cột **ở tổ chức mới**, trên cùng ca kiểm tra, theo ca, có khoảng tin cậy theo tổ chức; tách phần "có giá trị hay không" khỏi phần giá trị |
| Mã thay ô trống của 3 cột (98799, 425863, 360606), tìm bằng quy tắc giá trị hay gặp | SEF-DG [2612.01660](https://arxiv.org/abs/2612.01660), phụ lục C.2 | Đủ 24 cột, kiểm chéo bằng loại entity |
| Tra nhãn theo detector: macro-F1 0,68 → 0,43 khi giữ riêng tổ chức | [triagelens](https://github.com/jessem8/triagelens), 12/2026 | — |
| Hiệu chỉnh trên GUIDE rời tổ chức với ngân sách báo động sai (không phải bỏ sót TP) | [EA-OSA](https://github.com/estigeralynhbettin-eng/ea-osa-r1-s1), 16/12/2026 | Bỏ sót TP của ngưỡng tự đóng |
| Xếp hạng ưu tiên theo tổ chức, không soi feature | AIP [2607.16963](https://arxiv.org/abs/2607.16963) | — |
| Nhãn định danh (IP, cổng) làm mô hình phát hiện xâm nhập học tắt | [2406.07578](https://arxiv.org/abs/2406.07578), [2609.28725](https://arxiv.org/abs/2609.28725) (đọc tóm tắt) | — |

**Được nói là mới (theo 5 truy vấn web, không phải tổng quan hệ thống):** đo từng cột ở tổ chức mới với đối chứng cùng ca kiểm tra; tỉ lệ nhãn lệch của cùng một đầu vào trong và ngoài tổ chức; nối lựa chọn feature với tần suất vượt ngân sách bỏ sót. **Không được nói là mới:** OrgId gần như quyết định nhãn, điểm giảm khi giữ riêng tổ chức, có mã thay ô trống.

## Bổ sung đợt 4: xếp hạng feature, cũ so với mới (2026-12-26)

**Kết luận.** Xếp hạng feature trên GUIDE **đã có người làm** (từng cột, hoặc importance của một mô hình trên cách chia có sẵn). Chưa thấy ai so *cùng một bảng xếp hạng* giữa tổ chức đã gặp và tổ chức mới trên cùng ca kiểm tra, có khoảng tin cậy cho thứ hạng.

| Đã có | Nguồn | Còn lại cho mình |
|---|---|---|
| Chấm từng cột trên cách chia có sẵn; giữ riêng tổ chức cho 4 bộ cột; bỏ IncidentId, số dòng. Không có Shapley/SHAP | [soc-triage-audit](https://github.com/moh1984/soc-triage-audit) (đọc README và danh sách file) | Tầm quan trọng khi 5 cột dùng chung; cũ so với mới |
| Importance và ablation của một mô hình, huấn luyện GUIDE_Train, chấm GUIDE_Test (cùng tổ chức ở hai phía) | [SOC_optimization_through_ML_GUIDE](https://github.com/aliazmenau3177-code/SOC_optimization_through_ML_GUIDE), 05–11/2026. README nhắc bảng importance nhưng repo không kèm số | Như trên |
| LightGBM + SHAP cho từng ca, kiểm chéo theo OrgId | [Mauli05/soc-alert-triage](https://github.com/Mauli05/soc-alert-triage), 11/12/2026. Số công bố chỉ trên **mẫu tổng hợp**, không xếp hạng feature | Kết quả trên dữ liệu thật |
| SEF-DG [2612.01660](https://arxiv.org/abs/2612.01660): bỏ thành phần của bộ chọn, không xếp hạng feature | tìm từ khóa trong toàn văn | — |
| AIP [2607.16963](https://arxiv.org/abs/2607.16963): giải thích theo thành phần, độ hiếm **toàn cục giữa các tenant** | tóm tắt | Độ hiếm trong lịch sử *chính* tổ chức, đo ở tổ chức mới |
| SHAP trên dữ liệu flow, có bài so thứ hạng SHAP giữa CIC-IDS2017 và 2018 | [2602.23874](https://arxiv.org/abs/2602.23874), [IJIRT 211653](https://ijirt.org/publishedpaper/IJIRT211653_PAPER.pdf) (chỉ đọc đoạn trích của kết quả tìm) | Nhãn analyst, nhiều tổ chức |

**Phương pháp không phải của mình:** Shapley của hiệu năng khi học lại trên tập con ([Williamson & Feng, ICML 2020](https://proceedings.mlr.press/v119/williamson20a.html); [SAGE](https://arxiv.org/abs/2004.00668)); tập tin cậy cho thứ hạng từ các hiệu từng cặp ([Mogstad và cs.](https://www.nber.org/papers/w26883)).

**Được nói:** "chúng tôi không tìm thấy" phép so thứ hạng cũ/mới trên cảnh báo SOC nhiều tổ chức. **Không được nói:** người đầu tiên xếp hạng feature của GUIDE, hay người đầu tiên dùng SHAP cho triage. Phạm vi: 8 truy vấn web, không phải tổng quan hệ thống; bài của `soc-triage-audit` vẫn chưa tìm được.

## Bổ sung đợt 5: cần bao nhiêu nhãn của chính tổ chức mới (2026-12-26)

**Kết luận.** Không tìm thấy bài nào đo AUC hay phần đóng góp của từng cột theo **số ca đầu tiên đã chấm** của một tổ chức mới, trên GUIDE hay cảnh báo SOC khác. Nhưng ba ý xung quanh **đã có người làm**, nên câu hỏi thu lại còn: *k nhãn đầu mua được gì, và phần nào chỉ là biết tỉ lệ TP của tổ chức*.

| Đã có | Nguồn | Còn lại cho mình |
|---|---|---|
| Trên GUIDE: danh tính tổ chức giải thích 1,03 trong 1,50 bit của nhãn; tra "tổ chức này lần trước chấm cùng detector ra sao" đúng 0,911; ở ca "cold-start" thì tra lịch sử (AUROC 0,759) ngang gộp bằng chứng (0,755). Họ kết luận nhãn phản ánh chính sách của tổ chức | HESP [2609.33446](https://arxiv.org/abs/2609.33446), một đoạn trong mục chọn dữ liệu (đọc đoạn đó) | Đường cong theo k trên cùng ca kiểm tra; tách tỉ lệ TP khỏi giá trị cột; AUC trong nội bộ tổ chức; phần của từng cột. Bài không định nghĩa "cold-start" và không nói số nhãn |
| Đặc trưng tỉ lệ chấm theo từng tenant cộng với toàn cục; đặc trưng tenant ảnh hưởng hơn toàn cục | AACT [2505.09843](https://arxiv.org/abs/2505.09843) (tìm từ khóa trong toàn văn) | Tenant mới, số nhãn cần |
| Cảnh báo IDS: AUC/chi phí theo số nhãn, học chủ động | STRAL [2605.22324](https://arxiv.org/abs/2605.22324) (tóm tắt), Sandia [OSTI 1115032](https://www.osti.gov/servlets/purl/1115032) (đoạn trích) | Nhiều tổ chức, nhãn theo thứ tự thời gian |
| Lưu lượng mạng: so thích nghi với chỉ học trên nhãn đích cùng ngân sách, tỉ lệ 1:50 đến 1:5 | Chizari và cs. [10.3390/s26113610](https://doi.org/10.3390/s26113610) | Cảnh báo có nhãn analyst; vài chục nhãn; **bắt buộc có đối chứng "chỉ dùng nhãn cục bộ"** |
| Hiệu chỉnh lại xác suất bằng khoảng 100 nhãn đích đã giảm phần lớn sai số hiệu chỉnh (NSL-KDD) | Alalawi, IJACSA 17(8), 2026 (tóm tắt) | Xếp hạng, không phải hiệu chỉnh |

**Không được nói là mới:** nhãn GUIDE phụ thuộc tổ chức; lịch sử của chính tổ chức rất mạnh; mô hình trộn toàn cục với cục bộ (hiệu ứng ngẫu nhiên, có từ lâu trong thống kê). **Được nói:** "chúng tôi không tìm thấy" đường cong theo số nhãn của tổ chức mới có tách tỉ lệ TP khỏi giá trị cột. Phạm vi: 8 truy vấn web và README của 7 kho mã, không phải tổng quan hệ thống. Không mở được [preprints 202610.1041](https://www.preprints.org/manuscript/202610.1041) (401), nên không trích.
