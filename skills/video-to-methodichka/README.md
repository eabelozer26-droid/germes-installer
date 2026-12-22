# video-to-methodichka

Переносимый скилл для агентов: **локальные видеолекции → расшифровка → осмысленные кадры → подробный конспект → методичка DOCX + PDF**.

Не путать с `course-video-to-word-guide`: тот скилл делает пошаговые инструкции по интерфейсу с YouTube/платформы. Этот — про содержание лекций, редактуру и оформление методичек.

## Что умеет

- извлекать аудио и делать локальную расшифровку с таймкодами (`faster-whisper` или `whisper`), в том числе из отдельной дорожки `— звук.mp4`;
- извлекать кадры из видео (сцен-детекция + интервал), дедуплицировать по pHash, строить контактные листы;
- помогать выбирать 6–12 осмысленных кадров на урок (слайды, таблицы, схемы), без «пролистываний»;
- собирать подробный конспект в HTML по единому шаблону;
- генерировать DOCX с обложкой, автосодержанием, стилями, таблицами и рисунками;
- экспортировать PDF из DOCX через Word COM (или LibreOffice);
- проверять PDF постранично: заголовки, разрывы таблиц, оторванные подписи, пустые страницы.

## Требования

Обязательные:

- Python 3.10+;
- `ffmpeg` и `ffprobe` в PATH;
- Python-пакеты: `python-docx`, `lxml`, `Pillow`, `numpy`, `opencv-python`, `PyMuPDF`;
- локальный ASR: `faster-whisper` **или** CLI `whisper`;
- Microsoft Word (Windows) для экспорта PDF; альтернатива — LibreOffice.

Проверка:

```bash
python scripts/check_env.py
```

Установка Python-зависимостей:

```bash
python -m pip install python-docx lxml Pillow numpy opencv-python PyMuPDF faster-whisper
```

Модель `large-v3` занимает несколько ГБ. Перед скачиванием согласуйте это с пользователем. Если модель уже есть — укажите путь/имя через `--model`.

## Установка скилла

Скопируйте папку целиком в каталог скиллов агента, например:

```text
~/.agents/skills/video-to-methodichka/
```

или в проектный каталог скиллов. Внутри уже лежат `SKILL.md`, `scripts/`, `templates/`, `docs/`.

## Быстрый старт

```bash
# 1. Что есть в папке курса
python scripts/inventory.py --course-dir "<COURSE_DIR>"

# 2. Расшифровка (если готовой нет)
python scripts/transcribe.py \
  --video "<COURSE_DIR>/<LESSON> — видео.mp4" \
  --out   "<COURSE_DIR>/<LESSON> — расшифровка.txt" \
  --language ru

# 3. Кадры + дедупликация
python scripts/extract_frames.py \
  --video "<COURSE_DIR>/<LESSON> — видео.mp4" \
  --out-dir "<COURSE_DIR>/<LESSON> — кадры" \
  --mode hybrid --interval 5 --scene 0.25

python scripts/dedup_frames.py \
  --frames-dir "<COURSE_DIR>/<LESSON> — кадры" --threshold 10

# 4. Конспект: собрать и вычистить текст, затем сверстать его в
#    "<LESSON> — методичка.html" по templates/methodichka.html
#    (промежуточный "<LESSON> — конспект.html" — по желанию)

# 5. DOCX
python scripts/build_docx.py \
  --html "<COURSE_DIR>/<LESSON> — методичка.html" \
  --docx "<COURSE_DIR>/<LESSON> — методичка.docx" \
  --header "Курс · урок N"

# 6. PDF (Windows + Word)
powershell -ExecutionPolicy Bypass -File scripts/convert_docx_to_pdf.ps1 \
  -Docx "<COURSE_DIR>/<LESSON> — методичка.docx" \
  -Pdf  "<COURSE_DIR>/<LESSON> — методичка.pdf"

# 7. Проверка PDF
python scripts/audit_pdf.py \
  --pdf "<COURSE_DIR>/<LESSON> — методичка.pdf" \
  --out-dir "<COURSE_DIR>/pdf_qa"
```

Полный сценарий для агента: `docs/00-agent-quickstart.md`.
Пример прохода по уроку: `examples/course-lesson-walkthrough.md`.

## Структура репозитория

```text
video-to-methodichka/
├── SKILL.md
├── README.md
├── docs/
│   ├── 00-agent-quickstart.md
│   ├── 01-inventory-and-naming.md
│   ├── 02-transcript.md
│   ├── 03-frames.md
│   ├── 04-synopsis.md
│   ├── 05-methodichka-docx.md
│   ├── 06-layout-rules.md
│   ├── 07-troubleshooting.md
│   ├── 08-quality-gates.md
│   ├── 09-sharing-with-other-agents.md
│   └── 10-performance.md
├── scripts/
│   ├── check_env.py
│   ├── inventory.py
│   ├── transcribe.py
│   ├── extract_frames.py
│   ├── dedup_frames.py
│   ├── frame_candidates.py
│   ├── build_docx.py
│   ├── convert_docx_to_pdf.ps1
│   ├── audit_pdf.py
│   └── fix_heading_breaks.py
├── templates/
│   ├── methodichka.html
│   └── docx_config.json
└── examples/
    └── course-lesson-walkthrough.md
```

## Принципы

- исходные видео не изменяются и не удаляются;
- таймкоды — только в рабочей расшифровке, не в методичке;
- кадры — только осмысленные, с подписями;
- внешние дополнения — с пометкой «не из видео» и ссылкой;
- DOCX — редактируемый источник, PDF — экспорт из него;
- сдача только после постраничной проверки PDF.

## Лицензия и использование

Скилл содержит только инструкции и вспомогательные скрипты. Ответственность за соблюдение авторских прав на видео, расшифровки и материалы курса лежит на пользователе. Не публикуйте защищённые материалы и персональные данные.
