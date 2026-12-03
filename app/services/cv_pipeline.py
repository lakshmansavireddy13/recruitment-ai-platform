import os
import secrets
import uuid

from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import (
    Application, Candidate, ExtractedSkill, Resume, ResumeAnalysis, Skill, User,
)
from app.services.cv_parser import extract_text_from_file, parse_resume_text
from app.services.scoring_engine import score_candidate_for_job

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def is_allowed_file(filename: str) -> bool:
    _, ext = os.path.splitext((filename or "").lower())
    return ext in ALLOWED_EXTENSIONS


def ingest_resume_for_job(
    *,
    job,
    upload_folder: str,
    file_storage=None,
    raw_text: str | None = None,
    original_filename: str = "resume.txt",
    candidate: Candidate | None = None,
    location_override: str | None = None,
    experience_override: float | None = None,
    recruiter_settings=None,
):
    """Parse, store, and AI-score a CV for `job` and persist all linked DB records."""
    os.makedirs(upload_folder, exist_ok=True)
    safe_name = secure_filename(original_filename or "resume.txt") or "resume.txt"
    stored_filename = f"{uuid.uuid4().hex}_{safe_name}"
    dest_path = os.path.join(upload_folder, stored_filename)

    if file_storage is not None:
        file_storage.save(dest_path)
        file_size = os.path.getsize(dest_path)
        extracted_text = extract_text_from_file(dest_path)
    else:
        extracted_text = (raw_text or "").strip()
        with open(dest_path, "w", encoding="utf-8") as f:
            f.write(extracted_text)
        file_size = os.path.getsize(dest_path)

    all_skills = Skill.query.all()
    skill_by_lower = {s.name.lower(): s for s in all_skills}
    parsed = parse_resume_text(extracted_text, [s.name for s in all_skills], fallback_filename=safe_name)

    if candidate is None:
        email = parsed["parsed_email"] or f"cand.{uuid.uuid4().hex[:8]}@talentrank.demo"
        existing_user = User.query.filter_by(email=email).first()
        if existing_user and existing_user.candidate:
            candidate = existing_user.candidate
        else:
            if existing_user:
                email = f"cand.{uuid.uuid4().hex[:8]}@talentrank.demo"
            user = User(email=email, role="candidate", is_active=True)
            user.set_password(secrets.token_urlsafe(16))
            db.session.add(user)
            db.session.flush()

            candidate = Candidate(
                user_id=user.id,
                full_name=parsed["parsed_name"],
                phone=parsed["parsed_phone"],
                location=location_override or parsed["location"],
                headline=job.title,
                experience_years=experience_override if experience_override is not None else parsed["experience_years"],
            )
            db.session.add(candidate)
            db.session.flush()
    else:
        if location_override:
            candidate.location = location_override
        elif not candidate.location:
            candidate.location = parsed["location"]
        if experience_override is not None:
            candidate.experience_years = experience_override
        elif not candidate.experience_years:
            candidate.experience_years = parsed["experience_years"]
        if not candidate.headline:
            candidate.headline = job.title

    resume = Resume(
        candidate_id=candidate.id,
        original_filename=safe_name,
        stored_filename=stored_filename,
        file_size_bytes=file_size,
        extracted_text=extracted_text,
        parsed_name=parsed["parsed_name"],
        parsed_email=parsed["parsed_email"] or candidate.user.email,
        parsed_phone=parsed["parsed_phone"],
        education_text=parsed["education_text"],
        experience_text=parsed["experience_text"],
    )
    db.session.add(resume)
    db.session.flush()

    for skill_name in parsed["matched_skills"]:
        skill_obj = skill_by_lower.get(skill_name.lower())
        if skill_obj:
            db.session.add(ExtractedSkill(resume_id=resume.id, skill_id=skill_obj.id))

    scores = score_candidate_for_job(
        resume_text=extracted_text,
        matched_skills=parsed["matched_skills"],
        experience_years=float(candidate.experience_years or 0),
        job=job,
        settings=recruiter_settings,
    )

    app_status = (
        "shortlisted" if scores["recommendation_status"] == "shortlisted"
        else "under_review" if scores["recommendation_status"] == "consider"
        else "rejected"
    )

    existing_app = Application.query.filter_by(candidate_id=candidate.id, job_id=job.id).first()
    if existing_app:
        existing_app.resume_id = resume.id
        existing_app.keyword_match_score = scores["overall_score"]
        existing_app.status = app_status
        application = existing_app
    else:
        application = Application(
            candidate_id=candidate.id,
            job_id=job.id,
            resume_id=resume.id,
            status=app_status,
            keyword_match_score=scores["overall_score"],
        )
        db.session.add(application)
        db.session.flush()

    analysis = ResumeAnalysis(
        resume_id=resume.id,
        job_id=job.id,
        strengths=scores["strengths"],
        missing_skills=scores["missing_skills"],
        suggestions={
            "tips": scores["suggestions"],
            "scores": {
                "overall": scores["overall_score"],
                "technical": scores["technical_score"],
                "communication": scores["communication_score"],
                "experience": scores["experience_score"],
                "problem_solving": scores["problem_solving_score"],
                "customer_focus": scores["customer_focus_score"],
                "recommendation": scores["recommendation_status"],
            },
        },
        summary=scores["summary"],
        model_name=scores["model_name"],
    )
    db.session.add(analysis)
    db.session.commit()
    return application, analysis
