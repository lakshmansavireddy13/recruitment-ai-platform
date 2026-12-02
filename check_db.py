from app import create_app
from app.extensions import db
from app.models import Skill, User

app = create_app()

with app.app_context():
    db.session.execute(db.text("SELECT 1"))
    print("Connected to MySQL OK")

    print("Skills in database:", Skill.query.count())
    print("First 5 skills:", [s.name for s in Skill.query.order_by(Skill.id).limit(5)])
    print("Users in database:", User.query.count())