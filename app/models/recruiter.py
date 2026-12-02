from app.extensions import db


class Recruiter(db.Model):
    __tablename__ = "recruiters"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    company_name = db.Column(db.String(200), nullable=False)
    designation = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    user = db.relationship("User", back_populates="recruiter")
    jobs = db.relationship("Job", back_populates="recruiter")

    def __repr__(self):
        return f"<Recruiter {self.full_name} @ {self.company_name}>"