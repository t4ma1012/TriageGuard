# RAID: cách tính phiếu 5% theo tổ chức (GUIDE) và lặp lại với Gemma3 (SecAlertBench) — 2026-12-25

## Tóm tắt (3 dòng)
- Đã làm: so hai cách tính ngân sách 5% trên 1.200 incident GUIDE đã mở; chạy `gemma3:4b` cục bộ trên đúng 400 + 704 alert SecAlertBench; đối chiếu lại số Rieger đã lưu.
- Kết quả: hai cách tính phiếu **chưa thấy khác nhau**. Phát hiện "bỏ cả hai trường làm Qwen3 đóng nhầm nhiều hơn" **không lặp lại** ở Gemma3.
- Bạn cần làm: không bắt buộc. Mọi số là **thăm dò** trên dữ liệu đã mở, không phải test độc lập, không phải bảo đảm. Chưa có review chéo; đầu vào cho người review ở cuối file.

## Bảng sẵn sàng cho bài báo

| Nội dung | Bằng chứng | Viết được | Chưa viết được |
|---|---|---|---|
| GUIDE: một phiếu mỗi TP so với một phiếu mỗi tổ chức (SVM) | 400 TP, 177 tổ chức có TP, chia chéo theo tổ chức | "Trên mẫu này, chưa phân biệt được hai cách" kèm khoảng tin cậy | Cách nào an toàn hơn; hai cách tương đương |
| GUIDE: LLM ở ngân sách 5% | Qwen3 đóng 0/1200 ở cả hai cách, cả hai prompt | Điểm tự tin quá thô để chọn ngưỡng 5% | LLM nói chung không dùng được |
| GUIDE: tổ chức mới | Chỉ 47 TP thuộc 45 tổ chức SVM chưa thấy | Mô tả, kèm mẫu số | Khả năng tổng quát sang tổ chức mới |
| SecAlertBench: bỏ cả hai trường, quyết định mặc định | Qwen3 +20,6 điểm, Gemma3 +4,3 điểm; hiệu giữa hai model khác 0 sau hiệu chỉnh | Tác động **phụ thuộc model**, không lặp lại ở Gemma3 | Tác động chung cho LLM; "Gemma3 không bị ảnh hưởng" |
| SecAlertBench: Gemma3 ngưỡng 5% | Đóng 0–8/400 alert | Gần như không giảm được lượt duyệt | Gemma3 an toàn |
| Rieger-178 | Kết quả cũ, đã kiểm lại ID và mẫu số | Tham chiếu, nêu rõ khác giao thức | Bằng chứng lặp lại cho hai nghiên cứu trên |
| Bảo đảm rủi ro ≤ 5% | Không có | — | Mọi câu có chữ "bảo đảm" |

## 1. GUIDE: ai được bỏ phiếu khi hiệu chỉnh?

**Thiết kế (khóa trước khi chấm, `configs/guide_orgvote_protocol.json`)**
- Chia 479 tổ chức vào 5 phần. Ngưỡng cho mỗi phần chọn trên 4 phần còn lại, nên tổ chức hiệu chỉnh và tổ chức chấm luôn rời nhau. Mỗi incident được chấm đúng một lần.
- Cách A: mỗi TP một phiếu. Cách B: mỗi tổ chức có TP một phiếu, chia đều cho các TP của nó.
- Điểm bằng nhau thì đóng hoặc giữ cùng nhau. Không ngưỡng nào đạt 5%, hoặc dưới 20 đơn vị bỏ phiếu: luôn chuyển người.
- 302 tổ chức không có TP (624 incident) không bỏ phiếu và không vào mẫu số rủi ro, nhưng vẫn tính vào tỉ lệ bỏ duyệt.

**Kết quả** (% [CI 95%], lấy lại mẫu theo tổ chức 10.000 lần và chọn lại ngưỡng mỗi lần)

| Model, cách | Đóng | Rủi ro theo TP | Rủi ro theo tổ chức | Bỏ duyệt (trọng số) |
|---|---|---|---|---|
| SVM, A | 405/1200 | 20/400 = 5,0 [3,8; 7,3] | 10,54/177 = 6,0 [3,3; 8,3] | 111.358/303.220 = 36,7 [25,9; 46,3] |
| SVM, B | 393/1200 | 19/400 = 4,8 [2,5; 8,1] | 9,54/177 = 5,4 [3,9; 7,0] | 107.684/303.220 = 35,5 [24,7; 45,2] |
| Gemma3, A | 0 | 0 [0; 8,6] | 0 [0; 5,6] | 0 [0; 10,1] |
| Gemma3, B | 26/1200 | 9/400 = 2,3 [0; 10,4] | 4,54/177 = 2,6 [0; 5,2] | 7.149/303.220 = 2,4 [0; 11,0] |
| Qwen3, A và B | 0 | 0 | 0 | 0 |

