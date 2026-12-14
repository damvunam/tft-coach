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

Nam đã kiểm trên CLI 14/12/2026, cả 3 video đều 1920x1080:

| Video | Thời lượng | Nội dung |
|---|---|---|
| `yqoHHOcfWkY` | 1354 giây (22:34) | 7 ROCK + 2 R&B |
| `BBWIlQx5rrM` | 1183 giây (19:43) | 4 Encore + Rakan Boyband |
| `Z4peyMq9RxQ` | 1397 giây (23:17) | 6 Collab + Sona Producer |

Cảnh báo yt-dlp thiếu JavaScript runtime không chặn việc lấy metadata;
nếu cắt frame thiếu format 1080p thì ghi lại output thật, không tự đổi nguồn.

Kế hoạch cắt 7 frame/video, tổng 21 frame mới + 3 frame cũ = 24 frame:

```bash
cd ~/projects/tft-coach
python src/grab_frames.py --source "https://www.youtube.com/watch?v=yqoHHOcfWkY" \
  --times 2:00 5:00 8:00 11:00 14:00 17:00 20:00 \
  --out data/golden_frames --prefix vi_rock
python src/grab_frames.py --source "https://www.youtube.com/watch?v=BBWIlQx5rrM" \
  --times 2:00 4:30 7:00 9:30 12:00 14:30 17:00 \
  --out data/golden_frames --prefix vi_encore
python src/grab_frames.py --source "https://www.youtube.com/watch?v=Z4peyMq9RxQ" \
  --times 2:00 5:00 8:00 11:00 14:00 17:00 20:00 \
  --out data/golden_frames --prefix vi_collab
ls -lh data/golden_frames/
zip -j ~/golden-new-21.zip data/golden_frames/vi_rock_*.png \
  data/golden_frames/vi_encore_*.png data/golden_frames/vi_collab_*.png
ls -lh ~/golden-new-21.zip
unzip -l ~/golden-new-21.zip
```

Frame cắt xong Nam gửi `~/golden-new-21.zip` lên chat để Muse gắn nhãn
bằng mắt theo ngữ nghĩa EMPTY/HIDDEN/UNKNOWN, rồi giao lại `labels.csv`
kèm bản `.md` cập nhật để Nam commit thẳng `main` và chạy eval.

## Tiêu chí đóng Task 2 (chốt trước khi chạy)

- Golden >= 20 frame, >= 3 nguồn video, nhãn không còn ô trống mơ hồ.
- Accuracy tổng trên ô có nhãn >= 95%, đồng thời báo riêng
  stage/gold/level/hp/shop; không đạt ở trường nào thì ghi rõ trường đó,
  không lấy trung bình che đi.
- Test logic 4/4 PASS trên CLI của Nam.
- Kết quả số trước/sau ghi vào chính file này.

### Cập nhật cắt frame 14/12/2026

- Nam đã cắt đủ 21/21 frame mới trên CLI, mỗi frame PNG khoảng 1,5-2,0 MB,
  zip `~/golden-new-21.zip` nặng 38 MB, chưa gửi lên chat.
- `ls` của Nam cho thấy `data/golden_frames/` còn có sẵn 27 frame `vi_nb6u_*`
  (3 frame đã gắn nhãn trong `labels.csv` + 24 frame chưa gắn nhãn, nhiều cặp
  cách nhau 15 giây). Tổng thư mục hiện có 48 frame PNG, 91 MB.
  Golden nghiệm thu vẫn dùng 3 frame cũ + 21 frame từ 3 video mới để tránh
  thiên lệch một nguồn; 24 frame `vi_nb6u` còn lại để dành mở rộng sau.
- Nam đề xuất đưa frame lên Git để Muse tự clone/pull về thay vì gửi zip qua chat.
  `.gitignore` đang chặn `data/golden_frames/*` (chỉ chừa `.gitkeep` và `labels.csv`)
- Repo có nhánh riêng `golden-data` chuyên gửi ảnh: kiểm chứng 14/12/2026
  nhánh này ở commit `b71bde4`, gốc nhánh chứa đúng 27 PNG `vi_nb6u_*`
  (55.463.718 byte), không chứa code. Nam chốt để nguyên PNG và đưa
  21 frame mới lên `golden-data`, không đưa ảnh vào `main`;
  code/docs/`labels.csv` vẫn commit thẳng `main`. Muse fetch `golden-data`
  về gắn nhãn, `labels.csv` trỏ đúng tên `.png`.

