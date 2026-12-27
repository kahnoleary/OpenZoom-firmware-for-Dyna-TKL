#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the printable feature guide (PDF) from docs/feature-guide.md, so there is one text to keep right.
Understands what that file uses: headings, paragraphs, lists, tables, > notes, ``` blocks, one picture a line, **bold**, *italic*, `code`, [links](x).
Needs reportlab:  python -m pip install reportlab     Run:  python tools/make_guide.py [output.pdf]"""
import html
import os
import re
import sys

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import CondPageBreak, Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
WEB = "https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/blob/main/docs/"
VERSION = "1.1"
FONTS = os.path.join(ROOT, "pc-app", "openzoom_qt", "qml", "bench", "fonts")
INK, DIM, GREEN, HAIR, SOFT = (colors.HexColor(c) for c in ("#20262a", "#5b6468", "#17705b", "#c9cfcd", "#eef2f0"))
W = A4[0] - 36 * mm - 12           # the page frame keeps 6 points free on each side


def fonts():
    """The app's own typeface; Helvetica when its files are not there."""
    have = {f.lower(): os.path.join(FONTS, f) for f in os.listdir(FONTS)} if os.path.isdir(FONTS) else {}
    reg, bold = have.get("barlow-regular.ttf"), have.get("barlow-semibold.ttf")
    if not (reg and bold):
        return "Helvetica", "Helvetica-Bold"
    pdfmetrics.registerFont(TTFont("Barlow", reg))
    pdfmetrics.registerFont(TTFont("Barlow-B", bold))
    pdfmetrics.registerFontFamily("Barlow", normal="Barlow", bold="Barlow-B", italic="Barlow", boldItalic="Barlow-B")
    return "Barlow", "Barlow-B"


REG, BOLD = fonts()


def style(name, **k):
    return ParagraphStyle(name, **{**dict(fontName=REG, fontSize=9.6, leading=13, textColor=INK, spaceAfter=5), **k})


BODY = style("body")
CELL = style("cell", fontSize=8.8, leading=11.4, spaceAfter=0)
HEAD = style("head", fontName=BOLD, fontSize=8.8, leading=11.4, textColor=GREEN, spaceAfter=0)
ITEM = style("item", leftIndent=13, bulletIndent=1, spaceAfter=3, bulletFontName=REG, bulletFontSize=9.6)
NOTE = style("note", backColor=SOFT, borderPadding=(6, 8, 6, 8), leftIndent=8, rightIndent=8, spaceBefore=8, spaceAfter=12)
CODE = ParagraphStyle("code", fontName="Courier", fontSize=8.8, leading=11.5, textColor=INK, backColor=SOFT, borderPadding=(6, 8, 6, 8), leftIndent=8, rightIndent=8, spaceBefore=8, spaceAfter=12)
H = {1: style("h1", fontName=BOLD, fontSize=26, leading=31, spaceAfter=8),
     2: style("h2", fontName=BOLD, fontSize=17, leading=21, spaceBefore=6, spaceAfter=8),
     3: style("h3", fontName=BOLD, fontSize=12, leading=15, spaceBefore=9, spaceAfter=4)}


def inline(t):
    """Markdown inside a line -> reportlab's own marks."""
    kept = []

    def keep(m):
        kept.append('<font face="Courier" size="8.6">%s</font>' % html.escape(m.group(1), quote=False))
        return "\0%d\0" % (len(kept) - 1)
    t = html.escape(re.sub(r"`([^`]+)`", keep, t), quote=False)

    def link(m):
        to = m.group(2) if m.group(2).startswith("http") else WEB + m.group(2)
        return '<a href="%s" color="#17705b">%s</a>' % (to, m.group(1))
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, t)
    t = re.sub(r"\*\*(.+?)\*\*", r'<font face="%s">\1</font>' % BOLD, t)
    t = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*", r'<font color="#17705b">\1</font>', t)        # Barlow comes without an italic: the app's words in green
    return re.sub("\0(\\d+)\0", lambda m: kept[int(m.group(1))], t)


def table(rows):
    n = len(rows[0])
    long_ = [max(8, min(60, max(len(re.sub(r"[*`]", "", r[i])) for r in rows))) for i in range(n)]
    word = [max(len(w) for r in rows for w in re.sub(r"[*`]", "", r[i]).split() or [""]) for i in range(n)]
    share = [max(a ** 0.75, w * 1.05) for a, w in zip(long_, word)]
    cols = [W * s / sum(share) for s in share]
    t = Table([[Paragraph(inline(c), HEAD if i == 0 else CELL) for c in r] for i, r in enumerate(rows)], colWidths=cols, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.9, GREEN), ("LINEBELOW", (0, 1), (-1, -1), 0.4, HAIR),
                           ("LEFTPADDING", (0, 0), (0, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]))
    return t


