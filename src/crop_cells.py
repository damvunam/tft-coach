from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml
from PIL import Image

BENCH_ROW = 5
BENCH_SLOTS = 9
CROP_W_RATIO = 0.055
CROP_H_RATIO = 0.09
OUTPUT_SIZE = (96, 96)

INVALID_UNIT_TOKENS = {"OBSCURED", "HIDDEN", "UNKNOWN"}
UNCERTAIN_CONFIDENCE_MARKERS = (
    "partial_obscured",
    "partial_starup",
    "positions_unknown",
)
UNCERTAIN_NOTE_MARKERS = (
    "obscured",
    "unclear",
    "approximate",
    "not recorded",
)
RESAMPLE_LANCZOS = getattr(Image, "Resampling", Image).LANCZOS


def load_bench_cells(grid_path: Path) -> List[Dict[str, float]]:
    with grid_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict) or "cells" not in data:
        raise ValueError(f"Invalid grid YAML (missing 'cells'): {grid_path}")
    bench_cells = [
        {
            "row": int(cell["row"]),
            "col": int(cell["col"]),
            "x": float(cell["x"]),
            "y": float(cell["y"]),
        }
        for cell in data["cells"]
        if int(cell["row"]) == BENCH_ROW
    ]
    bench_cells.sort(key=lambda c: int(c["col"]))
    if len(bench_cells) != BENCH_SLOTS:
        raise ValueError(
            f"Expected {BENCH_SLOTS} bench cells in row {BENCH_ROW}, found {len(bench_cells)}"
        )
    return bench_cells


def parse_explicit_9slot_note(note: str, expected_units: List[str]) -> Optional[List[str]]:
    for clause in note.split(";"):
        if "/" not in clause or "empty" not in clause.lower():
            continue
        cleaned = re.sub(
            r"^.*?\b(?:verified|corrected)\s+(?:bench\s+)?",
            "",
            clause.strip(),
            flags=re.IGNORECASE,
        )
        parts = [p.strip() for p in cleaned.split("/") if p.strip()]
        expanded: List[str] = []
        for part in parts:
            match = re.fullmatch(r"empty\s*x\s*(\d+)", part, flags=re.IGNORECASE)
            if match:
                expanded.extend(["EMPTY"] * int(match.group(1)))
            elif part.upper() == "EMPTY":
                expanded.append("EMPTY")
            else:
                expanded.append(part)
        if len(expanded) != BENCH_SLOTS:
            continue
        non_empty_indices = [i for i, val in enumerate(expanded) if val != "EMPTY"]
        if len(non_empty_indices) != len(expected_units):
            continue
        resolved = list(expanded)
        matched = True
        for idx, expected in zip(non_empty_indices, expected_units):
            tok_l = expanded[idx].lower()
            exp_l = expected.lower()
            if tok_l == exp_l or exp_l.startswith(tok_l):
                resolved[idx] = expected
            else:
                matched = False
                break
        if matched:
            return resolved
    return None


def resolve_bench_slots(row: Dict[str, str]) -> Tuple[str, Optional[List[str]]]:
    confidence = (row.get("confidence") or "").strip()
    conf_l = confidence.lower()
    if "user_verified" not in conf_l:
        return ("skip_unverified", None)

    count_raw = (row.get("bench_count") or "").strip()
    if not count_raw.isdigit():
        return ("skip_invalid", None)
    bench_count = int(count_raw)
    if bench_count < 0 or bench_count > BENCH_SLOTS:
        return ("skip_invalid", None)

    units_raw = (row.get("bench_units") or "").strip()
    tokens = [t.strip() for t in units_raw.split(";") if t.strip()] if units_raw else []
    if any(t.upper() in INVALID_UNIT_TOKENS for t in tokens):
        return ("skip_invalid", None)

    non_empty = [t for t in tokens if t.upper() != "EMPTY"]
    if len(non_empty) != bench_count:
        return ("skip_mismatch", None)

    if any(marker in conf_l for marker in UNCERTAIN_CONFIDENCE_MARKERS):
        return ("position_uncertain", None)

    note = (row.get("note") or "").strip()
    note_l = note.lower()

    if bench_count == 0:
        if "obscured" in note_l:
            return ("position_uncertain", None)
        return ("ok", ["EMPTY"] * BENCH_SLOTS)

    if len(tokens) == BENCH_SLOTS:
        slots = ["EMPTY" if t.upper() == "EMPTY" else t for t in tokens]
        return ("ok", slots)

    if any(marker in note_l for marker in UNCERTAIN_NOTE_MARKERS):
        return ("position_uncertain", None)

    left_aligned_confirmed = (
        "then empty" in note_l
        or "rest empty" in note_l
        or (bench_count == 1 and "u1=" in note_l)
    )
    if left_aligned_confirmed and len(tokens) < BENCH_SLOTS:
        normalized = ["EMPTY" if t.upper() == "EMPTY" else t for t in tokens]
        slots = normalized + ["EMPTY"] * (BENCH_SLOTS - len(normalized))
        return ("ok", slots)

    parsed_from_note = parse_explicit_9slot_note(note, non_empty)
    if parsed_from_note is not None:
        return ("ok", parsed_from_note)

    return ("position_uncertain", None)


