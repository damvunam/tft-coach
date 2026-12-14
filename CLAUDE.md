# Quy tắc làm việc trong repo này

- Chỉ đọc các file được nêu tên trong yêu cầu. Không đọc toàn bộ `docs/`,
  không đọc nhật ký dài nếu không được yêu cầu rõ.
- Output lệnh shell giới hạn 50 dòng cuối (`| tail -50`).
- Không tự dò thêm ngoài phạm vi việc được giao. Thấy việc khác thì ghi
  một dòng vào báo cáo, không tự làm.
- Xong việc tóm tắt ngắn: đã sửa file nào, kết quả kiểm chứng, commit.
  Không giải thích dài.
- Phạm vi project: chỉ trận xếp hạng, mùa hiện tại (Set 19), HUD chuẩn
  client VI. Nội dung ngoài phạm vi này không đưa vào golden set.
- Commit thẳng `main`, không tạo branch code mới. Nhánh `golden-data`
  chỉ chứa ảnh PNG golden, không chứa code.
- Mọi thay đổi và kết quả eval ghi vào file `.md` trong `docs/`.
- Chỉ tuyên bố đóng Task 2 khi accuracy tổng trên golden >= 95% và báo
  riêng từng trường stage/gold/level/hp/shop.
- Không mở ảnh PNG/JPG trực tiếp để xem. Phân tích ảnh bằng script
  (PIL/numpy/OCR) và in số đo dạng text; chỉ mở ảnh khi được yêu cầu rõ.
