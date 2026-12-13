"""Load ROI config (tỷ lệ 0..1) và chuyển sang pixel theo độ phân giải bất kỳ."""
from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

DEFAULT_CONFIG = os.environ.get(
    "TFT_ROI_CONFIG", str(Path(__file__).resolve().parent.parent / "configs" / "roi_16_9.yaml")
)
ASPECT_TOLERANCE = 0.02


@dataclass(frozen=True)
class Box:
    """Vùng theo tỷ lệ (0..1)."""
    x: float
    y: float
    w: float
    h: float

    def sub(self, rel: "Box") -> "Box":
        """Vùng con `rel` (tỷ lệ trong box này) -> tỷ lệ trên cả frame."""
        return Box(self.x + rel.x * self.w, self.y + rel.y * self.h, rel.w * self.w, rel.h * self.h)

    def to_pixels(self, width: int, height: int) -> tuple[int, int, int, int]:
        x0, y0 = round(self.x * width), round(self.y * height)
        x1, y1 = round((self.x + self.w) * width), round((self.y + self.h) * height)
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(width, x1), min(height, y1)
        return x0, y0, x1 - x0, y1 - y0


def _box(d: dict, name: str) -> Box:
    try:
        b = Box(float(d["x"]), float(d["y"]), float(d["w"]), float(d["h"]))
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"ROI '{name}' không hợp lệ: {d}") from e
    if not (0 <= b.x <= 1 and 0 <= b.y <= 1 and 0 < b.w <= 1 and 0 < b.h <= 1
            and b.x + b.w <= 1 + 1e-9 and b.y + b.h <= 1 + 1e-9):
        raise ValueError(f"ROI '{name}' vượt ngoài [0,1]: {b}")
    return b


def load_rois(path: str | os.PathLike = DEFAULT_CONFIG) -> dict[str, Box]:
    """Trả về dict phẳng tên -> Box (tỷ lệ trên cả frame), đã mở rộng sub-regions & scoreboard.

    Tên sinh ra: stage, gold, level, shop_slot_1..5, shop_slot_1_name, shop_slot_1_cost, ...,
    scoreboard_row_1..8, scoreboard_row_1_hp, ...
    """
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    rois: dict[str, Box] = {n: _box(d, n) for n, d in cfg.get("regions", {}).items()}

    # Sub-regions theo tiền tố (vd. "shop_slot" áp cho shop_slot_1..5)
    for prefix, subs in (cfg.get("sub_regions") or {}).items():
        parents = [n for n in list(rois) if n.startswith(prefix + "_")]
        for parent in parents:
            for sub_name, d in subs.items():
                name = f"{parent}_{sub_name}"
                rois[name] = _box(rois[parent].sub(_box(d, name)).__dict__, name)

    sb = cfg.get("scoreboard")
    if sb:
        first = _box(sb["first_row"], "scoreboard.first_row")
        for i in range(int(sb["rows"])):
            row_name = f"scoreboard_row_{i + 1}"
            row = _box({**first.__dict__, "y": first.y + i * float(sb["row_step_y"])}, row_name)
            rois[row_name] = row
            for sub_name, d in (sb.get("sub_regions") or {}).items():
                name = f"{row_name}_{sub_name}"
                rois[name] = _box(row.sub(_box(d, name)).__dict__, name)
    return rois


def check_aspect(width: int, height: int) -> None:
    ratio = width / height
    if abs(ratio - 16 / 9) > ASPECT_TOLERANCE:
        raise ValueError(f"Frame {width}x{height} (tỷ lệ {ratio:.3f}) không phải 16:9")


def _is_bar(line, max_level: int = 45, uniform_frac: float = 0.85, tol: int = 8) -> bool:
    """Một hàng/cột là viền nếu tối và gần như đồng màu (cho phép logo nhỏ của kênh)."""
    med = np.median(line)
    return med <= max_level and np.mean(np.abs(line - med) <= tol) >= uniform_frac


def detect_game_area(frame) -> tuple[int, int, int, int]:
    """Tìm vùng game 16:9 trong frame có viền (letterbox/pillarbox). Trả về (x, y, w, h) pixel.

    Cắt dần các hàng/cột viền từ 4 phía, sau đó chỉnh lại cho đúng 16:9 (căn giữa).
    """
    g = frame if frame.ndim == 2 else frame.mean(axis=2)
    g = g.astype(np.int16)
    H, W = g.shape
    top, bot, left, right = 0, H, 0, W
    while top < bot - 1 and _is_bar(g[top]):
        top += 1
    while bot - 1 > top and _is_bar(g[bot - 1]):
        bot -= 1
    while left < right - 1 and _is_bar(g[top:bot, left]):
        left += 1
    while right - 1 > left and _is_bar(g[top:bot, right - 1]):
        right -= 1
    w, h = right - left, bot - top
    # Ép về 16:9 theo cạnh đáng tin hơn (viền có thể "ăn" vào cảnh game tối)
    if w / h > 16 / 9:
        nw = round(h * 16 / 9)
        left += (w - nw) // 2
        w = nw
    else:
        nh = round(w * 9 / 16)
        top += (h - nh) // 2
        h = nh
    if w < W * 0.5 or h < H * 0.5:
        raise ValueError(f"Vùng game phát hiện quá nhỏ ({w}x{h}) — kiểm tra lại frame")
    return left, top, w, h


def game_view(frame):
    """Trả về ảnh chỉ gồm vùng game 16:9 (view numpy, không copy)."""
    x, y, w, h = detect_game_area(frame)
    return frame[y:y + h, x:x + w]


def crop(frame, box: Box):
    """Cắt vùng `box` từ ảnh vùng game numpy (H, W, C) — gọi game_view() trước nếu có viền."""
    h, w = frame.shape[:2]
    x, y, bw, bh = box.to_pixels(w, h)
    return frame[y:y + bh, x:x + bw]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="In toạ độ pixel của các ROI")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--resolution", default="1920x1080")
    a = ap.parse_args()
    W, H = map(int, a.resolution.lower().split("x"))
    check_aspect(W, H)
    for n, b in load_rois(a.config).items():
        print(f"{n:24s} {b.to_pixels(W, H)}")
