import csv
import io

from flask import (
    Blueprint, Response, current_app, flash, jsonify, redirect, render_template,
    request, url_for,
)
from flask_login import current_user

from app.extensions import db
from app.models import Application, InterviewQuestion, Job, JobSkill, ResumeAnalysis, Skill
from app.services.cv_pipeline import ingest_resume_for_job, is_allowed_file
from app.services.dashboard_service import build_recruiter_dashboard_data
from app.services.rag_engine import generate_chat_response, search_candidate_chunks
from app.services.scoring_engine import generate_interview_questions_for_candidate
from app.services.seed_demo import seed_recruiter_demo_data
from app.services.storage import (
    RecruiterSettingsData, append_chat_message, clear_chat_history,
    load_chat_history, load_recruiter_settings, save_recruiter_settings,
)
from app.utils.decorators import role_required

recruiter_bp = Blueprint("recruiter", __name__, url_prefix="/recruiter")


def _recruiter_notifications(recruiter):
    job_ids = [j.id for j in recruiter.jobs]
    if not job_ids:
        return []
    recent_apps = (
        Application.query.filter(Application.job_id.in_(job_ids))
        .order_by(Application.applied_at.desc())
        .limit(4)
        .all()
    )
    return [
        {
            "id": a.id,
            "title": f"{a.candidate.full_name} analyzed",
            "subtitle": f"{a.job.title} • {round(float(a.keyword_match_score or 0))}% match",
        }
        for a in recent_apps
    ]


@recruiter_bp.app_context_processor
def inject_shell_context():
    if current_user.is_authenticated and current_user.role == "recruiter" and current_user.recruiter:
        notifs = _recruiter_notifications(current_user.recruiter)
        return {"shell_notifications": notifs, "shell_notif_count": len(notifs)}
    return {"shell_notifications": [], "shell_notif_count": 0}


@recruiter_bp.route("/dashboard")
@recruiter_bp.route("/results")
@role_required("recruiter")
def dashboard():
    recruiter = current_user.recruiter
    data = build_recruiter_dashboard_data(recruiter, request.args, current_app.config["UPLOAD_FOLDER"])
    active_page = "results" if request.path.endswith("/results") else "dashboard"
    return render_template("recruiter/dashboard.html", active_page=active_page, **data)


@recruiter_bp.route("/seed-demo", methods=["POST"])
@role_required("recruiter")
def seed_demo():
    stats = seed_recruiter_demo_data(current_user.recruiter, current_app.config["UPLOAD_FOLDER"])
    if stats["candidates_created"] > 0:
        flash(
            f"Loaded {stats['jobs_created']} sample jobs and {stats['candidates_created']} analyzed candidates.",
            "success",
        )
    else:
        flash("Sample jobs and candidates are already present in your workspace.", "info")
    return redirect(url_for("recruiter.dashboard"))


@recruiter_bp.route("/upload", methods=["GET", "POST"])
@role_required("recruiter")
def upload_cv():
    recruiter = current_user.recruiter
    jobs = Job.query.filter_by(recruiter_id=recruiter.id).order_by(Job.created_at.desc()).all()
    settings = load_recruiter_settings(current_app.config["UPLOAD_FOLDER"], recruiter.id)

    if request.method == "POST":
        job_id = request.form.get("job_id", type=int)
        job = Job.query.filter_by(id=job_id, recruiter_id=recruiter.id).first() if job_id else None
        if not job:
            flash("Please select a valid target job position first.", "danger")
            return redirect(url_for("recruiter.upload_cv"))

        files = request.files.getlist("cv_files")
        valid_files = [f for f in files if f and f.filename]
        if not valid_files:
            flash("Please choose at least one PDF, DOCX, or TXT CV file.", "warning")
            return redirect(url_for("recruiter.upload_cv"))

        processed = 0
        skipped = []
        for f in valid_files:
            if not is_allowed_file(f.filename):
                skipped.append(f.filename)
                continue
            try:
                ingest_resume_for_job(
                    job=job,
                    upload_folder=current_app.config["UPLOAD_FOLDER"],
                    file_storage=f,
                    original_filename=f.filename,
                    recruiter_settings=settings,
                )
                processed += 1
            except Exception:
                db.session.rollback()
                skipped.append(f.filename)

        if processed:
            flash(f"Successfully parsed and AI-scored {processed} CV(s) for {job.title}.", "success")
        if skipped:
            flash(f"Skipped unsupported/unreadable file(s): {', '.join(skipped)}", "warning")
        return redirect(url_for("recruiter.dashboard", job_id=job.id))

    return render_template("recruiter/upload.html", active_page="upload", jobs=jobs)