**Chênh lệch B trừ A, điểm phần trăm** (cùng incident, cùng dự đoán; trong ngoặc vuông thứ hai là khoảng đã hiệu chỉnh cho 9 phép so)

| | Rủi ro theo TP | Rủi ro theo tổ chức | Bỏ duyệt |
|---|---|---|---|
| SVM | −0,3 [−3,3; 2,8] [−5,0; 5,2] | −0,6 [−3,6; 2,4] [−5,2; 4,0] | −1,2 [−8,9; 4,8] [−13,0; 10,5] |
| Gemma3 | +2,3 [−4,6; 7,5] [−10,9; 12,1] | +2,6 [−2,9; 4,7] [−5,9; 5,8] | +2,4 [−4,9; 9,1] [−8,5; 12,2] |
| Qwen3 | 0 (không đóng gì, phép so rỗng) | 0 | 0 |

**Đọc thế nào**
- Không phép so nào vượt qua hiệu chỉnh. Khoảng tin cậy còn rộng, nên đây là "chưa phân biệt được", không phải "như nhau".
- Hiệu chỉnh đạt 5% không giữ được 5% khi chấm. Với SVM, rủi ro theo tổ chức vẫn trên 5% ở cả hai cách. Thử 200 cách chia khác: vượt 5% ở 96% số lần với cách A và 62% với cách B.
- Trong 200 cách chia đó, cách B thường chặt hơn một chút: trung vị −0,5 điểm rủi ro theo TP, −1,6 điểm bỏ duyệt. Đó chỉ là dao động do cách chia, chưa gồm dao động do lấy mẫu tổ chức.
- Gemma3 cách B đóng được là nhờ **một** phần duy nhất. Ở phần đó rủi ro khi chấm là 9/112 = 8,0% theo TP và 13,0% theo tổ chức. Không nên coi đây là lợi ích.
- Hai prompt GUIDE (phân tích phụ): cả Qwen3 và Gemma3 đều đóng 0.

**Hai đại lượng rủi ro không trả lời cùng một câu hỏi**
- *Theo TP*: mọi TP có cùng trọng số lấy mẫu (156,35), nên con số này cũng là ước lượng cho toàn bộ TP có nhãn của GUIDE Test.
- *Theo tổ chức*: chỉ là trung bình trên 177 tổ chức **có mặt trong mẫu**. Mẫu rút theo incident nên tổ chức lớn dễ có mặt hơn. Muốn suy ra mọi tổ chức cần số TP của từng tổ chức trong toàn GUIDE, và mình cố ý không đọc phần đó.

**Mức tập trung và trùng với dữ liệu huấn luyện**

| Kiểm tra | Kết quả |
|---|---|
| Tập trung TP | Tổ chức lớn nhất 21/400 (5,3%), 10 tổ chức lớn nhất 34,3%, 120/177 chỉ có 1 TP; tương đương 60 tổ chức đều nhau |
| Bỏ lần lượt từng tổ chức có TP | SVM: rủi ro theo TP 4,8–5,3% (A), 4,3–5,0% (B) |
| Tổ chức đã có trong tập train SVM | 1.066/1.200 incident, 353/400 TP |
| Văn bản trùng nguyên văn tập train SVM | 846/1.200 incident, 305/400 TP |
| Tổ chức có trong nhóm 200 ca few-shot / trong 4 ví dụ thật sự nằm trong prompt | 537 / 23 incident |
| Văn bản của 4 ví dụ xuất hiện lại trong mẫu | 10 incident |
| Văn bản xuất hiện ở phần hiệu chỉnh khác | 547 incident (179 TP) |
| Chỉ tổ chức SVM **chưa** thấy | Sót 4/47 (A), 3/47 (B); bỏ duyệt 25,3% và 21,2% |
| Chỉ văn bản SVM **chưa** thấy | Sót 6/95 (A), 5/95 (B) |

Tổ chức hiệu chỉnh và chấm rời nhau, nhưng SVM đã thấy phần lớn các tổ chức này. Vì vậy số của SVM có thể lạc quan. Không incident nào trong 1.200 nằm trong tập train hay few-shot. 81 TP chưa dùng và phần đi kèm **không bị đọc**: mã không mở file CSV gốc.

## 2. SecAlertBench: Gemma3 có lặp lại Qwen3 không?

**Giống hệt nghiên cứu Qwen3:** 400 + 704 ID, nhãn, 4 cách biểu diễn, prompt, schema, quy tắc ngưỡng và cách hiệu chỉnh cho 32 phép so. **Khác:** model, và bỏ tùy chọn `think` vì Gemma3 không có. Mẫu hội thoại của Gemma3 đặt system prompt vào lượt đầu của người dùng.

