"""Đo độ chính xác bộ trích xuất trên tập golden_frames (nhãn trong labels.csv).

Ví dụ:
    python src/eval_golden.py --frames data/golden_frames --labels data/golden_frames/labels.csv

In 1 dòng tóm tắt theo từng trường + danh sách ô sai (để dán gửi lại gọn nhẹ).
Mục tiêu nghiệm thu Task 2: tổng >= 95%.
"""
from __future__ import annotations

import argparse
import csv
import os
import time
from pathlib import Path

import cv2

from extract_state import DEFAULT_CHAMPIONS, Extractor, load_champions
from roi import DEFAULT_CONFIG, load_rois


UNKNOWN = "__UNKNOWN__"
EMPTY = "__EMPTY__"    # o shop trong that / khong co gia tri that
HIDDEN = "__HIDDEN__"  # UI bi an (shop dong, panel che scoreboard)


def norm(v):
    return None if v is None or str(v).strip() == "" else str(v).strip()


def norm_label(v):
    """Nhan vang: rong/UNKNOWN = chua gan nhan (loai khoi mau so, khong tinh dung).

    EMPTY/HIDDEN la nhan that: dung khi extractor tra None.
    """
    text = norm(v)
    if text is None or text.upper() == "UNKNOWN":
        return UNKNOWN
    if text.upper() in ("EMPTY", "HIDDEN"):
        return f"__{text.upper()}__"
    return text


def is_correct(label, pred) -> bool:
    if label in (EMPTY, HIDDEN):
        return pred is None
    return label == pred


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--frames", default="data/golden_frames")
    ap.add_argument("--labels", default="data/golden_frames/labels.csv")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--champions", default=DEFAULT_CHAMPIONS)
    a = ap.parse_args()

    ex = Extractor(load_rois(a.config), load_champions(a.champions))
    ok: dict[str, int] = {}
    tot: dict[str, int] = {}
    wrong: list[str] = []
    unknown = 0
    missing_images = 0
    t0, n = time.time(), 0

    with open(a.labels, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            img = cv2.imread(str(Path(a.frames) / row["frame"]))
            if img is None:
                missing_images += 1
                print(f"! thiếu ảnh {row['frame']}")
                for k in ("stage", "gold", "level", "hp", "shop_1", "shop_2", "shop_3", "shop_4", "shop_5"):
                    label = norm_label(row.get(k))
                    if label == UNKNOWN:
                        unknown += 1
                        continue
                    tot[k] = tot.get(k, 0) + 1
                    wrong.append(f"{row['frame']}:{k} đúng={label} đọc=THIEU_ANH")
                continue
            n += 1
            st = ex.extract(img)
            pred = {"stage": norm(st["stage"]), "gold": norm(st["gold"]), "level": norm(st["level"]),
                    "hp": norm(st["hp"])}
            for i in range(5):
                pred[f"shop_{i + 1}"] = norm(st["shop_units"][i])
            for k, p in pred.items():
                g = norm_label(row.get(k))
                if g == UNKNOWN:
                    unknown += 1
                    continue
                tot[k] = tot.get(k, 0) + 1
                if is_correct(g, p):
                    ok[k] = ok.get(k, 0) + 1
                else:
                    wrong.append(f"{row['frame']}:{k} đúng={g} đọc={p}")

    shop_ok = sum(v for k, v in ok.items() if k.startswith("shop_"))
    shop_tot = sum(v for k, v in tot.items() if k.startswith("shop_"))
    fields = [f"{k} {ok.get(k, 0)}/{tot.get(k, 0)}" for k in ("stage", "gold", "level", "hp")] + [f"shop {shop_ok}/{shop_tot}"]
    all_ok, all_tot = sum(ok.values()), sum(tot.values())
    print(f"acc {all_ok / max(all_tot, 1):.1%} ({all_ok}/{all_tot} ô có nhãn) | " + ", ".join(fields)
          + f" | {n} ảnh, thiếu {missing_images} ảnh, loại {unknown} ô UNKNOWN, "
          + f"{(time.time() - t0) / max(n, 1):.2f}s/ảnh")
    for w in wrong:
        print("  SAI", w)


if __name__ == "__main__":
    main()
