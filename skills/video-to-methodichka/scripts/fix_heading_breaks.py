# -*- coding: utf-8 -*-
import argparse, json, re, subprocess, sys
from pathlib import Path
from lxml import html, etree

SKILL = Path(__file__).resolve().parent.parent

def run(cmd):
    return subprocess.run(cmd, text=True, capture_output=True, encoding='utf-8', errors='replace')

def normalize(s):
    return ' '.join((s or '').split()).strip()

def add_break(html_path, heading_text):
    raw = html_path.read_text(encoding='utf-8')
    doc = html.fromstring(raw)
    target = normalize(heading_text)
    for h2 in doc.xpath('//h2'):
        if normalize(h2.text_content()).startswith(target):
            sec = h2.getparent()
            sid = sec.get('id')
            if not sid:
                return False
            pat = re.compile(r'<section[^>]*id="' + re.escape(sid) + r'"[^>]*>', re.I)
            m = pat.search(raw)
            if not m:
                return False
            tag = m.group(0)
            if 'class="' in tag:
                newtag = tag.replace('class="', 'class="page-break ', 1)
            else:
                newtag = tag[:-1].rstrip() + ' class="page-break">'
            raw = raw[:m.start()] + newtag + raw[m.end():]
            html_path.write_text(raw, encoding='utf-8')
            return True
    return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--html', required=True)
    ap.add_argument('--docx', required=True)
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--qa', required=True)
    ap.add_argument('--header', required=True)
    ap.add_argument('--footer', required=True)
    args = ap.parse_args()
    html_path = Path(args.html); docx = Path(args.docx); pdf = Path(args.pdf); qa = Path(args.qa)
    qa.mkdir(parents=True, exist_ok=True)
    report = qa / 'report.json'
    for attempt in range(1, 8):
        r = run([sys.executable, '-I', str(SKILL/'scripts/build_docx.py'),
                 '--html', str(html_path), '--docx', str(docx),
                 '--header', args.header, '--footer', args.footer])
        if r.returncode:
            print(r.stdout); print(r.stderr); return r.returncode
        r = run(['powershell', '-ExecutionPolicy', 'Bypass', '-File',
                 str(SKILL/'scripts/convert_docx_to_pdf.ps1'),
                 '-Docx', str(docx), '-Pdf', str(pdf)])
        if r.returncode:
            print(r.stdout); print(r.stderr); return r.returncode
        r = run([sys.executable, '-I', str(SKILL/'scripts/audit_pdf.py'),
                 '--pdf', str(pdf), '--out-dir', str(qa), '--json', str(report)])
        print(f'--- попытка {attempt} ---')
        print(r.stdout.strip())
        if r.returncode == 0:
            return 0
        data = json.loads(report.read_text(encoding='utf-8'))
        lows = [w for w in data.get('warnings', []) if w.get('code') == 'heading_low']
        if not lows:
            print('Остались не heading_low; автоматически не исправляю.')
            return 1
        changed = False
        for w in lows:
            m = re.search(r'\):\s*(.*?);\s*строк после', w.get('message', ''))
            if not m:
                continue
            if add_break(html_path, m.group(1)):
                print(f"Добавил page-break: {m.group(1)}")
                changed = True
        if not changed:
            print('Не удалось сопоставить заголовки.')
            return 1
    return 1

if __name__ == '__main__':
    raise SystemExit(main())
