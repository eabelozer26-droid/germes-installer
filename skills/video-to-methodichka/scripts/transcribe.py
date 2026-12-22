# -*- coding: utf-8 -*-
"""Локальная расшифровка видео в формат [H:MM:SS] текст."""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def fmt_time(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 3600}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"


AUDIO_EXT = {".m4a", ".mp3", ".wav", ".aac", ".ogg", ".flac", ".opus"}
VIDEO_SUFFIXES = [
    r"\s*[—-]\s*видео\s*720\s*$",
    r"\s*[—-]\s*видео\s*$",
]


def has_audio(path: Path) -> bool:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode == 0 and bool(r.stdout.strip())


def strip_video_suffix(stem: str) -> str:
    s = stem.strip()
    for pat in VIDEO_SUFFIXES:
        s = re.sub(pat, "", s, flags=re.I).strip()
    return s


def find_sidecar_audio(video: Path):
    """Ищет отдельную звуковую дорожку рядом с видео."""
    base = strip_video_suffix(video.stem)
    names = [f"{base} — звук", f"{base} - звук", f"{base} — аудио",
             f"{base} - аудио", f"{base} — audio", base]
    exts = list(AUDIO_EXT) + [".mp4", ".mkv", ".mov"]
    for name in names:
        for ext in exts:
            p = video.with_name(name + ext)
            if p.is_file() and p != video and has_audio(p):
                return p
    for p in video.parent.iterdir():
        if not p.is_file() or p == video:
            continue
        if p.suffix.lower() not in AUDIO_EXT | {".mp4", ".mkv", ".mov"}:
            continue
        low = p.stem.lower()
        if strip_video_suffix(p.stem) == base and ("звук" in low or "аудио" in low):
            if has_audio(p):
                return p
    return None


def extract_audio(source: Path, wav: Path):
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-i", str(source), "-vn", "-ac", "1", "-ar", "16000",
           "-c:a", "pcm_s16le", str(wav)]
    subprocess.run(cmd, check=True)


