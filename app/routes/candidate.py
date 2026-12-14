import os
import uuid

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import Application, ExtractedSkill, Job, Resume, Skill
from app.services.cv_parser import extract_text_from_file, parse_resume_text
from app.services.cv_pipeline import is_allowed_file
from app.services.scoring_engine import score_candidate_for_job
from app.utils.decorators import role_required

candidate_bp = Blueprint("candidate", __name__, url_prefix="/candidate")


def _build_resume_analyzer(cand, latest_resume, open_jobs):
    """Compute live ATS resume health metrics and per-job match breakdowns for the candidate."""
    if not latest_resume:
        return None, {}

    cand_skills = [es.skill.name for es in latest_resume.extracted_skills]
    cand_skills_lower = {s.lower() for s in cand_skills}
    exp_years = float(cand.experience_years or 0)
    resume_text = latest_resume.extracted_text or ""

    job_matches = {}
    best_score = 0
    best_job_title = None
    best_tips = []

    for job in open_jobs:
        sc = score_candidate_for_job(
            resume_text=resume_text,
            matched_skills=cand_skills,
            experience_years=exp_years,
            job=job,
        )
        overall = round(sc["overall_score"])
        job_skill_names = [js.skill.name for js in job.job_skills]
        matched_for_job = [s for s in job_skill_names if s.lower() in cand_skills_lower]
        missing_for_job = sc["missing_skills"]

        if overall >= 75:
            label, badge_cls = "Strong Match", "tr-status-consider"
        elif overall >= 50:
            label, badge_cls = "Good Fit", "tr-status-shortlisted"
        else:
            label, badge_cls = "Needs Work", "tr-status-rejected"

        job_matches[job.id] = {
            "overall": overall,
            "technical": round(sc["technical_score"]),
            "experience": round(sc["experience_score"]),
            "communication": round(sc["communication_score"]),
            "label": label,
            "badge_class": badge_cls,
            "matched_skills": matched_for_job,
            "missing_skills": missing_for_job,
            "tip": sc["suggestions"][0] if sc["suggestions"] else "",
        }
        if overall >= best_score:
            best_score = overall
            best_job_title = job.title
            best_tips = sc["suggestions"]

    if not open_jobs:
        best_score = min(95, 45 + len(cand_skills) * 4)

    analyzer = {
        "filename": latest_resume.original_filename,
        "best_score": best_score,
        "best_job_title": best_job_title,
        "skills_count": len(cand_skills),
        "experience_years": exp_years,
        "word_count": len(resume_text.split()),
        "has_email": bool(latest_resume.parsed_email or current_user.email),
        "has_phone": bool(latest_resume.parsed_phone or cand.phone),
        "tips": best_tips[:2],
    }
    return analyzer, job_matches


@candidate_bp.route("/dashboard")
@role_required("candidate")
def dashboard():
    cand = current_user.candidate
    resumes = Resume.query.filter_by(candidate_id=cand.id).order_by(Resume.uploaded_at.desc()).all()
    applications = Application.query.filter_by(candidate_id=cand.id).order_by(Application.applied_at.desc()).all()
    applied_job_ids = {a.job_id for a in applications}
    open_jobs = Job.query.filter_by(status="open").order_by(Job.created_at.desc()).all()

    latest_resume = resumes[0] if resumes else None
    analyzer, job_matches = _build_resume_analyzer(cand, latest_resume, open_jobs)

    return render_template(
        "candidate/dashboard.html",
        candidate=cand,
        resumes=resumes,
        applications=applications,
        applied_job_ids=applied_job_ids,
        open_jobs=open_jobs,
        analyzer=analyzer,
        job_matches=job_matches,
    )


