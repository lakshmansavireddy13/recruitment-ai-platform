from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import Job, User
from app.utils.decorators import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    counts = {
        "total": User.query.count(),
        "candidates": User.query.filter_by(role="candidate").count(),
        "recruiters": User.query.filter_by(role="recruiter").count(),
        "jobs": Job.query.count(),
    }
    return render_template("admin/dashboard.html", counts=counts)


@admin_bp.route("/jobs")
@role_required("admin")
def jobs():
    all_jobs = Job.query.order_by(Job.created_at.desc()).all()
    return render_template("admin/jobs.html", jobs=all_jobs)


@admin_bp.route("/jobs/<int:job_id>/status", methods=["POST"])
@role_required("admin")
def set_job_status(job_id):
    job = db.get_or_404(Job, job_id)
    new_status = request.form.get("status")
    if new_status not in ("open", "closed"):
        abort(400)
    job.status = new_status
    db.session.commit()
    flash(f"Job set to {new_status}.", "success")
    return redirect(url_for("admin.jobs"))


@admin_bp.route("/jobs/<int:job_id>/delete", methods=["POST"])
@role_required("admin")
def delete_job(job_id):
    job = db.get_or_404(Job, job_id)
    if job.applications:
        flash("This job has applications, so it can't be deleted. Close it instead.", "warning")
    else:
        db.session.delete(job)
        db.session.commit()
        flash("Job deleted.", "info")
    return redirect(url_for("admin.jobs"))