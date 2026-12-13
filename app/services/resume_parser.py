import re

import pymupdf

MAX_PAGES = 15
MAX_CHARS = 200_000


class ParseError(Exception):
    """The PDF could not be read; the message is safe to show the user."""


# ---------- 1. Reading the PDF ----------

def extract_text(pdf_path):
    try:
        with pymupdf.open(pdf_path) as doc:
            if doc.needs_pass:
                raise ParseError("This PDF is password protected.")
            parts = []
            for index, page in enumerate(doc):
                if index >= MAX_PAGES:
                    break
                parts.append(page.get_text("text"))
    except ParseError:
        raise
    except Exception:
        raise ParseError("This file could not be read as a PDF.")
    return clean_text("\n".join(parts))[:MAX_CHARS]


_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(text):
    text = _CONTROL_CHARS.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ---------- 2. Contact details ----------

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\+?\d[\d \t\-().]{8,17}\d")

NOT_A_NAME = {
    "resume", "curriculum", "vitae", "cv", "profile", "summary", "objective",
    "email", "phone", "contact", "address", "education", "skills",
    "experience", "projects",
}


def extract_email(text):
    match = EMAIL_RE.search(text)
    return match.group(0)[:255] if match else None


def extract_phone(text):
    without_emails = EMAIL_RE.sub(" ", text)       # email digits are not phone numbers
    for match in PHONE_RE.finditer(without_emails):
        digits = re.sub(r"\D", "", match.group(0))
        if 10 <= len(digits) <= 13:
            return match.group(0).strip()[:30]
    return None


def extract_name(text):
    """Best guess: the first short, letters-only line near the top."""
    for line in text.splitlines()[:12]:
        line = line.strip()
        if not line or "@" in line or any(ch.isdigit() for ch in line):
            continue
        words = line.replace(".", " ").split()
        if (
            2 <= len(words) <= 4
            and all(re.fullmatch(r"[A-Za-z'\-]+", w) for w in words)
            and not any(w.lower() in NOT_A_NAME for w in words)
        ):
            name = " ".join(words)
            return (name.title() if name.isupper() else name)[:150]
    return None


# ---------- 3. Sections (education, experience, ...) ----------

HEADINGS = {}
for _key, _names in {
    "education": ["education", "academic qualifications", "academic background",
                  "qualifications", "academics"],
    "experience": ["experience", "work experience", "professional experience",
                   "employment history", "work history", "internship", "internships"],
    "skills": ["skills", "technical skills", "key skills", "core competencies"],
    "projects": ["projects", "academic projects", "personal projects"],
    "other": ["summary", "profile", "objective", "career objective",
              "professional summary", "certifications", "certificates",
              "achievements", "languages", "interests", "hobbies",
              "references", "declaration", "personal details"],
}.items():
    for _name in _names:
        HEADINGS[_name] = _key


def split_sections(text):
    sections, current, buffer = {}, None, []
    for line in text.splitlines():
        key = HEADINGS.get(line.strip().rstrip(":").strip().lower())
        if key:
            if current:
                sections.setdefault(current, []).extend(buffer)
            current, buffer = key, []
        elif current:
            buffer.append(line)
    if current:
        sections.setdefault(current, []).extend(buffer)
    return {key: "\n".join(lines).strip() for key, lines in sections.items()}


# ---------- 4. Skills ----------

ALIASES = {
    "reactjs": "React",
    "react.js": "React",
    "restful api": "REST API",
    "restful apis": "REST API",
    "rest apis": "REST API",
}


def _word_pattern(word):
    # The skill must not be glued to other letters, digits, + or #.
    # So "Java" does not match inside "JavaScript", and "SQL" not inside "MySQL".
    return r"(?<![A-Za-z0-9+#])" + re.escape(word) + r"(?![A-Za-z0-9+#])"


def find_skills(text, skill_names):
    """Return a sorted list of the master-list skills that appear in the text."""
    found = set()
    for name in skill_names:
        if re.search(_word_pattern(name), text, re.IGNORECASE):
            found.add(name)
    for alias, canonical in ALIASES.items():
        if canonical in skill_names and re.search(_word_pattern(alias), text, re.IGNORECASE):
            found.add(canonical)
    return sorted(found, key=str.lower)