@candidate_bp.route("/upload-resume", methods=["POST"])
@role_required("candidate")
def upload_resume():
    cand = current_user.candidate
    file = request.files.get("resume_file")
    if not file or not file.filename or not is_allowed_file(file.filename):
        flash("Please upload a valid PDF, DOCX, or TXT file.", "danger")
        return redirect(url_for("candidate.dashboard"))

    upload_folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_folder, exist_ok=True)
    safe_name = secure_filename(file.filename) or "resume.pdf"
    stored_name = f"{uuid.uuid4().hex}_{safe_name}"
    dest = os.path.join(upload_folder, stored_name)
    file.save(dest)

    text = extract_text_from_file(dest)
    all_skills = Skill.query.all()
    skill_by_lower = {s.name.lower(): s for s in all_skills}
    parsed = parse_resume_text(text, [s.name for s in all_skills], fallback_filename=safe_name)

    if parsed["location"] and not cand.location:
        cand.location = parsed["location"]
    if parsed["experience_years"] and not float(cand.experience_years or 0):
        cand.experience_years = parsed["experience_years"]

    resume = Resume(
        candidate_id=cand.id,
        original_filename=safe_name,
        stored_filename=stored_name,
        file_size_bytes=os.path.getsize(dest),
        extracted_text=text,
        parsed_name=parsed["parsed_name"] or cand.full_name,
        parsed_email=parsed["parsed_email"] or current_user.email,
        parsed_phone=parsed["parsed_phone"] or cand.phone,
        education_text=parsed["education_text"],
        experience_text=parsed["experience_text"],
    )
    db.session.add(resume)
    db.session.flush()

    for sname in parsed["matched_skills"]:
        sk = skill_by_lower.get(sname.lower())
        if sk:
            db.session.add(ExtractedSkill(resume_id=resume.id, skill_id=sk.id))

    db.session.commit()
    flash(f"Uploaded '{safe_name}' and detected {len(parsed['matched_skills'])} skills.", "success")
    return redirect(url_for("candidate.dashboard"))


@candidate_bp.route("/apply/<int:job_id>", methods=["POST"])
@role_required("candidate")
def apply_job(job_id):
    cand = current_user.candidate
    job = Job.query.filter_by(id=job_id, status="open").first_or_404()
    latest_resume = Resume.query.filter_by(candidate_id=cand.id).order_by(Resume.uploaded_at.desc()).first()

    if not latest_resume:
        flash("Please upload a resume before applying to jobs.", "warning")
        return redirect(url_for("candidate.dashboard"))

    if Application.query.filter_by(candidate_id=cand.id, job_id=job.id).first():
        flash("You have already applied to this position.", "info")
        return redirect(url_for("candidate.dashboard"))

    matched_skills = [es.skill.name for es in latest_resume.extracted_skills]
    scores = score_candidate_for_job(
        resume_text=latest_resume.extracted_text or "",
        matched_skills=matched_skills,
        experience_years=float(cand.experience_years or 0),
        job=job,
    )
    app_status = (
        "shortlisted" if scores["recommendation_status"] == "shortlisted"
        else "under_review" if scores["recommendation_status"] == "consider"
        else "applied"
    )

    application = Application(
        candidate_id=cand.id,
        job_id=job.id,
        resume_id=latest_resume.id,
        status=app_status,
        keyword_match_score=scores["overall_score"],
    )
    db.session.add(application)

    from app.models import ResumeAnalysis
    db.session.add(
        ResumeAnalysis(
            resume_id=latest_resume.id,
            job_id=job.id,
            strengths=scores["strengths"],
            missing_skills=scores["missing_skills"],
            suggestions={"tips": scores["suggestions"], "scores": {
                "overall": scores["overall_score"],
                "technical": scores["technical_score"],
                "communication": scores["communication_score"],
                "experience": scores["experience_score"],
                "problem_solving": scores["problem_solving_score"],
                "customer_focus": scores["customer_focus_score"],
                "recommendation": scores["recommendation_status"],
            }},
            summary=scores["summary"],
            model_name=scores["model_name"],
        )
    )
    db.session.commit()
    flash(f"Applied to {job.title}! AI Match Score: {scores['overall_score']:.0f}%.", "success")
    return redirect(url_for("candidate.dashboard"))