def crop_cell(img: Image.Image, x_norm: float, y_norm: float) -> Image.Image:
    width, height = img.size
    cx = x_norm * width
    cy = y_norm * height
    half_w = (CROP_W_RATIO * width) / 2.0
    half_h = (CROP_H_RATIO * height) / 2.0

    left = max(0, int(round(cx - half_w)))
    top = max(0, int(round(cy - half_h)))
    right = min(width, int(round(cx + half_w)))
    bottom = min(height, int(round(cy + half_h)))

    if right <= left or bottom <= top:
        raise ValueError(f"Invalid crop box {(left, top, right, bottom)} for size {(width, height)}")

    cropped = img.crop((left, top, right, bottom))
    return cropped.resize(OUTPUT_SIZE, RESAMPLE_LANCZOS)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Crop TFT bench cells (row 5) from golden frames.")
    parser.add_argument("--frames", type=Path, default=Path("data/golden_frames"), help="Frames directory")
    parser.add_argument(
        "--labels",
        type=Path,
        default=Path("data/golden_frames/labels_board.csv"),
        help="Path to labels_board.csv",
    )
    parser.add_argument(
        "--grid",
        type=Path,
        default=Path("configs/board_cells_16x10.yaml"),
        help="Path to board_cells_16x10.yaml",
    )
    parser.add_argument("--out", type=Path, default=Path("data/cells"), help="Output directory")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    bench_cells = load_bench_cells(args.grid)

    crops_dir = args.out / "crops"
    crops_dir.mkdir(parents=True, exist_ok=True)
    index_path = args.out / "index.csv"

    index_rows: List[Dict[str, str]] = []
    class_counts: Counter[str] = Counter()
    missing_frames: List[str] = []
    position_uncertain_count = 0
    cropped_cells_count = 0

    with args.labels.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            frame_name = (row.get("frame") or "").strip()
            if not frame_name:
                continue

            status, slots = resolve_bench_slots(row)
            if status == "position_uncertain":
                position_uncertain_count += 1
                continue
            if status != "ok" or slots is None:
                continue

            img_path = args.frames / frame_name
            if not img_path.is_file():
                missing_frames.append(frame_name)
                print(f"[MISSING FRAME] {frame_name}")
                continue

            try:
                with Image.open(img_path) as raw_img:
                    img = raw_img.convert("RGB")
            except OSError as exc:
                missing_frames.append(frame_name)
                print(f"[UNREADABLE FRAME] {frame_name}: {exc}")
                continue

            frame_stem = Path(frame_name).stem
            for cell, label in zip(bench_cells, slots):
                r_num = int(cell["row"])
                c_num = int(cell["col"])
                cell_img = crop_cell(img, float(cell["x"]), float(cell["y"]))
                out_file = crops_dir / f"{frame_stem}_r{r_num}_c{c_num}.png"
                cell_img.save(out_file, format="PNG")

                cropped_cells_count += 1
                class_counts[label] += 1
                index_rows.append(
                    {
                        "frame": frame_name,
                        "row": str(r_num),
                        "col": str(c_num),
                        "label": label,
                        "path": out_file.as_posix(),
                    }
                )

    with index_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["frame", "row", "col", "label", "path"])
        writer.writeheader()
        writer.writerows(index_rows)

    print("\n=== TONG KET CROP CELLS ===")
    print(f"Index xuat ra: {index_path.as_posix()}")
    print(f"So o cat: {cropped_cells_count}")
    print(f"So nhan chac: {len(index_rows)}")
    print(f"So frame thieu: {len(missing_frames)}")
    if missing_frames:
        print("Danh sach frame thieu: " + ", ".join(missing_frames))
    print(f"So dong position_uncertain: {position_uncertain_count}")
    print("Phan bo lop:")
    if class_counts:
        for label, count in sorted(class_counts.items(), key=lambda kv: (-kv[1], kv[0])):
            print(f"  {label}: {count}")
    else:
        print("  (khong co mau nao)")


if __name__ == "__main__":
    main()
