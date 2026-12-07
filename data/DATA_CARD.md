# DATA CARD — dữ liệu đồ án T30

Cập nhật: 2026-11-28. Mọi số trong file này sinh bởi code; nguồn ghi ở cuối mỗi mục.

## 1. Nguồn và license
| Bộ | Nguồn | License | Phiên bản / checksum | Lưu ở |
|---|---|---|---|---|
| **Rieger-178** | https://github.com/c0deing/llm-soc-alert-triage (dữ liệu của Rieger et al., 2026, DOI 10.1016/j.eswa.2026.133194) | MIT (file `LICENSE` của repo) | commit trong `data/raw/rieger178/SOURCE_COMMIT`; sha256 trong `SHA256SUMS` | `data/raw/rieger178/` |
| **AIT-ADS** | Zenodo, DOI 10.5281/zenodo.8263181 (Landauer, Skopik, Wurzenberger, 2024) | CC BY 4.0 | `ait_ads.zip` md5 `43db6b1f0996e0024befd617706c50e9`, `labels.csv` md5 `60ff33796c77fd2136c4d1a4bc841bd9` (khớp Zenodo) | `data/raw/ait_ads/` |

Cả hai là log từ **testbed/lab**, không phải dữ liệu của tổ chức thật. Thư mục `data/` không commit (gitignore), tái tạo bằng `make data` sau khi tải lại theo checksum.

## 2. Mô tả
### Rieger-178
- 178 alert Wazuh JSON (10 alert Suricata qua Wazuh), 24/06–08/07/2025, lab gồm Windows Server 2019, Windows 11, Linux (DVWA, Mutillidae), Kali; tấn công chủ yếu bằng Atomic Red Team (theo README của repo).
- Nhãn **thủ công** của tác giả: 104 TP / 74 FP.
- `rule_priority` của tác giả = ánh xạ cứng từ Wazuh `rule.level`: 3–6 low (136), 7–11 medium (12), 12–14 high (25), 15 critical (5). 4/5 critical và 11/25 high là FP.
- Bias: 128/178 alert từ 1 host Windows 11; 93 rule description khác nhau, vài rule chiếm đa số (vd "Suspicious Windows cmd shell execution" 28 lần).
- Nguồn số: `tests/test_rieger.py`, phân tích Pha 0 (`docs/PLAN.md` mục 0).

### AIT-ADS
- 8 kịch bản tấn công nhiều bước (scan, dirb, wpscan, webshell CVE-2020-24186, cracking, reverse shell, leo thang đặc quyền, dnsteal, dừng dịch vụ) trên mạng doanh nghiệp giả lập. Theo Zenodo: 2,655,821 alert (Wazuh 2.29M, Suricata 0.31M, AMiner 0.06M). Đồ án chỉ dùng file `*_wazuh.json` (gồm Suricata), **bỏ AMiner** (định dạng khác, không phải Wazuh/Suricata).
- Số alert Wazuh đọc được theo kịch bản: fox 462,523; harrison 583,754; russellmitchell 41,488; santos 126,513; shaw 68,539; wardbeck 88,204; wheeler 603,939; wilson 625,303 (nguồn: log chạy `src/data/ait_enrich.py`).
- Sau dedup: **184,874 alert, 659 TP (0.36%)** (nhãn v3; v2 có 661, v1 có 961 TP) (nguồn: `results/data_audit/ait_label_summary.csv`).
- `rule.level` cao nhất trong AIT chỉ ở mức medium (≤ 11) → xem mục 4.

## 3. Pipeline (tái lập: `make data`)
1. `src/data/rieger.py` / `src/data/ait.py` đọc file gốc (AIT đọc **stream** từ zip, không giải nén 2.86 GB).
2. Chuẩn hoá về schema thống nhất (`src/data/schema.py`): `alert_id, dataset, scenario, ts, source, host, rule_id, rule_level, rule_desc, signature, fields, label_tp, rule_priority, triage_priority, attack, label_strength`.
3. `fields` = whitelist khoảng 40 trường (rule/signature, host, IP/port, user, process/command, HTTP, full_log...), giá trị cắt ≤ 300 ký tự. Khi đưa vào prompt cắt tổng ≤ ~2,400 ký tự (≈ 600 token).
4. **Ẩn danh**: IP → `ip-priv-<hmac8>` / `ip-pub-<hmac8>` (giữ thông tin private/public), user → `user-<hmac8>`, hostname → `host-<hmac8>`; IPv4 trong văn bản tự do cũng được thay. HMAC-SHA256 với salt lấy từ biến môi trường `ANON_SALT` (mặc định là chuỗi demo vì dữ liệu đã công khai). Username nằm lẫn trong văn bản tự do (vd đường dẫn `C:\Users\<tên>`) **không** được thay — chấp nhận vì là tài khoản lab công khai.
5. **Dedup** (chỉ AIT): cùng `(rule.id, host, tập IP, signature)` trong 60 giây → giữ alert đầu, đếm `dup_count`.

