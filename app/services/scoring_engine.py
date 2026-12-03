import json
import re

from app.services.rag_engine import call_optional_llm, tfidf_cosine_scores

COMMUNICATION_KEYWORDS = {
    "communication", "english", "presentation", "stakeholder", "negotiation",
    "writing", "verbal", "interpersonal", "collaboration", "empathy", "client",
    "support", "coaching", "mentoring", "bilingual", "public speaking",
}
PROBLEM_SOLVING_KEYWORDS = {
    "problem solving", "troubleshooting", "root cause", "debug", "analytics",
    "optimization", "escalations", "resolution", "conflict resolution",
    "critical thinking", "incident", "architecture", "algorithm", "testing",
}
CUSTOMER_FOCUS_KEYWORDS = {
    "customer", "client", "csat", "nps", "sla", "crm", "zendesk", "salesforce",
    "live chat", "ticketing", "retention", "onboarding", "service", "satisfaction",
    "ux", "user experience", "stakeholder",
}


def _keyword_density_score(text_lower: str, keywords: set[str], baseline: float = 48.0) -> float:
    hits = sum(1 for kw in keywords if kw in text_lower)
    score = baseline + min(hits * 9.5, 48.0)
    return round(min(98.0, max(30.0, score)), 1)


def score_candidate_for_job(
    resume_text: str,
    matched_skills: list[str],
    experience_years: float,
    job,
    settings=None,
) -> dict:
    """Compute 5-category scores, overall weighted score, and structured AI insights."""
    text_lower = (resume_text or "").lower()
    job_skills = [js.skill.name for js in job.job_skills]
    required_skills = [js.skill.name for js in job.job_skills if js.is_required] or job_skills

    matched_lower = {s.lower() for s in matched_skills}
    req_matched = [s for s in required_skills if s.lower() in matched_lower]
    missing_skills = [s for s in required_skills if s.lower() not in matched_lower]

    # 1. Technical / Role Skills Score (skill overlap + TF-IDF job description similarity)
    if required_skills:
        skill_ratio = len(req_matched) / len(required_skills)
    else:
        skill_ratio = min(1.0, len(matched_skills) / 6.0)

    jd_text = f"{job.title} {job.description} {' '.join(job_skills)}"
    sim = tfidf_cosine_scores(jd_text, [resume_text or ""])[0]
    technical_score = round(min(98.0, max(28.0, 34.0 + skill_ratio * 46.0 + sim * 32.0)), 1)

    # 2. Communication Score
    communication_score = _keyword_density_score(text_lower, COMMUNICATION_KEYWORDS, baseline=46.0)
    if "communication" in matched_lower or "english" in matched_lower:
        communication_score = min(97.0, round(communication_score + 8.0, 1))

    # 3. Experience Score (compared against job.min_experience & max_experience)
    min_exp = float(job.min_experience or 0)
    max_exp = float(job.max_experience or (min_exp + 4))
    exp = float(experience_years or 0)
    if exp >= min_exp:
        span = max(max_exp - min_exp, 1.0)
        bonus = min(1.0, (exp - min_exp) / span) * 18.0
        experience_score = round(min(97.0, 74.0 + bonus), 1)
    else:
        ratio = exp / max(min_exp, 1.0)
        experience_score = round(max(30.0, 35.0 + ratio * 38.0), 1)

    # 4. Problem Solving Score
    problem_solving_score = _keyword_density_score(text_lower, PROBLEM_SOLVING_KEYWORDS, baseline=45.0)
    if "problem solving" in matched_lower:
        problem_solving_score = min(96.0, round(problem_solving_score + 8.0, 1))

    # 5. Customer Focus Score
    customer_focus_score = _keyword_density_score(text_lower, CUSTOMER_FOCUS_KEYWORDS, baseline=44.0)
    if "customer focus" in matched_lower or "crm" in matched_lower:
        customer_focus_score = min(96.0, round(customer_focus_score + 8.0, 1))

    # Weighted Overall Score
    w_tech = getattr(settings, "weight_technical", 35)
    w_comm = getattr(settings, "weight_communication", 25)
    w_exp = getattr(settings, "weight_experience", 20)
    w_prob = getattr(settings, "weight_problem_solving", 10)
    w_cust = getattr(settings, "weight_customer_focus", 10)
    w_total = max(w_tech + w_comm + w_exp + w_prob + w_cust, 1)

    overall_score = round(
        (
            technical_score * w_tech
            + communication_score * w_comm
            + experience_score * w_exp
            + problem_solving_score * w_prob
            + customer_focus_score * w_cust
        ) / w_total,
        1,
    )

    shortlist_thresh = getattr(settings, "shortlist_threshold", 75)
    consider_thresh = getattr(settings, "consider_threshold", 50)
    if overall_score >= shortlist_thresh:
        recommendation_status = "shortlisted"
    elif overall_score >= consider_thresh:
        recommendation_status = "consider"
    else:
        recommendation_status = "not_suitable"

    strengths = []
    if req_matched:
        strengths.append(f"Matched key job skills: {', '.join(req_matched[:5])}")
    if exp >= min_exp:
        strengths.append(f"Meets experience target with {exp:.1f} years in relevant roles")
    if communication_score >= 70:
        strengths.append("Strong communication & stakeholder collaboration indicators")
    if not strengths:
        strengths.append("Relevant foundational background detected in CV")

    suggestions = []
    if missing_skills:
        suggestions.append(f"Probe proficiency in unverified skills: {', '.join(missing_skills[:4])}")
    if exp < min_exp:
        suggestions.append(f"Assess hands-on depth against the {min_exp:.1f}+ year target")
    if not suggestions:
        suggestions.append("Prioritize for technical/behavioral interview round")

    summary = (
        f"Candidate scored {overall_score:.0f}% overall for {job.title} "
        f"(Technical {technical_score:.0f}%, Communication {communication_score:.0f}%, "
        f"Experience {experience_score:.0f}%). "
        f"{'Recommended for shortlist.' if recommendation_status == 'shortlisted' else 'Worth considering with targeted screening.' if recommendation_status == 'consider' else 'Lower alignment with core requirements.'}"
    )

    model_name = "talentrank-scorer-v1"

    # Optional LLM enrichment if API key is configured
    llm_prompt = (
        f"Job Title: {job.title}\nRequired Skills: {', '.join(required_skills)}\n"
        f"Matched Skills: {', '.join(matched_skills)}\nExperience: {exp} years\n"
        f"Computed Scores: Overall={overall_score}%, Technical={technical_score}%, "
        f"Communication={communication_score}%, Experience={experience_score}%.\n"
        f"Resume Excerpt:\n{(resume_text or '')[:1500]}\n\n"
        "Return strict JSON with keys: summary (1-2 sentences), strengths (list of 3 short strings), "
        "suggestions (list of 2 short strings)."
    )
    llm_raw, llm_model = call_optional_llm("You are an HR resume evaluator returning valid JSON only.", llm_prompt)
    if llm_raw:
        try:
            cleaned = re.sub(r"^```json\s*|\s*```$", "", llm_raw.strip(), flags=re.MULTILINE)
            parsed = json.loads(cleaned)
            if isinstance(parsed.get("summary"), str) and parsed["summary"].strip():
                summary = parsed["summary"].strip()
            if isinstance(parsed.get("strengths"), list) and parsed["strengths"]:
                strengths = [str(x) for x in parsed["strengths"][:4]]
            if isinstance(parsed.get("suggestions"), list) and parsed["suggestions"]:
                suggestions = [str(x) for x in parsed["suggestions"][:3]]
            model_name = llm_model
        except (json.JSONDecodeError, TypeError, ValueError):
            pass

    return {
        "overall_score": overall_score,
        "technical_score": technical_score,
        "communication_score": communication_score,
        "experience_score": experience_score,
        "problem_solving_score": problem_solving_score,
        "customer_focus_score": customer_focus_score,
        "recommendation_status": recommendation_status,
        "strengths": strengths,
        "missing_skills": missing_skills,
        "suggestions": suggestions,
        "summary": summary,
        "model_name": model_name,
    }


