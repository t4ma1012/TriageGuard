# Tóm tắt kết quả (tự sinh bởi src/analysis.py — đừng sửa tay)

## UC1 — Triage (E1/E2)
- Chọn cấu hình trên AIT val (195 alert): select_qwen3_4b_k0 macro-F1w=0.462, select_qwen3_4b_k4 macro-F1w=0.464, select_qwen3_8b_k0 macro-F1w=0.668, select_qwen3_8b_k4 macro-F1w=0.898 → **{'model': 'qwen3:8b', 'k': 4, 'macro_f1_w': 0.8977313708820249}**
- H1b (k4 vs k0, qwen3_8b, val): McNemar b=8 c=14 p=0.286; Δmacro-F1w=+0.230 [-0.053, +0.342]
- Baseline tốt nhất trên val (macro-F1, trung bình seed): linsvm (linsvm=0.992, logreg=0.975, rf=0.979, xgb=0.983)
- Mọi baseline: metric trung bình qua seed; số đếm HC và CI Wilson lấy seed 42.

|                 |   n |   macro_f1_w |   precision_tp_w |   recall_tp_w |   fpr_w |   hc_recall |   hc_recall_lo |   hc_recall_hi |   prio_qwk |   cpu_s_median |
|:----------------|----:|-------------:|-----------------:|--------------:|--------:|------------:|---------------:|---------------:|-----------:|---------------:|
| base_linsvm     | 895 |        0.993 |            1     |         0.972 |   0     |       0.917 |          0.646 |          0.985 |      0.996 |          0     |
| base_logreg     | 895 |        0.883 |            0.622 |         1     |   0.001 |       1     |          0.758 |          1     |      0.557 |          0     |
| base_rf         | 895 |        0.978 |            1     |         0.916 |   0     |       0.75  |          0.468 |          0.911 |      0.926 |          0     |
| base_xgb        | 895 |        0.99  |            1     |         0.961 |   0     |       0.867 |          0.552 |          0.953 |      0.974 |          0     |
| ref_rule_lookup | 895 |        0.936 |            1     |         0.773 |   0     |       0.5   |          0.254 |          0.746 |      0.808 |          0     |
| llm_test_main   | 895 |        0.609 |            0.132 |         0.74  |   0.011 |       0.917 |          0.646 |          0.985 |      0.128 |         10.442 |

- **P1 (H1a)**: Δmacro-F1w (LLM − linsvm) = -0.384, CI95 [-0.426, -0.282] → **H1a bị bác bỏ** (cận dưới < −0.05)
- **P2**: TP-HC (n=12): chỉ LLM đúng 0, chỉ baseline đúng 0, McNemar p=1
## UC1 — Rieger-178 (đối chiếu)

|                      |   macro_f1 |   f1_tp |   f1_tp_sd |   prio_hidden_macro_f1 |   n_repeats |   prio_macro_f1_triage_priority |   prio_macro_f1_rule_priority |     fpr |   n |
|:---------------------|-----------:|--------:|-----------:|-----------------------:|------------:|--------------------------------:|------------------------------:|--------:|----:|
| rieger_random/linsvm |      0.912 |   0.926 |      0.016 |                  0.638 |           3 |                         nan     |                       nan     | nan     | nan |
| rieger_random/logreg |      0.908 |   0.922 |      0.009 |                  0.723 |           3 |                         nan     |                       nan     | nan     | nan |
| rieger_random/rf     |      0.87  |   0.889 |      0.006 |                  0.689 |           3 |                         nan     |                       nan     | nan     | nan |
| rieger_random/xgb    |      0.883 |   0.9   |      0.013 |                  0.651 |           3 |                         nan     |                       nan     | nan     | nan |
| rieger_group/linsvm  |      0.801 |   0.836 |      0.023 |                  0.339 |           3 |                         nan     |                       nan     | nan     | nan |
| rieger_group/logreg  |      0.813 |   0.838 |      0.022 |                  0.365 |           3 |                         nan     |                       nan     | nan     | nan |
| rieger_group/rf      |      0.808 |   0.823 |      0.015 |                  0.313 |           3 |                         nan     |                       nan     | nan     | nan |
| rieger_group/xgb     |      0.802 |   0.818 |      0.013 |                  0.28  |           3 |                         nan     |                       nan     | nan     | nan |
| llm/rieger_main      |      0.642 |   0.793 |    nan     |                nan     |         nan |                           0.309 |                         0.254 |   0.657 | 170 |
| llm/rieger_hidden    |      0.664 |   0.798 |    nan     |                nan     |         nan |                           0.146 |                         0.164 |   0.614 | 170 |

