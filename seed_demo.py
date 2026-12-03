from app import create_app
from app.services.seed_demo import ensure_demo_recruiter, seed_recruiter_demo_data

app = create_app()

if __name__ == "__main__":
    with app.app_context():
        recruiter = ensure_demo_recruiter()
        stats = seed_recruiter_demo_data(recruiter, app.config["UPLOAD_FOLDER"])
        print("Demo recruiter ready: recruiter@talentrank.ai / Recruit123!")
        print("Seeded:", stats)
