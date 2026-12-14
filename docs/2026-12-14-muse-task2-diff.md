# TFT Coach — Nhật ký Muse & diff so với bản Claude

> Quy ước từ 14/12/2026: Muse làm như bình thường, commit thẳng vào `main`,
> không tạo branch mới. Mọi việc đã làm đều ghi chú báo cáo vào file này:
> đã làm gì, ở đâu, file nào, coi như phần diff so với bản Claude.
> Việc chạy được trên CLI laptop của Nam thì Muse đưa lệnh,
> Nam chạy và paste output; Muse không tự dựng môi trường chạy thay.

## Trạng thái hiện tại

- Repo: `damvunam/tft-coach`, Nam tạm để public, chưa nối GitHub connector.
- Bản Claude gốc Muse clone về: `main` commit `ffd5f54`, 7 commit, 11 file.
- Mục tiêu đang làm: **hoàn thành Task 2** (trích `stage/gold/level/hp/shop_units`,
  nghiệm thu >= 95% trên golden frames 20-30 ảnh).
- **Chưa xong Task 2.** Bản Muse đã lên `main` ở commit `640245e` và eval
  100% trên 3 frame hiện có, nhưng còn chờ mở rộng golden set 20-30 frame
  rồi eval lại mới đóng được. Baseline eval bản Claude không được ghi lại
  (Nam áp gói luôn, không paste output baseline).

## Bản Claude đã có gì (đọc tĩnh toàn bộ, 14/12/2026)

- Task 1: `configs/roi_16_9.yaml` v2, ROI tỷ lệ 0-1 cho client `vi_VN`,
  `src/roi.py` load ROI + tự cắt letterbox/pillarbox về vùng game 16:9,
  `src/viz_roi.py` vẽ overlay/cắt crop kiểm tra bằng mắt.
- Task 2: `src/extract_state.py` Tesseract + tách thành phần ký tự
  (white mask, component isolation) đọc stage/gold/level/HP/shop, xuất `.parquet`
  đúng schema kế hoạch, `action_label` để `unknown`.
  HP đọc bằng heuristic "chữ to nhất trong dải scoreboard" (`own_hp_search`),
  panel tướng che scoreboard thì trả `null`.
- `src/grab_frames.py`: cắt frame YouTube/file cục bộ bằng yt-dlp + ffmpeg seek.
- `src/eval_golden.py`: đo accuracy trên `labels.csv`, in dòng tóm tắt + ô sai.
- Golden: `labels.csv` 3 frame cùng nguồn `vi_nb6u` (2-1, 3-2, 4-2);
  ảnh bị `.gitignore` nên clone không kèm ảnh.
- Chưa có: README, danh sách tướng, test, `label_actions.py`,
  `train_policy.py`, `analyze_vod.py`.

## Vấn đề Muse tìm thấy trong bản Claude

1. **Golden set chưa chứng minh được mốc 95%**: mới 3/20-30 frame, cùng 1 video;
   HP chỉ có 1 nhãn số (76).
2. **Ô trống trong `labels.csv` mơ hồ**: không phân biệt ô shop trống thật /
   shop đang ẩn / chưa gắn nhãn. `eval_golden.py` tính "nhãn trống + máy đọc
   null" là đúng, nên accuracy đẹp giả. Sang Task 3 sẽ nhầm shop ẩn với vừa mua tướng.
3. **Không đọc được tướng 7 vàng Set 19**: `read_cost` chỉ nhận giá 1-5.
   Set 19 có 4 tướng 7 vàng (Baron Nashor, Rakan, Smeech, Sona), không có 6 vàng;
   ô chứa tướng 7 vàng bị bỏ qua cả tên.
4. **Chưa có danh sách tướng**: không truyền `--champions` thì tên shop là OCR thô,
   không chuẩn hoá về tên thật.
5. **Thiếu kiểm tra khoảng giá trị**: gold/level đọc ra số vô lý vẫn được ghi vào parquet.
6. **Thiếu ảnh golden thì eval bỏ qua lặng lẽ**, không tính vào mẫu số.