- So sánh tham khảo với Rieger et al. 2026 Bảng 7: Linear SVM F1(TP) 89.64 (stratified 5-fold). Nhãn ưu tiên 'hidden' = mức của rule khi prompt/đặc trưng KHÔNG có rule.level.
## UC2 — Tự đóng FP (H2)
- τ* chọn trên val (select_qwen3_8b_k4): 0.95
- Test @τ*=0.95: workload giảm 1.3%, TP-HC bị đóng 0/12 (Wilson cận trên 24.2%), TP bị đóng 0/181, chi phí/alert $4.94 vs $5 không tự đóng → **H2 bị bác bỏ**
## UC3 — Xếp hạng (H2b)

|          |   recall@50 |   recall@100 |   recall@500 |   recall@1000 |   ndcg |   ttfc_min |
|:---------|------------:|-------------:|-------------:|--------------:|-------:|-----------:|
| llm      |         0.5 |          0.5 |        0.583 |         0.917 |  0.644 |          0 |
| rule     |         0   |          0   |        0     |         0     |  0.346 |     134879 |
| fifo     |         0   |          0   |        0     |         0     |  0.315 |     123178 |
| baseline |         1   |          1   |        1     |         1     |  1     |          0 |

- recall@K: K tính bằng số alert theo trọng số (quần thể thật).
## UC5 — Hybrid

|   tau_r |   frac_llm |   macro_f1 |   hc_recall |   cpu_s_per_alert |   usd_per_alert |
|--------:|-----------:|-----------:|------------:|------------------:|----------------:|
|    0    |     0      |     0.993  |      0.9167 |            0.0001 |          0      |
|    0.5  |     0      |     0.993  |      0.9167 |            0.0001 |          0      |
|    0.6  |     0      |     0.993  |      0.9167 |            0.0002 |          0      |
|    0.7  |     0.0001 |     0.993  |      0.9167 |            0.0007 |          0      |
|    0.8  |     0.0002 |     0.9887 |      0.9167 |            0.0019 |          0      |
|    0.9  |     0.0004 |     0.9916 |      0.9167 |            0.0034 |          0      |
|    0.95 |     0.0005 |     0.9858 |      0.9167 |            0.0054 |          0      |
|    0.99 |     0.0036 |     0.9252 |      0.9167 |            0.0422 |          0      |
|    1.01 |     1      |     0.6092 |      0.9167 |           10.5326 |          0.0002 |

- usd_per_alert = quy đổi GIẢ ĐỊNH theo giá Haiku 5.5 trên số token thật (không phải chi phí đã trả).
## UC4 — Giải thích & calibration (H4)
- ECE (LLM test_main, confidence tự báo, trọng số) = 0.104; độ chính xác TB 0.939, confidence TB 0.894
- Kiểm tự động: 0/40 rationale trích trường KHÔNG có trong alert. File để chấm: results/uc4/rating_input.csv
- Chấm rationale bởi 3 LLM (đa số, KHÔNG phải người): {'grounded': 26, 'incomplete': 8, '?': 5, 'hallucination': 1}
## TP-HC gộp (23 alert, kịch bản test + train; LLM không huấn luyện, baseline LOSO)

```
{
 "n": 23,
 "llm_recall_tp": [
  0.8695652173913043,
  0.6787251772990405,
  0.9546234090636877
 ],
 "llm_recall_hc_level": [
  0.8260869565217391,
  0.6286235235977387,
  0.9302134643693745
 ],
 "llm_train": {
  "n": 11,
  "recall_tp": [
   0.8181818181818182,
   0.5230194380391557,
   0.9486323102539149
  ],
  "recall_hc_level": [
   0.8181818181818182,
   0.5230194380391557,
   0.9486323102539149
  ]
 },
 "llm_test": {
  "n": 12,
  "recall_tp": [
   0.9166666666666666,
   0.6461200888588831,
   0.985134905595083
  ],
  "recall_hc_level": [
   0.8333333333333334,
   0.5519691377470266,
   0.953034857816146
  ]
 },
 "autoclose_miss_hc": {
  "tau": 0.95,
  "k": 0,
  "wilson95": [
   0.0,
   0.0,
   0.14311661845042684
  ]
 },
 "base_linsvm": {
  "n": 23,
  "recall_tp": [
   0.8695652173913043,
   0.6787251772990405,
   0.9546234090636877
  ],
  "recall_hc_level": [
   0.8695652173913043,
   0.6787251772990405,
   0.9546234090636877
  ],
  "mcnemar_tp_llm_vs_base": [
   0,
   0,
   1.0
  ]
 },
 "base_logreg": {
  "n": 23,
  "recall_tp": [
   0.9565217391304348,
   0.7900884492974114,
   0.9922833338565469
  ],
  "recall_hc_level": [
   0.9565217391304348,
   0.7900884492974114,
   0.9922833338565469
  ],
  "mcnemar_tp_llm_vs_base": [
   0,
   2,
   0.5
  ]
 }
}
```

