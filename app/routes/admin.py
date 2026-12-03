from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user

from app.extensions import db
from app.models import Application, Job, Resume, User
from app.utils.decorators import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    counts = {
        "total": User.query.count(),
        "candidates": User.query.filter_by(role="candidate").count(),
        "recruiters": User.query.filter_by(role="recruiter").count(),
        "jobs": Job.query.count(),
        "resumes": Resume.query.count(),
        "applications": Application.query.count(),
    }
    users = User.query.order_by(User.created_at.desc()).limit(30).all()
    return render_template("admin/dashboard.html", counts=counts, users=users)


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("You cannot deactivate your own admin account.", "warning")
    else:
        user.is_active = not user.is_active
        db.session.commit()
        flash(f"Updated {user.email} active status to {user.is_active}.", "success")
    return redirect(url_for("admin.dashboard"))
