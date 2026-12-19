"""Small reportlab helper used by all documentation builders."""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, PageBreak, Table, TableStyle, Image, KeepTogether, ListFlowable, ListItem
from reportlab.lib.utils import ImageReader
NAVY = colors.HexColor("#1f4e79"); TEAL = colors.HexColor("#2e9e8f"); LIGHT = colors.HexColor("#eef3f8")
ss = getSampleStyleSheet()
ST = {
 "title": ParagraphStyle("t", parent=ss["Title"], fontSize=26, textColor=NAVY, leading=30, alignment=0, spaceAfter=10),
 "sub": ParagraphStyle("s", parent=ss["Normal"], fontSize=12, textColor=colors.HexColor("#555"), leading=16, spaceAfter=4),
 "h1": ParagraphStyle("h1", parent=ss["Heading1"], fontSize=16, textColor=NAVY, spaceBefore=6, spaceAfter=8, leading=19),
 "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12.5, textColor=TEAL, spaceBefore=8, spaceAfter=4, leading=15),
 "p": ParagraphStyle("p", parent=ss["Normal"], fontSize=9.6, leading=13.4, spaceAfter=5),
 "small": ParagraphStyle("sm", parent=ss["Normal"], fontSize=8.2, leading=10.5, textColor=colors.HexColor("#444")),
 "cell": ParagraphStyle("c", parent=ss["Normal"], fontSize=8.2, leading=10.2),
 "cellb": ParagraphStyle("cb", parent=ss["Normal"], fontSize=8.2, leading=10.2, textColor=colors.white, fontName="Helvetica-Bold"),
 "code": ParagraphStyle("code", parent=ss["Code"], fontSize=7.6, leading=9.6, backColor=colors.HexColor("#f4f4f4"), borderPadding=4, spaceAfter=6),
 "callout": ParagraphStyle("co", parent=ss["Normal"], fontSize=9.4, leading=13, backColor=colors.HexColor("#fff6e0"), borderColor=colors.HexColor("#e0a030"), borderWidth=0.8, borderPadding=6, spaceBefore=4, spaceAfter=8),
}
class Doc:
    def __init__(self, path, title, subtitle="", footer="University Library Analytics | FA1 Data Warehouse Project"):
        self.path, self.title, self.footer, self.story = path, title, footer, []
        self.doc = BaseDocTemplate(path, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm, topMargin=2.0*cm, bottomMargin=1.8*cm, title=title, author="Group 04")
        fr = Frame(2*cm, 1.8*cm, A4[0]-4*cm, A4[1]-3.8*cm, id="f")
        self.doc.addPageTemplates([PageTemplate(id="p", frames=[fr], onPage=self._deco)])
        self.W = A4[0] - 4*cm
    def _deco(self, c, d):
        c.saveState(); c.setStrokeColor(NAVY); c.setLineWidth(1.2); c.line(2*cm, A4[1]-1.4*cm, A4[0]-2*cm, A4[1]-1.4*cm)
        c.setFont("Helvetica", 8); c.setFillColor(colors.HexColor("#666")); c.drawString(2*cm, A4[1]-1.2*cm, self.title)
        c.drawString(2*cm, 1.0*cm, self.footer); c.drawRightString(A4[0]-2*cm, 1.0*cm, f"Page {d.page}"); c.restoreState()
    def cover(self, title, sub, lines):
        self.story += [Spacer(1, 3.5*cm), Paragraph(title, ST["title"]), Paragraph(sub, ST["sub"]), Spacer(1, 1*cm)]
        for l in lines: self.story.append(Paragraph(l, ST["sub"]))
        self.story.append(PageBreak())
    def h1(self, t): self.story.append(Paragraph(t, ST["h1"]))
    def h2(self, t): self.story.append(Paragraph(t, ST["h2"]))
    def p(self, t): self.story.append(Paragraph(t, ST["p"]))
    def callout(self, t): self.story.append(Paragraph(t, ST["callout"]))
    def code(self, t): self.story.append(Paragraph(t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>").replace(" ", "&nbsp;"), ST["code"]))
    def bullets(self, items):
        self.story.append(ListFlowable([ListItem(Paragraph(i, ST["p"]), leftIndent=12) for i in items], bulletType="bullet", start="•", leftIndent=14, bulletFontSize=8))
    def sp(self, h=0.3): self.story.append(Spacer(1, h*cm))
    def pb(self): self.story.append(PageBreak())
    def table(self, rows, widths=None, header=True, fs=None):
        data = [[Paragraph(str(c), ST["cellb"] if (header and i == 0) else ST["cell"]) for c in r] for i, r in enumerate(rows)]
        if widths: widths = [w * self.W for w in widths]
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c8d0da")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
        if header: style += [("BACKGROUND", (0, 0), (-1, 0), NAVY)]
        for i in range(1 if header else 0, len(rows)):
            if i % 2 == 0: style.append(("BACKGROUND", (0, i), (-1, i), LIGHT))
        t.setStyle(TableStyle(style)); self.story += [t, Spacer(1, 0.3*cm)]
    def img(self, path, width=None, max_h=None):
        iw, ih = ImageReader(path).getSize(); w = width or self.W; h = w * ih / iw
        if max_h and h > max_h: w, h = w * max_h / h, max_h
        self.story.append(Image(path, width=w, height=h)); self.sp(0.2)
    def build(self):
        self.doc.build(self.story)
        from pypdf import PdfReader
        n = len(PdfReader(self.path).pages); print(os.path.basename(self.path), n, "pages"); return n
