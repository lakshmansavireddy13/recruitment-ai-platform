from flask import current_app
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Skill, User

BASE_SKILLS = [
    "Python", "Flask", "Django", "SQL", "MySQL",
    "HTML", "CSS", "JavaScript", "Bootstrap", "Git",
    "Pandas", "NumPy", "REST API", "Docker", "AWS",
    "Machine Learning", "Java", "React", "Linux", "Testing",
]

EXTRA_SKILLS = [
    "Communication", "Problem Solving", "Customer Focus", "CRM",
    "Zendesk", "Salesforce", "Excel", "Data Analysis", "Leadership",
    "Project Management", "TypeScript", "Node.js", "PostgreSQL",
    "FastAPI", "NLP", "Time Management", "Conflict Resolution",
    "Ticketing Systems", "Live Chat Support", "English",
]


def ensure_schema():
    """Create tables if missing (e.g. fresh cloud DB), seed skills, and seed demo data if empty."""
    if not inspect(db.engine).has_table("users"):
        db.create_all()

    existing_skill_names = {s.name.lower() for s in Skill.query.all()}
    for name in BASE_SKILLS + EXTRA_SKILLS:
        if name.lower() not in existing_skill_names:
            try:
                db.session.add(Skill(name=name))
                db.session.commit()
                existing_skill_names.add(name.lower())
            except IntegrityError:
                db.session.rollback()

    if User.query.count() == 0:
        try:
            from app.services.seed_demo import ensure_demo_recruiter, seed_recruiter_demo_data
            recruiter = ensure_demo_recruiter()
            seed_recruiter_demo_data(recruiter, current_app.config["UPLOAD_FOLDER"])
        except IntegrityError:
            db.session.rollback()
