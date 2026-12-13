import os

CHECKS = {
    # Phase 6
    "app/forms/job_forms.py": "class JobForm",
    "app/services/job_service.py": "def sync_job_skills",
    "app/routes/jobs.py": "def job_detail",
    "app/routes/recruiter.py": "def create_job",
    "app/routes/admin.py": "def set_job_status",
    "app/models/job.py": "passive_deletes=True",
    "app/templates/base.html": "jobs.list_jobs",
    "app/templates/recruiter/dashboard.html": "stats.total",
    "app/templates/recruiter/jobs.html": "My jobs",
    "app/templates/recruiter/job_form.html": "form.skills",
    "app/templates/jobs/list.html": "pagination",
    "app/templates/jobs/detail.html": "Required skills",
    "app/templates/admin/jobs.html": "All jobs",
    "app/templates/admin/dashboard.html": "counts.jobs",
    # Phase 7
    "app/utils/file_validation.py": "def looks_like_pdf",
    "app/forms/profile_forms.py": "class ResumeUploadForm",
    "app/services/resume_service.py": "def save_resume",
    "app/routes/resumes.py": "def view_resume",
    "app/routes/candidate.py": "def remove_resume",
    "app/templates/candidate/dashboard.html": "resume_count",
    "app/templates/candidate/profile.html": "Save profile",
    "app/templates/candidate/resumes.html": "multipart/form-data",
    "app/__init__.py": "resumes_bp",
}

print("FILE CHECK")
for path, marker in CHECKS.items():
    if not os.path.exists(path):
        print(f"  MISSING FILE   {path}")
        continue
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if not text.strip():
        print(f"  EMPTY          {path}")
    elif marker not in text:
        print(f"  OLD/INCOMPLETE {path}  (expected: {marker})")
    else:
        print(f"  OK             {path}")

print("\nROUTE CHECK")
try:
    from app import create_app

    app = create_app()
    endpoints = {rule.endpoint for rule in app.url_map.iter_rules()}
    for name in [
        "recruiter.my_jobs", "recruiter.create_job", "recruiter.edit_job",
        "recruiter.delete_job", "jobs.list_jobs", "jobs.job_detail",
        "admin.jobs", "admin.set_job_status", "admin.delete_job",
        "candidate.profile", "candidate.resumes", "candidate.remove_resume",
        "resumes.view_resume",
    ]:
        print(f"  {'OK     ' if name in endpoints else 'MISSING'} {name}")
except Exception as e:
    print(f"  The app could not start: {type(e).__name__}: {e}")