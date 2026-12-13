from flask import Blueprint, abort, current_app, request, send_from_directory
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Application, Job, Resume

resumes_bp = Blueprint("resumes", __name__, url_prefix="/resumes")


def can_view_resume(user, resume):
    if user.role == "admin":
        return True
    if user.role == "candidate":
        return user.candidate is not None and resume.candidate_id == user.candidate.id
    if user.role == "recruiter" and user.recruiter is not None:
        # only if this candidate applied to one of THIS recruiter's jobs
        return (
            db.session.query(Application.id)
            .join(Job, Application.job_id == Job.id)
            .filter(Application.resume_id == resume.id, Job.recruiter_id == user.recruiter.id)
            .first()
            is not None
        )
    return False


@resumes_bp.route("/<int:resume_id>/file")
@login_required
def view_resume(resume_id):
    resume = db.get_or_404(Resume, resume_id)
    if not can_view_resume(current_user, resume):
        abort(404)                      # 404, so we don't reveal the file exists

    response = send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        resume.stored_filename,
        mimetype="application/pdf",
        as_attachment=request.args.get("download") == "1",
        download_name=resume.original_filename,
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    return response