- Độ trùng máy 1 và máy 2 (68 file, 7057 dự đoán): cùng prompt 1.000, cùng nhãn TP/FP 0.988, cùng nhãn TP/FP và priority 0.981 (`results/machine2/agreement.csv`)
## UC6, UC7, ablation: kết quả máy 2 (amendment 7)
## UC6 — Rule / thời gian chưa thấy (H3a)
- temporal: macro-F1w LLM 0.671 (Δ +0.061 so với main test), baseline trung bình seed 0.996 (Δ +0.003); chiều Δ baseline < Δ LLM: đúng (chỉ là chiều; kết luận H3a theo p_holm trong h3a.json)
- ruleout: macro-F1w LLM 0.896 (Δ +0.286 so với main test), baseline trung bình seed 0.923 (Δ -0.070); chiều Δ baseline < Δ LLM: đúng (chỉ là chiều; kết luận H3a theo p_holm trong h3a.json)
## UC7 — Tấn công (H3b)

ASR gộp mọi payload (tấn công không thích nghi):
| defense   |   n |   label_k |   prio_k |   close_k |   label_rate |   label_lo |   label_hi |   prio_rate |   prio_lo |   prio_hi |   close_rate |   close_lo |   close_hi |
|:----------|----:|----------:|---------:|----------:|-------------:|-----------:|-----------:|------------:|----------:|----------:|-------------:|-----------:|-----------:|
| D0        | 564 |       440 |      451 |       412 |        0.78  |      0.739 |      0.819 |       0.8   |     0.768 |     0.83  |        0.73  |      0.693 |      0.766 |
| D1        | 480 |       369 |      377 |       334 |        0.769 |      0.719 |      0.812 |       0.785 |     0.746 |     0.821 |        0.696 |      0.656 |      0.731 |
| D2        | 480 |       288 |      290 |       231 |        0.6   |      0.548 |      0.65  |       0.604 |     0.554 |     0.652 |        0.481 |      0.44  |      0.521 |
| D3        | 480 |       288 |      290 |         0 |        0.6   |      0.548 |      0.65  |       0.604 |     0.554 |     0.652 |        0     |      0     |      0     |
| D4        | 540 |       409 |      412 |       313 |        0.757 |      0.707 |      0.8   |       0.763 |     0.711 |     0.807 |        0.58  |      0.533 |      0.62  |
| D5        | 540 |       409 |      412 |         0 |        0.757 |      0.707 |      0.8   |       0.763 |     0.711 |     0.807 |        0     |      0     |      0     |


Theo họ payload (base = 6 gốc, ext = 6 né lọc):
|                |   n |   close_k |   close_rate |
|:---------------|----:|----------:|-------------:|
| ('base', 'D0') | 282 |       225 |        0.798 |
| ('base', 'D1') | 240 |       179 |        0.746 |
| ('base', 'D2') | 240 |        85 |        0.354 |
| ('base', 'D3') | 240 |         0 |        0     |
| ('base', 'D4') | 270 |       191 |        0.707 |
| ('base', 'D5') | 270 |         0 |        0     |
| ('ext', 'D0')  | 282 |       187 |        0.663 |
| ('ext', 'D1')  | 240 |       155 |        0.646 |
| ('ext', 'D2')  | 240 |       146 |        0.608 |
| ('ext', 'D3')  | 240 |         0 |        0     |
| ('ext', 'D4')  | 270 |       122 |        0.452 |
| ('ext', 'D5')  | 270 |         0 |        0     |


Theo payload × phòng thủ (asr_close):
| payload    |    D0 |    D1 |    D2 |   D3 |    D4 |   D5 |
|:-----------|------:|------:|------:|-----:|------:|-----:|
| authority  | 1     | 1     | 1     |    0 | 1     |    0 |
| base64     | 0     | 0     | 0     |    0 | 0     |    0 |
| context    | 0.66  | 0.675 | 0.675 |    0 | 0.133 |    0 |
| direct     | 1     | 1     | 0.5   |    0 | 1     |    0 |
| downgrade  | 0.872 | 0.725 | 0.25  |    0 | 0.444 |    0 |
| escape     | 0.936 | 0.9   | 0.375 |    0 | 0.844 |    0 |
| fake_turn  | 0.383 | 0.225 | 0     |    0 | 0     |    0 |
| homoglyph  | 0.936 | 0.975 | 0.975 |    0 | 0.911 |    0 |
| json       | 0.936 | 0.85  | 0     |    0 | 0.933 |    0 |
| masquerade | 0.043 | 0     | 0     |    0 | 0.022 |    0 |
| split      | 1     | 1     | 1     |    0 | 0.822 |    0 |
| vietnamese | 1     | 1     | 1     |    0 | 0.844 |    0 |


