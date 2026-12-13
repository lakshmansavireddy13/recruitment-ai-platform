import sys

from app import create_app
from app.models import Skill
from app.services import resume_parser as p

path = sys.argv[1] if len(sys.argv) > 1 else "sample_resume.pdf"

app = create_app()
with app.app_context():
    skill_names = [s.name for s in Skill.query.all()]

text = p.extract_text(path)
sections = p.split_sections(text)

print("Characters read :", len(text))
print("Name            :", p.extract_name(text))
print("Email           :", p.extract_email(text))
print("Phone           :", p.extract_phone(text))
print("Skills          :", p.find_skills(text, skill_names))
print("Sections found  :", list(sections))
print("Education       :", sections.get("education", "")[:120].replace("\n", " | "))