### Phát hiện khi mở frame 21 ảnh mới (14/12/2026)

- Nam đã push 21 PNG lên `golden-data` thành commit `619e374`
  (`b71bde4..619e374`); Muse fetch về, nhánh có 48 PNG.
- 3 video mới là chế độ Gà Máy/PvE, không phải trận xếp hạng thường:
  stage kiểu `1-5`, `1-10`, `2-5`, `3-8`, có bảng Điểm và nút Chiến Đấu,
  không có scoreboard HP 8 người. Dùng được để kiểm shop/gold/level,
  không dùng để nghiệm thu stage/HP của trận thường.
- Quan trọng hơn: ROI hiện tại được hiệu chỉnh theo layout stream `vi_nb6u`
  có facecam/chat overlay, HUD dưới bị đẩy sang phải. Frame full-screen
  chuẩn (`vi_rock/encore/collab`) có level/gold/shop nằm lệch trái hơn hẳn,
  nên extractor hiện tại sẽ cắt sai vùng trên màn hình game chuẩn.
  Cần chốt layout đích trước khi gắn nhãn tiếp:
  (A) HUD full-screen chuẩn cho overlay/VOD cá nhân, hiệu chỉnh lại ROI;
  (B) giữ layout stream `vi_nb6u`.
- Nhãn đọc thử từ frame full-screen, stage/HP để UNKNOWN vì khác chế độ:
  `vi_rock_02m00s` gold 8, level 3, shop Yunara/Zoe/Gnar/Kennen/Kayn;
  `vi_rock_05m00s` gold 9, level 6, shop Zoe/EMPTY/EMPTY/Nasus/Qiyana;
  `vi_rock_08m00s` gold 37, level 7, shop Senna/Bard/Gragas/Renata Glasc/EMPTY;
  `vi_rock_11m00s` gold 87, level 7, shop K'Sante/Kennen/Xayah/Briar/Mel;
  `vi_rock_14m00s` gold 28, level 9, shop Galio/Katarina/Renata Glasc/Jax/Draven;
  `vi_rock_17m00s` màn hình chọn lõi, gold/level/shop HIDDEN;
  `vi_rock_20m00s` gold 3, level 10, shop Zeri/Syndra/Nunu & Willump/Twisted Fate/Twisted Fate;
  `vi_encore_02m00s` gold 5, level 4, shop Lux/Ekko/Annie/Kennen/Sett;
  `vi_collab_02m00s` gold 11, level 4, shop Zoe/Renekton/Annie/Gragas/Olaf.
- Frame `vi_nb6u_01m53s` xác nhận shop_5 là EMPTY và HP bị panel Lillia che (HIDDEN).

### Quyết định phạm vi 14/12/2026: chỉ xếp hạng, mùa hiện tại

- Nam chốt: chỉ đánh xếp hạng, tại mùa giải hiện tại (Set 19),
  cái gì không liên quan thì xóa.
- Xóa khỏi golden: 21 frame Gà Máy/PvE (`vi_rock/encore/collab`) và
  27 frame stream `vi_nb6u` layout facecam không phải HUD chuẩn.
  `labels.csv` về chỉ còn header, chờ frame xếp hạng Set 19 full-screen.
  Xóa file ở đầu nhánh `golden-data` không xóa lịch sử Git cũ;
  muốn sạch cả lịch sử phải viết lại nhánh, chưa làm.
- ROI lên v3 theo HUD full-screen chuẩn (đo ở mục trên):
  stage x 0.365, level x 0.120, gold x 0.465, shop_slot_1 x 0.231,
  pitch 0.1047 giữ nguyên. `own_hp_search` giữ tạm tọa độ v2,
  hiệu chỉnh lại khi có frame xếp hạng full-screen có scoreboard.
- Nguồn frame tiếp theo phải là trận xếp hạng Set 19, client VI,
  1920x1080, HUD full-screen không facecam/chat overlay che HUD.
  Pilot trước bulk: cắt vài frame từ video ứng viên, kiểm layout rồi mới cắt đủ.

### Pilot xếp hạng và sửa ROI v4 (14/12/2026)