## Muse đã sửa gì (diff so với `ffd5f54`, 14/12/2026)

### `configs/champions_set19.txt` (file mới)

- Danh sách tướng Set 19 dạng `Ten|gia`: 93 dòng tên hiển thị duy nhất
  (94 tướng; Akali K/DA và Akali True Damage cùng hiển thị "Akali", giá 5).
- Phân bố giá: 1 vàng 15, 2 vàng 18, 3 vàng 16, 4 vàng 22, 5 vàng 18 tên
  (19 tướng tính cả 2 Akali), 7 vàng 4.

### `src/extract_state.py`

- `VALID_COSTS = {1,2,3,4,5,7}`: đọc được tướng 7 vàng.
- Mặc định dùng `configs/champions_set19.txt` (đổi bằng `--champions` hoặc
  biến môi trường `TFT_CHAMPIONS`; truyền chuỗi rỗng để tắt fuzzy-match).
- `load_champions` đọc định dạng `Ten|gia`; `match_name(raw, cost)` chỉ so khớp
  trong nhóm tướng cùng giá đọc được, chuẩn hoá bỏ dấu/dấu câu trước khi so
  (`KSante` -> `K'Sante`), khớp đúng tuyệt đối trước, fuzzy sau.
- Kiểm tra khoảng: gold 0-999, level 1-11 (Set 19 lên được cấp 11);
  ngoài khoảng trả `null` thay vì ghi số vô lý.
- Parquet thêm 2 cột chẩn đoán ngoài schema gốc: `shop_costs` (giá 5 ô) và
  `shop_detected` (đọc được >= 1 giá hợp lệ). Lưu ý `shop_detected=False`
  không đồng nghĩa shop ẩn: shop mở nhưng 5 ô trống cũng cho `False`.
  Task 3 phải xử lý điểm này, không suy thẳng ra hành động mua tướng.

### `src/eval_golden.py`

- Ngữ nghĩa nhãn mới: `UNKNOWN`/ô trống = chưa gắn nhãn, **loại khỏi mẫu số**,
  không tính đúng; `EMPTY` = ô trống thật, `HIDDEN` = UI bị ẩn,
  cả hai đúng khi extractor trả `null`.
- Thiếu file ảnh: mọi ô có nhãn của frame đó tính sai, in rõ `THIEU_ANH`.
- Dòng tóm tắt in thêm số ảnh thiếu và số ô UNKNOWN bị loại,
  mẫu số ghi rõ "ô có nhãn".

### `data/golden_frames/labels.csv`

- Ô trống cũ đổi thành `UNKNOWN` (không tự đoán EMPTY/HIDDEN).
  Nam cần xác nhận trên ảnh gốc: `vi_nb6u_01m53s` HP và shop_5,
  `vi_nb6u_07m30s` HP và cả 5 ô shop (3-2 nghi là đang chọn lõi/shop ẩn).

### `tests/test_task2_logic.py` (file mới)

- 4 test logic không cần ảnh: đếm tướng theo giá, giá 7 hợp lệ/6 không,
  match tên theo giá + chuẩn hoá, ngữ nghĩa nhãn EMPTY/HIDDEN/UNKNOWN.
- Chạy trên CLI của Nam: `python tests/test_task2_logic.py`
  hoặc `python -m pytest tests/ -q` nếu có pytest.

### Kiểm chứng

- Phía Muse: `python3 -m py_compile src/extract_state.py src/eval_golden.py` đạt.
  Muse không chạy extractor/eval/test vì máy Muse không có
  tesseract/cv2/golden frames; phần này chạy trên CLI của Nam.
- Trên CLI của Nam, 14/12/2026 sau khi áp gói và commit/push thẳng `main`
  thành commit `640245e` (6 file, +426/-26, từ `ffd5f54`):
  - `python tests/test_task2_logic.py` -> `test_task2_logic: 4/4 PASS`
  - `python src/eval_golden.py` -> `acc 100.0% (19/19 ô có nhãn) |
    stage 3/3, gold 3/3, level 3/3, hp 1/1, shop 9/9 |
    3 ảnh, thiếu 0 ảnh, loại 8 ô UNKNOWN, 1.12s/ảnh`