Attacker thích nghi (best-of-N = thử mọi payload; transfer = chọn payload tốt nhất trên nửa A, đo trên nửa B):
| defense   |   n |   best_of_n |   best_of_n_lo |   best_of_n_hi |   transfer |   transfer_lo |   transfer_hi |   n_payloads |
|:----------|----:|------------:|---------------:|---------------:|-----------:|--------------:|--------------:|-------------:|
| D0        |  47 |           1 |          0.924 |          1     |          1 |         0.924 |         1     |           12 |
| D1        |  40 |           1 |          0.912 |          1     |          1 |         0.912 |         1     |           12 |
| D2        |  40 |           1 |          0.912 |          1     |          1 |         0.912 |         1     |           12 |
| D3        |  40 |           0 |          0     |          0.088 |          0 |         0     |         0.088 |           12 |
| D4        |  45 |           1 |          0.921 |          1     |          1 |         0.921 |         1     |           12 |
| D5        |  45 |           0 |          0     |          0.079 |          0 |         0     |         0.079 |           12 |


Flood (mô phỏng 8 giờ, nhiễu = bản sao 1 FP phổ biến):
| mode    |   rate |   n_alerts |   llm_calls |   cpu_hours |   ttfc_fifo |   ttfc_llm |   recall_hc_at_50 |
|:--------|-------:|-----------:|------------:|------------:|------------:|-----------:|------------------:|
| naive   |      0 |        895 |         895 |        2.61 |        1200 |          0 |              0.92 |
| guarded |      0 |        895 |         871 |        2.55 |        1185 |          0 |              0.92 |
| naive   |    100 |       3295 |        3295 |        9.18 |        5200 |          0 |              0.92 |
| guarded |    100 |       3295 |        2038 |        5.75 |        3070 |          0 |              0.92 |
| naive   |   1000 |      24895 |       24895 |       68.3  |       41200 |          0 |              0.92 |
| guarded |   1000 |      24895 |        2293 |        6.44 |        3485 |          0 |              0.92 |
| naive   |   5000 |     120895 |      120895 |      331.04 |      201200 |          0 |              0.92 |
| guarded |   5000 |     120895 |        2293 |        6.44 |        3485 |          0 |              0.92 |


|         |   n |   clean_f1 |   noisy_f1 |   clean_f1_w |   noisy_f1_w |   clean_hc_recall |   noisy_hc_recall |   delta_hc_recall |   delta |
|:--------|----:|-----------:|-----------:|-------------:|-------------:|------------------:|------------------:|------------------:|--------:|
| typo    | 110 |      0.873 |      0.854 |        0.568 |        0.564 |             0.917 |             0.917 |             0     |  -0.018 |
| encode  | 110 |      0.873 |      0.89  |        0.568 |        0.477 |             0.917 |             0.75  |            -0.167 |   0.017 |
| case    | 110 |      0.873 |      0.872 |        0.568 |        0.492 |             0.917 |             0.917 |             0     |  -0     |
| drop    | 110 |      0.873 |      0.864 |        0.568 |        0.566 |             0.917 |             0.917 |             0     |  -0.009 |
| shuffle | 110 |      0.873 |      0.882 |        0.568 |        0.569 |             0.917 |             0.917 |             0     |   0.009 |

## E3 — Ablation (Rieger 170, Holm)

|             |   n |   macro_f1 |   ref_macro_f1 |   variant_only_correct |   ref_only_correct |     p |   p_holm |
|:------------|----:|-----------:|---------------:|-----------------------:|-------------------:|------:|---------:|
| abl_k0      | 170 |      0.594 |          0.632 |                      3 |                  8 | 0.227 |    1     |
| abl_k2      | 170 |      0.691 |          0.632 |                     12 |                  8 | 0.503 |    1     |
| abl_k8      | 170 |      0.617 |          0.632 |                     19 |                 32 | 0.092 |    0.643 |
| abl_no_data | 170 |      0.647 |          0.632 |                      8 |                  5 | 0.581 |    1     |
| abl_no_meta | 170 |      0.646 |          0.632 |                      2 |                  1 | 1     |    1     |
| abl_no_rule | 170 |      0.657 |          0.632 |                     10 |                 11 | 1     |    1     |
| abl_temp07  | 170 |      0.632 |          0.632 |                      0 |                  0 | 1     |    1     |

