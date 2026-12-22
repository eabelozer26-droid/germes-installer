# -*- coding: utf-8 -*-
"""pHash-дедупликация кадров и контактные листы."""
import argparse
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def content_gray(path: Path, size: int, crop_right: float, crop_top: float):
    img = Image.open(path).convert("L")
    w, h = img.size
    img = img.crop((0, int(h * crop_top), int(w * crop_right), h))
    return img.resize((size, size), Image.LANCZOS)


def phash(path: Path, hash_size: int, highfreq: int, crop_right: float, crop_top: float):
    img = content_gray(path, hash_size * highfreq, crop_right, crop_top)
    a = np.asarray(img, dtype=np.float32)
    dct = cv2.dct(a)
    low = dct[:hash_size, :hash_size]
    med = np.median(low[1:, :])
    return (low > med).flatten()


def edge_score(path: Path, crop_right: float, crop_top: float):
    img = content_gray(path, 320, crop_right, crop_top).filter(ImageFilter.FIND_EDGES)
    return float(np.asarray(img, dtype=np.float32).var())


def hamming(a, b):
    return int(np.count_nonzero(a != b))


def cluster(items, threshold):
    clusters = []
    for t, path, h, score in items:
        best, bestd = None, 999
        for ci, cl in enumerate(clusters):
            d = hamming(h, cl["rep_hash"])
            if d < bestd:
                bestd, best = d, ci
        if best is not None and bestd <= threshold:
            cl = clusters[best]
            cl["members"].append((t, path, score))
            if score > cl["rep_score"]:
                cl["rep_t"], cl["rep_path"], cl["rep_hash"], cl["rep_score"] = t, path, h, score
        else:
            clusters.append(dict(rep_t=t, rep_path=path, rep_hash=h, rep_score=score,
                                 members=[(t, path, score)]))
    clusters.sort(key=lambda c: c["rep_t"])
    return clusters


def contact_sheets(clusters, out_dir: Path, per_sheet=40):
    cols, tw, th = 5, 320, 180
    out = []
    for si in range(0, len(clusters), per_sheet):
        chunk = clusters[si:si + per_sheet]
        rows = math.ceil(len(chunk) / cols)
        sheet = Image.new("RGB", (cols * tw, rows * (th + 22)), "white")
        draw = ImageDraw.Draw(sheet)
        for i, c in enumerate(chunk):
            x = (i % cols) * tw
            y = (i // cols) * (th + 22)
            img = Image.open(c["rep_path"]).convert("RGB").resize((tw, th), Image.LANCZOS)
            sheet.paste(img, (x, y))
            t = int(c["rep_t"])
            label = f"{si + i + 1:03d}  {t//3600:02d}:{(t%3600)//60:02d}:{t%60:02d}  x{len(c['members'])}"
            draw.text((x + 4, y + th + 3), label, fill="black")
        path = out_dir / f"clusters_sheet_{si//per_sheet + 1:02d}.jpg"
        sheet.save(path, quality=88)
        out.append(path)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames-dir", required=True)
    ap.add_argument("--threshold", type=int, default=10)
    ap.add_argument("--crop-right", type=float, default=0.78,
                    help="доля ширины, остающаяся после обрезки окошка спикера")
    ap.add_argument("--crop-top", type=float, default=0.06,
                    help="доля высоты, отрезаемая сверху (браузер)")
    ap.add_argument("--hash-size", type=int, default=8)
    ap.add_argument("--highfreq", type=int, default=4)
    ap.add_argument("--per-sheet", type=int, default=40)
    ap.add_argument("--out-json", default="")
    args = ap.parse_args()

    base = Path(args.frames_dir)
    if not base.is_dir():
        print(f"НЕТ ПАПКИ: {base}", file=sys.stderr)
        sys.exit(2)

    js = base / "_кадры.json"
    if js.exists():
        data = json.loads(js.read_text(encoding="utf-8"))
    else:
        files = sorted([p for p in base.glob("*.jpg")])
        data = [{"file": p.name, "t": float(i)} for i, p in enumerate(files)]
        print("ВНИМАНИЕ: _кадры.json нет; время условное (индекс кадра)", file=sys.stderr)

    items = []
    for it in data:
        path = base / it["file"]
        if not path.exists():
            continue
        try:
            h = phash(path, args.hash_size, args.highfreq, args.crop_right, args.crop_top)
            s = edge_score(path, args.crop_right, args.crop_top)
            items.append((float(it.get("t", 0)), path, h, s))
        except Exception as e:
            print(f"ПРОПУСК {path.name}: {e}", file=sys.stderr)

    if not items:
        print("Нет читаемых кадров", file=sys.stderr)
        sys.exit(3)

    print(f"Кадров: {len(items)}")
    for t in (6, 8, 10, 12, 14):
        print(f"  порог {t:2d}: {len(cluster(items, t))} кластеров")

    clusters = cluster(items, args.threshold)
    out_json = Path(args.out_json) if args.out_json else base / "clusters.json"
    payload = [dict(t=round(c["rep_t"], 3), file=Path(c["rep_path"]).name,
                    members=len(c["members"]), score=round(c["rep_score"], 1))
               for c in clusters]
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    sheets = contact_sheets(clusters, base, args.per_sheet)
    print(f"\nКластеров: {len(clusters)}")
    print(f"JSON: {out_json}")
    for s in sheets:
        print(f"Лист: {s}")
    print("\nОткройте контактные листы и выберите 6–12 осмысленных кадров.")


if __name__ == "__main__":
    main()
