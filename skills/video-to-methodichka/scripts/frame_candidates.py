# -*- coding: utf-8 -*-
"""Контактный лист ближайших кадров к заданным смысловым точкам."""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def parse_time(s: str) -> float:
    s = s.strip()
    if not s:
        return 0.0
    parts = s.split(":")
    try:
        parts = [float(p) for p in parts]
    except ValueError:
        return 0.0
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames-dir", required=True)
    ap.add_argument("--times", required=True, help="00:00:54,00:18:51 или секунды")
    ap.add_argument("--labels", default="", help="подписи через запятую")
    ap.add_argument("--out-sheet", default="")
    ap.add_argument("--cols", type=int, default=4)
    args = ap.parse_args()

    base = Path(args.frames_dir)
    js = base / "_кадры.json"
    if not js.exists():
        print(f"НЕТ _кадры.json: {js}", file=sys.stderr)
        sys.exit(2)
    data = json.loads(js.read_text(encoding="utf-8"))
    data = [x for x in data if (base / x["file"]).exists()]
    if not data:
        print("Нет существующих кадров", file=sys.stderr)
        sys.exit(3)

    times = [parse_time(x) for x in args.times.split(",")]
    labels = [x.strip() for x in args.labels.split(",")] if args.labels else [""] * len(times)

    picks = []
    for i, t in enumerate(times):
        best = min(data, key=lambda x: abs(float(x["t"]) - t))
        label = labels[i] if i < len(labels) else ""
        picks.append((float(best["t"]), base / best["file"], label))

    cols = max(1, args.cols)
    tw, th = 400, 225
    rows = (len(picks) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 24)), "white")
    draw = ImageDraw.Draw(sheet)
    for i, (t, path, label) in enumerate(picks):
        x = (i % cols) * tw
        y = (i // cols) * (th + 24)
        img = Image.open(path).convert("RGB").resize((tw, th), Image.LANCZOS)
        sheet.paste(img, (x, y))
        hh = int(t) // 3600
        mm = (int(t) % 3600) // 60
        ss = int(t) % 60
        draw.text((x + 4, y + th + 4), f"{i+1:02d} {hh:02d}:{mm:02d}:{ss:02d} {label}", fill="black")

    out = Path(args.out_sheet) if args.out_sheet else base / "candidates.jpg"
    sheet.save(out, quality=88)
    print(f"Лист: {out}")
    for i, (t, path, label) in enumerate(picks, 1):
        print(f"{i:02d}  {int(t)//3600:02d}:{(int(t)%3600)//60:02d}:{int(t)%60:02d}  {path.name}  {label}")


if __name__ == "__main__":
    main()
