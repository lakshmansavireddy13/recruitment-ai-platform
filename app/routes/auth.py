from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.forms.auth_forms import LoginForm, RegistrationForm
from app.models import Candidate, Recruiter, User

auth_bp = Blueprint("auth", __name__)


def redirect_to_dashboard(user):
    """Send a user to the dashboard that matches their role."""
    return redirect(url_for(f"{user.role}.dashboard"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect_to_dashboard(current_user)

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(email=form.email.data.strip().lower(), role=form.role.data)
        user.set_password(form.password.data)
        try:
            db.session.add(user)
            db.session.flush()  # gives `user` its id without committing yet

            if user.role == "candidate":
                profile = Candidate(user_id=user.id, full_name=form.full_name.data.strip())
            else:
                profile = Recruiter(
                    user_id=user.id,
                    full_name=form.full_name.data.strip(),
                    company_name=form.company_name.data.strip(),
                )
            db.session.add(profile)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That email is already registered.", "danger")
            return render_template("auth/register.html", form=form)

        flash("Account created! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect_to_dashboard(current_user)

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and user.is_active and user.check_password(form.password.data):
            login_user(user)
            flash("Welcome back!", "success")
            return redirect_to_dashboard(user)
        flash("Invalid email or password.", "danger")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.home"))