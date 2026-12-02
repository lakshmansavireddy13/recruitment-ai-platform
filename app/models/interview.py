from app.extensions import db


class InterviewQuestion(db.Model):
    __tablename__ = "interview_questions"

    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id"), nullable=False)
    candidate_id = db.Column(db.Integer, db.ForeignKey("candidates.id"))
    difficulty = db.Column(db.Enum("beginner", "intermediate", "advanced"), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    job = db.relationship("Job", back_populates="questions")
    candidate = db.relationship("Candidate")

    def __repr__(self):
        return f"<InterviewQuestion {self.difficulty}>"