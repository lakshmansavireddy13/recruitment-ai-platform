from sqlalchemy import func

from app.extensions import db
from app.models import JobSkill, Skill


def parse_extra_skills(text):
    """'Spring Boot, docker ,, SPRING boot' -> ['Spring Boot', 'docker']"""
    names, seen = [], set()
    for part in (text or "").split(","):
        name = " ".join(part.split())
        if name and len(name) <= 80 and name.lower() not in seen:
            seen.add(name.lower())
            names.append(name)
    return names[:10]


def sync_job_skills(job, skill_ids, extra_text):
    """Make job.job_skills match the chosen skills, adding or removing rows as needed."""
    wanted = set(skill_ids or [])

    for name in parse_extra_skills(extra_text):
        skill = Skill.query.filter(func.lower(Skill.name) == name.lower()).first()
        if skill is None:
            skill = Skill(name=name)
            db.session.add(skill)
            db.session.flush()
        wanted.add(skill.id)

    existing = {js.skill_id: js for js in job.job_skills}
    for skill_id, link in list(existing.items()):
        if skill_id not in wanted:
            job.job_skills.remove(link)
    for skill_id in wanted - existing.keys():
        job.job_skills.append(JobSkill(skill_id=skill_id, is_required=True))


def populate_job(job, form):
    """Copy validated form data onto a Job object."""
    job.title = form.title.data.strip()
    job.location = (form.location.data or "").strip() or None
    job.job_type = form.job_type.data
    job.min_experience = form.min_experience.data
    job.max_experience = form.max_experience.data
    job.status = form.status.data
    job.description = form.description.data.strip()
    sync_job_skills(job, form.skills.data, form.extra_skills.data)