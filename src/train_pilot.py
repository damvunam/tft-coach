from __future__ import annotations

import argparse
import csv
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

RESAMPLE_BILINEAR = getattr(Image, "Resampling", Image).BILINEAR


def resolve_image_path(raw_path: str, index_path: Path) -> Optional[Path]:
    candidate = Path(raw_path)
    if candidate.is_file():
        return candidate
    relative_to_index = index_path.parent / raw_path
    if relative_to_index.is_file():
        return relative_to_index
    fallback_crops = index_path.parent / "crops" / candidate.name
    if fallback_crops.is_file():
        return fallback_crops
    return None


def load_index(index_path: Path) -> Tuple[List[Dict[str, str]], int]:
    rows: List[Dict[str, str]] = []
    missing_images = 0
    with index_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            frame = (row.get("frame") or "").strip()
            label = (row.get("label") or "").strip()
            raw_path = (row.get("path") or "").strip()
            if not frame or not label or not raw_path:
                continue
            resolved = resolve_image_path(raw_path, index_path)
            if resolved is None:
                missing_images += 1
                continue
            rows.append(
                {
                    "frame": frame,
                    "label": label,
                    "path": resolved.as_posix(),
                }
            )
    return rows, missing_images


def extract_features(paths: List[str], img_size: int) -> np.ndarray:
    features: List[np.ndarray] = []
    size_tuple = (img_size, img_size)
    for path_str in paths:
        with Image.open(path_str) as raw_img:
            img = raw_img.convert("RGB").resize(size_tuple, RESAMPLE_BILINEAR)
            arr = np.asarray(img, dtype=np.float32) / 255.0
            features.append(arr.reshape(-1))
    return np.vstack(features)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train lightweight CPU pilot classifier on cropped bench cells.")
    parser.add_argument("--index", type=Path, default=Path("data/cells/index.csv"), help="Path to index.csv")
    parser.add_argument("--min-samples", type=int, default=4, help="Minimum samples per class")
    parser.add_argument("--test-size", type=float, default=0.25, help="Fraction of frames for test set")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--img-size", type=int, default=32, help="Resize image width/height for features")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.index.is_file():
        print(f"[DUNG] Khong tim thay file index: {args.index.as_posix()}")
        sys.exit(1)

    rows, missing_images = load_index(args.index)
    if missing_images > 0:
        print(f"[CANH BAO] Bo qua {missing_images} dong do thieu file anh cat.")

    if not rows:
        print("[DUNG] Khong co mau hop le nao trong index.csv (hoac thieu toan bo anh).")
        sys.exit(1)

    label_counts = Counter(r["label"] for r in rows)
    eligible_labels = {label for label, count in label_counts.items() if count >= args.min_samples}
    filtered_rows = [r for r in rows if r["label"] in eligible_labels]

    if len(eligible_labels) < 2:
        print(
            f"[DUNG] Khong du lop de train: chi co {len(eligible_labels)} lop dat >= {args.min_samples} mau."
        )
        for label, count in label_counts.most_common():
            print(f"  {label}: {count}")
        sys.exit(1)

    unique_frames = sorted({r["frame"] for r in filtered_rows})
    if len(unique_frames) < 2:
        print(
            f"[DUNG] Khong du frame de chia train/test: chi co {len(unique_frames)} frame hop le."
        )
        sys.exit(1)

    paths = [r["path"] for r in filtered_rows]
    labels = np.array([r["label"] for r in filtered_rows], dtype=object)
    groups = np.array([r["frame"] for r in filtered_rows], dtype=object)

    splitter = GroupShuffleSplit(n_splits=1, test_size=args.test_size, random_state=args.seed)
    train_idx, test_idx = next(splitter.split(np.arange(len(filtered_rows)), labels, groups=groups))

    train_frames = set(groups[train_idx].tolist())
    test_frames = set(groups[test_idx].tolist())
    if not train_frames.isdisjoint(test_frames):
        print("[DUNG] Loi chia du lieu: co frame trung giua train va test.")
        sys.exit(1)

    y_train = labels[train_idx]
    y_test = labels[test_idx]

    if len(y_train) == 0 or len(y_test) == 0:
        print(f"[DUNG] Tap train ({len(y_train)}) hoac test ({len(y_test)}) bi rong sau khi chia theo frame.")
        sys.exit(1)

    train_classes = set(y_train.tolist())
    test_classes = set(y_test.tolist())
    if len(train_classes) < 2:
        print(
            f"[DUNG] Tap train chi co {len(train_classes)} lop ({sorted(train_classes)}), khong the huan luyen."
        )
        sys.exit(1)

    if len(test_classes) < 2:
        print(
            f"[DUNG] Tap test chi co {len(test_classes)} lop ({sorted(test_classes)}), khong du danh gia khach quan."
        )
        sys.exit(1)

    X_train = extract_features([paths[i] for i in train_idx], args.img_size)
    X_test = extract_features([paths[i] for i in test_idx], args.img_size)

    model = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, random_state=args.seed)),
        ]
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    repeats = 20
    t_start = time.perf_counter()
    for _ in range(repeats):
        _ = model.predict(X_test)
    t_elapsed_ms = (time.perf_counter() - t_start) * 1000.0
    avg_infer_ms = t_elapsed_ms / (repeats * len(X_test))

    test_acc = float(accuracy_score(y_test, y_pred))
    majority_label, _ = Counter(y_train.tolist()).most_common(1)[0]
    baseline_acc = float(np.mean(y_test == majority_label))

    confusion_pairs = Counter(
        (str(true_lbl), str(pred_lbl))
        for true_lbl, pred_lbl in zip(y_test.tolist(), y_pred.tolist())
        if true_lbl != pred_lbl
    )

    print("=== KET QUA TRAIN PILOT ===")
    print(f"So lop (>= {args.min_samples} mau): {len(eligible_labels)} ({', '.join(sorted(eligible_labels))})")
    print(f"So lop trong train / test: {len(train_classes)} / {len(test_classes)}")
    print(
        f"So mau train / test: {len(y_train)} ({len(train_frames)} frame) / "
        f"{len(y_test)} ({len(test_frames)} frame)"
    )
    print(f"Accuracy test: {test_acc:.4f} ({test_acc * 100:.2f}%)")
    print(
        f"Accuracy baseline (doan lop dong nhat '{majority_label}'): "
        f"{baseline_acc:.4f} ({baseline_acc * 100:.2f}%)"
    )
    if confusion_pairs:
        (true_lbl, pred_lbl), err_count = confusion_pairs.most_common(1)[0]
        print(f"Cap nham nhieu nhat: {true_lbl} -> {pred_lbl} ({err_count} lan)")
    else:
        print("Cap nham nhieu nhat: Khong co loi nham lan tren tap test")
    print(f"Thoi gian suy luan trung binh moi o: {avg_infer_ms:.4f} ms")


if __name__ == "__main__":
    main()