@recruiter_bp.route("/candidates/<int:application_id>")
@role_required("recruiter")
def candidate_detail(application_id):
    recruiter = current_user.recruiter
    application = Application.query.get_or_404(application_id)
    if application.job.recruiter_id != recruiter.id:
        flash("You do not have access to this candidate.", "danger")
        return redirect(url_for("recruiter.dashboard"))

    analyses = [a for a in application.resume.analyses if a.job_id == application.job_id]
    analysis = analyses[-1] if analyses else (application.resume.analyses[-1] if application.resume.analyses else None)
    scores = analysis.scores if analysis else {}
    questions = (
        InterviewQuestion.query.filter_by(job_id=application.job_id, candidate_id=application.candidate_id)
        .order_by(InterviewQuestion.id.desc())
        .all()
    )
    skills = [es.skill.name for es in application.resume.extracted_skills]

    return render_template(
        "recruiter/candidate_detail.html",
        active_page="results",
        application=application,
        analysis=analysis,
        scores=scores,
        skills=skills,
        questions=questions,
    )


STATUS_LABELS = {
    "applied": "Pending Review",
    "under_review": "Consider",
    "shortlisted": "Shortlisted",
    "rejected": "Not Suitable",
}


@recruiter_bp.route("/candidates/<int:application_id>/status", methods=["POST"])
@role_required("recruiter")
def update_candidate_status(application_id):
    """Save or clear a recruiter hiring decision and notes for an application."""
    application = Application.query.get_or_404(application_id)
    if application.job.recruiter_id != current_user.recruiter.id:
        return redirect(url_for("recruiter.dashboard"))

    action = (request.form.get("action") or "").strip()
    if action == "clear":
        application.status = "applied"
        application.recruiter_notes = ""
        db.session.commit()
        flash(f"Cleared hiring decision for {application.candidate.full_name} (Pending Review).", "info")
    else:
        new_status = request.form.get("status")
        if new_status in STATUS_LABELS:
            application.status = new_status
        notes = request.form.get("recruiter_notes")
        if notes is not None:
            application.recruiter_notes = notes.strip()
        db.session.commit()
        label = STATUS_LABELS.get(application.status, application.status)
        flash(f"Decision saved for {application.candidate.full_name}: {label}.", "success")

    next_url = request.form.get("next") or url_for("recruiter.candidate_detail", application_id=application.id)
    return redirect(next_url)


@recruiter_bp.route("/candidates/<int:application_id>/delete", methods=["POST"])
@role_required("recruiter")
def delete_candidate_application(application_id):
    """Remove a candidate application and its job-specific analysis from recruiter screening."""
    application = Application.query.get_or_404(application_id)
    if application.job.recruiter_id != current_user.recruiter.id:
        return redirect(url_for("recruiter.dashboard"))

    candidate_name = application.candidate.full_name
    InterviewQuestion.query.filter_by(
        job_id=application.job_id, candidate_id=application.candidate_id
    ).delete()
    ResumeAnalysis.query.filter_by(
        resume_id=application.resume_id, job_id=application.job_id
    ).delete()
    db.session.delete(application)
    db.session.commit()

    flash(f"Removed {candidate_name} from screening.", "info")
    next_url = request.form.get("next") or url_for("recruiter.dashboard")
    return redirect(next_url)


@recruiter_bp.route("/candidates/<int:application_id>/questions", methods=["POST"])
@role_required("recruiter")
def generate_questions(application_id):
    application = Application.query.get_or_404(application_id)
    if application.job.recruiter_id != current_user.recruiter.id:
        return redirect(url_for("recruiter.dashboard"))

    analyses = [a for a in application.resume.analyses if a.job_id == application.job_id]
    analysis = analyses[-1] if analyses else None
    pairs = generate_interview_questions_for_candidate(application.job, application.candidate, analysis)

    InterviewQuestion.query.filter_by(
        job_id=application.job_id, candidate_id=application.candidate_id
    ).delete()
    for diff, q_text in pairs:
        db.session.add(
            InterviewQuestion(
                job_id=application.job_id,
                candidate_id=application.candidate_id,
                difficulty=diff,
                question_text=q_text,
            )
        )
    db.session.commit()
    flash("Generated tailored interview questions.", "success")
    return redirect(url_for("recruiter.candidate_detail", application_id=application.id))


