import io, re
from docx import Document
from pypdf import PdfReader


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages).strip()
    if name.endswith(".docx"):
        d = Document(io.BytesIO(data))
        lines = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                lines.append(" | ".join(c.text for c in row.cells))
        return "\n".join(lines).strip()
    raise ValueError("Only PDF and DOCX files are supported")


PROMPT = """Extract the CV below into JSON with exactly this shape (use "" or [] when unknown, never invent data):
{"personal":{"full_name":"","title":"","email":"","phone":"","location":"","links":""},
"sections":{"summary":[{"text":""}],
"experience":[{"company":"","role":"","location":"","start":"","end":"","description":"one bullet per line"}],
"education":[{"school":"","degree":"","field":"","start":"","end":"","details":""}],
"skills":[{"name":""}],"projects":[{"name":"","link":"","description":""}],
"certifications":[{"name":"","issuer":"","year":""}],"languages":[{"name":"","level":""}],"achievements":[{"text":""}]}}
CV TEXT:
"""


def heuristic_parse(text: str) -> dict:
    """Fallback when AI is disabled: extracts contact details only; the user completes the rest."""
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    phone = re.search(r"\+?\d[\d\s().-]{8,}\d", text)
    first = next((l.strip() for l in text.splitlines() if l.strip()), "")
    return {"personal": {"full_name": first[:80], "title": "", "email": email.group(0) if email else "",
                         "phone": phone.group(0).strip() if phone else "", "location": "", "links": ""},
            "sections": {"summary": [{"text": ""}], "experience": [], "education": [], "skills": [], "projects": [],
                         "certifications": [], "languages": [], "achievements": []}}