def picture(path):
    w, h = ImageReader(path).getSize()
    im = Image(path, W * 0.8, W * 0.8 * h / w)
    im.hAlign = "LEFT"
    return im


class Heading(Paragraph):
    pass


def story(text):
    out, lines, i, seen = [], text.replace("\r\n", "\n").split("\n"), 0, 0

    def heading(level, words):
        p = Heading(inline(words), H[level])
        p.level, p.words = level, re.sub(r"[*`]", "", words)
        return p
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif ln.startswith("```"):
            j = i + 1
            while not lines[j].startswith("```"):
                j += 1
            out.append(Preformatted("\n".join(lines[i + 1:j]), CODE))
            i = j + 1
        elif ln.startswith("#"):
            level = len(ln) - len(ln.lstrip("#"))
            if level == 2 and re.match(r"## \d", ln):                      # a chapter: a new page when little is left of this one
                if not seen:
                    toc = TableOfContents()
                    toc.levelStyles = [style("t1", fontName=BOLD, fontSize=10, leading=12.5, spaceBefore=1, spaceAfter=0), style("t2", leftIndent=14, fontSize=9.2, leading=11, spaceAfter=0)]
                    out += [PageBreak(), Paragraph("Contents", H[2]), toc, PageBreak()]
                else:
                    out += [Spacer(1, 12), CondPageBreak(120 * mm)]
                seen += 1
            elif level == 3:
                out.append(CondPageBreak(45 * mm))
            out.append(heading(level, ln.lstrip("# ")))
            i += 1
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            assert len({len(r) for r in rows}) == 1, "a table row has another number of cells: %r" % rows[0]
            out += [Spacer(1, 2), table(rows), Spacer(1, 8)]
        elif re.match(r"!\[", ln):
            out += [picture(os.path.join(DOCS, re.search(r"\]\(([^)]+)\)", ln).group(1))), Spacer(1, 8)]
            i += 1
        elif re.match(r"(- |\d+\. )", ln):
            while i < len(lines) and re.match(r"(- |\d+\. )", lines[i]):
                mark, words = lines[i].split(" ", 1)
                out.append(Paragraph(inline(words), ITEM, bulletText="\u2022" if mark == "-" else mark))
                i += 1
            out.append(Spacer(1, 4))
        elif ln.startswith("> "):
            out.append(Paragraph(inline(ln[2:]), NOTE))
            i += 1
        else:
            out.append(Paragraph(inline(ln), BODY))
            i += 1
    return out


class Doc(SimpleDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Heading) and f.level in (2, 3):
            key = "h_" + re.sub(r"\W+", "_", f.words) + "_%d" % self.page
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(f.words, key, f.level - 2, closed=True)
            self.notify("TOCEntry", (f.level - 2, html.escape(f.words, quote=False), self.page, key))


def build(out):
    def foot(c, d):
        c.saveState()
        c.setFont(REG, 7.8)
        c.setFillColor(DIM)
        c.drawString(18 * mm, 9 * mm, "OpenZoom %s, feature guide. Unofficial, open source (GPL-3.0), not made or supported by Meletrix." % VERSION)
        c.drawRightString(A4[0] - 18 * mm, 9 * mm, str(d.page))
        c.restoreState()
    text = open(os.path.join(DOCS, "feature-guide.md"), encoding="utf-8").read()
    Doc(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=17 * mm, title="OpenZoom feature guide",
        author="OpenZoom").multiBuild(story(text), onFirstPage=foot, onLaterPages=foot)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(DOCS, "OpenZoom_Feature_Guide.pdf"))
