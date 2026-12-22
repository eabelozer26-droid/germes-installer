# -*- coding: utf-8 -*-
"""Собирает DOCX методички из HTML по контракту templates/methodichka.html."""
import argparse
import json
from pathlib import Path

import lxml.html
from PIL import Image
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = SKILL_ROOT / "templates" / "docx_config.json"

DEFAULTS = dict(
    accent="B4552F", accent2="2F4F4F", ink="211E1A", muted="6C645A",
    line="DCD2C2", paper="FFFDF8", soft="EFE7D8", cover_bg="1C1A17",
    cover_kicker="D9B99A", cover_text="FFF9EF", cover_lede="E8DFD1",
    cover_meta="D8CDBB",
    content_width_cm=17.0, cover_height_cm=23.0,
    font_body="Calibri", font_head="Georgia",
    size_body=10.5, size_h1=22, size_h2=15, size_h3=12.5,
    size_caption=9, size_table=9, size_cover_title=32, size_cover_lede=12,
    image_max_height_cm=10.6,
)


def rgb(x):
    return RGBColor.from_string(x)


class Builder:
    def __init__(self, cfg):
        self.cfg = cfg
        self.cw = float(cfg["content_width_cm"])

    # ---------- low level ----------
    def font(self, run, name=None, size=None, color=None, bold=None, italic=None):
        name = name or self.cfg["font_body"]
        run.font.name = name
        rPr = run._element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts"); rPr.append(rFonts)
        for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rFonts.set(qn(a), name)
        if size is not None:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = rgb(color)
        if bold is not None:
            run.bold = bold
        if italic is not None:
            run.italic = italic

    def cell_bg(self, cell, color):
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), color)
        tcPr.append(shd)

    def cell_margins(self, cell, top=0.18, start=0.22, bottom=0.18, end=0.22):
        tcPr = cell._tc.get_or_add_tcPr()
        mar = OxmlElement("w:tcMar")
        for tag, val in (("top", top), ("start", start), ("bottom", bottom),
                         ("end", end), ("left", start), ("right", end)):
            el = OxmlElement(f"w:{tag}")
            el.set(qn("w:w"), str(int(val * 567)))
            el.set(qn("w:type"), "dxa")
            mar.append(el)
        tcPr.append(mar)

    def cell_borders(self, cell, color=None, size=6, left=None, none=False):
        color = color or self.cfg["line"]
        tcPr = cell._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        for edge in ("top", "left", "bottom", "right"):
            el = OxmlElement(f"w:{edge}")
            if left is not None and edge == "left":
                el.set(qn("w:val"), "single"); el.set(qn("w:sz"), str(left)); el.set(qn("w:color"), color)
            elif none:
                el.set(qn("w:val"), "nil")
            else:
                el.set(qn("w:val"), "single"); el.set(qn("w:sz"), str(size)); el.set(qn("w:color"), color)
            borders.append(el)
        tcPr.append(borders)

    def table_borders(self, table, color=None, size=4):
        color = color or self.cfg["line"]
        tblPr = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single"); el.set(qn("w:sz"), str(size)); el.set(qn("w:color"), color)
            borders.append(el)
        tblPr.append(borders)

    def no_borders(self, table):
        tblPr = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}"); el.set(qn("w:val"), "nil")
            borders.append(el)
        tblPr.append(borders)

    def cant_split(self, row):
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    def header_row(self, row):
        row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))

    def widths(self, table, ncols):
        w = self.cw / max(1, ncols)
        for row in table.rows:
            for i in range(min(ncols, len(row.cells))):
                row.cells[i].width = Cm(w)

    def hyperlink(self, p, url, text, size=None):
        part = p.part
        r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)
        h = OxmlElement("w:hyperlink"); h.set(qn("r:id"), r_id)
        r = OxmlElement("w:r"); rPr = OxmlElement("w:rPr")
        font = OxmlElement("w:rFonts")
        for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            font.set(qn(a), self.cfg["font_body"])
        rPr.append(font)
        if size:
            sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(int(size * 2))); rPr.append(sz)
        c = OxmlElement("w:color"); c.set(qn("w:val"), self.cfg["accent2"]); rPr.append(c)
        u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rPr.append(u)
        r.append(rPr)
        t = OxmlElement("w:t"); t.text = text; t.set(qn("xml:space"), "preserve"); r.append(t)
        h.append(r); p._p.append(h)

    def inline(self, p, el, size=None, color=None, bold=False, italic=False):
        size = self.cfg["size_body"] if size is None else size

        def add(text, b=None, i=None, c=None, sz=None):
            if not text:
                return
            r = p.add_run(text)
            self.font(r, size=sz if sz is not None else size,
                      color=c if c is not None else color,
                      bold=bold if b is None else b,
                      italic=italic if i is None else i)

        if el.text:
            add(el.text)
        for ch in el:
            tag = ch.tag.lower() if isinstance(ch.tag, str) else ""
            if tag in ("strong", "b"):
                add("".join(ch.itertext()), b=True)
            elif tag in ("em", "i"):
                add("".join(ch.itertext()), i=True)
            elif tag == "a":
                self.hyperlink(p, ch.get("href") or "", "".join(ch.itertext()), size)
            elif tag == "br":
                p.add_run().add_break()
            elif tag in ("ul", "ol"):
                pass
            else:
                self.inline(p, ch, size=size, color=color, bold=bold, italic=italic)
            if ch.tail:
                add(ch.tail)

    def field(self, p, instr, placeholder=""):
        r1 = p.add_run(); f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin"); r1._r.append(f1)
        r2 = p.add_run(); it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr; r2._r.append(it)
        r3 = p.add_run(); f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "separate"); r3._r.append(f3)
        r4 = p.add_run(placeholder); self.font(r4, size=9, color=self.cfg["muted"])
        r5 = p.add_run(); f5 = OxmlElement("w:fldChar"); f5.set(qn("w:fldCharType"), "end"); r5._r.append(f5)

    def bottom_border(self, p):
        pPr = p._p.get_or_add_pPr()
        b = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "24")
        bottom.set(qn("w:space"), "4"); bottom.set(qn("w:color"), self.cfg["accent"])
        b.append(bottom); pPr.append(b)

    # ---------- blocks ----------
    def heading(self, doc, text, level, page_break=False):
        p = doc.add_paragraph(style=f"Heading {level}")
        r = p.add_run(text)
        if level == 1:
            self.font(r, self.cfg["font_head"], self.cfg["size_h1"], self.cfg["ink"], True)
            p.paragraph_format.page_break_before = page_break
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(10)
            self.bottom_border(p)
        elif level == 2:
            self.font(r, self.cfg["font_head"], self.cfg["size_h2"], self.cfg["accent2"], True)
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(6)
        else:
            self.font(r, self.cfg["font_head"], self.cfg["size_h3"], self.cfg["accent"], True)
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        return p

    def bullets(self, container, el, ordered=False, checklist=False, size=None):
        size = size or self.cfg["size_body"]
        items = [li for li in el if li.tag == "li"]
        for idx, li in enumerate(items, 1):
            p = container.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.65)
            p.paragraph_format.first_line_indent = Cm(-0.65)
            p.paragraph_format.space_after = Pt(3)
            if checklist:
                r = p.add_run("✓  "); self.font(r, size=size, color=self.cfg["accent2"], bold=True)
            elif ordered:
                r = p.add_run(f"{idx}.  "); self.font(r, size=size, color=self.cfg["accent2"], bold=True)
            else:
                r = p.add_run("•  "); self.font(r, size=size, color=self.cfg["accent"], bold=True)
            self.inline(p, li, size=size)
            for sub in li:
                if sub.tag in ("ul", "ol"):
                    self.bullets(container, sub, ordered=(sub.tag == "ol"), size=size)

    def table(self, doc, el):
        heads = el.xpath(".//thead/tr")
        body = el.xpath(".//tbody/tr")
        rows = heads + body
        if not rows:
            return
        ncols = max(len(r.xpath("./th|./td")) for r in rows)
        t = doc.add_table(rows=len(rows), cols=ncols)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = True
        self.table_borders(t)
        self.widths(t, ncols)
        fs = self.cfg["size_table"]
        for ri, tr in enumerate(rows):
            row = t.rows[ri]
            self.cant_split(row)
            if ri == 0:
                self.header_row(row)
            cells = tr.xpath("./th|./td")
            for ci in range(ncols):
                cell = row.cells[ci]
                self.cell_margins(cell)
                cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                p = cell.paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.05
                if ci < len(cells):
                    if ri == 0:
                        self.inline(p, cells[ci], size=fs, color="FFFFFF", bold=True)
                    else:
                        self.inline(p, cells[ci], size=fs)
                if ri == 0:
                    self.cell_bg(cell, self.cfg["accent2"])
                elif ri % 2 == 0:
                    self.cell_bg(cell, "FBF7EF")
                if ri < len(rows) - 1:
                    for cp in cell.paragraphs:
                        cp.paragraph_format.keep_with_next = True
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    def figure(self, doc, el, base_dir: Path):
        img = el.xpath(".//img")
        if not img:
            return
        src = img[0].get("src") or ""
        path = (base_dir / src).resolve()
        if not path.exists():
            print(f"ВНИМАНИЕ: нет картинки {path}")
            return
        cap = el.xpath(".//figcaption")
        t = doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        cell = t.cell(0, 0)
        cell.width = Cm(self.cw)
        self.cell_bg(cell, self.cfg["paper"])
        self.cell_borders(cell, self.cfg["line"], 8)
        self.cell_margins(cell, 0.22, 0.22, 0.22, 0.22)
        self.cant_split(t.rows[0])
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_after = Pt(4)
        with Image.open(path) as im:
            w, h = im.size
        width_cm = self.cw - 0.6
        height_cm = width_cm * h / w
        if height_cm > self.cfg["image_max_height_cm"]:
            height_cm = self.cfg["image_max_height_cm"]
            width_cm = height_cm * w / h
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        if cap:
            cp = cell.add_paragraph()
            cp.paragraph_format.space_after = Pt(0)
            cp.paragraph_format.keep_together = True
            self.inline(cp, cap[0], size=self.cfg["size_caption"], color=self.cfg["muted"], italic=True)
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    def callout(self, doc, el, kind):
        if kind == "editor":
            bg, line = "F9EDE4", "8A3F22"
        elif kind == "important":
            bg, line = "EDF2EF", self.cfg["accent2"]
        else:
            bg, line = "FBF2EA", self.cfg["accent"]
        t = doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        cell = t.cell(0, 0)
        cell.width = Cm(self.cw)
        self.cell_bg(cell, bg)
        self.cell_borders(cell, line, 4, left=24, none=True)
        self.cell_margins(cell, 0.28, 0.34, 0.28, 0.34)
        self.cant_split(t.rows[0])
        h4 = el.xpath("./h4")
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(4)
        if h4:
            r = p.add_run("".join(h4[0].itertext()).strip().upper())
            self.font(r, size=9, color=line, bold=True)
        for ch in el:
            tag = ch.tag
            if tag == "h4":
                continue
            if tag == "p":
                cp = cell.add_paragraph()
                cls = ch.get("class") or ""
                self.inline(cp, ch, size=8.5 if "src" in cls else 9.5,
                            color=self.cfg["muted"] if "src" in cls else None,
                            italic=("src" in cls))
                cp.paragraph_format.space_after = Pt(3)
            elif tag in ("ul", "ol"):
                self.bullets(cell, ch, ordered=(tag == "ol"), size=9.5)
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    def mini_grid(self, doc, el):
        minis = el.xpath(".//div[contains(@class,'mini')]")
        if not minis:
            return
        n = len(minis)
        t = doc.add_table(rows=1, cols=n)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = True
        self.table_borders(t, "FFFFFF", 2)
        self.widths(t, n)
        self.cant_split(t.rows[0])
        for i, mini in enumerate(minis):
            cell = t.cell(0, i)
            self.cell_bg(cell, self.cfg["soft"])
            self.cell_margins(cell, 0.25, 0.28, 0.25, 0.28)
            h4 = mini.xpath("./h4")
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            if h4:
                r = p.add_run("".join(h4[0].itertext()).strip())
                self.font(r, self.cfg["font_head"], 10.5, self.cfg["ink"], True)
            for pp in mini.xpath("./p"):
                cp = cell.add_paragraph()
                cp.paragraph_format.space_after = Pt(0)
                self.inline(cp, pp, size=9, color="4A443C")
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    def kpi(self, doc, el):
        cells = [c for c in el if isinstance(c.tag, str)]
        if not cells:
            return
        n = len(cells)
        t = doc.add_table(rows=1, cols=n)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = True
        self.table_borders(t, "FFFFFF", 2)
        self.widths(t, n)
        self.cant_split(t.rows[0])
        for i, ch in enumerate(cells):
            cell = t.cell(0, i)
            self.cell_bg(cell, self.cfg["soft"])
            self.cell_margins(cell, 0.25, 0.28, 0.25, 0.28)
            p = cell.paragraphs[0]
            b = ch.find("b")
            if b is not None:
                r = p.add_run("".join(b.itertext()).strip())
                self.font(r, self.cfg["font_head"], 18, self.cfg["accent2"], True)
            span = ch.find("span")
            if span is not None:
                cp = cell.add_paragraph()
                cp.paragraph_format.space_after = Pt(0)
                self.inline(cp, span, size=9, color="4A443C")
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    # ---------- document ----------
    def build(self, html_path: Path, docx_path: Path, header_text: str, footer_text: str,
              make_cover=True, make_toc=True):
        tree = lxml.html.fromstring(html_path.read_text(encoding="utf-8"))
        doc = Document()
        sec = doc.sections[0]
        sec.page_width = Cm(21); sec.page_height = Cm(29.7)
        sec.left_margin = Cm(2.0); sec.right_margin = Cm(2.0)
        sec.top_margin = Cm(1.8); sec.bottom_margin = Cm(1.8)
        sec.header_distance = Cm(0.9); sec.footer_distance = Cm(0.9)
        sec.different_first_page_header_footer = True

        normal = doc.styles["Normal"]
        normal.font.name = self.cfg["font_body"]
        normal.font.size = Pt(self.cfg["size_body"])
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.15
        normal.paragraph_format.widow_control = True
        rPr = normal.element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts"); rPr.append(rFonts)
        for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rFonts.set(qn(a), self.cfg["font_body"])
        lang = OxmlElement("w:lang"); lang.set(qn("w:val"), "ru-RU"); rPr.append(lang)

        try:
            toc_style = doc.styles.add_style("TOC Heading", WD_STYLE_TYPE.PARAGRAPH)
        except ValueError:
            toc_style = doc.styles["TOC Heading"]
        toc_style.base_style = doc.styles["Normal"]
        toc_style.font.name = self.cfg["font_head"]
        toc_style.font.size = Pt(20)
        toc_style.font.bold = True
        toc_style.font.color.rgb = rgb(self.cfg["accent2"])
        toc_style.paragraph_format.space_after = Pt(12)
        toc_style.paragraph_format.keep_with_next = True

        hp = sec.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = hp.add_run(header_text); self.font(r, size=8, color=self.cfg["muted"])

        fp = sec.footer.paragraphs[0]
        fp.paragraph_format.tab_stops.add_tab_stop(Cm(self.cw), WD_TAB_ALIGNMENT.RIGHT)
        r = fp.add_run(footer_text); self.font(r, size=8, color=self.cfg["muted"])
        fp.add_run("\t")
        r = fp.add_run("стр. "); self.font(r, size=8, color=self.cfg["muted"])
        self.field(fp, " PAGE ")

        if make_cover:
            cover = tree.xpath("//header[contains(@class,'cover')]")
            if not cover:
                cover = tree.xpath("//*[contains(@class,'cover')]")
            if cover:
                c = cover[0]
                kicker = c.xpath(".//div[contains(@class,'kicker')]")
                h1 = c.xpath(".//h1")
                lede = c.xpath(".//p[contains(@class,'lede')]")
                metas = c.xpath(".//div[contains(@class,'meta')]//span")
                badges = c.xpath(".//div[contains(@class,'tag-row')]//span")
                t = doc.add_table(rows=1, cols=1)
                t.alignment = WD_TABLE_ALIGNMENT.CENTER
                t.autofit = False
                cell = t.cell(0, 0)
                cell.width = Cm(self.cw)
                self.cell_bg(cell, self.cfg["cover_bg"])
                self.no_borders(t)
                self.cell_margins(cell, 1.0, 1.1, 1.0, 1.1)
                self.cant_split(t.rows[0])
                t.rows[0].height = Cm(self.cfg["cover_height_cm"])
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                p = cell.paragraphs[0]
                if kicker:
                    r = p.add_run("".join(kicker[0].itertext()).strip().upper())
                    self.font(r, size=9.5, color=self.cfg["cover_kicker"], bold=True)
                if h1:
                    p2 = cell.add_paragraph()
                    p2.paragraph_format.space_before = Pt(10)
                    p2.paragraph_format.space_after = Pt(8)
                    r = p2.add_run("".join(h1[0].itertext()).strip())
                    self.font(r, self.cfg["font_head"], self.cfg["size_cover_title"],
                              self.cfg["cover_text"], True)
                if lede:
                    p3 = cell.add_paragraph(); p3.paragraph_format.space_after = Pt(14)
                    r = p3.add_run("".join(lede[0].itertext()).strip())
                    self.font(r, size=self.cfg["size_cover_lede"], color=self.cfg["cover_lede"])
                for m in metas:
                    pm = cell.add_paragraph(); pm.paragraph_format.space_after = Pt(2)
                    r = pm.add_run("".join(m.itertext()).strip())
                    self.font(r, size=9, color=self.cfg["cover_meta"])
                if badges:
                    pb = cell.add_paragraph(); pb.paragraph_format.space_before = Pt(14)
                    r = pb.add_run("   ".join("".join(b.itertext()).strip() for b in badges))
                    self.font(r, size=9, color=self.cfg["cover_kicker"], bold=True)
                doc.add_page_break()

        if make_toc:
            doc.add_paragraph("Содержание", style="TOC Heading")
            p = doc.add_paragraph()
            self.field(p, ' TOC \\o "1-2" \\h \\z \\u ',
                       "Оглавление обновится при открытии документа (F9).")
            doc.add_page_break()

        main = tree.xpath("//main")
        root = main[0] if main else tree.xpath("//body")[0]
        first_section = True
        for ch in root:
            tag = ch.tag if isinstance(ch.tag, str) else ""
            cls = (ch.get("class") or "") if hasattr(ch, "get") else ""
            if tag == "p" and "lead" in cls:
                p = doc.add_paragraph()
                self.inline(p, ch, size=12, color="3B3731")
                p.paragraph_format.space_after = Pt(12)
            elif tag == "nav":
                continue
            elif tag == "div" and "grid" in cls:
                self.mini_grid(doc, ch)
            elif tag == "section":
                h2s = ch.xpath("./h2")
                if not h2s:
                    continue
                h2_cls = h2s[0].get("class") or ""
                page_break = ("page-break" in cls) or ("page-break" in h2_cls)
                self.heading(doc, "".join(h2s[0].itertext()).strip(), 1,
                             page_break=page_break)
                first_section = False
                children = [x for x in ch if x is not h2s[0]]
                chain = True  # держим заголовок и вступление вместе со следующим артефактом
                for idx, el in enumerate(children):
                    t = el.tag if isinstance(el.tag, str) else ""
                    c = (el.get("class") or "") if hasattr(el, "get") else ""
                    nxt = children[idx + 1] if idx + 1 < len(children) else None
                    nxt_t = nxt.tag if (nxt is not None and isinstance(nxt.tag, str)) else ""
                    nxt_c = (nxt.get("class") or "") if (nxt is not None and hasattr(nxt, "get")) else ""
                    next_is_artifact = (nxt_t in ("table", "figure") or
                                        (nxt_t == "div" and
                                         any(k in nxt_c for k in ("callout", "grid", "kpi"))))
                    if t == "h3":
                        self.heading(doc, "".join(el.itertext()).strip(), 2)
                        chain = True
                    elif t == "h4":
                        self.heading(doc, "".join(el.itertext()).strip(), 3)
                        chain = True
                    elif t == "p":
                        p = doc.add_paragraph()
                        if "table-note" in c:
                            self.inline(p, el, size=8.5, color=self.cfg["muted"], italic=True)
                            p.paragraph_format.space_after = Pt(8)
                        else:
                            self.inline(p, el, size=self.cfg["size_body"])
                        if chain:
                            p.paragraph_format.keep_with_next = True
                        chain = False
                    elif t in ("ul", "ol"):
                        self.bullets(doc, el, ordered=(t == "ol"),
                                     checklist=("checklist" in c))
                    elif t == "table":
                        self.table(doc, el)
                        chain = False
                    elif t == "figure":
                        self.figure(doc, el, html_path.parent)
                        chain = False
                    elif t == "div" and "callout" in c:
                        kind = "editor" if "editor" in c else ("important" if "important" in c else "normal")
                        self.callout(doc, el, kind)
                        chain = False
                    elif t == "div" and "grid" in c:
                        self.mini_grid(doc, el)
                        chain = False
                    elif t == "div" and "kpi" in c:
                        self.kpi(doc, el)
                        chain = False
                    elif t == "div" and "footer" in c:
                        for fp2 in el.xpath("./p"):
                            pp = doc.add_paragraph()
                            self.inline(pp, fp2, size=8.5, color=self.cfg["muted"], italic=True)

        settings = doc.settings.element
        upd = OxmlElement("w:updateFields"); upd.set(qn("w:val"), "true")
        settings.append(upd)

        title_el = tree.xpath("//header[contains(@class,'cover')]//h1")
        title = "".join(title_el[0].itertext()).strip() if title_el else docx_path.stem
        doc.core_properties.title = title
        doc.core_properties.subject = header_text
        doc.core_properties.author = "video-to-methodichka"
        doc.save(str(docx_path))
        print(f"DOCX: {docx_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", required=True)
    ap.add_argument("--docx", default="")
    ap.add_argument("--config", default="")
    ap.add_argument("--header", default="")
    ap.add_argument("--footer", default="")
    ap.add_argument("--no-cover", action="store_true")
    ap.add_argument("--no-toc", action="store_true")
    args = ap.parse_args()

    html = Path(args.html)
    if not html.is_file():
        raise SystemExit(f"НЕТ HTML: {html}")
    docx = Path(args.docx) if args.docx else html.with_suffix(".docx")

    cfg = dict(DEFAULTS)
    cfg_path = Path(args.config) if args.config else DEFAULT_CONFIG
    if cfg_path.exists():
        cfg.update(json.loads(cfg_path.read_text(encoding="utf-8")))

    header = args.header or "Методичка"
    footer = args.footer or html.stem.replace(" — методичка", "")
    Builder(cfg).build(html, docx, header, footer,
                       make_cover=not args.no_cover, make_toc=not args.no_toc)


if __name__ == "__main__":
    main()
