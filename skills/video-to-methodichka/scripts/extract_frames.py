# -*- coding: utf-8 -*-
"""Извлечение кадров из видео: интервал, сцен-детекция или гибрид."""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

VID_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv"}


def ffmpeg_run(args, log_path):
    with open(log_path, "w", encoding="utf-8") as log:
        r = subprocess.run(["ffmpeg", "-hide_banner"] + args,
                           stdout=subprocess.DEVNULL, stderr=log)
    if r.returncode != 0:
        text = Path(log_path).read_text(encoding="utf-8", errors="replace")[-2000:]
        raise RuntimeError(f"ffmpeg rc={r.returncode}\n{text}")


def vfr_flag():
    """ffmpeg >=5: -fps_mode vfr; старые: -vsync vfr."""
    try:
        r = subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=20)
        text = (r.stdout or b"").decode("utf-8", "replace")
        m = re.search(r"ffmpeg version (\d+)", text)
        if m and int(m.group(1)) >= 5:
            return ["-fps_mode", "vfr"]
    except Exception:
        pass
    return ["-vsync", "vfr"]


def extract_interval(video: Path, out: Path, interval: float, quality: int, log: Path):
    out.mkdir(parents=True, exist_ok=True)
    pattern = out / "interval_%05d.jpg"
    ffmpeg_run(["-loglevel", "error", "-i", str(video),
                "-vf", f"fps=1/{interval}", "-q:v", str(quality), str(pattern)], log)
    files = sorted(out.glob("interval_*.jpg"))
    return [(f, (i) * interval, "interval") for i, f in enumerate(files)]


def extract_scene(video: Path, out: Path, threshold: float, quality: int, log: Path):
    out.mkdir(parents=True, exist_ok=True)
    pattern = out / "scene_%05d.jpg"
    ffmpeg_run(["-loglevel", "info", "-i", str(video),
                "-vf", f"select='gt(scene,{threshold})',showinfo",
                *vfr_flag(), "-q:v", str(quality), str(pattern)], log)
    files = sorted(out.glob("scene_*.jpg"))
    text = Path(log).read_text(encoding="utf-8", errors="replace")
    times = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", text)]
    if len(times) != len(files):
        print(f"ВНИМАНИЕ: кадров {len(files)}, меток {len(times)}; "
              f"недостающие метки будут расставлены по порядку", file=sys.stderr)
    result = []
    for i, f in enumerate(files):
        t = times[i] if i < len(times) else float(i)
        result.append((f, t, "scene"))
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--mode", default="hybrid", choices=["interval", "scene", "hybrid"])
    ap.add_argument("--interval", type=float, default=5.0, help="секунд между кадрами")
    ap.add_argument("--scene", type=float, default=0.25, help="порог сцен-детекции")
    ap.add_argument("--quality", type=int, default=2, help="q:v ffmpeg (2 — высокое)")
    ap.add_argument("--max-frames", type=int, default=800)
    args = ap.parse_args()

    video = Path(args.video)
    out = Path(args.out_dir)
    if not video.is_file():
        print(f"НЕТ ВИДЕО: {video}", file=sys.stderr)
        sys.exit(2)
    if not shutil.which("ffmpeg"):
        print("НЕТ ffmpeg в PATH", file=sys.stderr)
        sys.exit(3)

    out.mkdir(parents=True, exist_ok=True)
    log = out / "_ffmpeg_frames.log"
    items = []

    if args.mode in ("interval", "hybrid"):
        items += extract_interval(video, out, args.interval, args.quality, log)

    if args.mode in ("scene", "hybrid"):
        try:
            items += extract_scene(video, out, args.scene, args.quality, log)
        except Exception as e:
            print(f"Сцен-детекция не сработала: {e}", file=sys.stderr)
            if args.mode == "scene":
                print("Перехожу на интервал 10 с", file=sys.stderr)
                items += extract_interval(video, out, 10.0, args.quality, log)

    # если сцен-детекция ничего не дала — добавляем интервал
    if args.mode == "scene" and not items:
        print("Сцен-детекция не дала кадров, извлекаю интервалом 10 с")
        items += extract_interval(video, out, 10.0, args.quality, log)

    if not items:
        print("Не удалось извлечь кадры", file=sys.stderr)
        sys.exit(4)

    items.sort(key=lambda x: x[1])
    if len(items) > args.max_frames:
        step = len(items) / args.max_frames
        items = [items[int(i * step)] for i in range(args.max_frames)]
        print(f"ВНИМАНИЕ: кадров больше {args.max_frames}, оставлена равномерная выборка")

    # переименовываем в единый вид frame_00001.jpg
    final = []
    for i, (f, t, source) in enumerate(items, 1):
        new = out / f"frame_{i:05d}.jpg"
        if f != new:
            f.replace(new)
        final.append({"file": new.name, "t": round(float(t), 3), "source": source})

    (out / "_кадры.json").write_text(
        json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Кадров: {len(final)}")
    print(f"Папка: {out}")
    print(f"JSON: {out / '_кадры.json'}")
    print("Дальше: python scripts/dedup_frames.py --frames-dir \"%s\" --threshold 10" % out)


if __name__ == "__main__":
    main()
