"""Trích xuất trạng thái TFT (stage, gold, level, hp, shop_units) từ frame/video -> .parquet.

Đầu vào: thư mục ảnh frame HOẶC file video. Chạy hoàn toàn cục bộ (Tesseract + OpenCV).

Ví dụ:
    python src/extract_state.py --input data/golden_frames --out data/my_states.parquet \
        --source-type personal_vod --patch-version 16.1 --video-id my_vod
    python src/extract_state.py --input my_vod.mp4 --every 2 --workers 6 --out data/my_states.parquet

Yêu cầu: tesseract-ocr + gói ngôn ngữ vie (sudo apt install tesseract-ocr tesseract-ocr-vie).
"""
from __future__ import annotations

import argparse
import difflib
import os
import re
import unicodedata
from dataclasses import dataclass, field
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OMP_THREAD_LIMIT", "1")  # tránh Tesseract tranh nhau CPU khi chạy nhiều worker

import cv2
import numpy as np
import pytesseract

from roi import DEFAULT_CONFIG, Box, crop, detect_game_area, load_rois

IMG_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
VIDEO_EXT = {".mp4", ".mkv", ".webm", ".mov", ".avi"}
STAGE_RE = re.compile(r"^[1-9]-[1-7]$")
VALID_COSTS = {1, 2, 3, 4, 5, 7}  # Set 19 co tuong 7 vang, khong co 6 vang
DEFAULT_CHAMPIONS = os.environ.get(
    "TFT_CHAMPIONS", str(Path(__file__).resolve().parent.parent / "configs" / "champions_set19.txt")
)
DIGITS_CFG = "--psm 7 -c tessedit_char_whitelist=0123456789"
DIGIT_CFG_1 = "--psm 8 -c tessedit_char_whitelist=0123456789"


