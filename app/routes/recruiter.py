from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.forms.job_forms import JobForm
from app.models import Job
from app.services.job_service import populate_job
from app.utils.decorators import role_required

recruiter_bp = Blueprint("recruiter", __name__, url_prefix="/recruiter")


def get_owned_job_or_404(job_id):
    """Return the job only if it belongs to the logged-in recruiter."""
    return Job.query.filter_by(
        id=job_id, recruiter_id=current_user.recruiter.id
    ).first_or_404()


@recruiter_bp.route("/dashboard")
@role_required("recruiter")
def dashboard():
    jobs = Job.query.filter_by(recruiter_id=current_user.recruiter.id).all()
    stats = {
        "total": len(jobs),
        "open": sum(1 for j in jobs if j.status == "open"),
        "applications": sum(len(j.applications) for j in jobs),
    }
    return render_template("recruiter/dashboard.html", stats=stats)


@recruiter_bp.route("/jobs")
@role_required("recruiter")
def my_jobs():
    jobs = (
        Job.query.filter_by(recruiter_id=current_user.recruiter.id)
        .order_by(Job.created_at.desc())
        .all()
    )
    return render_template("recruiter/jobs.html", jobs=jobs)


@recruiter_bp.route("/jobs/new", methods=["GET", "POST"])
@role_required("recruiter")
def create_job():
    form = JobForm()
    if form.validate_on_submit():
        job = Job(recruiter_id=current_user.recruiter.id)
        populate_job(job, form)
        db.session.add(job)
        db.session.commit()
        flash("Job created.", "success")
        return redirect(url_for("recruiter.my_jobs"))
    return render_template("recruiter/job_form.html", form=form, heading="Post a new job")


@recruiter_bp.route("/jobs/<int:job_id>/edit", methods=["GET", "POST"])
@role_required("recruiter")
def edit_job(job_id):
    job = get_owned_job_or_404(job_id)
    form = JobForm(obj=job)
    if request.method == "GET":
        form.skills.data = [js.skill_id for js in job.job_skills]
    if form.validate_on_submit():
        populate_job(job, form)
        db.session.commit()
        flash("Job updated.", "success")
        return redirect(url_for("recruiter.my_jobs"))
    return render_template("recruiter/job_form.html", form=form, heading="Edit job")


@recruiter_bp.route("/jobs/<int:job_id>/delete", methods=["POST"])
@role_required("recruiter")
def delete_job(job_id):
    job = get_owned_job_or_404(job_id)
    if job.applications:
        flash("This job already has applications, so it can't be deleted. "
              "Edit it and set the status to Closed instead.", "warning")
    else:
        db.session.delete(job)
        db.session.commit()
        flash("Job deleted.", "info")
    return redirect(url_for("recruiter.my_jobs"))