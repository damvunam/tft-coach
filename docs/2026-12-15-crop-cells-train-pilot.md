# Crop o hang cho + train pilot (2026-12-15)

- Them `src/crop_cells.py`, `src/train_pilot.py`, `configs/board_cells_16x10.yaml`, `data/golden_frames/labels_board.csv`.
- Them `pillow`, `scikit-learn` vao requirements.txt.
- Kiem chung: chay crop_cells tren anh gia (640x400) -> 198 o 96x96, 2 frame thieu duoc dem dung. Chua chay tren anh golden that (anh khong co trong may) va chua chay train_pilot.
- Du kien tren du lieu that: 24 frame ro vi tri, 22 dong position_uncertain.
