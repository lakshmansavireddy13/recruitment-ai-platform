from app.extensions import db
from app.models import Job, JobSkill, Recruiter, Skill, User
from app.services.cv_pipeline import ingest_resume_for_job
from app.services.storage import load_recruiter_settings

SAMPLE_JOBS = [
    {
        "title": "Customer Service Representative",
        "location": "Jakarta, Indonesia",
        "job_type": "full_time",
        "min_experience": 2.0,
        "max_experience": 5.0,
        "description": (
            "Handle multichannel customer inquiries via live chat, email, and Zendesk/Salesforce CRM. "
            "Maintain high CSAT and SLA resolution targets, resolve escalations with empathy, "
            "and collaborate with product teams on root cause fixes."
        ),
        "skills": ["Communication", "Problem Solving", "Customer Focus", "CRM", "Zendesk", "English", "Conflict Resolution"],
    },
    {
        "title": "Senior Python Backend Engineer",
        "location": "Singapore",
        "job_type": "full_time",
        "min_experience": 3.0,
        "max_experience": 7.0,
        "description": (
            "Design and scale Flask/FastAPI REST APIs, MySQL/PostgreSQL schemas, and Dockerized NLP/RAG microservices. "
            "Strong experience with automated testing, Linux, AWS, and cross-functional communication."
        ),
        "skills": ["Python", "Flask", "SQL", "MySQL", "REST API", "Docker", "AWS", "Testing", "Communication"],
    },
]

SAMPLE_RESUMES = [
    {
        "job_idx": 0,
        "filename": "Alya_Pratama_CV.txt",
        "location": "Jakarta, Indonesia",
        "experience": 4.2,
        "text": (
            "Alya Pratama\nEmail: alya.pratama@example.com\nPhone: +62 812-3456-7890\n"
            "Location: Jakarta, Indonesia\n\nSummary\n"
            "Customer Service Team Lead with 4.2 years experience in e-commerce CRM, Zendesk, Salesforce, "
            "live chat support, conflict resolution, and root cause troubleshooting. Achieved 96% CSAT and 98% SLA compliance.\n\n"
            "Skills\nCommunication, Problem Solving, Customer Focus, CRM, Zendesk, Salesforce, English, Conflict Resolution, Live Chat Support, Excel\n\n"
            "Experience\nSenior Customer Support Specialist at Tokopedia Partner (2022-2026) - Managed escalations, trained 12 agents, built SLA dashboards.\n"
            "Education\nBachelor of Communication, Universitas Indonesia"
        ),
    },
    {
        "job_idx": 0,
        "filename": "Budi_Santoso_CV.txt",
        "location": "Bandung, Indonesia",
        "experience": 3.6,
        "text": (
            "Budi Santoso\nEmail: budi.santoso@example.com\nPhone: +62 813-9988-7766\n"
            "Location: Bandung, Indonesia\n\nSummary\n"
            "Experienced Customer Support Specialist with 3.6 years experience handling ticketing systems, Zendesk workflows, "
            "client onboarding, and SLA reporting.\n\n"
            "Skills\nCommunication, Customer Focus, CRM, Zendesk, Ticketing Systems, English, Time Management\n\n"
            "Experience\nCustomer Care Associate at FinPay Indonesia (2022-2026) - Resolved 65+ tickets daily with 91% CSAT.\n"
            "Education\nB.A. Management, Padjadjaran University"
        ),
    },
    {
        "job_idx": 0,
        "filename": "Citra_Wijaya_CV.txt",
        "location": "Surabaya, Indonesia",
        "experience": 3.1,
        "text": (
            "Citra Wijaya\nEmail: citra.wijaya@example.com\nPhone: +62 815-4433-2211\n"
            "Location: Surabaya, Indonesia\n\nSummary\n"
            "Support Representative with 3.1 years experience in phone and email customer service, CRM data entry, and escalation logging.\n\n"
            "Skills\nCommunication, Customer Focus, CRM, Excel, Data Analysis\n\n"
            "Experience\nCustomer Service Executive at RetailHub (2023-2026) - Assisted order tracking and billing inquiries.\n"
            "Education\nDiploma in Business Administration"
        ),
    },
    {
        "job_idx": 0,
        "filename": "Dimas_Kurniawan_CV.txt",
        "location": "Jakarta, Indonesia",
        "experience": 5.0,
        "text": (
            "Dimas Kurniawan\nEmail: dimas.k@example.com\nPhone: +62 811-2233-4455\n"
            "Location: Jakarta, Indonesia\n\nSummary\n"
            "Senior CX & Escalation Specialist with 5.0 years experience in SaaS client retention, Zendesk automation, "
            "NPS optimization, conflict resolution, and bilingual English communication.\n\n"
            "Skills\nCommunication, Problem Solving, Customer Focus, CRM, Zendesk, Salesforce, English, Conflict Resolution, Leadership\n\n"
            "Experience\nCX Lead at CloudDesk Asia (2021-2026) - Led VIP support desk, reduced churn by 18%.\n"
            "Education\nB.Sc. Information Systems, Binus University"
        ),
    },
    {
        "job_idx": 0,
        "filename": "Rina_Kusuma_CV.txt",
        "location": "Yogyakarta, Indonesia",
        "experience": 1.2,
        "text": (
            "Rina Kusuma\nEmail: rina.kusuma@example.com\nPhone: +62 817-6655-4433\n"
            "Location: Yogyakarta, Indonesia\n\nSummary\n"
            "Junior administrative assistant with 1.2 years experience in scheduling, basic Excel reporting, and front-desk support.\n\n"
            "Skills\nExcel, Time Management\n\n"
            "Experience\nOffice Coordinator at Mitra Karya (2025-2026)\n"
            "Education\nB.A. Literature, UGM"
        ),
    },
    {
        "job_idx": 1,
        "filename": "Nadia_Rahman_CV.txt",
        "location": "Singapore",
        "experience": 5.4,
        "text": (
            "Nadia Rahman\nEmail: nadia.rahman@example.com\nPhone: +65 9123 4567\n"
            "Location: Singapore\n\nSummary\n"
            "Senior Backend Engineer with 5.4 years experience building Python, Flask, FastAPI, SQL/MySQL services, "
            "Docker containers, AWS ECS pipelines, and NLP search engines. Strong stakeholder communication and incident debugging.\n\n"
            "Skills\nPython, Flask, FastAPI, SQL, MySQL, PostgreSQL, REST API, Docker, AWS, Testing, Git, NLP, Communication, Problem Solving\n\n"
            "Experience\nStaff Backend Developer at PayGrid (2021-2026) - Built high-throughput REST APIs and automated pytest suites.\n"
            "Education\nB.Comp Computer Science, NUS"
        ),
    },
    {
        "job_idx": 1,
        "filename": "Fajar_Hidayat_CV.txt",
        "location": "Jakarta, Indonesia",
        "experience": 3.8,
        "text": (
            "Fajar Hidayat\nEmail: fajar.hidayat@example.com\nPhone: +62 818-1122-3344\n"
            "Location: Jakarta, Indonesia\n\nSummary\n"
            "Python Backend Developer with 3.8 years experience in Django, Flask, REST API development, MySQL tuning, and Linux deployment.\n\n"
            "Skills\nPython, Flask, Django, SQL, MySQL, REST API, Git, Linux, Testing, Problem Solving\n\n"
            "Experience\nSoftware Engineer at LogiTrack (2022-2026) - Built tracking APIs and SQL optimization.\n"
            "Education\nB.Eng Informatics, ITB"
        ),
    },
]