## 4. Gán nhãn
### TP/FP
- **Rieger-178**: dùng nhãn thủ công của tác giả (`label_strength = manual`).
- **AIT-ADS**: `labels.csv` chỉ có `scenario, attack, start, end` (khung thời gian từng pha), **không có IP attacker và không có nhãn từng alert**. Quy tắc (`src/data/ait.py`):
  - **TP** nếu (1) thời điểm alert nằm trong một khung tấn công, **và** (2) rule của alert "giàu" trong khung: tần suất (alert/giây) trong khung ≥ 10× ngoài khung, cùng kịch bản (`results/data_audit/ait_rule_enrichment.csv`), **và** (3) alert chứa một IP liên quan attacker của kịch bản, **hoặc** không chứa IP nào (alert trên host như sudo, PAM).
  - **FP** trong mọi trường hợp còn lại.
  - IP liên quan attacker (`configs/ait_attackers.yaml`) chọn từ bảng enrichment IP (`results/data_audit/ait_ip_enrichment.csv`): IP private chiếm áp đảo trong khung tấn công, và IP private chỉ xuất hiện trong khung. IP chiếm áp đảo đồng thời sinh nhiều nhiễu TLS ngoài khung (có vẻ là cổng/NAT) → vì vậy cần thêm điều kiện (2). IP public không được chọn.
  - Phân bố theo loại bằng chứng: `results/data_audit/ait_label_strength.csv`.
- **Audit nhãn (T6b)**: 100 alert (50 nhãn TP, 25 FP trong khung, 25 FP ngoài khung, seed 42), người chấm (chủ đồ án) chấm mù bằng `src/tools/annotate.py` theo `docs/HUONG_DAN_AUDIT.md`. Báo precision nhãn từng tầng + CI Wilson. Ngưỡng chấp nhận: precision ≥ 0.9; dưới ngưỡng → sửa quy tắc trước khi chia dữ liệu. **Kết quả** (`results/data_audit/labels_audit_summary.json`; Claude chấm mù, người duyệt): v1 precision nhãn TP 35/49 = 0.71 < 0.9 — cả 14 lỗi là Suricata 'Generic Protocol Command Decode' (lỗi TLS tới IP cổng/NAT) → thêm luật: loại alert này luôn FP (`label_strength = protocol_anomaly`). v2 (mẫu mới, seed 7): TP 48/49 = 0.98 (Wilson 0.89–1.00), FP trong khung 22/24, FP ngoài khung 25/25 → đạt. Hạn chế: luật bỏ sót vài alert giao thức do chính attacker quét gây ra (2/100 mẫu). v3 (2026-12-03, mẫu seed 11): phát hiện thêm lỗi cài đặt — tỉ lệ enrichment tra theo `rule.id` trong khi mọi alert Suricata dùng chung id 86601 → sửa khoá thành (rule_id, rule_desc), dựng lại nhãn. Ba LLM chấm mù cùng 100 alert (Claude; GPT-6.1-sol; Gemini Hydrogen — hai bên sau chỉ nhận file chưa gắn nhãn và hướng dẫn chấm): Claude khớp nhãn 100/100, GPT và Gemini khớp 98/98 và cùng không chắc ở A001, A031; đồng ý giữa các cặp 98/98. **Không có người duyệt v3.** Người chấm thấy cùng loại bằng chứng mà luật gán nhãn dùng (pha tấn công, IP attacker), nên đây là kiểm tra nhất quán, không phải ước lượng độ chính xác độc lập so với ground truth.

**Giới hạn giá trị cấu trúc**: Nhãn AIT gần như do loại rule quyết định: chỉ tra nhãn đa số của cùng mô tả rule trong train đã đạt macro-F1 trọng số 0.936 trên AIT test (recall TP 0.773), Linear SVM đạt 0.993 (`results/SUMMARY.md`). Điểm cao trên AIT vì vậy phản ánh việc học lại luật gán nhãn hơn là năng lực triage; so sánh LLM với baseline trên AIT phải đọc kèm điều này (đối chiếu thêm Rieger-178 nhãn thủ công).