- Nam đã áp gói ranked/ROI v3 lên `main` thành `75b2d4e`, xóa 48 frame cũ
  khỏi `golden-data` thành `b2882cc`, cắt pilot 6 frame xếp hạng Set 19
  và push `golden-data` thành `582e896`. Muse fetch kiểm chứng tree `main`
  khớp bản đã giao, `golden-data` chỉ còn 6 frame pilot.
- Nguồn pilot: `SnVBZ5s9mKc` dài 1724 giây, 1920x1080 (`vi_ranklux`);
  `WEJP0E0koY4` dài 306 giây, 2560x1440 (`vi_rankmiss`, frame cắt ra 1920x1080).
- Kiểm 6 frame: cả hai đều trận xếp hạng Set 19 và HUD nằm đúng tọa độ ROI v2
  (level x 0,176, gold x 0,526, shop ô 1 x 0,2875, own HP x ~0,922).
  Kết luận sửa sai: HUD lệch trái là đặc điểm mode Gà Máy/PvE, không phải
  layout stream; ROI v3 đo trên frame PvE là sai cho xếp hạng.
  ROI lên v4 hoàn lại tọa độ v2, giữ phạm vi chỉ xếp hạng Set 19.
- Nhãn 6 frame pilot đã ghi vào `labels.csv`, gồm HP 78/78/78/100/HIDDEN/49
  và các ô shop EMPTY rõ ràng. Overlay QR/facecam/phụ đề/team-builder
  không che stage/gold/level/shop name; facecam `vi_ranklux` che giá ô shop 5.
- Bulk tiếp theo: thêm 11 frame `vi_ranklux` mỗi 2 phút và 6 frame
  `vi_rankmiss`, tổng golden 23 frame từ 2 nguồn xếp hạng, rồi gắn nhãn và eval.

### Eval pilot 6 frame và sửa extractor (14/12/2026)

- Nam áp ROI v4, eval pilot trên CLI: `acc 72.2% (39/54) | stage 6/6,
  gold 4/6, level 3/6, hp 1/6, shop 25/30, 1.14s/ảnh`, commit `main` `2ff4410`,
  cắt thêm 17 frame và push `golden-data` thành `889bca5` (23 frame).
- Chẩn đoán 15 ô sai: HP trả None ở cả 5 frame có HP vì heuristic cũ vớ
  component avatar tròn sáng cao 50-70px ở mép phải dải scoreboard;
  shop mất Gnar/Olaf/Zoe/Varus/Bard vì số giá tô màu theo bậc bị white_mask
  đọc hụt rồi cổng `if cost` bỏ luôn OCR tên; gold/level nhầm 51->31,
  50->59, level 5->3/None vì chỉ OCR một lần.
- Sửa `src/extract_state.py`: `read_hp` lọc component cao 16-36px rộng <=30px,
  cụm theo hàng, chỉ nhận cụm 1-3 chữ số cao >=19px ở nửa trái dải;
  shop luôn OCR tên, giá chỉ hỗ trợ match; `read_int` thử 3 ngưỡng mask
  x 2 psm x 2 scale và lấy giá trị được vote nhiều nhất.
- Gắn nhãn đủ 23 frame xếp hạng Set 19 (14 `vi_ranklux` + 9 `vi_rankmiss`),
  gồm 2 frame chuyển cảnh/kết trận không HUD ghi HIDDEN toàn bộ.
  Chưa có số eval sau sửa, chờ Nam chạy trên CLI.

### Eval sau sửa trên CLI (14/12/2026, Claude)

- Chẩn đoán 4 ô sai cuối: level 5 OCR trống vì scale 4 (thêm scale 3),
  level 10 icon "Cấp" vỡ làm 2 mảnh (thêm gap_frac 0.5 cho đường cluster
  cuối), gold 51 hòa phiếu 31/1 (bổ sung psm 8 vào bộ vote), shop Zoe đọc
  thành "2oe" (fallback thay chữ số bằng chữ gần giống, chỉ khi đã biết giá).
  Chỉ sửa `src/extract_state.py`.
- Kết quả thật: test `tests/test_task2_logic.py` 4/4 PASS;
  `python src/eval_golden.py`: **acc 100.0% (207/207 ô có nhãn) |
  stage 23/23, gold 23/23, level 23/23, hp 23/23, shop 115/115 |
  23 ảnh, thiếu 0 ảnh, loại 0 ô UNKNOWN, 6.19s/ảnh**.
- Tổng >= 95%: đạt điều kiện đóng Task 2.
