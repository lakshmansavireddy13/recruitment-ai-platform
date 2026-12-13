from datetime import datetime, timedelta

from app.models import Application, Job, Skill
from app.services.storage import load_recruiter_settings


def _get_analysis_scores(app_row: Application) -> dict:
    """Extract 5-category scores from the latest ResumeAnalysis or derive safe fallbacks."""
    analyses = [a for a in app_row.resume.analyses if a.job_id == app_row.job_id]
    if not analyses:
        analyses = app_row.resume.analyses
    latest = analyses[-1] if analyses else None
    scores = latest.scores if latest else {}
    overall = float(scores.get("overall", app_row.keyword_match_score or 0))
    return {
        "analysis": latest,
        "overall": round(overall),
        "technical": round(float(scores.get("technical", overall))),
        "communication": round(float(scores.get("communication", max(overall - 4, 30)))),
        "experience": round(float(scores.get("experience", max(overall - 2, 30)))),
        "problem_solving": round(float(scores.get("problem_solving", max(overall - 6, 30)))),
        "customer_focus": round(float(scores.get("customer_focus", max(overall - 8, 30)))),
    }


def _initials(name: str) -> str:
    parts = [p for p in (name or "").split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    if parts:
        return parts[0][:2].upper()
    return "CA"


def build_recruiter_dashboard_data(recruiter, args, upload_folder: str) -> dict:
    """Build filtered candidate rankings, KPIs, filter options, and chart datasets."""
    settings = load_recruiter_settings(upload_folder, recruiter.id)
    jobs = Job.query.filter_by(recruiter_id=recruiter.id).order_by(Job.created_at.desc()).all()
    job_ids = [j.id for j in jobs]

    all_apps = (
        Application.query.filter(Application.job_id.in_(job_ids)).all()
        if job_ids else []
    )

    # Filter options from all recruiter applications
    distinct_locations = sorted({
        (a.candidate.location or "").strip()
        for a in all_apps
        if (a.candidate.location or "").strip()
    })
    all_skills = [s.name for s in Skill.query.order_by(Skill.name).all()]

    # Query params
    selected_job_id = args.get("job_id", type=int)
    selected_exp = (args.get("experience") or "").strip()
    selected_location = (args.get("location") or "").strip()
    selected_skills = [s.strip() for s in args.getlist("skills") if s.strip()]
    date_from_str = (args.get("date_from") or "").strip()
    date_to_str = (args.get("date_to") or "").strip()
    search_q = (args.get("q") or "").strip().lower()

    date_from = None
    date_to = None
    try:
        if date_from_str:
            date_from = datetime.strptime(date_from_str, "%Y-%m-%d")
    except ValueError:
        date_from_str = ""
    try:
        if date_to_str:
            date_to = datetime.strptime(date_to_str, "%Y-%m-%d") + timedelta(days=1)
    except ValueError:
        date_to_str = ""

    filtered_items = []
    for app_row in all_apps:
        if selected_job_id and app_row.job_id != selected_job_id:
            continue

        exp = float(app_row.candidate.experience_years or 0)
        if selected_exp == "0-2" and not (0 <= exp <= 2):
            continue
        if selected_exp == "3-5" and not (2.5 <= exp <= 5.5):
            continue
        if selected_exp == "5+" and exp < 5:
            continue

        loc = (app_row.candidate.location or "").strip()
        if selected_location and loc.lower() != selected_location.lower():
            continue

        cand_skills = [es.skill.name for es in app_row.resume.extracted_skills]
        cand_skills_lower = {s.lower() for s in cand_skills}
        if selected_skills and not all(req.lower() in cand_skills_lower for req in selected_skills):
            continue

        if date_from and app_row.applied_at and app_row.applied_at < date_from:
            continue
        if date_to and app_row.applied_at and app_row.applied_at >= date_to:
            continue

        if search_q:
            haystack = " ".join([
                app_row.candidate.full_name or "",
                app_row.candidate.location or "",
                app_row.job.title or "",
                " ".join(cand_skills),
            ]).lower()
            if search_q not in haystack:
                continue

        sc = _get_analysis_scores(app_row)
        filtered_items.append({
            "application": app_row,
            "application_id": app_row.id,
            "candidate": app_row.candidate,
            "candidate_name": app_row.candidate.full_name,
            "initials": _initials(app_row.candidate.full_name),
            "job_title": app_row.job.title,
            "experience_years": exp,
            "location": loc or "Remote",
            "status": app_row.status,
            "skills": cand_skills,
            "overall_score": sc["overall"],
            "technical_score": sc["technical"],
            "communication_score": sc["communication"],
            "experience_score": sc["experience"],
            "problem_solving_score": sc["problem_solving"],
            "customer_focus_score": sc["customer_focus"],
            "analysis": sc["analysis"],
            "applied_at": app_row.applied_at,
        })

    filtered_items.sort(key=lambda x: (x["overall_score"], x["experience_years"]), reverse=True)
    for idx, item in enumerate(filtered_items, start=1):
        item["rank"] = idx

    total_count = len(filtered_items)
    scores_list = [i["overall_score"] for i in filtered_items]
    highest_score = max(scores_list) if scores_list else 0
    avg_score = round(sum(scores_list) / total_count) if total_count else 0
    recommended_count = sum(
        1 for i in filtered_items
        if i["status"] != "rejected"
        and (i["status"] == "shortlisted" or i["overall_score"] >= settings.shortlist_threshold)
    )

    # Chart 1: Match Score Distribution
    buckets = [0, 0, 0, 0, 0]
    for s in scores_list:
        if s <= 20:
            buckets[0] += 1
        elif s <= 40:
            buckets[1] += 1
        elif s <= 60:
            buckets[2] += 1
        elif s <= 80:
            buckets[3] += 1
        else:
            buckets[4] += 1

    # Chart 2: Average Score per Category
    if total_count:
        cat_avgs = [
            round(sum(i["technical_score"] for i in filtered_items) / total_count),
            round(sum(i["communication_score"] for i in filtered_items) / total_count),
            round(sum(i["experience_score"] for i in filtered_items) / total_count),
            round(sum(i["problem_solving_score"] for i in filtered_items) / total_count),
            round(sum(i["customer_focus_score"] for i in filtered_items) / total_count),
        ]
    else:
        cat_avgs = [0, 0, 0, 0, 0]

    # Chart 3: Candidate Status Donut
    shortlisted_cnt = sum(1 for i in filtered_items if i["status"] == "shortlisted")
    consider_cnt = sum(1 for i in filtered_items if i["status"] in ("applied", "under_review"))
    not_suitable_cnt = sum(1 for i in filtered_items if i["status"] == "rejected")

    selected_job = next((j for j in jobs if j.id == selected_job_id), None)
    subtitle_position = selected_job.title if selected_job else "All Open Positions"

    return {
        "jobs": jobs,
        "selected_job_id": selected_job_id,
        "subtitle_position": subtitle_position,
        "distinct_locations": distinct_locations,
        "all_skills": all_skills,
        "filters": {
            "job_id": selected_job_id or "",
            "experience": selected_exp,
            "location": selected_location,
            "skills": selected_skills,
            "date_from": date_from_str,
            "date_to": date_to_str,
            "q": args.get("q") or "",
        },
        "kpis": {
            "total": total_count,
            "highest": highest_score,
            "average": avg_score,
            "recommended": recommended_count,
        },
        "candidates": filtered_items,
        "charts": {
            "distribution": buckets,
            "category_labels": [
                "Technical Skills", "Communication", "Experience", "Problem Solving", "Customer Focus"
            ],
            "category_averages": cat_avgs,
            "status_counts": [shortlisted_cnt, consider_cnt, not_suitable_cnt],
            "total": total_count,
        },
        "settings": settings,
    }
