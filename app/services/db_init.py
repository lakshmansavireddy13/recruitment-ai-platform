from app.extensions import db
from app.models import Skill

EXTRA_SKILLS = [
    "Communication", "Problem Solving", "Customer Focus", "CRM",
    "Zendesk", "Salesforce", "Excel", "Data Analysis", "Leadership",
    "Project Management", "TypeScript", "Node.js", "PostgreSQL",
    "FastAPI", "NLP", "Time Management", "Conflict Resolution",
    "Ticketing Systems", "Live Chat Support", "English",
]


def ensure_schema():
    """Ensure baseline TalentRank skills exist using standard DML privileges."""
    existing_skill_names = {s.name.lower() for s in Skill.query.all()}
    added = False
    for name in EXTRA_SKILLS:
        if name.lower() not in existing_skill_names:
            db.session.add(Skill(name=name))
            added = True
    if added:
        db.session.commit()