def parse_srt(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    out = []
    for block in re.split(r"\r?\n\r?\n", text.strip()):
        lines = [l for l in block.splitlines() if l.strip()]
        if len(lines) < 2:
            continue
        m = re.search(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->", lines[0])
        if not m:
            continue
        h, mi, s, ms = map(int, m.groups())
        start = h * 3600 + mi * 60 + s + ms / 1000
        body = " ".join(lines[1:]).strip()
        if body:
            out.append((start, body))
    return out


def merge_segments(segments, max_len=90):
    """Склеивает короткие обрывки в более читаемые фразы."""
    merged = []
    buf_t = None
    buf = ""
    for t, text in segments:
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        if buf_t is None:
            buf_t, buf = t, text
        else:
            buf = (buf + " " + text).strip()
        if len(buf) >= max_len or re.search(r"[.!?…]$", buf):
            merged.append((buf_t, buf))
            buf_t, buf = None, ""
    if buf_t is not None:
        merged.append((buf_t, buf))
    return merged


def transcribe_faster(audio: Path, model_name: str, language: str, device: str,
                      compute_type: str, vad: bool, local_files_only: bool = False):
    from faster_whisper import WhisperModel
    kwargs = dict(device=device, compute_type=compute_type,
                  local_files_only=local_files_only)
    try:
        model = WhisperModel(model_name, **kwargs)
    except Exception:
        if local_files_only:
            raise
        # Сеть/прокси может быть недоступна, но модель уже в кэше.
        kwargs["local_files_only"] = True
        model = WhisperModel(model_name, **kwargs)
        print("Модель загружена из локального кэша (без обращения к Hugging Face)")
    segments, info = model.transcribe(str(audio), language=language,
                                      beam_size=5, vad_filter=vad)
    result = []
    for seg in segments:
        result.append((seg.start, seg.text))
    return result, getattr(info, "duration", 0.0)


def transcribe_whisper_cli(audio: Path, model_name: str, language: str, vad: bool):
    tmp = Path(tempfile.mkdtemp(prefix="v2m_asr_"))
    try:
        cmd = ["whisper", str(audio), "--model", model_name,
               "--language", language, "--task", "transcribe",
               "--output_format", "srt", "--output_dir", str(tmp),
               "--fp16", "False"]
        subprocess.run(cmd, check=True)
        srt = next(tmp.glob("*.srt"))
        return parse_srt(srt), 0.0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--audio", default="",
                    help="отдельная звуковая дорожка, если в видео её нет")
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--language", default="ru")
    ap.add_argument("--backend", default="auto", choices=["auto", "faster", "whisper"])
    ap.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    ap.add_argument("--compute-type", default="", help="int8, float16, float32")
    ap.add_argument("--local-files-only", action="store_true",
                    help="не обращаться к Hugging Face, брать модель из кэша")
    ap.add_argument("--no-vad", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--keep-audio", action="store_true")
    args = ap.parse_args()

    video = Path(args.video)
    out = Path(args.out)
    if not video.is_file():
        print(f"НЕТ ВИДЕО: {video}", file=sys.stderr)
        sys.exit(2)
    if out.exists() and not args.force:
        print(f"УЖЕ ЕСТЬ: {out} (используйте --force, чтобы перезаписать)")
        return

    if not shutil.which("ffmpeg"):
        print("НЕТ ffmpeg в PATH", file=sys.stderr)
        sys.exit(3)
    if not shutil.which("ffprobe"):
        print("НЕТ ffprobe в PATH", file=sys.stderr)
        sys.exit(3)

    audio_source = None
    if args.audio:
        audio_source = Path(args.audio)
        if not audio_source.is_file():
            print(f"НЕТ АУДИО: {audio_source}", file=sys.stderr)
            sys.exit(2)
    elif has_audio(video):
        audio_source = video
    else:
        audio_source = find_sidecar_audio(video)
        if not audio_source:
            print("В видео нет аудиодорожки и рядом не найден файл «— звук».\n"
                  "Укажите его явно: --audio \"<путь к аудио>\"", file=sys.stderr)
            sys.exit(5)
        print(f"В видео нет звука, использую: {audio_source.name}")

    work = Path(tempfile.mkdtemp(prefix="v2m_audio_"))
    wav = work / "audio.wav"
    try:
        print(f"Извлекаю аудио: {audio_source.name}")
        extract_audio(audio_source, wav)

        device = args.device
        compute = args.compute_type
        if device == "auto":
            device = "cuda"
            compute = compute or "float16"
        if device == "cpu" and not compute:
            compute = "int8"

        segments = None
        duration = 0.0
        backend = args.backend

        if backend in ("auto", "faster"):
            try:
                segments, duration = transcribe_faster(
                    wav, args.model, args.language, device, compute, not args.no_vad,
                    args.local_files_only)
                backend = "faster"
            except Exception as e:
                if args.device == "auto" and device == "cuda":
                    print(f"CUDA не сработала ({type(e).__name__}: {e}), пробую CPU int8")
                    try:
                        segments, duration = transcribe_faster(
                            wav, args.model, args.language, "cpu", "int8", not args.no_vad,
                            args.local_files_only)
                        backend = "faster-cpu"
                    except Exception as e2:
                        print(f"faster-whisper CPU не сработал ({type(e2).__name__}: {e2})")
                        segments = None
                elif args.backend == "faster":
                    raise
                else:
                    print(f"faster-whisper не сработал ({type(e).__name__}: {e}), пробую CLI whisper")
                    segments = None

        if segments is None:
            if not shutil.which("whisper"):
                print("Нет ни faster-whisper, ни CLI whisper. Установите один из них.", file=sys.stderr)
                sys.exit(4)
            segments, duration = transcribe_whisper_cli(
                wav, args.model, args.language, not args.no_vad)
            backend = "whisper"

        segments = merge_segments(segments)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            for t, text in segments:
                f.write(f"[{fmt_time(t)}] {text}\n")

        print(f"Готово: {out}")
        print(f"Движок: {backend}; фраз: {len(segments)}; длительность: {duration:.0f} с")
        print(f"Последняя метка: {fmt_time(segments[-1][0]) if segments else '—'}")
    finally:
        if args.keep_audio:
            keep = out.with_name("audio.wav")
            shutil.copy2(wav, keep)
            print(f"Аудио сохранено: {keep}")
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
