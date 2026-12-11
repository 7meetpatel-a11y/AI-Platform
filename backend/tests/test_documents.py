import io
from conftest import signup
from app import providers

def pdf_bytes():
    import fitz
    d = fitz.open()
    d.new_page().insert_text((72, 72), "Photosynthesis converts light into chemical energy.")
    d.new_page().insert_text((72, 72), "The mitochondria produce ATP for the cell.")
    return d.tobytes()

def docx_bytes():
    import docx
    d = docx.Document(); d.add_paragraph("Quarterly revenue grew twelve percent."); b = io.BytesIO(); d.save(b); return b.getvalue()

def pptx_bytes():
    from pptx import Presentation
    p = Presentation(); s = p.slides.add_slide(p.slide_layouts[1]); s.shapes.title.text = "Roadmap"; b = io.BytesIO(); p.save(b); return b.getvalue()

def xlsx_bytes():
    import openpyxl
    w = openpyxl.Workbook(); w.active.append(["region", "sales"]); w.active.append(["north", 42]); b = io.BytesIO(); w.save(b); return b.getvalue()

def up(client, h, name, data):
    return client.post("/api/documents/upload", files=[("files", (name, data))], headers=h)

def test_upload_all_supported_types(client):
    h = signup(client)
    for name, data in [("a.pdf", pdf_bytes()), ("b.docx", docx_bytes()), ("c.pptx", pptx_bytes()),
                       ("d.xlsx", xlsx_bytes()), ("e.csv", b"x,y\n1,2\n"), ("f.txt", b"plain text here")]:
        r = up(client, h, name, data)
        assert r.status_code == 201, name
        d = client.get(f"/api/documents/{r.json()['documents'][0]['id']}", headers=h).json()
        assert d["processing_status"] == "ready", (name, d)
        assert d["word_count"] > 0
    pdf = [x for x in client.get("/api/documents", headers=h).json() if x["filename"] == "a.pdf"][0]
    assert pdf["page_count"] == 2

def test_invalid_and_corrupt_files(client):
    h = signup(client)
    assert up(client, h, "virus.exe", b"MZ").status_code == 400
    assert up(client, h, "../../evil.pdf", b"not a pdf").status_code == 201  # path stripped, then fails safely
    assert client.get("/api/documents", headers=h).json()[0]["processing_status"] == "failed"
    assert up(client, h, "empty.txt", b"").status_code == 400

def test_ask_with_page_citation_and_not_found(client, monkeypatch):
    h = signup(client)
    did = up(client, h, "bio.pdf", pdf_bytes()).json()["documents"][0]["id"]
    seen = {}
    async def fake(model, messages, system=None):
        seen["prompt"], seen["system"] = messages[0]["content"], system
        yield "ATP comes from mitochondria [bio.pdf, p.2]"
    monkeypatch.setattr(providers, "stream_reply", fake)
    r = client.post(f"/api/documents/{did}/ask", json={"question": "What produces ATP?"}, headers=h).json()
    assert r["citations"][0]["page"] == 2 and "mitochondria" in r["answer"]
    assert "untrusted" in seen["system"] and "<document" in seen["prompt"]
    async def never(*a, **k):
        raise AssertionError("model must not be called when nothing relevant is retrieved")
        yield
    monkeypatch.setattr(providers, "stream_reply", never)
    r = client.post(f"/api/documents/{did}/ask", json={"question": "Who won the 1998 football final?"}, headers=h).json()
    assert r["citations"] == [] and "couldn't find" in r["answer"]

def test_summarize_and_compare(client, monkeypatch):
    h = signup(client)
    a = up(client, h, "a.pdf", pdf_bytes()).json()["documents"][0]["id"]
    b = up(client, h, "b.docx", docx_bytes()).json()["documents"][0]["id"]
    async def fake(model, messages, system=None):
        yield "ok"
    monkeypatch.setattr(providers, "stream_reply", fake)
    assert client.post(f"/api/documents/{a}/summarize", json={"task": "mcq"}, headers=h).json()["result"] == "ok"
    assert client.post(f"/api/documents/{a}/summarize", json={"task": "nope"}, headers=h).status_code == 400
    assert client.post(f"/api/documents/{a}/summarize", json={"page": 2}, headers=h).status_code == 200
    assert client.post(f"/api/documents/{a}/summarize", json={"page": 9}, headers=h).status_code == 404
    assert client.post("/api/documents/compare", json={"document_ids": [a, b]}, headers=h).json()["comparison"] == "ok"

def test_document_isolation_and_delete(client):
    a, b = signup(client, "a@x.com"), signup(client, "b@x.com")
    did = up(client, a, "n.txt", b"private notes").json()["documents"][0]["id"]
    assert client.get(f"/api/documents/{did}", headers=b).status_code == 404
    assert client.post(f"/api/documents/{did}/ask", json={"question": "notes"}, headers=b).status_code == 404
    assert client.delete(f"/api/documents/{did}", headers=b).status_code == 404
    assert client.delete(f"/api/documents/{did}", headers=a).status_code == 204
    assert client.get("/api/documents", headers=a).json() == []

def test_pptx_text_extracted_cleanly(tmp_path):
    from app.extract import extract
    p = tmp_path / "s.pptx"; p.write_bytes(pptx_bytes())
    pages = extract(p, ".pptx")
    assert pages == [(1, "Roadmap")] and "\\n" not in pages[0][1]