@recruiter_bp.route("/export")
@role_required("recruiter")
def export_csv():
    data = build_recruiter_dashboard_data(
        current_user.recruiter, request.args, current_app.config["UPLOAD_FOLDER"]
    )
    candidates = data["candidates"]
    top_n = request.args.get("top", type=int)
    if top_n:
        candidates = candidates[:top_n]

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Rank", "Candidate Name", "Email", "Position", "Experience (Years)",
        "Location", "Match Score (%)", "Technical (%)", "Communication (%)",
        "Experience (%)", "Problem Solving (%)", "Customer Focus (%)", "Status", "Skills",
    ])
    for item in candidates:
        writer.writerow([
            item["rank"],
            item["candidate_name"],
            item["candidate"].user.email,
            item["job_title"],
            f"{item['experience_years']:.1f}",
            item["location"],
            item["overall_score"],
            item["technical_score"],
            item["communication_score"],
            item["experience_score"],
            item["problem_solving_score"],
            item["customer_focus_score"],
            item["status"],
            ", ".join(item["skills"]),
        ])

    filename = f"talentrank_top_{top_n}.csv" if top_n else "talentrank_candidates.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@recruiter_bp.route("/jobs", methods=["GET", "POST"])
@role_required("recruiter")
def jobs():
    recruiter = current_user.recruiter
    all_skills = Skill.query.order_by(Skill.name).all()

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        location = (request.form.get("location") or "").strip() or "Remote"
        job_type = request.form.get("job_type") or "full_time"
        min_exp = request.form.get("min_experience", type=float) or 0.0
        max_exp = request.form.get("max_experience", type=float)
        selected_skill_ids = request.form.getlist("skill_ids", type=int)

        if not title or not description:
            flash("Job title and description are required.", "danger")
        else:
            if max_exp is not None and max_exp < min_exp:
                max_exp = min_exp
            job = Job(
                recruiter_id=recruiter.id,
                title=title,
                description=description,
                location=location,
                job_type=job_type if job_type in ("full_time", "part_time", "internship", "contract") else "full_time",
                min_experience=min_exp,
                max_experience=max_exp,
                status="open",
            )
            db.session.add(job)
            db.session.flush()
            for sid in selected_skill_ids:
                db.session.add(JobSkill(job_id=job.id, skill_id=sid, is_required=True))
            db.session.commit()
            flash(f"Created job posting: {job.title}", "success")
            return redirect(url_for("recruiter.jobs"))

    recruiter_jobs = Job.query.filter_by(recruiter_id=recruiter.id).order_by(Job.created_at.desc()).all()
    return render_template("recruiter/jobs.html", active_page="jobs", jobs=recruiter_jobs, all_skills=all_skills)


@recruiter_bp.route("/jobs/<int:job_id>/status", methods=["POST"])
@role_required("recruiter")
def toggle_job_status(job_id):
    job = Job.query.filter_by(id=job_id, recruiter_id=current_user.recruiter.id).first_or_404()
    job.status = "closed" if job.status == "open" else "open"
    db.session.commit()
    flash(f"Updated '{job.title}' status to {job.status}.", "info")
    return redirect(url_for("recruiter.jobs"))


@recruiter_bp.route("/ai-chat", methods=["GET"])
@role_required("recruiter")
def ai_chat():
    recruiter = current_user.recruiter
    jobs = Job.query.filter_by(recruiter_id=recruiter.id).order_by(Job.created_at.desc()).all()
    history = load_chat_history(current_app.config["UPLOAD_FOLDER"], current_user.id)

    job_skills_map = {}
    all_job_skills = []
    for j in jobs:
        j_skills = [js.skill.name for js in j.job_skills]
        job_skills_map[str(j.id)] = j_skills[:3]
        for s in j_skills:
            if s not in all_job_skills:
                all_job_skills.append(s)

    return render_template(
        "recruiter/ai_chat.html",
        active_page="ai_chat",
        jobs=jobs,
        history=history,
        job_skills_map=job_skills_map,
        default_skills=all_job_skills[:2],
    )