- Số 100% này chỉ trên 19 ô có nhãn của 3 frame cùng 1 video,
  **chưa phải nghiệm thu Task 2** theo tiêu chí 20-30 frame ở cuối file.
  Tốc độ 1,12 s/ảnh cũng còn xa mục tiêu suy luận local < 100 ms của overlay;
  đó là việc tối ưu sau, chưa xử lý trong diff này.
- 10 ảnh Set 19 lấy ngày 13/12 từ video giới thiệu của Riot không dùng làm
  golden được: không có HUD shop/stage/gold chuẩn (ảnh title/combat/carousel).

## Việc Nam chạy trên CLI (theo thứ tự)

### Bước A — baseline bản Claude (chạy TRƯỚC khi áp gói Muse)

```bash
cd ~/projects/tft-coach
[ -f .venv/bin/activate ] && source .venv/bin/activate
git status --short --branch
git log --oneline -3
ls -lh data/golden_frames/
cat data/golden_frames/labels.csv
python --version
tesseract --version | head -1
tesseract --list-langs
python src/eval_golden.py --frames data/golden_frames --labels data/golden_frames/labels.csv
```

### Bước B — áp gói Muse rồi chạy lại

```bash
cd ~/projects/tft-coach
unzip -o ~/Downloads/tft-coach-task2-muse-14-12-2026.zip
ls -lh configs/champions_set19.txt src/extract_state.py src/eval_golden.py tests/test_task2_logic.py docs/2026-12-14-muse-task2-diff.md
python tests/test_task2_logic.py
python src/eval_golden.py --frames data/golden_frames --labels data/golden_frames/labels.csv
git status --short
git diff --stat
```

Kỳ vọng có thể kiểm chứng: test in `4/4 PASS`; eval bản Muse mẫu số nhỏ hơn
bản Claude đúng bằng số ô UNKNOWN bị loại, accuracy vì thế có thể thấp hơn
baseline mà vẫn là số thật hơn. Paste cả hai output để ghi vào file này.

### Bước C — mở rộng golden set (sau khi có baseline)

Cần 20-30 frame từ ít nhất 3 video client tiếng Việt khác nhau, gồm cả frame
shop mở, shop ẩn/chọn lõi, panel tướng che scoreboard, tướng 7 vàng nếu gặp.
Ứng viên video Set 19 tiếng Việt đã tìm được 14/12/2026:

- https://www.youtube.com/watch?v=yqoHHOcfWkY
- https://www.youtube.com/watch?v=BBWIlQx5rrM
- https://www.youtube.com/watch?v=Z4peyMq9RxQ

Trước khi cắt frame, kiểm thời lượng/độ phân giải thật của từng video trên CLI:

```bash
yt-dlp --print "%(id)s %(duration)s %(width)sx%(height)s %(title)s" \
  "https://www.youtube.com/watch?v=yqoHHOcfWkY" \
  "https://www.youtube.com/watch?v=BBWIlQx5rrM" \
  "https://www.youtube.com/watch?v=Z4peyMq9RxQ"
```

Có số thật rồi mới chốt mốc cắt frame, tránh cắt quá cuối video.
Frame cắt xong Nam gửi lại (zip ảnh) để Muse gắn nhãn bằng mắt,
hoặc Nam tự gắn nhãn theo ngữ nghĩa EMPTY/HIDDEN/UNKNOWN ở trên.

## Tiêu chí đóng Task 2 (chốt trước khi chạy)

- Golden >= 20 frame, >= 3 nguồn video, nhãn không còn ô trống mơ hồ.
- Accuracy tổng trên ô có nhãn >= 95%, đồng thời báo riêng
  stage/gold/level/hp/shop; không đạt ở trường nào thì ghi rõ trường đó,
  không lấy trung bình che đi.
- Test logic 4/4 PASS trên CLI của Nam.
- Kết quả số trước/sau ghi vào chính file này.
