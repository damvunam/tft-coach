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

from extract_state import Extractor, load_champions
from roi import DEFAULT_CONFIG, load_rois


def norm(v):
    return None if v is None or str(v).strip() == "" else str(v).strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--frames", default="data/golden_frames")
    ap.add_argument("--labels", default="data/golden_frames/labels.csv")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--champions", default=os.environ.get("TFT_CHAMPIONS"))
    a = ap.parse_args()

    ex = Extractor(load_rois(a.config), load_champions(a.champions))
    ok: dict[str, int] = {}
    tot: dict[str, int] = {}
    wrong: list[str] = []
    t0, n = time.time(), 0

    with open(a.labels, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            img = cv2.imread(str(Path(a.frames) / row["frame"]))
            if img is None:
                print(f"! thiếu ảnh {row['frame']}")
                continue
            n += 1
            st = ex.extract(img)
            pred = {"stage": norm(st["stage"]), "gold": norm(st["gold"]), "level": norm(st["level"]),
                    "hp": norm(st["hp"])}
            for i in range(5):
                pred[f"shop_{i + 1}"] = norm(st["shop_units"][i])
            for k, p in pred.items():
                g = norm(row.get(k))
                tot[k] = tot.get(k, 0) + 1
                if g == p:
                    ok[k] = ok.get(k, 0) + 1
                else:
                    wrong.append(f"{row['frame']}:{k} đúng={g} đọc={p}")

    shop_ok = sum(v for k, v in ok.items() if k.startswith("shop_"))
    shop_tot = sum(v for k, v in tot.items() if k.startswith("shop_"))
    fields = [f"{k} {ok.get(k, 0)}/{tot[k]}" for k in ("stage", "gold", "level", "hp")] + [f"shop {shop_ok}/{shop_tot}"]
    all_ok, all_tot = sum(ok.values()), sum(tot.values())
    print(f"acc {all_ok / max(all_tot, 1):.1%} ({all_ok}/{all_tot}) | " + ", ".join(fields)
          + f" | {n} ảnh, {(time.time() - t0) / max(n, 1):.2f}s/ảnh")
    for w in wrong:
        print("  SAI", w)


if __name__ == "__main__":
    main()