@recruiter_bp.route("/api/ai-chat", methods=["POST"])
@role_required("recruiter")
def api_ai_chat():
    payload = request.get_json(silent=True) or {}
    message = (payload.get("message") or "").strip()
    job_id = payload.get("job_id")
    if not message:
        return jsonify({"error": "Message is required."}), 400

    recruiter = current_user.recruiter
    jobs = Job.query.filter_by(recruiter_id=recruiter.id).all()
    job_ids = [j.id for j in jobs]
    target_title = "All Positions"

    if job_id:
        try:
            jid = int(job_id)
            if jid in job_ids:
                job_ids = [jid]
                target_job = next((j for j in jobs if j.id == jid), None)
                if target_job:
                    target_title = target_job.title
        except (TypeError, ValueError):
            pass

    apps = Application.query.filter(Application.job_id.in_(job_ids)).all() if job_ids else []
    answer, sources, model_used = generate_chat_response(message, apps, target_title)

    folder = current_app.config["UPLOAD_FOLDER"]
    append_chat_message(folder, current_user.id, "user", message, job_title=target_title)
    append_chat_message(folder, current_user.id, "assistant", answer, sources=sources, job_title=target_title)

    return jsonify({"answer": answer, "sources": sources, "model": model_used})


@recruiter_bp.route("/ai-chat/clear", methods=["POST"])
@role_required("recruiter")
def clear_ai_chat():
    clear_chat_history(current_app.config["UPLOAD_FOLDER"], current_user.id)
    flash("AI Chat history cleared.", "info")
    return redirect(url_for("recruiter.ai_chat"))


@recruiter_bp.route("/rag-search", methods=["GET"])
@role_required("recruiter")
def rag_search():
    recruiter = current_user.recruiter
    jobs = Job.query.filter_by(recruiter_id=recruiter.id).order_by(Job.created_at.desc()).all()
    query = (request.args.get("q") or "").strip()
    selected_job_id = request.args.get("job_id", type=int)

    job_ids = [j.id for j in jobs]
    if selected_job_id and selected_job_id in job_ids:
        job_ids = [selected_job_id]

    results = []
    if query and job_ids:
        apps = Application.query.filter(Application.job_id.in_(job_ids)).all()
        results = search_candidate_chunks(query, apps, top_k=10)

    return render_template(
        "recruiter/rag_search.html",
        active_page="rag_search",
        jobs=jobs,
        query=query,
        selected_job_id=selected_job_id,
        results=results,
    )


@recruiter_bp.route("/account", methods=["GET", "POST"])
@role_required("recruiter")
def account():
    recruiter = current_user.recruiter
    if request.method == "POST":
        recruiter.full_name = (request.form.get("full_name") or recruiter.full_name).strip()
        recruiter.company_name = (request.form.get("company_name") or recruiter.company_name).strip()
        recruiter.designation = (request.form.get("designation") or "").strip()
        recruiter.phone = (request.form.get("phone") or "").strip()
        db.session.commit()
        flash("Account profile saved.", "success")
        return redirect(url_for("recruiter.account"))

    return render_template("recruiter/account.html", active_page="account", recruiter=recruiter)


@recruiter_bp.route("/settings", methods=["GET", "POST"])
@role_required("recruiter")
def settings():
    recruiter = current_user.recruiter
    folder = current_app.config["UPLOAD_FOLDER"]
    current = load_recruiter_settings(folder, recruiter.id)

    if request.method == "POST":
        updated = RecruiterSettingsData(
            shortlist_threshold=max(50, min(95, request.form.get("shortlist_threshold", type=int) or 75)),
            consider_threshold=max(20, min(74, request.form.get("consider_threshold", type=int) or 50)),
            weight_technical=max(0, request.form.get("weight_technical", type=int) or 35),
            weight_communication=max(0, request.form.get("weight_communication", type=int) or 25),
            weight_experience=max(0, request.form.get("weight_experience", type=int) or 20),
            weight_problem_solving=max(0, request.form.get("weight_problem_solving", type=int) or 10),
            weight_customer_focus=max(0, request.form.get("weight_customer_focus", type=int) or 10),
        )
        save_recruiter_settings(folder, recruiter.id, updated)
        flash("Scoring weights & threshold settings saved.", "success")
        return redirect(url_for("recruiter.settings"))

    return render_template("recruiter/settings.html", active_page="settings", settings=current)


@recruiter_bp.route("/scoring-guide")
@role_required("recruiter")
def scoring_guide():
    settings = load_recruiter_settings(current_app.config["UPLOAD_FOLDER"], current_user.recruiter.id)
    return render_template("recruiter/scoring_guide.html", active_page="scoring_guide", settings=settings)
