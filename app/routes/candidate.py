from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user

from app.extensions import db
from app.forms.profile_forms import ProfileForm, ResumeUploadForm
from app.models import Resume
from app.services.resume_processor import process_resume
from app.services.resume_service import ResumeError, delete_resume, save_resume
from app.utils.decorators import role_required

candidate_bp = Blueprint("candidate", __name__, url_prefix="/candidate")

MAX_RESUMES = 5


def get_own_resume_or_404(resume_id):
    return Resume.query.filter_by(
        id=resume_id, candidate_id=current_user.candidate.id
    ).first_or_404()


@candidate_bp.route("/dashboard")
@role_required("candidate")
def dashboard():
    candidate = current_user.candidate
    return render_template(
        "candidate/dashboard.html",
        candidate=candidate,
        resume_count=len(candidate.resumes),
        application_count=len(candidate.applications),
    )


@candidate_bp.route("/profile", methods=["GET", "POST"])
@role_required("candidate")
def profile():
    candidate = current_user.candidate
    form = ProfileForm(obj=candidate)
    if form.validate_on_submit():
        candidate.full_name = form.full_name.data.strip()
        candidate.phone = (form.phone.data or "").strip() or None
        candidate.location = (form.location.data or "").strip() or None
        candidate.headline = (form.headline.data or "").strip() or None
        candidate.degree = (form.degree.data or "").strip() or None
        candidate.institution = (form.institution.data or "").strip() or None
        candidate.graduation_year = form.graduation_year.data
        candidate.experience_years = form.experience_years.data or 0
        db.session.commit()
        flash("Profile saved.", "success")
        return redirect(url_for("candidate.profile"))
    return render_template("candidate/profile.html", form=form)


@candidate_bp.route("/resumes", methods=["GET", "POST"])
@role_required("candidate")
def resumes():
    candidate = current_user.candidate
    form = ResumeUploadForm()
    if form.validate_on_submit():
        if len(candidate.resumes) >= MAX_RESUMES:
            flash(f"You can keep at most {MAX_RESUMES} resumes. Delete one first.", "warning")
        else:
            try:
                resume = save_resume(candidate, form.resume.data)
                ok, message = process_resume(resume)
                if ok:
                    flash(f"Resume uploaded. {message}", "success")
                else:
                    flash(f"Resume uploaded, but it could not be analysed: {message}", "warning")
                return redirect(url_for("candidate.resumes"))
            except ResumeError as error:
                flash(str(error), "danger")

    resume_list = (
        Resume.query.filter_by(candidate_id=candidate.id)
        .order_by(Resume.uploaded_at.desc())
        .all()
    )
    return render_template(
        "candidate/resumes.html", form=form, resumes=resume_list, max_resumes=MAX_RESUMES
    )


@candidate_bp.route("/resumes/<int:resume_id>")
@role_required("candidate")
def resume_detail(resume_id):
    resume = get_own_resume_or_404(resume_id)
    return render_template("candidate/resume_detail.html", resume=resume)


@candidate_bp.route("/resumes/<int:resume_id>/rescan", methods=["POST"])
@role_required("candidate")
def rescan_resume(resume_id):
    resume = get_own_resume_or_404(resume_id)
    ok, message = process_resume(resume)
    flash(message if ok else f"Could not analyse this resume: {message}",
          "success" if ok else "warning")
    return redirect(url_for("candidate.resume_detail", resume_id=resume.id))


@candidate_bp.route("/resumes/<int:resume_id>/delete", methods=["POST"])
@role_required("candidate")
def remove_resume(resume_id):
    resume = get_own_resume_or_404(resume_id)
    try:
        delete_resume(resume)
        flash("Resume deleted.", "info")
    except ResumeError as error:
        flash(str(error), "warning")
    return redirect(url_for("candidate.resumes"))