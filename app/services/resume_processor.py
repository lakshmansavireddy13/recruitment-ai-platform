import os

from flask import current_app

from app.extensions import db
from app.models import ExtractedSkill, Skill
from app.services import resume_parser as parser


def process_resume(resume):
    """Read the stored PDF and save what was found. Returns (ok, message)."""
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], resume.stored_filename)
    if not os.path.exists(path):
        return False, "The PDF file is missing from the server."

    try:
        text = parser.extract_text(path)
    except parser.ParseError as error:
        return False, str(error)

    if len(text) < 50:
        return False, ("No readable text was found. This may be a scanned image. "
                       "Please upload a text-based PDF.")

    try:
        skills_by_name = {s.name: s for s in Skill.query.all()}
        found = parser.find_skills(text, list(skills_by_name))
        sections = parser.split_sections(text)

        resume.extracted_text = text
        resume.parsed_name = parser.extract_name(text)
        resume.parsed_email = parser.extract_email(text)
        resume.parsed_phone = parser.extract_phone(text)
        resume.education_text = sections.get("education", "")[:3000] or None
        resume.experience_text = sections.get("experience", "")[:3000] or None

        ExtractedSkill.query.filter_by(resume_id=resume.id).delete()
        for name in found:
            db.session.add(ExtractedSkill(resume_id=resume.id, skill_id=skills_by_name[name].id))
        db.session.commit()
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Could not save parsed resume %s", resume.id)
        return False, "The text was read but could not be saved."

    return True, f"Found {len(found)} skills."