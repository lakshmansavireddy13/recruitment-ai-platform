from app.extensions import db


class ResumeAnalysis(db.Model):
    __tablename__ = "resume_analysis"

    id = db.Column(db.Integer, primary_key=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id"), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id"))
    strengths = db.Column(db.JSON)
    missing_skills = db.Column(db.JSON)
    suggestions = db.Column(db.JSON)
    summary = db.Column(db.Text)
    model_name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    resume = db.relationship("Resume", back_populates="analyses")
    job = db.relationship("Job")

    def __repr__(self):
        return f"<ResumeAnalysis resume={self.resume_id}>"