def generate_interview_questions_for_candidate(job, candidate, analysis) -> list[tuple[str, str]]:
    """Generate tailored beginner/intermediate/advanced interview questions."""
    missing = analysis.missing_skills or [] if analysis else []
    strengths_text = ", ".join(analysis.strengths or []) if analysis else ""
    skills_hint = ", ".join(missing[:2]) if missing else job.title

    questions = [
        (
            "beginner",
            f"Walk me through your {float(candidate.experience_years or 0):.1f} years of experience and what drew you to the {job.title} role.",
        ),
        (
            "intermediate",
            f"Describe a challenging situation where you applied {skills_hint} to resolve a high-priority issue. What metrics improved?",
        ),
        (
            "advanced",
            f"If hired as {job.title}, how would you design a scalable workflow to improve team quality and turnaround in your first 90 days?",
        ),
    ]

    llm_raw, _ = call_optional_llm(
        "Return strict JSON array of 3 objects with keys 'difficulty' (beginner|intermediate|advanced) and 'question'.",
        f"Job: {job.title}\nCandidate: {candidate.full_name} ({candidate.experience_years} yrs)\n"
        f"Missing Skills: {missing}\nStrengths: {strengths_text}",
    )
    if llm_raw:
        try:
            cleaned = re.sub(r"^```json\s*|\s*```$", "", llm_raw.strip(), flags=re.MULTILINE)
            parsed = json.loads(cleaned)
            if isinstance(parsed, list) and len(parsed) >= 3:
                out = []
                for item in parsed[:3]:
                    diff = item.get("difficulty", "intermediate")
                    if diff not in ("beginner", "intermediate", "advanced"):
                        diff = "intermediate"
                    q_txt = str(item.get("question", "")).strip()
                    if q_txt:
                        out.append((diff, q_txt))
                if out:
                    return out
        except (json.JSONDecodeError, TypeError, ValueError):
            pass

    return questions
