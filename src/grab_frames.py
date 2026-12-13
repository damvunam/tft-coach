"""Cắt frame từ video YouTube (hoặc file video cục bộ) tại các mốc thời gian.

Không tải cả video: lấy URL stream rồi để ffmpeg seek thẳng tới từng mốc.
Cần: yt-dlp (pip) và ffmpeg trong PATH.

Ví dụ:
    python src/grab_frames.py --source "https://www.youtube.com/watch?v=nb6uSM6Ct_A" \
        --times 1:33 7:10 13:42 --out data/golden_frames --prefix vi_nb6u
    python src/grab_frames.py --source my_vod.mp4 --times 90 300.5 --out data/golden_frames
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path


def parse_time(t: str) -> float:
    """'1:33' | '01:02:03' | '93' | '93.5' -> giây."""
    parts = [float(p) for p in t.strip().split(":")]
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec


def fmt_time(sec: float) -> str:
    m, s = divmod(int(round(sec)), 60)
    return f"{m:02d}m{s:02d}s"


def resolve_stream(source: str, height: int, cookies_from_browser: str | None = None) -> str:
    if not re.match(r"^https?://", source):
        return source
    fmt = f"bestvideo[height={height}][vcodec^=avc1]/bestvideo[height={height}]/bestvideo[height<={height}]"
    cmd = ["yt-dlp", "-g", "-f", fmt]
    if cookies_from_browser:
        cmd += ["--cookies-from-browser", cookies_from_browser]
    cmd.append(source)
    out = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return out.stdout.strip().splitlines()[0]


def grab(stream: str, sec: float, dest: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{sec:.3f}", "-i", stream,
         "-frames:v", "1", str(dest)],
        check=True,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True, help="URL YouTube hoặc đường dẫn file video")
    ap.add_argument("--times", nargs="+", required=True, help="Các mốc: 1:33 7:10 hoặc số giây")
    ap.add_argument("--offsets", nargs="*", type=float, default=[0.0],
                    help="Lấy thêm frame lệch so với mỗi mốc (giây), vd. 0 10 20")
    ap.add_argument("--height", type=int, default=1080, help="Độ phân giải dọc mong muốn")
    ap.add_argument("--out", default="data/golden_frames")
    ap.add_argument("--prefix", default="frame")
    ap.add_argument("--cookies-from-browser", default=None,
                    help="Tùy chọn: tên trình duyệt (vd. chrome, firefox) nếu YouTube yêu cầu cookie")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stream = resolve_stream(a.source, a.height, a.cookies_from_browser)
    for t in a.times:
        for off in a.offsets:
            sec = parse_time(t) + off
            dest = out / f"{a.prefix}_{fmt_time(sec)}.png"
            grab(stream, sec, dest)
            print(dest)


if __name__ == "__main__":
    main()
