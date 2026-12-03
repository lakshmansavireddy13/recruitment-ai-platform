from flask import Blueprint, render_template

from app.models import User
from app.utils.decorators import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    counts = {
        "total": User.query.count(),
        "candidates": User.query.filter_by(role="candidate").count(),
        "recruiters": User.query.filter_by(role="recruiter").count(),
    }
    return render_template("admin/dashboard.html", counts=counts)