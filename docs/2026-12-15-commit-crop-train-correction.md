# Sửa danh sách commit crop_cells + train_pilot — 15/12/2026

## Vấn đề

Danh sách 4 file vừa đề xuất (`src/crop_cells.py`, `src/train_pilot.py`,
`configs/board_cells_16x10.yaml`, `docs/2026-12-15-gemini-crop-train-check.md`)
chưa đủ để chạy lại từ clone mới:

- `src/crop_cells.py` mặc định đọc `data/golden_frames/labels_board.csv`
  (dòng `--labels`), nhưng file này đang bị `.gitignore` chặn
  (`data/golden_frames/*` chỉ ngoại lệ `.gitkeep` và `labels.csv`).
- 15 frame cafe/ranklux bổ sung đã báo `[MISSING FRAME]` trên laptop
  chưa có trên nhánh `golden-data` (nhánh đó mới có 23 frame gốc),
  nên số 81 ô / accuracy 65% trên laptop là kết quả với data thiếu,
  khác số 216 ô kiểm chứng trên máy Muse.

## Trước khi commit, kiểm trên laptop

```bash
cd ~/projects/tft-coach
wc -l data/golden_frames/labels_board.csv
git check-ignore -v data/golden_frames/labels_board.csv
```

Bản nhãn mới nhất bên Muse là 58 dòng (57 dòng dữ liệu + header).
Nếu laptop ít hơn, lấy bản mới nhất trước khi commit.

## Danh sách commit tối thiểu chạy lại được phần nhãn

Thêm vào cuối `.gitignore` hai dòng ngoại lệ:

```gitignore
!data/golden_frames/labels_board.csv
!data/golden_frames/labels_bench_slots_exact.csv
```

Nếu file nhãn exact chưa vào project thì chuyển vào trước:

```bash
mv ~/Downloads/2026-12-15-labels-bench-slots-exact.csv data/golden_frames/labels_bench_slots_exact.csv
mv ~/Downloads/2026-12-15-commit-crop-train-correction.md docs/
ls -lh data/golden_frames/labels_bench_slots_exact.csv docs/2026-12-15-commit-crop-train-correction.md
```

Rồi add đích danh, không `git add .`:

```bash
git add .gitignore src/crop_cells.py src/train_pilot.py \
  configs/board_cells_16x10.yaml \
  data/golden_frames/labels_board.csv \
  data/golden_frames/labels_bench_slots_exact.csv \
  docs/2026-12-15-gemini-crop-train-check.md \
  docs/2026-12-15-commit-crop-train-correction.md
git diff --cached --stat
```

Chỉ commit khi `git diff --cached --stat` hiện đúng 8 file trên.
Frame cafe/jhin/ranklux bổ sung vẫn chưa lên `golden-data`, nên commit
này lưu code + nhãn, chưa lưu đủ ảnh để tái lập 216 ô.
