"""Text extraction -> list of (page_number, text). Word/sheets/text have no real pages, so they are split into numbered sections."""
import csv, io
from pathlib import Path

ALLOWED = {".pdf", ".docx", ".pptx", ".xlsx", ".csv", ".txt", ".md", ".png", ".jpg", ".jpeg"}

def _group(lines, limit=3000):
    pages, cur, n = [], [], 0
    for ln in lines:
        if n + len(ln) > limit and cur:
            pages.append("\n".join(cur)); cur, n = [], 0
        cur.append(ln); n += len(ln) + 1
    if cur:
        pages.append("\n".join(cur))
    return [(i + 1, t) for i, t in enumerate(pages)]

def _ocr(png: bytes) -> str:
    try:
        import pytesseract
        from PIL import Image
        return pytesseract.image_to_string(Image.open(io.BytesIO(png)))
    except Exception:
        return ""

def extract(path: Path, ext: str) -> list[tuple[int, str]]:
    if ext == ".pdf":
        import fitz
        out = []
        with fitz.open(path) as d:
            for i, pg in enumerate(d):
                t = pg.get_text().strip() or _ocr(pg.get_pixmap(dpi=200).tobytes("png")).strip()
                out.append((i + 1, t))
        return out
    if ext == ".docx":
        import docx
        d = docx.Document(str(path))
        lines = [p.text for p in d.paragraphs if p.text.strip()]
        for t in d.tables:
            lines += [" | ".join(c.text.strip() for c in r.cells) for r in t.rows]
        return _group(lines)
    if ext == ".pptx":
        from pptx import Presentation
        out = []
        for i, s in enumerate(Presentation(str(path)).slides):
            t = [sh.text_frame.text for sh in s.shapes if sh.has_text_frame]
            if s.has_notes_slide:
                t.append(s.notes_slide.notes_text_frame.text)
            out.append((i + 1, "\n".join(x for x in t if x.strip())))
        return out
    if ext == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        out = []
        for ws in wb.worksheets:
            rows = [" | ".join("" if c is None else str(c) for c in r) for r in ws.iter_rows(values_only=True)]
            out.append((len(out) + 1, f"Sheet: {ws.title}\n" + "\n".join(rows)))
        return out
    if ext == ".csv":
        txt = path.read_text(encoding="utf-8", errors="replace")
        return _group([" | ".join(r) for r in csv.reader(io.StringIO(txt))])
    if ext in (".txt", ".md"):
        return _group(path.read_text(encoding="utf-8", errors="replace").splitlines())
    if ext in (".png", ".jpg", ".jpeg"):
        return [(1, _ocr(path.read_bytes()).strip())]
    raise ValueError(f"Unsupported type {ext}")

def chunk(pages, size=1000, overlap=150):
    out = []
    for pg, text in pages:
        text = text.strip()
        i = 0
        while i < len(text):
            piece = text[i:i + size]
            if i + size < len(text):  # prefer breaking at a paragraph/sentence boundary
                cut = max(piece.rfind("\n"), piece.rfind(". "))
                if cut > size // 2:
                    piece = piece[:cut + 1]
            if piece.strip():
                out.append((pg, piece.strip()))
            i += max(len(piece) - overlap, 1)
    return out