# ----------------------------------------------------------------------------- ảnh -> chữ
def white_mask(img: np.ndarray, vmin: int = 165, smax: int = 70) -> np.ndarray:
    """Mặt nạ chữ trắng/xám sáng (bỏ icon vàng, nền màu)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return ((hsv[..., 2] >= vmin) & (hsv[..., 1] <= smax)).astype(np.uint8) * 255


def _components(mask: np.ndarray, min_h_frac: float = 0.25, rel_h: float = 0.6):
    """Các thành phần liên thông có dạng ký tự (bỏ nhiễu, dấu, mảnh icon), trả về [(x, y, w, h)] theo trục x."""
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    H = mask.shape[0]
    comps = [tuple(int(v) for v in stats[i, :4]) for i in range(1, n)
             if stats[i, cv2.CC_STAT_HEIGHT] >= min_h_frac * H and stats[i, cv2.CC_STAT_AREA] >= 6]
    if not comps:
        return []
    max_h = max(c[3] for c in comps)
    return sorted(c for c in comps if c[3] >= rel_h * max_h)


def _last_cluster(comps, gap_frac: float = 0.35):
    """Tách cụm theo khoảng trống rộng, lấy cụm cuối (vd. số sau chữ 'Cấp')."""
    if not comps:
        return comps
    med_h = float(np.median([c[3] for c in comps]))
    cluster = [comps[0]]
    for prev, cur in zip(comps, comps[1:]):
        if cur[0] - (prev[0] + prev[2]) > gap_frac * med_h:
            cluster = []
        cluster.append(cur)
    return cluster


def _ocr_mask(mask: np.ndarray, cfg: str, lang: str = "eng", scale: int = 4) -> str:
    m = cv2.resize(mask, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    m = 255 - cv2.threshold(m, 127, 255, cv2.THRESH_BINARY)[1]  # chữ đen nền trắng
    m = cv2.copyMakeBorder(m, 30, 30, 30, 30, cv2.BORDER_CONSTANT, value=255)
    return pytesseract.image_to_string(m, lang=lang, config=cfg).strip()


def read_int(region: np.ndarray, last_cluster: bool = False, max_len: int = 3,
             min_value: int | None = None, max_value: int | None = None) -> int | None:
    """Đọc 1 số nguyên từ vùng crop (vàng, level).

    Thử nhiều ngưỡng mask/scale/psm rồi lấy giá trị xuất hiện nhiều nhất:
    1 lần OCR duy nhất hay nhầm 5->3, 0->9 trên số vàng/level nhỏ.
    """
    votes: dict[int, int] = {}
    # Mức cluster cuối (level): icon "Cấp" vỡ thành nhiều mảnh, số có thể tách
    # làm 2 (vd. level 10 = mảnh '1' '0') nên thử 2 trị gap + 2 scale.
    gap_fracs = (0.35, 0.5) if last_cluster else (0.35,)
    scales = (3, 4) if last_cluster else (4,)
    for vmin in (140, 190):
        mask = white_mask(region, vmin=vmin)
        base_comps = _components(mask)
        if not base_comps:
            continue
        for gap_frac in gap_fracs:
            comps = _last_cluster(base_comps, gap_frac=gap_frac) if last_cluster else base_comps
            if not comps:
                continue
            x0 = min(c[0] for c in comps); x1 = max(c[0] + c[2] for c in comps)
            y0 = min(c[1] for c in comps); y1 = max(c[1] + c[3] for c in comps)
            pad = 2
            sub = mask[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad]
            cfgs = [DIGIT_CFG_1, DIGITS_CFG, "--psm 13 -c tessedit_char_whitelist=0123456789"]
            for scale in scales:
                for cfg in cfgs:
                    txt = re.sub(r"\D", "", _ocr_mask(sub, cfg, scale=scale))
                    if not txt or len(txt) > max_len:
                        continue
                    value = int(txt)
                    if min_value is not None and value < min_value:
                        continue
                    if max_value is not None and value > max_value:
                        continue
                    votes[value] = votes.get(value, 0) + len(txt)  # uu tien doc du chu so (51 hon 1)
    if not votes:
        return None
    return max(votes.items(), key=lambda kv: kv[1])[0]


def read_stage(region: np.ndarray) -> str | None:
    g = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if b.mean() < 127:
        b = 255 - b
    b = cv2.copyMakeBorder(b, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
    txt = pytesseract.image_to_string(b, config="--psm 7 -c tessedit_char_whitelist=0123456789-").strip()
    return txt if STAGE_RE.match(txt) else None


def read_cost(region: np.ndarray) -> int | None:
    v = read_int(region, max_len=1)
    return v if v in VALID_COSTS else None


def read_name_text(region: np.ndarray, psm: int = 7) -> str:
    g = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if b.mean() < 127:
        b = 255 - b
    b = cv2.copyMakeBorder(b, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
    txt = pytesseract.image_to_string(b, lang="vie", config=f"--psm {psm}").strip()
    txt = re.sub(r"[^\w\s'.]", " ", txt, flags=re.UNICODE)
    # bỏ các mảnh rác 1 ký tự (vd. dấu gạch bị đọc thành chữ), gộp khoảng trắng
    words = [w for w in txt.split() if len(w) > 1 or w.isalpha() and w.isupper()]
    return " ".join(words)


def read_hp(strip: np.ndarray) -> int | None:
    """HP của mình = cụm 1-3 chữ số ở mép trái dải scoreboard.

    Đo trên 23 frame golden 1920x1080: số HP của mình cao 14px (bằng số HP
    người khác, không to hơn), rộng 4-10px/chữ số, bắt đầu ở x 22-29 trong
    dải rộng 90px, các chữ số cách nhau 10-12px. Số HP người khác bắt đầu
    x ~58, số thống kê trong panel tướng rộng 14px/chữ số nên bị loại.
    Trả None nếu không có cụm đạt chuẩn (panel che, màn hình không HUD).
    """
    mask = white_mask(strip, vmin=180, smax=60)
    scale = strip.shape[1] / 90.0  # dải chuẩn rộng 90px ở 1920x1080
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    comps = [tuple(int(v) for v in stats[i, :4]) for i in range(1, n)
             if stats[i, cv2.CC_STAT_AREA] >= 12 * scale * scale
             and 11 * scale <= stats[i, cv2.CC_STAT_HEIGHT] <= 17 * scale
             and stats[i, cv2.CC_STAT_WIDTH] <= 11 * scale
             and 15 * scale <= stats[i, cv2.CC_STAT_LEFT] <= 50 * scale]
    if not comps:
        return None
    comps.sort(key=lambda c: (c[1], c[0]))
    rows: list[list[tuple]] = []
    for c in comps:
        for row in rows:
            if abs(c[1] - row[0][1]) < 0.5 * max(c[3], row[0][3]):
                row.append(c)
                break
        else:
            rows.append([c])
    best = None
    for row in rows:
        row = sorted(row)
        if not 1 <= len(row) <= 3:
            continue
        if not 18 * scale <= row[0][0] <= 35 * scale:
            continue
        if row[-1][0] + row[-1][2] - row[0][0] > 38 * scale:
            continue
        # cụm thật: chữ số cao sát 14px chuẩn; cụm rác thường thấp hơn
        score = -abs(max(c[3] for c in row) - 14 * scale)
        if best is None or score > best[0]:
            best = (score, row)
    if best is None:
        return None
    row = best[1]
    x0 = min(c[0] for c in row); x1 = max(c[0] + c[2] for c in row)
    y0 = min(c[1] for c in row); y1 = max(c[1] + c[3] for c in row)
    txt = re.sub(r"\D", "", _ocr_mask(mask[max(0, y0 - 2):y1 + 2, max(0, x0 - 2):x1 + 2], DIGITS_CFG))
    return int(txt) if txt and 0 <= int(txt) <= 100 else None


# ----------------------------------------------------------------------------- trạng thái
def normalize_name(text: str) -> str:
    """Bo dau, dau cau va khoang trang thua de so khop OCR (K'Sante -> ksante)."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", text.lower())


@dataclass
class Extractor:
    rois: dict[str, Box]
    champions: list[tuple[str, int | None]] = field(default_factory=list)
    match_cutoff: float = 0.75

    def match_name(self, raw: str, cost: int | None = None) -> str | None:
        raw = raw.strip()
        if not raw:
            return None
        if not self.champions:
            return raw if len(raw) >= 2 else None
        candidates = self.champions
        if cost is not None:
            same_cost = [c for c in candidates if c[1] == cost]
            if same_cost:
                candidates = same_cost
        raw_norm = normalize_name(raw)
        for name, _ in candidates:
            if normalize_name(name) == raw_norm:
                return name
        by_norm = {normalize_name(name): name for name, _ in candidates}
        hit = difflib.get_close_matches(raw_norm, list(by_norm), n=1, cutoff=self.match_cutoff)
        return by_norm[hit[0]] if hit else None

    def extract(self, frame: np.ndarray) -> dict:
        gx, gy, gw, gh = detect_game_area(frame)
        game = frame[gy:gy + gh, gx:gx + gw]
        R = self.rois
        shop: list[str | None] = []
        shop_costs: list[int | None] = []
        for i in range(1, 6):
            cost = read_cost(crop(game, R[f"shop_slot_{i}_cost"]))
            shop_costs.append(cost)
            # Luôn OCR tên: số giá tô màu theo bậc (xám/xanh/tím/vàng) nên
            # white_mask hay đọc hụt giá, lấy giá làm cổng sẽ mất cả tên đúng.
            # Ô trống: OCR ra rác, match_name cutoff sẽ trả None.
            raw7 = read_name_text(crop(game, R[f"shop_slot_{i}_name"]))
            name = self.match_name(raw7, cost)
            if name is None:
                # tên ngắn (Zoe, Lux) hay hụt ở psm 7, thử psm 13 một lần
                name = self.match_name(read_name_text(crop(game, R[f"shop_slot_{i}_name"]), psm=13), cost)
            if name is None and cost is not None:
                # OCR đọc 'Zoe' thành '2oe' (chữ Z hoa đầu dòng bị nhầm số):
                # thay các chữ số bằng ký tự chữ gần giống rồi thử lại, chỉ khi
                # đã biết giá (bộ ứng viên hạn chế, hạn chế đoán sai).
                swapped = {**{"2": "z", "6": "b"},
                           **{d: c for d, c in zip("01345789", "OILHAEBAG")}}
                name = self.match_name(re.sub(r"\d", lambda m: swapped.get(m.group(), "z"), raw7), cost)
            shop.append(name)
        stage = read_stage(crop(game, R["stage"]))
        if stage is None:
            # Không thấy stage = không có HUD (chuyển cảnh/kết trận):
            # không đoán gold/level/hp/shop từ hình nền sáng.
            return {"resolution": f"{gw}x{gh}", "stage": None, "gold": None,
                    "level": None, "hp": None, "shop_units": [None] * 5,
                    "shop_costs": [None] * 5, "shop_detected": False}
        return {
            "resolution": f"{gw}x{gh}",
            "stage": stage,
            "gold": read_int(crop(game, R["gold"]), min_value=0, max_value=999),
            "level": read_int(crop(game, R["level"]), last_cluster=True, max_len=2,
                              min_value=1, max_value=11),
            "hp": read_hp(crop(game, R["own_hp_search"])),
            "shop_units": shop,
            "shop_costs": shop_costs,
            # Chi khang dinh "thay shop" khi doc duoc it nhat 1 gia hop le.
            # False khong dong nghia shop an: shop mo nhung 5 o trong cung cho False.
            "shop_detected": any(c is not None for c in shop_costs),
        }


# ----------------------------------------------------------------------------- nguồn dữ liệu
def parse_ts(name: str, fallback: float) -> float:
    m = re.search(r"(\d+)m(\d+)s", name)
    return int(m[1]) * 60 + int(m[2]) if m else fallback


def iter_images(folder: Path):
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in IMG_EXT)
    for i, p in enumerate(files):
        img = cv2.imread(str(p))
        if img is not None:
            yield p.name, parse_ts(p.stem, float(i)), img


