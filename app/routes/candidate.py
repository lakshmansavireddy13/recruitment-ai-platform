from flask import Blueprint, render_template

from app.utils.decorators import role_required

candidate_bp = Blueprint("candidate", __name__, url_prefix="/candidate")


@candidate_bp.route("/dashboard")
@role_required("candidate")
def dashboard():
    return render_template("candidate/dashboard.html")