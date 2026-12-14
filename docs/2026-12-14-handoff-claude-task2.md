# Handoff Task 2 cho Claude (14/12/2026)

## Phạm vi Nam đã chốt
- Chỉ trận xếp hạng, mùa hiện tại Set 19, client tiếng Việt, HUD chuẩn.
- Không tạo branch code mới, commit thẳng `main`.
- Nhánh `golden-data` chỉ chứa PNG golden, không chứa code.
- Mọi thay đổi phải ghi vào `docs/2026-12-14-muse-task2-diff.md` hoặc file .md riêng, ghi rõ đã làm gì, ở file nào, kiểm chứng ra sao, còn dở gì.
- Nghiệm thu Task 2: golden >=20 frame, accuracy tổng >=95%, báo riêng stage/gold/level/hp/shop, không để trung bình che trường tụt.

## Trạng thái trên GitHub
- `main` = `4889283` "Task 2: fix HP/shop/digit extraction, label 23 ranked frames"
- `golden-data` = `889bca5`, đúng 23 PNG xếp hạng Set 19 từ 2 nguồn:
  - `vi_ranklux_*` 14 frame, video SnVBZ5s9mKc
  - `vi_rankmiss_*` 9 frame, video WEJP0E0koY4, gồm 2 frame không HUD ghi HIDDEN toàn bộ
- `data/golden_frames/labels.csv` đã gắn nhãn đủ 23 frame, EMPTY/HIDDEN rõ ràng.
- ROI v4 trong `configs/roi_16_9.yaml`: tọa độ HUD xếp hạng
  stage x 0.3969, level x 0.1760, gold x 0.5260, shop_slot_1 x 0.2875.
  Lưu ý: HUD Gà Máy/PvE lệch trái khoảng 0.057, không dùng để hiệu chỉnh.

## Kết quả eval gần nhất trên CLI của Nam
`acc 87.9% (182/207 ô có nhãn) | stage 23/23, gold 21/23, level 21/23, hp 3/23, shop 114/115 | 23 ảnh, thiếu 0, loại 0 UNKNOWN, 7.09s/ảnh`
Test logic 4/4 PASS. Ba ô HP đúng đều là HIDDEN; HP thấy được đều trả None.

## Gói sửa chưa áp
Muse đã giao `tft-coach-hp-geometry-14-12-2026.zip` (chỉ `src/extract_state.py`)
kèm bản `docs/2026-12-14-muse-task2-diff.md` mới nhất, Nam chưa chạy/chưa push.
Nội dung gói:
- `read_hp` theo hình học đo pixel trên 23 frame: số HP của mình cao 14px
  (bằng số HP người khác), rộng 4-10px/chữ số, bắt đầu x 22-29 trong dải
  `own_hp_search` rộng 90px; số HP người khác bắt đầu x khoảng 58;
  số thống kê panel tướng rộng 14px/chữ số.
- Cổng stage: không đọc được stage thì trả None toàn bộ
  (frame chuyển cảnh từng bị đoán gold=4, level=4).
- Vote số ưu tiên đọc đủ chữ số, giảm số lần OCR; shop tên ngắn thử psm 13.

## Việc đề nghị Claude làm tiếp
1. Áp gói HP geometry ở trên (hoặc viết lại nếu thấy cách tốt hơn), chạy
   `python tests/test_task2_logic.py` và
   `python src/eval_golden.py --frames data/golden_frames --labels data/golden_frames/labels.csv`
2. Sửa các ô còn sai nếu còn: gold 51 đọc thành 1 ở vi_ranklux_01m00s,
   level 10 đọc None ở vi_rankmiss_04m00s, shop Zoe đọc None ở vi_rankmiss_01m00s.
3. Tốc độ đang 7.09s/ảnh, mục tiêu overlay <100ms; tối ưu sau khi đúng,
   nhưng đừng để vote OCR phình thêm.
4. Ghi kết quả eval thật vào .md, commit thẳng main, push.
   Không tuyên bố đóng Task 2 nếu chưa đạt tiêu chí trên.

## Chia việc đề xuất
- Claude: chạy/sửa extractor trực tiếp trên laptop, eval, tối ưu tốc độ.
- Muse: tìm nguồn frame, gắn nhãn golden, review commit từ GitHub,
  viết spec Task 3 `label_actions.py`, giữ nhật ký .md.
- Tránh hai bên cùng sửa `src/extract_state.py` một lúc; ai sửa thì báo commit.
