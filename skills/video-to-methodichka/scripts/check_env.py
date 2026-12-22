# -*- coding: utf-8 -*-
"""Проверка окружения для video-to-methodichka. Ничего не устанавливает."""
import importlib
import importlib.util
import os
import shutil
import subprocess
import sys

OK = "OK"
NO = "NO"


def cmd_version(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=20)
        first = (r.stdout or r.stderr).decode("utf-8", "replace").splitlines()
        return OK, (first[0][:90] if first else "")
    except Exception as e:
        return NO, f"{type(e).__name__}: {e}"


def module_version(name):
    try:
        if name == "fitz":
            try:
                m = importlib.import_module("pymupdf")
                return OK, getattr(m, "__version__", "")
            except ImportError:
                pass
        m = importlib.import_module(name)
        return OK, getattr(m, "__version__", "")
    except Exception as e:
        return NO, type(e).__name__


def word_status():
    if os.name != "nt":
        return NO, "не Windows"
    keys = [
        r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\winword.exe",
        r"HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\winword.exe",
    ]
    for k in keys:
        try:
            r = subprocess.run(["reg", "query", k], capture_output=True, timeout=20)
            if r.returncode == 0 and b"WINWORD" in r.stdout.upper():
                return OK, k
        except Exception:
            pass
    return NO, "Word не найден в реестре"


def main():
    print("video-to-methodichka · check_env\n")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    print(f"Платформа: {sys.platform}\n")

    rows = []
    for cmd in (["ffmpeg", "-version"], ["ffprobe", "-version"]):
        rows.append((cmd[0], *cmd_version(cmd)))

    for mod in ("docx", "lxml", "PIL", "numpy", "cv2", "fitz"):
        rows.append((mod, *module_version(mod)))

    rows.append(("Word", *word_status()))
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    rows.append(("LibreOffice", (OK if soffice else NO), soffice or "не найден"))

    for name, status, info in rows:
        print(f"{name:12} {status:3}  {info}")

    print("\nASR (нужен хотя бы один):")
    for mod in ("faster_whisper", "whisper"):
        status, info = module_version(mod)
        print(f"  {mod:16} {status:3}  {info}")
    print("  CLI whisper:", "OK" if shutil.which("whisper") else "NO")

    missing = [n for n, s, _ in rows if s == NO and n in ("docx", "lxml", "PIL", "numpy", "cv2", "fitz")]
    if missing:
        print("\nУстановите Python-пакеты:")
        print("  python -m pip install python-docx lxml Pillow numpy opencv-python PyMuPDF")
    no_ff = [n for n, s, _ in rows if s == NO and n in ("ffmpeg", "ffprobe")]
    if no_ff:
        print("\nНет ffmpeg/ffprobe в PATH. Установите ffmpeg и добавьте его bin в PATH:")
        print("  https://ffmpeg.org/download.html")
    if any(n == "Word" and s == NO for n, s, _ in rows):
        print("\nWord не найден: PDF можно собрать через LibreOffice (soffice --headless).")
    if not (importlib.util.find_spec("faster_whisper") or shutil.which("whisper")):
        print("\nНет локального ASR. Установите faster-whisper или CLI whisper:")
        print("  python -m pip install faster-whisper")
    print("\nГотово. Скрипт ничего не менял.")


if __name__ == "__main__":
    main()
