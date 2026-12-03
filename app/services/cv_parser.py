import os
import re
from pathlib import Path

from docx import Document
from pypdf import PdfReader

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3,4}[\s.-]?\d{3,5}")
EXP_YEARS_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp)?",
    re.IGNORECASE,
)
LOCATION_RE = re.compile(
    r"(?:location|address|based in|city)\s*[:\-]\s*([A-Za-z\s,.-]{3,60})",
    re.IGNORECASE,
)

COMMON_CITIES = [
    "Jakarta, Indonesia", "Bandung, Indonesia", "Surabaya, Indonesia",
    "Yogyakarta, Indonesia", "Medan, Indonesia", "Bali, Indonesia",
    "Singapore", "Kuala Lumpur", "Bangalore, India", "Mumbai, India",
    "Delhi, India", "New York, USA", "San Francisco, USA", "London, UK",
    "Remote",
]


def extract_text_from_file(filepath: str) -> str:
    """Extract plain text from a PDF, DOCX, or TXT resume file."""
    ext = Path(filepath).suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(filepath)
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    if ext == ".docx":
        doc = Document(filepath)
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts).strip()
    if ext in {".txt", ".md"}:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read().strip()
    raise ValueError(f"Unsupported file format: {ext}")


def _extract_section(text: str, headings: tuple[str, ...], stop_headings: tuple[str, ...]) -> str:
    lines = text.splitlines()
    capture = False
    collected = []
    for line in lines:
        clean = line.strip()
        lower = clean.lower().rstrip(":")
        if any(lower == h or lower.startswith(h + " ") for h in headings):
            capture = True
            continue
        if capture and any(lower == s or lower.startswith(s + " ") for s in stop_headings):
            break
        if capture and clean:
            collected.append(clean)
    return "\n".join(collected[:12])


def parse_resume_text(text: str, known_skills: list[str], fallback_filename: str = "") -> dict:
    """Parse structured candidate metadata and detected skills from resume text."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # Guess candidate name from first non-contact line or fallback filename
    parsed_name = None
    for ln in lines[:5]:
        if "@" not in ln and not re.search(r"\d{5,}", ln) and 2 <= len(ln.split()) <= 5 and len(ln) <= 60:
            if not any(kw in ln.lower() for kw in ("resume", "curriculum vitae", "cv", "profile", "summary")):
                parsed_name = ln
                break
    if not parsed_name and fallback_filename:
        stem = os.path.splitext(os.path.basename(fallback_filename))[0]
        parsed_name = re.sub(r"[_-]+", " ", stem).title()[:120]

    email_match = EMAIL_RE.search(text)
    parsed_email = email_match.group(0).lower() if email_match else None

    phone_match = PHONE_RE.search(text)
    parsed_phone = phone_match.group(0).strip()[:30] if phone_match else None

    # Location detection
    location = None
    loc_match = LOCATION_RE.search(text)
    if loc_match:
        location = loc_match.group(1).strip().splitlines()[0][:100]
    else:
        text_lower = text.lower()
        for city in COMMON_CITIES:
            if city.split(",")[0].lower() in text_lower:
                location = city
                break

    # Experience years detection
    exp_matches = [float(m.replace(",", ".")) for m in EXP_YEARS_RE.findall(text)]
    experience_years = max(exp_matches) if exp_matches else 1.5
    experience_years = min(round(experience_years, 1), 40.0)

    education_text = _extract_section(
        text,
        ("education", "academic", "qualifications"),
        ("experience", "work history", "skills", "projects", "certifications"),
    )
    experience_text = _extract_section(
        text,
        ("experience", "work experience", "employment", "work history"),
        ("education", "skills", "projects", "certifications", "references"),
    )
    if not experience_text:
        experience_text = "\n".join(lines[2:10])

    # Skill extraction (case-insensitive word-boundary matching)
    matched_skills = []
    text_lower = text.lower()
    for skill in known_skills:
        pattern = r"(?<![A-Za-z0-9])" + re.escape(skill.lower()) + r"(?![A-Za-z0-9])"
        if re.search(pattern, text_lower):
            matched_skills.append(skill)

    return {
        "parsed_name": parsed_name or "Candidate",
        "parsed_email": parsed_email,
        "parsed_phone": parsed_phone,
        "location": location or "Jakarta, Indonesia",
        "experience_years": experience_years,
        "education_text": education_text or "Not explicitly sectioned",
        "experience_text": experience_text or "Not explicitly sectioned",
        "matched_skills": matched_skills,
    }