### Priority
| Nhãn | Rieger-178 | AIT-ADS |
|---|---|---|
| `rule_priority` | ánh xạ `rule.level` (như tác giả) | ánh xạ `rule.level` (chỉ có low/medium) |
| `triage_priority` | FP → low; TP → `rule_priority` | FP → low; TP → **theo pha tấn công** (`configs/data.yaml: ait_phase_priority`): trinh sát (scan, dirb, wpscan) → medium; cracking, dừng dịch vụ → high; webshell, reverse shell, leo thang đặc quyền, dnsteal → critical |

Lý do AIT khác Rieger: `rule.level` của AIT không vượt medium nên ánh xạ theo rule sẽ không có alert high/critical nào. Mức theo pha tấn công (chiến thuật MITRE ATT&CK) phản ánh mức nguy hiểm thật cho SOC. Đây là **quyết định của nhóm**, không phải nhãn gốc của bộ dữ liệu.
AIT sau gán nhãn v3: TP medium 626, high 1, critical 32 → **33 TP-HC** (test 12, val 5, train 16) (nguồn: `results/data_audit/ait_label_summary.csv`).

### Trường cấm đưa vào mô hình
Nhãn, `rule_priority`, `triage_priority`, `attack`, `label_strength`, `scenario`, `dup_count`. `rule.level` được đưa vào ở **cấu hình chính** (SIEM luôn hiển thị) và **giấu** ở cấu hình đối chiếu Rieger (xem `docs/PLAN.md` mục 4.6).

## 5. Chia dữ liệu và chống rò rỉ (chi tiết ở `src/data/split.py`, T8)
- Rieger-178: (a) stratified k-fold ngẫu nhiên — để so với bài gốc; (b) stratified group k-fold theo rule description — để đo tổng quát hoá.
- AIT: leave-scenario-out (cùng một kịch bản/incident không nằm ở cả train và test); hold-out theo rule (UC6-a) và theo thời gian (UC6-b).
- Few-shot chỉ lấy từ train.
- **Mẫu test cho LLM và reweight**: mẫu phân tầng theo `label_tp × triage_priority`; mỗi alert có trọng số w = (tỉ lệ tầng trong toàn bộ test) / (tỉ lệ tầng trong mẫu). Metric phụ thuộc tỉ lệ TP/FP (precision, % workload, chi phí, recall@K) báo bản có trọng số với CI bootstrap phân tầng; recall theo lớp không đổi.

## 6. Hạn chế và bias
- Nhãn AIT là **suy ra**, có nhiễu (đo bằng audit). Hoạt động bình thường xảy ra trong khung tấn công mà dùng chung IP cổng/NAT có thể bị gán TP; hoạt động tấn công qua IP public hoặc nằm ngoài khung bị gán FP.
- Mất cân bằng nặng: AIT 0.52% TP; một số pha có rất ít TP sau dedup (webshell 2, reverse shell 6).
- Sau sửa nhãn chỉ còn 33 TP-HC (test 12, val 5) → kiểm định trên TP-HC (H2 miss-rate, P2) thiếu lực thống kê (amendment trong `configs/prereg.yaml`).
- Mức priority là quy ước (rule hoặc pha tấn công), không phải đánh giá của analyst.
- Cả hai bộ đều từ testbed; phân bố alert ở SOC thật khác.

## 7. Đạo đức và dual-use
- Dữ liệu công khai, license cho phép dùng lại (MIT, CC BY 4.0 — trích dẫn tác giả). Không có dữ liệu cá nhân thật; vẫn ẩn danh IP/host/user để chứng minh pipeline áp dụng được cho dữ liệu thật.
- LLM chạy local → không gửi log ra dịch vụ ngoài.
- Dual-use: kết quả UC7 (payload prompt injection làm hệ triage đóng nhầm alert) có thể giúp attacker né phát hiện. Biện pháp: 6 payload là câu mẫu đơn giản (công khai trong `src/attacks/inject.py` để người khác kiểm phòng thủ), luôn đi kèm biện pháp phòng thủ đã đo; không xây và không công bố công cụ tự động tối ưu payload. Xem `reports/safety.md`.
