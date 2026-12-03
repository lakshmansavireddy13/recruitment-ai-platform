import getpass

from app import create_app
from app.extensions import db
from app.models import User

app = create_app()

with app.app_context():
    email = input("Admin email: ").strip().lower()

    if User.query.filter_by(email=email).first():
        print("A user with that email already exists.")
        raise SystemExit(1)

    password = getpass.getpass("Password (min 8 characters): ")
    confirm = getpass.getpass("Confirm password: ")

    if len(password) < 8 or password != confirm:
        print("Passwords must match and be at least 8 characters.")
        raise SystemExit(1)

    admin = User(email=email, role="admin")
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    print(f"Admin created: {email}")