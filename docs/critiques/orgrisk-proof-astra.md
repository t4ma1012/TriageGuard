**Kết luận — Proposition 1 đúng nếu bổ sung giả thiết về không gian điểm và tính khả thi của \(\Delta\). Phát biểu hiện tại chưa đủ chặt.**

1. **Phản ví dụ thực sự.** Cho \(B=2,J=45,\alpha=.05,\delta=.1\). Giả sử mức 0 chỉ có thể đóng TP của tổ chức \(N=1\). Chọn mức 0 khi cả 45 tổ chức đều có \(M(0)=0\), còn lại chọn −1.
   Nếu \(R_Q(0)>.05\) thì \(Q(M(0)>0)>.05\), nên xác suất vi phạm \(\le .95^{45}=.09944\). Quy tắc hợp lệ.
   Nhưng với \(P(N=1,M(0)=0)=1\), xác suất chọn mức 0 bằng 1, vượt cận \(0.32184\).
2. **Sửa giả thiết.** Cố định hàm điểm, lưới và tập đóng trước calibration. Yêu cầu tồn tại tổ chức khả dĩ có \(N=B,M(0)=B\), và lớp phân phối chứa mọi hỗn hợp \(Q_\varepsilon\). Tính lồng nhau chưa đủ. Không cần điểm thấp nhất toàn cục.
3. **Diễn giải.** \(\hat k\ge0\) nghĩa là chọn mức hoạt động, chưa chắc thực sự đóng incident nào. Sửa cụm “closing anything”.
4. **Dấu bất đẳng thức đúng.** Dùng \(>\alpha\) rồi lấy giới hạn từ phía trên cho cận \(\le\) hoàn toàn hợp lệ. Không cần tính liên tục của quy tắc. Bổ sung \(0<\alpha,\delta<1\), \(B,J\) nguyên dương.
5. **Tổ chức không có TP.** Giả thiết \(N\ge1\) phù hợp với `calibrate`. Nêu rõ \(P=P_{\rm org}(\cdot\mid N>0)\), \(J\) đếm tổ chức có TP. Nếu \(J\) ngẫu nhiên, cần validity có điều kiện theo \(J\) để áp dụng từng cận.
6. **Quy tắc ngẫu nhiên.** Chứng minh vẫn đúng nếu tính cả randomness độc lập của thuật toán vào xác suất validity và xác suất chọn mức.
7. **Trọng số capped và trung bình tổ chức.** Đúng với \(R_w=E[wM/N]/E[w]\), \(w=\min(N,c)\) hoặc \(w=1\), miễn \(\Delta\) đạt trọng số tối đa và tỷ lệ đóng 1. Nếu \(c>B\), dùng \(\min(c,B)\).
8. **2,3% đúng**, vì \(1/(19\ln10)=2.28576\%\). Đây là điều kiện cần đã nới lỏng. Với \(B=\mu=1\), cận chính xác vẫn đòi hỏi \(J\ge45\) khi \(\eta\to0\).
9. **`closing_bound`, dòng 239.** Công thức đúng nhưng đã tái hiện `OverflowError` với `(15000,1,1,.05,.1)`. Tính trên thang log bằng `log1p`, chặn trước khi lấy hàm mũ. `mean_n` phải là kỳ vọng tổng thể, `biggest` là giới hạn giả định, không mặc nhiên là cực đại mẫu.
10. **Văn liệu.** Đây là lập luận contamination kiểu [Bahadur–Savage (1956), Lemma 1.1 trong ghi chú của Shaikh](https://home.uchicago.edu/~amshaikh/webfiles/bahadur_savage.pdf). Chưa xác nhận được tên riêng cho chính cận hữu hạn này.

Không sửa tệp.