**Chất lượng lượt chạy**

| Mục | Số |
|---|---|
| Model | `gemma3:4b` Q4_K_M, Ollama 0.40.17 cục bộ, chỉ CPU; digest `68ceab7e468a…` khớp kho chính thức và lần chạy GUIDE cũ; mã băm file trọng số khớp |
| Lượt gọi tính điểm / dòng / lấy từ cache | 2.272 / 4.416 / 2.144 |
| Trả lời hợp lệ ngay lần đầu / phải dùng dự phòng | 4.416 / 0 |
| Thời gian mỗi lượt sau khởi động | trung vị 8,3 s, phân vị 95 là 10,2 s, tổng 5,4 giờ; lượt khởi động 26,4 s không tính |
| Gửi lại 12 prompt | 12/12 giống từng chữ |

**Số đóng / Attack bị đóng** (trên 400 / 209)

| Nhánh | Gemma3 mặc định | Qwen3 mặc định | Gemma3 ngưỡng 5% riêng | Qwen3 ngưỡng 5% riêng |
|---|---|---|---|---|
| Đủ trường | 144 / 60 | 120 / 84 | 6 / 0 | 24 / 7 |
| Bỏ `attack_type` | 130 / 64 | 152 / 91 | 0 / 0 | 32 / 16 |
| Bỏ `kill_chain_all` | 185 / 97 | 163 / 87 | 8 / 1 | 16 / 0 |
| Bỏ cả hai | 167 / 69 | 239 / 127 | 4 / 1 | 26 / 10 |

Khi hiệu chỉnh trên 704 dòng của chính nó, Gemma3 đóng 7, 13, 68, 85 alert, trong đó 0, 0, 3, 18 trên 445 là Attack (thứ tự như bảng).

**Tác động chính: chênh lệch tỉ lệ Attack bị đóng ở quyết định mặc định, điểm phần trăm** [CI 95%]

| | Gemma3 | Qwen3 | Gemma3 trừ Qwen3 | Kết luận theo quy tắc đã khóa |
|---|---|---|---|---|
| Bỏ `attack_type` | +1,9 [−11,3; 18,8] | +3,3 [−18,3; 24,4] | −1,4 [−21,1; 15,6] | Chưa kết luận ở cả hai |
| Bỏ `kill_chain_all` | +17,7 [−1,7; 31,4] | +1,4 [−4,1; 5,3] | +16,3 [−0,8; 28,1] | Chưa kết luận ở cả hai |
| Bỏ cả hai | +4,3 [−10,7; 24,5] | **+20,6 [6,6; 38,3]** | **−16,3 [−27,1; −8,3]** | **Chỉ có ở Qwen3** |
| Tương tác | −15,3 [−29,9; 1,0] | +15,8 [2,2; 27,0] | −31,1 [−55,9; −3,0] | Chưa kết luận ở cả hai |

Tỉ lệ bỏ duyệt cho cùng bức tranh. Bỏ cả hai trường: Gemma3 +5,8 [−3,6; 17,3], Qwen3 **+29,8 [16,6; 44,4]**, hiệu **−24,0 [−36,2; −13,4]**. In đậm = vẫn khác 0 sau hiệu chỉnh (32 phép cho từng model, 8 phép cho cột hiệu).

**Đọc thế nào**
- Phát hiện rõ nhất của Qwen3 không lặp lại, và khác biệt giữa hai model cũng vượt qua hiệu chỉnh. Không được viết như tính chất chung của LLM.
- Khoảng của Gemma3 rộng: có thể vẫn có tác động tới khoảng 24 điểm mà phép này không thấy.
- So thẳng hai model ở quyết định mặc định: không nhánh nào khác nhau sau hiệu chỉnh. Hai model đóng nhầm các alert khác nhau; ở nhánh đủ trường, 41 Attack bị cả hai đóng, 19 chỉ Gemma3, 43 chỉ Qwen3.
- Ở ngưỡng 5%, Gemma3 gần như không đóng gì. 0/209 ở nhánh đủ trường đi kèm chỉ 6/400 alert được đóng, và 6 alert này phụ thuộc vào một mẫu rule hiệu chỉnh (bỏ nó ra có lúc còn 0). Đây không phải bằng chứng an toàn; bootstrap cho khoảng [0; 0] khi không có ca sót là vô nghĩa.
- Phạm vi lặp lại: một model nhỏ thứ hai, cùng dữ liệu, cùng prompt, cùng mẫu rule. Chưa phải lặp lại trên dữ liệu khác. Không gộp với GUIDE.

## 3. Rieger-178: chỉ dùng số đã lưu

