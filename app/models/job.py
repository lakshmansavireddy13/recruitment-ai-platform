from app.extensions import db


class Skill(db.Model):
    __tablename__ = "skills"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)

    def __repr__(self):
        return f"<Skill {self.name}>"


class Job(db.Model):
    __tablename__ = "jobs"

    id = db.Column(db.Integer, primary_key=True)
    recruiter_id = db.Column(db.Integer, db.ForeignKey("recruiters.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(120))
    job_type = db.Column(
        db.Enum("full_time", "part_time", "internship", "contract"),
        nullable=False, default="full_time",
    )
    min_experience = db.Column(db.Numeric(4, 1), nullable=False, default=0)
    max_experience = db.Column(db.Numeric(4, 1))
    status = db.Column(db.Enum("open", "closed", "draft"), nullable=False, default="open")
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, server_default=db.func.now(), onupdate=db.func.now())

    recruiter = db.relationship("Recruiter", back_populates="jobs")
    job_skills = db.relationship("JobSkill", back_populates="job", cascade="all, delete-orphan")
    applications = db.relationship("Application", back_populates="job", passive_deletes=True)
    questions = db.relationship("InterviewQuestion", back_populates="job", passive_deletes=True)

    def __repr__(self):
        return f"<Job {self.title}>"


class JobSkill(db.Model):
    """Junction table: which skills a job needs (many-to-many)."""
    __tablename__ = "job_skills"

    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id"), primary_key=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id"), primary_key=True)
    is_required = db.Column(db.Boolean, nullable=False, default=True)

    job = db.relationship("Job", back_populates="job_skills")
    skill = db.relationship("Skill")