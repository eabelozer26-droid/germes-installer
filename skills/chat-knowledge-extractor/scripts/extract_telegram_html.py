#!/usr/bin/env python3
"""Extract Telegram Desktop HTML exports to normalized JSONL locally.

No network calls are made and exported JavaScript is never executed. By default
records stream to stdout. Use --output only when a local working index is useful;
existing output files are never overwritten.
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

MESSAGE_ID = re.compile(r"^message-?\d+$")
PART_NUMBER = re.compile(r"^messages(\d*)\.html$", re.IGNORECASE)


def natural_key(path: Path) -> tuple[int, str]:
    match = PART_NUMBER.match(path.name)
    number = int(match.group(1) or "1") if match else 10**9
    return number, path.name.casefold()


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def page_title(source: str) -> str:
    match = re.search(
        r'<div\s+class="page_header"[^>]*>.*?<div\s+class="text bold"[^>]*>(.*?)</div>',
        source,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return ""
    return clean_text(unescape(re.sub(r"<[^>]+>", " ", match.group(1))))


def normalize_date(raw: str) -> str:
    if not raw:
        return ""
    normalized = re.sub(r"\s+", " ", raw.replace("GMT", " ")).strip()
    try:
        return datetime.strptime(normalized, "%d.%m.%Y %H:%M:%S %z").isoformat()
    except ValueError:
        return raw


class ExportParser(HTMLParser):
    def __init__(self, source_file: str, previous: dict[str, str] | None = None) -> None:
        super().__init__(convert_charrefs=True)
        self.source_file = source_file
        self.last_metadata: dict[str, str] = dict(previous or {})
        self.records: list[dict[str, Any]] = []
        self.current: dict[str, Any] | None = None
        self.div_depth = 0
        self.capture_mode: str | None = None
        self.capture_depth: int | None = None
        self.capture_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: (value or "") for key, value in attrs}
        classes = set(attr.get("class", "").split())
        if tag == "div":
            if self.current is None and "message" in classes:
                # Channel service events (join/date/change notices) are not posts.
                if "service" in classes:
                    return
                message_id = attr.get("id", "")
                if not MESSAGE_ID.match(message_id):
                    return
                self.current = {
                    "source_file": self.source_file,
                    "source_locator": f"{self.source_file}#{message_id}",
                    "message_id": message_id,
                    "kind": "post",
                    "joined": "joined" in classes,
                    "timestamp": "",
                    "author": "",
                    "text_parts": [],
                    "links": [],
                    "attachments": [],
                }
                self.div_depth = 1
                return
            if self.current is not None:
                self.div_depth += 1
                if {"pull_right", "date", "details"}.issubset(classes):
                    self.current["timestamp"] = attr.get("title", "")
                if "from_name" in classes:
                    self._begin_capture("author")
                elif "text" in classes and "details" not in classes:
                    self._begin_capture("text")
                return
        if self.current is None:
            return
        if tag == "a":
            href = attr.get("href", "").strip()
            if href and not href.startswith("#"):
                target = "links" if href.startswith(("http://", "https://", "tg://", "mailto:")) else "attachments"
                self.current[target].append(href)
        elif tag in {"img", "video", "audio", "source"}:
            src = (attr.get("src", "") or attr.get("poster", "")).strip()
            if src:
                self.current["attachments"].append(src)
            alt = attr.get("alt", "").strip()
            if alt:
                self.current.setdefault("media_alt", []).append(alt)
        elif tag == "br" and self.capture_mode == "text":
            self.capture_parts.append(" ")

    def _begin_capture(self, mode: str) -> None:
        if self.capture_mode is None:
            self.capture_mode = mode
            self.capture_depth = self.div_depth
            self.capture_parts = []

    def handle_data(self, data: str) -> None:
        if self.current is not None and self.capture_mode is not None:
            self.capture_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "div" or self.current is None:
            return
        if self.capture_mode is not None and self.capture_depth == self.div_depth:
            value = clean_text("".join(self.capture_parts))
            if value:
                if self.capture_mode == "author":
                    self.current["author"] = value
                else:
                    self.current["text_parts"].append(value)
            self.capture_mode = None
            self.capture_depth = None
            self.capture_parts = []
        self.div_depth -= 1
        if self.div_depth <= 0:
            self._finish()

    def _finish(self) -> None:
        assert self.current is not None
        text = "\n".join(part for part in self.current.pop("text_parts") if part)
        if self.current.get("joined") and not self.current.get("timestamp") and self.last_metadata.get("timestamp"):
            self.current["timestamp"] = self.last_metadata["timestamp"]
            self.current["author"] = self.current.get("author") or self.last_metadata.get("author", "")
            self.current["continuation_of"] = self.last_metadata.get("source_locator", "")
        self.current["links"] = list(dict.fromkeys(self.current["links"]))
        self.current["attachments"] = list(dict.fromkeys(self.current["attachments"]))
        self.current["text"] = text
        self.current["text_length"] = len(text)
        self.current["timestamp_iso"] = normalize_date(self.current.get("timestamp", ""))
        if self.current.get("timestamp"):
            self.last_metadata["timestamp"] = self.current["timestamp"]
        if self.current.get("author"):
            self.last_metadata["author"] = self.current["author"]
        self.last_metadata["source_locator"] = self.current["source_locator"]
        self.records.append(self.current)
        self.current = None
        self.div_depth = 0
        self.capture_mode = None
        self.capture_depth = None
        self.capture_parts = []


def page_files(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    if not input_path.is_dir():
        raise FileNotFoundError(input_path)
    return sorted(input_path.glob("messages*.html"), key=natural_key)


def extract(inputs: list[Path]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    for root in inputs:
        files = page_files(root)
        chat_title = ""
        start = len(records)
        last_metadata: dict[str, str] = {}
        for source in files:
            html = source.read_text(encoding="utf-8", errors="replace")
            if not chat_title:
                chat_title = page_title(html)
            parser = ExportParser(source.name, last_metadata)
            parser.feed(html)
            parser.close()
            records.extend(parser.records)
            last_metadata = parser.last_metadata
        group = records[start:]
        for item in group:
            item["chat_title"] = chat_title
        dates = [item["timestamp_iso"] for item in group if item["timestamp_iso"]]
        summaries.append({
            "input": str(root), "chat_title": chat_title,
            "pages": [source.name for source in files], "posts": len(group),
            "with_text": sum(bool(item["text"]) for item in group),
            "with_links": sum(bool(item["links"]) for item in group),
            "with_attachments": sum(bool(item["attachments"]) for item in group),
            "link_count": sum(len(item["links"]) for item in group),
            "attachment_count": sum(len(item["attachments"]) for item in group),
            "first_date": min(dates) if dates else "", "last_date": max(dates) if dates else "",
            "text_chars": sum(item["text_length"] for item in group),
        })
    return records, summaries


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("inputs", nargs="+", type=Path, help="Telegram export directories or messages*.html files")
    cli.add_argument("--output", type=Path, help="Write JSONL here; otherwise stream to stdout. Existing files are never overwritten.")
    cli.add_argument("--summary", action="store_true", help="Print per-chat counts and date ranges only.")
    cli.add_argument("--query", action="append", default=[], help="Case-insensitive text filter; repeated values are alternatives (OR).")
    cli.add_argument("--min-chars", type=int, default=0, help="Minimum message text length.")
    cli.add_argument("--limit", type=int, help="Maximum output records, in source order.")
    args = cli.parse_args()
    if args.output and args.output.exists():
        cli.error(f"refusing to overwrite existing file: {args.output}")

    records, summaries = extract(args.inputs)
    if args.summary:
        print(json.dumps(summaries, ensure_ascii=False, indent=2))
        return 0
    queries = [value.casefold() for value in args.query if value.strip()]
    selected = [item for item in records if item["text_length"] >= args.min_chars]
    if queries:
        selected = [item for item in selected if any(query in item["text"].casefold() for query in queries)]
    if args.limit is not None:
        selected = selected[:max(0, args.limit)]
    stream = args.output.open("x", encoding="utf-8", newline="\n") if args.output else sys.stdout
    try:
        for item in selected:
            stream.write(json.dumps(item, ensure_ascii=False) + "\n")
    finally:
        if args.output:
            stream.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