def iter_video(path: Path, every: float):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise SystemExit(f"Không mở được video: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    step, idx = max(1, round(every * fps)), 0
    while idx < total or total == 0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, img = cap.read()
        if not ok:
            break
        yield path.name, idx / fps, img
        idx += step
    cap.release()


_EXTRACTOR: Extractor | None = None


def _init_worker(config: str, champions: list[tuple[str, int | None]]):
    global _EXTRACTOR
    _EXTRACTOR = Extractor(load_rois(config), champions)


def _work(item):
    name, ts, img = item
    return name, ts, _EXTRACTOR.extract(img)


def load_champions(path: str | None) -> list[tuple[str, int | None]]:
    """Doc file tuong: moi dong `Ten|gia` (gia tuy chon, vd. `Sona|7` hoac `Sona`)."""
    if not path:
        return []
    champions: list[tuple[str, int | None]] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, sep, cost = line.partition("|")
        champions.append((name.strip(), int(cost) if sep and cost.strip().isdigit() else None))
    return champions


def extract_all(items, config: str, champions: list[tuple[str, int | None]], workers: int):
    if workers <= 1:
        _init_worker(config, champions)
        yield from map(_work, items)
    else:
        with Pool(workers, _init_worker, (config, champions)) as pool:
            yield from pool.imap(_work, items, chunksize=1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="Thư mục ảnh hoặc file video")
    ap.add_argument("--out", default=os.environ.get("TFT_OUT", "data/states.parquet"))
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--champions", default=DEFAULT_CHAMPIONS,
                    help="File txt tên tướng, mỗi dòng Ten|gia (mặc định configs/champions_set19.txt; truyền chuỗi rỗng để tắt)")
    ap.add_argument("--source-type", default="personal_vod", choices=["youtube_pro", "personal_vod"])
    ap.add_argument("--patch-version", default="unknown")
    ap.add_argument("--video-id", default=None, help="Mặc định: tên thư mục/file")
    ap.add_argument("--every", type=float, default=2.0, help="Video: lấy 1 frame mỗi N giây")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()

    src = Path(a.input)
    items = iter_video(src, a.every) if src.suffix.lower() in VIDEO_EXT else iter_images(src)
    video_id = a.video_id or src.stem

    import pandas as pd  # import muộn để --help chạy nhanh
    rows = []
    for name, ts, st in extract_all(items, a.config, load_champions(a.champions), a.workers):
        rows.append({
            "source_type": a.source_type, "patch_version": a.patch_version,
            "video_id": video_id, "timestamp_sec": float(ts), "resolution": st["resolution"],
            "stage": st["stage"], "gold": st["gold"], "level": st["level"], "hp": st["hp"],
            "shop_units": st["shop_units"], "shop_costs": st["shop_costs"],
            "shop_detected": st["shop_detected"], "action_label": "unknown",
        })
        print(f"[{len(rows)}] {name} ts={ts:.1f} stage={st['stage']} gold={st['gold']} lv={st['level']} "
              f"hp={st['hp']} shop={st['shop_units']}", flush=True)

    df = pd.DataFrame(rows).astype({"gold": "Int64", "level": "Int64", "hp": "Int64"})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(a.out, index=False)
    print(f"Đã ghi {len(df)} dòng -> {a.out}")


if __name__ == "__main__":
    main()
