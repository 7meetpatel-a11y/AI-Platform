import io, re
from xml.sax.saxutils import escape

def _plain(s: str) -> str:
    return re.sub(r"[*_`]+", "", s)

def to_md(title: str, md: str) -> bytes:
    return f"# {title}\n\n{md}\n".encode()

def to_docx(title: str, md: str) -> bytes:
    import docx
    d = docx.Document(); d.add_heading(title, 0)
    for ln in md.splitlines():
        if not ln.strip(): continue
        if m := re.match(r"^(#{1,3})\s+(.*)", ln): d.add_heading(_plain(m[2]), len(m[1]))
        elif m := re.match(r"^\s*[-*]\s+(.*)", ln): d.add_paragraph(_plain(m[1]), style="List Bullet")
        elif m := re.match(r"^\s*\d+[.)]\s+(.*)", ln): d.add_paragraph(_plain(m[1]), style="List Number")
        else: d.add_paragraph(_plain(ln))
    b = io.BytesIO(); d.save(b); return b.getvalue()

def to_pdf(title: str, md: str) -> bytes:
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    st = getSampleStyleSheet(); b = io.BytesIO()
    flow = [Paragraph(escape(title), st["Title"])]
    for ln in md.splitlines():
        if not ln.strip(): flow.append(Spacer(1, 6)); continue
        if m := re.match(r"^(#{1,3})\s+(.*)", ln): flow.append(Paragraph(escape(_plain(m[2])), st[f"Heading{len(m[1])}"]))
        elif m := re.match(r"^\s*[-*]\s+(.*)", ln): flow.append(Paragraph("• " + escape(_plain(m[1])), st["BodyText"], bulletText=None))
        else: flow.append(Paragraph(escape(_plain(ln)), st["BodyText"]))
    SimpleDocTemplate(b, title=title).build(flow)
    return b.getvalue()
