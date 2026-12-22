# -*- coding: utf-8 -*-
"""Инвентаризация курса: уроки, видео, расшифровки, кадры, конспекты, методички."""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

VID_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".flv",
           ".ts", ".mts", ".mpg", ".mpeg", ".3gp"}
TEXT_EXT = {".txt", ".srt", ".vtt", ".html", ".docx", ".pdf"}
SKIP_DIR_SUFFIXES = ("— кадры", "- кадры", "— методичка_files", "- методичка_files",
                     "pdf_qa", "_frames_tmp")
SUFFIXES = [
    r"\s*[—-]\s*видео\s*720\s*$",
    r"\s*[—-]\s*видео\s*$",
    r"\s*[—-]\s*звук\s*$",
    r"\s*[—-]\s*расшифровка\s*$",
    r"\s*[—-]\s*конспект\s*$",
    r"\s*[—-]\s*методичка\s*$",
    r"\s*[—-]\s*описание\s*$",
]


def base_stem(stem: str) -> str:
    s = stem.strip()
    for pat in SUFFIXES:
        s = re.sub(pat, "", s, flags=re.I).strip()
    return s


def in_skipped_dir(path: Path, root: Path) -> bool:
    try:
        rel = path.relative_to(root)
    except ValueError:
        return True
    for part in rel.parts[:-1]:
        if part.endswith(SKIP_DIR_SUFFIXES):
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--course-dir", required=True)
    ap.add_argument("--report", default="", help="куда сохранить CSV")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = Path(args.course_dir)
    if not root.is_dir():
        print(f"НЕТ ПАПКИ: {root}", file=sys.stderr)
        sys.exit(2)

    lessons = {}

    def get(base):
        return lessons.setdefault(base, dict(
            base=base, videos=[], transcripts=[], frames=[], notes=[],
            methodichka=[], docx=[], pdf=[], extra=[]))

    # папки кадров
    for p in root.rglob("*"):
        if not p.is_dir():
            continue
        name = p.name
        base = None
        for suf in (" — кадры", " - кадры"):
            if name.endswith(suf):
                base = name[:-len(suf)].strip()
                break
        if base:
            get(base)["frames"].append(str(p))
            get(base)["frame_count"] = get(base).get("frame_count", 0) + len(list(p.glob("*.jpg")))

    # файлы
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if p.name.startswith("~$"):
            continue
        if in_skipped_dir(p, root):
            continue
        ext = p.suffix.lower()
        if ext not in VID_EXT | TEXT_EXT:
            continue
        stem = p.stem
        base = base_stem(stem)
        if not base:
            continue
        rec = get(base)
        if ext in VID_EXT and "звук" not in stem.lower():
            rec["videos"].append(str(p))
        elif ext in (".srt", ".vtt") or (ext == ".txt" and "расшифровка" in stem.lower()):
            rec["transcripts"].append(str(p))
        elif ext == ".html":
            if "методичка" in stem.lower():
                rec["methodichka"].append(str(p))
            else:
                rec["notes"].append(str(p))
        elif ext == ".docx":
            rec["docx"].append(str(p))
        elif ext == ".pdf":
            rec["pdf"].append(str(p))
        else:
            rec["extra"].append(str(p))

    rows = []
    for base in sorted(lessons, key=lambda s: s.lower()):
        r = lessons[base]
        has_video = bool(r["videos"])
        has_text = bool(r["transcripts"]) or bool(r["notes"])
        has_methodichka = bool(r["methodichka"])
        has_docx = bool(r["docx"])
        has_pdf = bool(r["pdf"])
        if base.startswith("00 ") and not has_video:
            status = "служебный"
        elif has_docx and has_pdf:
            status = "готово"
        elif has_docx:
            status = "DOCX без PDF"
        elif has_pdf:
            status = "PDF без DOCX"
        elif has_methodichka:
            status = "методичка HTML"
        elif has_text:
            status = "конспект"
        elif has_video:
            status = "нужно расшифровать"
        else:
            status = "нет видео"
        rows.append(dict(
            lesson=base, videos=len(r["videos"]),
            transcript="да" if r["transcripts"] else "нет",
            frames=r.get("frame_count", 0), notes=len(r["notes"]),
            methodichka="да" if has_methodichka else "нет",
            docx="да" if has_docx else "нет", pdf="да" if has_pdf else "нет",
            status=status,
            video_paths=r["videos"], transcript_paths=r["transcripts"],
            frames_paths=r["frames"], note_paths=r["notes"],
            methodichka_paths=r["methodichka"],
            docx_paths=r["docx"], pdf_paths=r["pdf"],
        ))

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        print(f"Курс: {root}")
        print(f"Уроков: {len(rows)}\n")
        print(f"{'Урок':<44} {'вид':>3} {'расш':>4} {'кадры':>5} {'консп':>5} "
              f"{'метод':>5} {'docx':>4} {'pdf':>3}  статус")
        print("-" * 116)
        for r in rows:
            print(f"{r['lesson'][:44]:<44} {r['videos']:>3} {r['transcript']:>4} {r['frames']:>5} "
                  f"{r['notes']:>5} {r['methodichka']:>5} {r['docx']:>4} {r['pdf']:>3}  {r['status']}")
        print("\nСледующие шаги:")
        for r in rows:
            if r["status"] == "нужно расшифровать":
                print(f"  • {r['lesson']}: transcribe.py")
            elif r["status"] == "конспект":
                print(f"  • {r['lesson']}: вычистить текст и сверстать методичку")
            elif r["status"] == "методичка HTML":
                print(f"  • {r['lesson']}: собрать DOCX/PDF")
            elif r["status"] in ("DOCX без PDF", "PDF без DOCX"):
                print(f"  • {r['lesson']}: дособрать комплект DOCX + PDF")
            elif r["status"] == "нет видео":
                print(f"  • {r['lesson']}: проверить исходники")

    if args.report:
        out = Path(args.report)
        with open(out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["урок", "видео", "расшифровка", "кадров", "конспектов",
                        "методичка HTML", "docx", "pdf", "статус"])
            for r in rows:
                w.writerow([r["lesson"], r["videos"], r["transcript"], r["frames"],
                            r["notes"], r["methodichka"], r["docx"], r["pdf"], r["status"]])
        print(f"\nCSV: {out}")


if __name__ == "__main__":
    main()
