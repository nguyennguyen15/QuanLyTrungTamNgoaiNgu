from datetime import date

from sqlalchemy import func

from ..extensions import db
from ..models import (
    Student,
    Course,
    Class,
    Enrollment,
    User,
    Invoice,
    Payment
)


def student_count_by_course():
    results = db.session.query(
        Course.course_name.label("name"),
        func.count(Enrollment.enrollment_id).label("total")
    ).outerjoin(
        Class, Course.course_id == Class.course_id
    ).outerjoin(
        Enrollment, Class.class_id == Enrollment.class_id
    ).group_by(
        Course.course_id,
        Course.course_name
    ).all()

    return [
        {
            "name": name,
            "total": total
        }
        for name, total in results
    ]


def get_admin_dashboard_data():
    total_students = Student.query.count()

    active_courses = Course.query.filter(
        Course.course_status == "ACTIVE"
    ).count()

    active_classes = Class.query.filter(
        Class.class_status.in_(("OPEN", "IN_PROGRESS"))
    ).count()

    today = date.today()
    month_start = today.replace(day=1)

    if month_start.month == 12:
        next_month = date(month_start.year + 1, 1, 1)
    else:
        next_month = date(month_start.year, month_start.month + 1, 1)

    monthly_revenue = db.session.query(
        func.coalesce(func.sum(Payment.payment_amount), 0)
    ).filter(
        Payment.payment_status == "SUCCESS",
        Payment.payment_date >= month_start,
        Payment.payment_date < next_month
    ).scalar()

    recent_results = db.session.query(
        Student.student_code,
        User.full_name,
        Course.course_name,
        Enrollment.enrollment_date,
        Enrollment.enrollment_status,
        func.coalesce(Invoice.total_amount, 0).label("tuition_fee")
    ).join(
        User, Student.user_id == User.user_id
    ).join(
        Enrollment, Student.student_id == Enrollment.student_id
    ).join(
        Class, Enrollment.class_id == Class.class_id
    ).join(
        Course, Class.course_id == Course.course_id
    ).outerjoin(
        Invoice, Enrollment.enrollment_id == Invoice.enrollment_id
    ).order_by(
        Enrollment.enrollment_date.desc()
    ).limit(5).all()

    recent_enrollments = [
        {
            "student_code": student_code,
            "full_name": full_name,
            "course_name": course_name,
            "enrollment_date": enrollment_date,
            "enrollment_status": enrollment_status,
            "tuition_fee": tuition_fee
        }
        for student_code, full_name, course_name,
        enrollment_date, enrollment_status, tuition_fee in recent_results
    ]

    current_month = month_start.month - 5
    current_year = month_start.year

    while current_month <= 0:
        current_month += 12
        current_year -= 1

    chart_start_date = date(current_year, current_month, 1)

    month_key = func.date_format(
        Payment.payment_date, "%Y-%m"
    ).label("month_key")

    month_label = func.date_format(
        func.min(Payment.payment_date), "%m/%Y"
    ).label("month_label")

    monthly_results = db.session.query(
        month_key,
        month_label,
        func.coalesce(func.sum(Payment.payment_amount), 0).label("revenue")
    ).filter(
        Payment.payment_status == "SUCCESS",
        Payment.payment_date >= chart_start_date
    ).group_by(
        month_key
    ).order_by(
        month_key
    ).all()

    monthly_revenue_chart = [
        {
            "month_key": month_key,
            "month_label": month_label,
            "revenue": revenue
        }
        for month_key, month_label, revenue in monthly_results
    ]

    return {
        "total_students": total_students,
        "active_courses": active_courses,
        "active_classes": active_classes,
        "monthly_revenue": monthly_revenue,
        "recent_enrollments": recent_enrollments,
        "monthly_revenue_chart": monthly_revenue_chart
    }