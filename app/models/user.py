from app.extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum("admin", "recruiter", "candidate"), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    # one-to-one: a user has at most one profile of each kind
    candidate = db.relationship("Candidate", back_populates="user", uselist=False)
    recruiter = db.relationship("Recruiter", back_populates="user", uselist=False)

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"