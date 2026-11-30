from flask import Blueprint, render_template
from ..decorators import role_required
from ..services.report_service import get_admin_dashboard_data

bp = Blueprint("report", __name__, url_prefix="/reports")


@bp.get("/")
@role_required("ADMIN")
def dashboard():
    dashboard_data = get_admin_dashboard_data()

    return render_template(
        "reports/dashboard.html",
        dashboard=dashboard_data
    )