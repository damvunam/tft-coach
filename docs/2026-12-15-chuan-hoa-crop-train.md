# Chuan hoa crop_cells + train_pilot (Claude, 15/12/2026)

Theo buoc tiep trong docs/2026-12-15-gemini-crop-train-check.md.

- crop_cells.py: uu tien `labels_bench_slots_exact.csv` (26 frame, 9 o chinh xac), khong doan vi tri tu note
  khi co file nay (`--slots`). Them `--dx/--dy` dich tam crop (ty le anh).
- train_pilot.py: in rieng so o EMPTY va o tuong dung/tong, so lop train/test.
- Kiem chung: file exact doc duoc 26 frame, co them lop Ekko/Amumu (>=4 mau). Chua chay tren anh that (khong co anh trong VM).
- Muse ghi nhan crop lech chan tuong ~30px trai/40px thap tren 1920x1080: thu `--dx 0.0156 --dy -0.037`
  (uoc luong, chua kiem). Neu frame 16:9 va luoi 16:10 thi can calibrate lai luoi.