Kiểm lại từ dự đoán cũ: 178/178 ID và nhãn khớp dữ liệu gốc; bảng số cũ tính lại ra đúng. Không chạy lại model nào.

| Kết quả cũ | Mẫu số | TP bị đoán là không-TP | FP bị giữ lại | F1 (TP) |
|---|---|---|---|---|
| Qwen3, thấy `rule.level` | 170 (100 TP) | 4/100 | 46/70 | 0,793 |
| Qwen3, giấu `rule.level` | 170 (100 TP) | 5/100 | 43/70 | 0,798 |
| SVM, chia ngẫu nhiên, 3 lần | cùng 170 | 7, 10, 4 | 7, 7, 7 | 0,930 |
| SVM, chia theo rule, 3 lần | cùng 170 | 14, 16, 12 | 19, 18, 15 | 0,846 |

- **Nhãn TP/FP là thủ công. Nhãn ưu tiên thì không**: nó là phép ánh xạ cố định từ `rule.level`, đúng 178/178 dòng. Không dùng điểm ưu tiên để nói về mức nguy hiểm thật.
- Qwen3 chạy trên 170 vì 8 alert dành cho ví dụ bị loại (4 TP). SVM trong bảng công bố cũ dùng đủ 178; bảng trên đưa về cùng 170.
- LLM trong bài Rieger là zero-shot trên đủ 178 với model khác. Không so trực tiếp với Qwen3 4 ví dụ ở đây.

## Đầu vào cho người review độc lập

| Cần gì | Ở đâu |
|---|---|
| Giao thức đã khóa (kèm mã băm code, ID, dự đoán) | `configs/guide_orgvote_protocol.json`, `configs/secbench_gemma_protocol.json` |
| Số gộp, tử/mẫu số, khoảng tin cậy, độ nhạy, từng phần | `results/{guide_orgvote,secbench_gemma,rieger_saved}/results.json` |
| GUIDE từng dòng: phần, nhãn, trọng số, điểm, ngưỡng, quyết định | **chỉ ở máy**: `data/interim/guide_orgvote/{decisions,incidents}.csv` |
| Gemma3 từng dòng: trả lời, điểm, ngưỡng, quyết định, mẫu rule | **chỉ ở máy**: `data/interim/secbench_gemma/{decisions.csv,test_*.jsonl,cal_*.jsonl,cache.jsonl,timing.jsonl}` |
| Mã băm các file cục bộ | trường `local_files_sha256` trong từng `results.json` |
| Tính lại bằng mã riêng, không dùng `src` | `scripts/recheck_guide_orgvote.py`, `scripts/recheck_secbench_gemma.py` |

## Tự kiểm tra lại
```bash
cd /home/t4ma/orca/workspaces/PPHM/raid-org-risk
P=/home/t4ma/projects/PPHM; PY=$P/.venv/bin/python; export PYTHONDONTWRITEBYTECODE=1
$PY scripts/recheck_guide_orgvote.py                 # chỉ đọc, 1 giây
$PY scripts/recheck_secbench_gemma.py                # chỉ đọc, 1 giây
$PY -m src.guide_orgvote evaluate --primary $P       # 15 giây, ghi lại kết quả
$PY -m src.secbench_gemma llm                        # chạy tiếp được; đủ rồi thì chỉ gọi 1 lượt khởi động
$PY -m src.secbench_gemma evaluate                   # 1 phút
$PY -m src.rieger_saved --primary $P
$PY -m pytest -q -p no:cacheprovider tests
```
Mong đợi: `independent checks passed 69` và `56`; 126 test đạt, 1 bỏ qua; ba `results.json` ra trùng từng byte (đã thử). `freeze` từ chối ghi đè. Chạy lại `llm` sẽ thêm dòng vào `timing.jsonl`, làm phần `timing` trong kết quả đổi theo.

## Còn thiếu / rủi ro
- Mọi dữ liệu đã mở từ trước. Khi khóa giao thức GUIDE, mình đã biết đường rủi ro gộp của mọi model; chưa biết kết quả chia theo tổ chức.
- Chưa có review chéo khác hãng: nhiệm vụ yêu cầu chỉ dùng một Claude và chuẩn bị đầu vào cho người review.
- Chưa commit, chưa push. G1 và các kết quả cũ giữ nguyên.

## Thuật ngữ
- Chia chéo theo tổ chức: lần lượt giữ một nhóm tổ chức để chấm, chọn ngưỡng trên các nhóm còn lại.
- Bỏ duyệt: tỉ lệ ca máy tự đóng, không cần người xem.
- Mẫu rule: tên rule sau khi bỏ mã CVE, số và ghi chú trong ngoặc.
- Hiệu chỉnh nhiều phép so (Bonferroni): nới rộng khoảng tin cậy để bù cho việc so nhiều lần.
