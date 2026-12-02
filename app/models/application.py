from app.extensions import db


class Application(db.Model):
    __tablename__ = "applications"

    id = db.Column(db.Integer, primary_key=True)
    candidate_id = db.Column(db.Integer, db.ForeignKey("candidates.id"), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id"), nullable=False)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id"), nullable=False)
    status = db.Column(
        db.Enum("applied", "under_review", "shortlisted", "rejected"),
        nullable=False, default="applied",
    )
    keyword_match_score = db.Column(db.Numeric(5, 2))
    recruiter_notes = db.Column(db.Text)
    applied_at = db.Column(db.DateTime, server_default=db.func.now())
    status_updated_at = db.Column(db.DateTime, server_default=db.func.now(), onupdate=db.func.now())

    candidate = db.relationship("Candidate", back_populates="applications")
    job = db.relationship("Job", back_populates="applications")
    resume = db.relationship("Resume")

    __table_args__ = (
        db.UniqueConstraint("candidate_id", "job_id", name="uq_one_application_per_job"),
    )

    def __repr__(self):
        return f"<Application candidate={self.candidate_id} job={self.job_id} {self.status}>"