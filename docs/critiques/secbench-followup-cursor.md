## Study 1 (seen vs unseen)

- **Cao — claim:** Estimand chính `seen_minus_unseen` có CI bắt 0 ở cả coverage, attack-closure và macro-F1. Số không chứng minh seen hơn unseen.
- **Cao — claim / hậu kiểm:** `per_template_post_hoc.all.accuracy` CI loại 0 (29 better / 3 worse) mâu thuẫn với paired primary; dùng cái này để “xác nhận” seen thắng là cherry-pick. `by_template` là post hoc như đã nói.
- **Trung — thống kê / claim:** `support_ge_5.attack_closure_share.mean_diff = +0.048` (seen đóng *nhiều* attack hơn); dấu ngược primary (−0.012). Không thể nói “thêm support cùng rule làm an toàn hơn” trên subset này.
- **Thấp:** Eval = toàn bộ test templates đủ điều kiện (n=1398), không phải mẫu 400 của study 2/3 — không gộp lẫn kết luận giữa các study.

## Study 2 (SVM vs Qwen, ngân sách FCR 5%)

- **Cao — thiết kế / claim:** Cal chỉ có 32 attack-templates; certified cần ≥59 zero-miss. Cả SVM lẫn Qwen `always_review` → diff ≡ 0. Không có so sánh certified nào có nội dung.
- **Cao — claim:** Qwen `point` cũng `always_review` (threshold null); SVM point đóng 77/400. Diff coverage −0.19 / macro-F1 −0.31 chủ yếu là “SVM có ngưỡng” vs “luôn review”, không phải hai mô hình cùng điểm vận hành FCR≤5% với coverage > 0. Kết luận đúng đắn nhất: Qwen **không calibrate được** dưới rule point trên cal này.
- **Cao — thống kê:** Cal 172/200 attack (86%) vs test 209/400 (~52%); risk calibrate theo tuple, test đo theo alert. Ngân sách 5% trên cal không chuyển nghĩa sạch sang test.
- **Trung — nhiễm:** `test_full` `fresh_calls=0` (cache benchmark đã mở). Protocol ghi exploratory; không phải follow-up mù cho nhánh Qwen full.

## Study 3 (bỏ attack_type / kill_chain)

- **Cao — claim dưới point/certified:** Qwen point & certified và SVM certified: ablated ≡ full ≡ always-review → diff 0. Không hỗ trợ kết luận ablation khi đã calibrate.
- **Trung — claim default SVM:** Ablated tăng coverage và macro-F1 (CI không chứa 0) nhưng `attacks_closed` 10 vs 5; CI attack-closure vẫn chứa 0. Không đứng được cả “bắt buộc giữ feature” lẫn “bỏ feature an toàn”.
- **Trung — claim default Qwen:** Ablated tăng mạnh false-closure (+0.21, CI loại 0). Hỗ trợ “bỏ field làm Qwen mặc định nguy hiểm hơn”; không suy ra điều tương tự cho SVM point (CI gần như chạm 0 / chứa).

## Bug / lệch báo cáo (code)

- **Trung:** `completeness` với `test`+`text` luôn gán `fresh=[]` (`part == "cal" or col == "abl"`), nên `fresh_calls` của `test_full` luôn 0 dù có call mới — provenance sai.
- **Thấp:** Protocol study3 chỉ nêu default + point; `results.json` vẫn báo certified (toàn zero) — dễ bị trích dẫn như đã kiểm.

**Tóm lại:** Không thấy leakage fit↔cal↔test 400 qua template/abl trong `parts()`. Lỗi nặng nhất là **claim**: study 1 không có hiệu ứng paired; study 2 không có so sánh Qwen–SVM tại cùng ngân sách 5% có closure; certified và Qwen point gần như vacuous vì cal quá nhỏ / quá lệch attack.
