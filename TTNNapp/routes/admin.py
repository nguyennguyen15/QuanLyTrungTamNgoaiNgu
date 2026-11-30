
from flask import Blueprint, flash, redirect, render_template, request, url_for,session
from ..decorators import role_required
from ..models import Role, User
from ..services.account_service import create_account
from ..services.report_service import get_admin_dashboard_data
from ..extensions import db
from ..services.regulation_service import update_level_tuition
from ..services.course_service import (
    get_courses,
    get_course_levels,
    get_course_by_id,
    create_course,
    update_course,
    delete_course
)
from ..services.class_service import (
    get_class_options,
    get_classes,
    get_class_by_id,
    create_class,
    update_class,
    delete_class
)
bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/regulations", methods=["GET", "POST"])
@role_required("ADMIN")
def regulations():
    if request.method == "POST":
        try:
            update_level_tuition(
                request.form["level_id"],
                request.form["tuition_fee"]
            )
            flash("Cập nhật học phí thành công.", "success")
        except ValueError as error:
            flash(str(error), "danger")

        return redirect(url_for("admin.regulations"))

    levels = get_course_levels()

    return render_template(
        "admin/regulations.html",
        levels=levels
    )


@bp.route("/users", methods=["GET", "POST"])
@role_required("ADMIN")
def users():
    if request.method == "POST":
        try:
            create_account(
                request.form["full_name"],
                request.form["email"],
                request.form["password"],
                request.form["role_code"],
                request.form.get("profile_code")
            )
            flash("Đã lưu tài khoản vào MySQL.", "success")
        except ValueError as error:
            flash(str(error), "danger")

        return redirect(url_for("admin.users"))

    return render_template(
        "admin/users.html",
        users=User.query.order_by(User.user_id.desc()).all(),
        roles=Role.query.order_by(Role.role_id).all()
    )


@bp.get("/dashboard")
@role_required("ADMIN")
def dashboard():
    dashboard_data = get_admin_dashboard_data()
    return render_template(
        "admin/dashboard.html",
        dashboard=dashboard_data
    )


@bp.route("/courses", methods=["GET", "POST"])
@role_required("ADMIN")
def courses():
    if request.method == "POST":
        try:
            create_course(
                request.form["course_code"],
                request.form["course_name"],
                request.form["level_id"],
                request.form.get("description", ""),
                request.form["duration_hours"],
                request.form["course_status"]
            )
            flash("Thêm khóa học thành công.", "success")
        except ValueError as error:
            flash(str(error), "danger")

        return redirect(url_for("admin.courses"))

    keyword = request.args.get("q", "")
    level_id = request.args.get("level_id", type=int)
    status = request.args.get("status", "")

    course_list = get_courses(
        keyword=keyword,
        level_id=level_id,
        status=status
    )

    levels = get_course_levels()

    return render_template(
        "admin/courses.html",
        courses=course_list,
        levels=levels,
        keyword=keyword,
        selected_level=level_id,
        selected_status=status
    )


@bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@role_required("ADMIN")
def edit_course(course_id):
    course = get_course_by_id(course_id)

    if course is None:
        flash("Không tìm thấy khóa học.", "danger")
        return redirect(url_for("admin.courses"))

    if request.method == "POST":
        try:
            update_course(
                course_id,
                request.form["course_code"],
                request.form["course_name"],
                request.form["level_id"],
                request.form.get("description", ""),
                request.form["duration_hours"],
                request.form["course_status"]
            )
            flash("Cập nhật khóa học thành công.", "success")
            return redirect(url_for("admin.courses"))
        except ValueError as error:
            flash(str(error), "danger")

        course = get_course_by_id(course_id)

    return render_template(
        "admin/course_form.html",
        course=course,
        levels=get_course_levels()
    )


@bp.post("/courses/<int:course_id>/delete")
@role_required("ADMIN")
def remove_course(course_id):
    try:
        delete_course(course_id)
        flash("Xóa khóa học thành công.", "success")
    except ValueError as error:
        flash(str(error), "danger")

    return redirect(url_for("admin.courses"))



@bp.route("/classes", methods=["GET", "POST"])
@role_required("ADMIN")
def classes():
    options = get_class_options()

    if request.method == "POST":
        try:
            create_class(
                request.form["class_code"],
                request.form["class_name"],
                request.form["course_id"],
                request.form["term_id"],
                request.form["teacher_id"],
                request.form["scheme_id"],
                request.form["max_students"],
                request.form["start_date"],
                request.form["end_date"],
                request.form["class_status"]
            )
            flash("Tạo lớp học thành công.", "success")
        except ValueError as error:
            flash(str(error), "danger")

        return redirect(url_for("admin.classes"))

    keyword = request.args.get("q", "")
    term_id = request.args.get("term_id", type=int)
    course_id = request.args.get("course_id", type=int)
    status = request.args.get("status", "")

    class_list = get_classes(
        keyword=keyword,
        term_id=term_id,
        course_id=course_id,
        status=status
    )

    return render_template(
        "admin/classes.html",
        classes=class_list,
        courses=options["courses"],
        terms=options["terms"],
        teachers=options["teachers"],
        schemes=options["schemes"],
        keyword=keyword,
        selected_term=term_id,
        selected_course=course_id,
        selected_status=status
    )


@bp.route("/classes/<int:class_id>/edit", methods=["GET", "POST"])
@role_required("ADMIN")
def edit_class(class_id):
    current_class = get_class_by_id(class_id)

    if current_class is None:
        flash("Không tìm thấy lớp học.", "danger")
        return redirect(url_for("admin.classes"))

    if request.method == "POST":
        try:
            update_class(
                class_id,
                request.form["class_code"],
                request.form["class_name"],
                request.form["course_id"],
                request.form["term_id"],
                request.form["teacher_id"],
                request.form["scheme_id"],
                request.form["max_students"],
                request.form["start_date"],
                request.form["end_date"],
                request.form["class_status"]
            )
            flash("Cập nhật lớp học thành công.", "success")
            return redirect(url_for("admin.classes"))

        except ValueError as error:
            flash(str(error), "danger")

        current_class = get_class_by_id(class_id)

    options = get_class_options()

    return render_template(
        "admin/class_form.html",
        current_class=current_class,
        courses=options["courses"],
        terms=options["terms"],
        teachers=options["teachers"],
        schemes=options["schemes"]
    )


@bp.post("/classes/<int:class_id>/delete")
@role_required("ADMIN")
def remove_class(class_id):
    try:
        delete_class(class_id)
        flash("Xóa lớp học thành công.", "success")
    except ValueError as error:
        flash(str(error), "danger")

    return redirect(url_for("admin.classes"))

@bp.post("/users/<int:user_id>/toggle-status")
@role_required("ADMIN")
def toggle_user_status(user_id):
    user = db.session.get(User, user_id)

    if user is None:
        flash("Không tìm thấy tài khoản.", "danger")
    elif user.user_id == session.get("user_id"):
        flash("Bạn không thể khóa tài khoản đang đăng nhập.", "danger")
    else:
        if user.account_status == "ACTIVE":
            user.account_status = "LOCKED"
            flash("Đã khóa tài khoản.", "success")
        else:
            user.account_status = "ACTIVE"
            flash("Đã mở khóa tài khoản.", "success")

        db.session.commit()

    return redirect(url_for("admin.users"))