def ensure_demo_recruiter() -> Recruiter:
    """Create or retrieve the default demo recruiter account (`recruiter@talentrank.ai`)."""
    demo_email = "recruiter@talentrank.ai"
    user = User.query.filter_by(email=demo_email).first()
    if not user:
        user = User(email=demo_email, role="recruiter", is_active=True)
        user.set_password("Recruit123!")
        db.session.add(user)
        db.session.flush()
        recruiter = Recruiter(
            user_id=user.id,
            full_name="Ade Pamungkas",
            company_name="TalentRank AI",
            designation="Lead Talent Acquisition",
            phone="+62 811-0000-1234",
        )
        db.session.add(recruiter)
        db.session.commit()
    elif not user.recruiter:
        recruiter = Recruiter(
            user_id=user.id,
            full_name="Ade Pamungkas",
            company_name="TalentRank AI",
            designation="Lead Talent Acquisition",
        )
        db.session.add(recruiter)
        db.session.commit()
    return user.recruiter


def seed_recruiter_demo_data(recruiter: Recruiter, upload_folder: str) -> dict:
    """Seed sample jobs and analyzed candidates for `recruiter` if none exist yet."""
    if Job.query.filter_by(recruiter_id=recruiter.id).count() > 0:
        return {"jobs_created": 0, "candidates_created": 0}

    skill_map = {s.name.lower(): s for s in Skill.query.all()}
    settings = load_recruiter_settings(upload_folder, recruiter.id)

    created_jobs = []
    for jdata in SAMPLE_JOBS:
        job = Job(
            recruiter_id=recruiter.id,
            title=jdata["title"],
            location=jdata["location"],
            job_type=jdata["job_type"],
            min_experience=jdata["min_experience"],
            max_experience=jdata["max_experience"],
            description=jdata["description"],
            status="open",
        )
        db.session.add(job)
        db.session.flush()
        for sname in jdata["skills"]:
            sk = skill_map.get(sname.lower())
            if not sk:
                sk = Skill(name=sname)
                db.session.add(sk)
                db.session.flush()
                skill_map[sname.lower()] = sk
            db.session.add(JobSkill(job_id=job.id, skill_id=sk.id, is_required=True))
        created_jobs.append(job)

    db.session.commit()

    count_cands = 0
    for sample in SAMPLE_RESUMES:
        target_job = created_jobs[sample["job_idx"]]
        ingest_resume_for_job(
            job=target_job,
            upload_folder=upload_folder,
            raw_text=sample["text"],
            original_filename=sample["filename"],
            location_override=sample["location"],
            experience_override=sample["experience"],
            recruiter_settings=settings,
        )
        count_cands += 1

    return {"jobs_created": len(created_jobs), "candidates_created": count_cands}
