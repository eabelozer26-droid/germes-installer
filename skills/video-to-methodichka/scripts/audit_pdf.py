# -*- coding: utf-8 -*-
"""Постраничная проверка PDF: заголовки, подписи, пустые страницы, оглавление."""
import argparse
import json
import re
import sys
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:  # старые версии PyMuPDF
    import fitz

CAPTION_RE = re.compile(r"^Рис\.?\s*\d+", re.I)
HEADING_RE = re.compile(r"^\d+(?:\.\d+)*\.?\s+\S")
TOC_LINE_RE = re.compile(r"\.{2,}\s*\d+\s*$")


def page_content(page):
    h = page.rect.height
    lines, images = [], []
    for b in page.get_text("dict").get("blocks", []):
        if b.get("type") == 1:
            images.append(tuple(b.get("bbox", (0, 0, 0, 0))))
        elif b.get("type") == 0:
            for line in b.get("lines", []):
                spans = line.get("spans", [])
                text = "".join(s.get("text", "") for s in spans).strip()
                if not text:
                    continue
                y0 = line["bbox"][1]
                y1 = line["bbox"][3]
                if y0 < h * 0.045 or y1 > h * 0.955:
                    continue
                size = max((s.get("size", 0) for s in spans), default=0)
                lines.append((y0, text, float(size)))
    lines.sort(key=lambda x: x[0])
    return lines, images, h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out-dir", default="")
    ap.add_argument("--dpi", type=int, default=100)
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    pdf = Path(args.pdf)
    if not pdf.is_file():
        print(f"НЕТ PDF: {pdf}", file=sys.stderr)
        sys.exit(2)
    out_dir = Path(args.out_dir) if args.out_dir else pdf.with_name("pdf_qa")
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(str(pdf))
    warnings = []
    pages_info = []
    total_images = 0
    caption_count = 0
    toc_pages = []

    for i, page in enumerate(doc, 1):
        lines, images, h = page_content(page)
        total_images += len(images)
        first = lines[0][1] if lines else ""
        caps = [(y, t) for y, t, s in lines if CAPTION_RE.match(t)]
        caption_count += len(caps)
        pages_info.append(dict(page=i, lines=len(lines), images=len(images),
                               first=first[:120], captions=len(caps)))

        if not lines and not images:
            warnings.append((i, "blank", "пустая страница"))

        for y, t in caps:
            above = [bbox for bbox in images if bbox[3] <= y + 4]
            if not above:
                warnings.append((i, "caption_without_image",
                                 f"подпись без картинки выше: {t[:80]}"))

        if first and CAPTION_RE.match(first):
            if not any(bbox[3] <= lines[0][0] + 4 for bbox in images):
                warnings.append((i, "caption_first",
                                 f"страница начинается с подписи: {first[:80]}"))

        for idx, (y, t, size) in enumerate(lines):
            if CAPTION_RE.match(t) or TOC_LINE_RE.search(t):
                continue
            # заголовок — только крупный шрифт; иначе это пункт списка
            if size >= 12.0 and HEADING_RE.match(t) and y > h * 0.66:
                after = len(lines) - idx - 1
                if after <= 4:
                    warnings.append((i, "heading_low",
                                     f"заголовок низко ({y/h:.0%}): {t[:80]}; строк после: {after}"))

        if any("Содержание" in t for _, t, _ in lines[:3]):
            nums = sum(1 for _, t, _ in lines if TOC_LINE_RE.search(t))
            if nums >= 3:
                toc_pages.append(i)
            else:
                warnings.append((i, "toc_empty",
                                 "страница «Содержание» без номеров страниц"))

    if not toc_pages:
        warnings.append((0, "no_toc", "не найдено оглавление с номерами страниц"))
    if caption_count and total_images == 0:
        warnings.append((0, "no_images", f"есть подписи ({caption_count}), но изображений 0"))
    if caption_count > total_images:
        warnings.append((0, "caption_gt_images",
                         f"подписей больше, чем изображений: {caption_count} > {total_images}"))

    rendered = []
    for i, page in enumerate(doc, 1):
        pix = page.get_pixmap(dpi=args.dpi)
        p = out_dir / f"page_{i:02d}.png"
        pix.save(p)
        rendered.append(str(p))

    report = dict(pdf=str(pdf), pages=doc.page_count, total_images=total_images,
                  caption_count=caption_count, toc_pages=toc_pages,
                  warnings=[dict(page=p, code=c, message=m) for p, c, m in warnings],
                  pages_info=pages_info, rendered=rendered)
    if args.json:
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"PDF: {pdf}")
    print(f"Страниц: {doc.page_count}; изображений: {total_images}; подписей: {caption_count}")
    if warnings:
        print(f"\nПРЕДУПРЕЖДЕНИЯ ({len(warnings)}):")
        for p, c, m in warnings:
            print(f"  стр. {p or '—'} [{c}] {m}")
        print(f"\nPNG для просмотра: {out_dir}")
        sys.exit(1)
    print("Проблем не найдено.")
    print(f"PNG для выборочного просмотра: {out_dir}")


if __name__ == "__main__":
    main()
