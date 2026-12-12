from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import Job, JobSkill, Skill

jobs_bp = Blueprint("jobs", __name__, url_prefix="/jobs")

JOB_TYPES = {
    "full_time": "Full time",
    "part_time": "Part time",
    "internship": "Internship",
    "contract": "Contract",
}


@jobs_bp.route("/")
@login_required
def list_jobs():
    q = request.args.get("q", "").strip()
    job_type = request.args.get("job_type", "")
    skill_id = request.args.get("skill", type=int)
    page = request.args.get("page", 1, type=int)

    query = Job.query.filter_by(status="open")
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Job.title.ilike(like), Job.description.ilike(like)))
    if job_type in JOB_TYPES:
        query = query.filter(Job.job_type == job_type)
    if skill_id:
        query = query.filter(Job.job_skills.any(JobSkill.skill_id == skill_id))

    pagination = query.order_by(Job.created_at.desc()).paginate(
        page=page, per_page=9, error_out=False
    )
    skills = Skill.query.order_by(Skill.name).all()
    return render_template(
        "jobs/list.html", pagination=pagination, skills=skills,
        q=q, job_type=job_type, skill_id=skill_id, job_types=JOB_TYPES,
    )


@jobs_bp.route("/<int:job_id>")
@login_required
def job_detail(job_id):
    job = db.get_or_404(Job, job_id)
    if job.status != "open":
        is_owner = (
            current_user.role == "recruiter"
            and current_user.recruiter is not None
            and job.recruiter_id == current_user.recruiter.id
        )
        if not (is_owner or current_user.role == "admin"):
            abort(404)
    return render_template("jobs/detail.html", job=job, job_types=JOB_TYPES)