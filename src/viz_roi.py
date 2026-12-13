"""Vẽ khung ROI lên ảnh và/hoặc cắt từng vùng ra file để kiểm tra bằng mắt.

Ví dụ:
    python src/viz_roi.py --image data/golden_frames/f001.png --out out/viz
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from roi import DEFAULT_CONFIG, check_aspect, crop, detect_game_area, load_rois

COLORS = {"shop": (0, 200, 255), "own_hp": (255, 120, 0)}
DEFAULT_COLOR = (0, 255, 0)


def color_for(name: str):
    return next((c for k, c in COLORS.items() if name.startswith(k)), DEFAULT_COLOR)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", required=True, help="Ảnh frame (có thể có viền đen, tự cắt về vùng game 16:9)")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--out", default="out/viz", help="Thư mục xuất kết quả")
    ap.add_argument("--no-crops", action="store_true", help="Chỉ vẽ overlay, không cắt vùng")
    ap.add_argument("--no-letterbox", action="store_true", help="Không tự cắt viền (frame đã đúng 16:9)")
    ap.add_argument("--upscale", type=int, default=1080,
                    help="Phóng vùng game lên chiều cao này cho dễ nhìn (0 = giữ nguyên)")
    a = ap.parse_args()

    img = cv2.imread(a.image)
    if img is None:
        raise SystemExit(f"Không đọc được ảnh: {a.image}")
    if not a.no_letterbox:
        gx, gy, gw, gh = detect_game_area(img)
        print(f"Vùng game: x={gx} y={gy} {gw}x{gh} (frame {img.shape[1]}x{img.shape[0]})")
        img = img[gy:gy + gh, gx:gx + gw]
    h, w = img.shape[:2]
    check_aspect(w, h)
    if a.upscale and h != a.upscale:
        img = cv2.resize(img, (round(a.upscale * 16 / 9), a.upscale), interpolation=cv2.INTER_CUBIC)
        h, w = img.shape[:2]

    rois = load_rois(a.config)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = Path(a.image).stem

    overlay = img.copy()
    for name, box in rois.items():
        x, y, bw, bh = box.to_pixels(w, h)
        c = color_for(name)
        is_sub = name.endswith(("_name", "_cost"))
        cv2.rectangle(overlay, (x, y), (x + bw, y + bh), c, 1 if is_sub else 2)
        cv2.putText(overlay, name, (x, max(10, y - 3)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, c, 1, cv2.LINE_AA)
        if not a.no_crops:
            cv2.imwrite(str(out / f"{stem}__{name}.png"), crop(img, box))

    cv2.imwrite(str(out / f"{stem}__overlay.png"), overlay)
    print(f"Đã ghi {len(rois)} ROI -> {out}/{stem}__overlay.png")


if __name__ == "__main__":
    main()
