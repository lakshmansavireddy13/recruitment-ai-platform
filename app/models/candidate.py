from app.extensions import db


class Candidate(db.Model):
    __tablename__ = "candidates"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20))
    location = db.Column(db.String(120))
    headline = db.Column(db.String(200))
    degree = db.Column(db.String(150))
    institution = db.Column(db.String(200))
    graduation_year = db.Column(db.SmallInteger)
    experience_years = db.Column(db.Numeric(4, 1), nullable=False, default=0)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    user = db.relationship("User", back_populates="candidate")
    resumes = db.relationship("Resume", back_populates="candidate")
    applications = db.relationship("Application", back_populates="candidate")

    def __repr__(self):
        return f"<Candidate {self.full_name}>"