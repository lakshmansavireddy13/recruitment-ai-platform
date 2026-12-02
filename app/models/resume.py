from sqlalchemy.dialects.mysql import LONGTEXT

from app.extensions import db


class Resume(db.Model):
    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    candidate_id = db.Column(db.Integer, db.ForeignKey("candidates.id"), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), unique=True, nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)
    extracted_text = db.Column(LONGTEXT)
    parsed_name = db.Column(db.String(150))
    parsed_email = db.Column(db.String(255))
    parsed_phone = db.Column(db.String(30))
    education_text = db.Column(db.Text)
    experience_text = db.Column(db.Text)
    uploaded_at = db.Column(db.DateTime, server_default=db.func.now())

    candidate = db.relationship("Candidate", back_populates="resumes")
    extracted_skills = db.relationship(
        "ExtractedSkill", back_populates="resume", cascade="all, delete-orphan"
    )
    analyses = db.relationship("ResumeAnalysis", back_populates="resume")

    def __repr__(self):
        return f"<Resume {self.original_filename}>"


class ExtractedSkill(db.Model):
    """Junction table: skills detected in a resume (many-to-many)."""
    __tablename__ = "extracted_skills"

    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id"), primary_key=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id"), primary_key=True)

    resume = db.relationship("Resume", back_populates="extracted_skills")
    skill = db.relationship("Skill")