from sqlalchemy import text
from ..extensions import db


def student_count_by_course():
    return db.session.execute(text(
        "SELECT co.course_name AS name, COUNT(e.enrollment_id) AS total FROM courses co "
        "LEFT JOIN classes cl ON cl.course_id = co.course_id "
        "LEFT JOIN enrollments e ON e.class_id = cl.class_id GROUP BY co.course_id"
    )).mappings().all()

def get_admin_dashboard_data():
    total_students = db.session.execute(
        text("SELECT COUNT(*) FROM students")
    ).scalar_one()

    active_courses = db.session.execute(
        text("SELECT COUNT(*) FROM courses WHERE course_status = 'ACTIVE'")
    ).scalar_one()

    active_classes = db.session.execute(
        text("SELECT COUNT(*) FROM classes WHERE class_status IN ('OPEN', 'IN_PROGRESS')")
    ).scalar_one()

    monthly_revenue = db.session.execute(
        text("""
            SELECT COALESCE(SUM(payment_amount), 0)
            FROM payments
            WHERE payment_status = 'SUCCESS'
            AND YEAR(payment_date) = YEAR(CURRENT_DATE())
            AND MONTH(payment_date) = MONTH(CURRENT_DATE())
        """)
    ).scalar_one()

    recent_enrollments = db.session.execute(
        text("""
            SELECT
                s.student_code,
                u.full_name,
                co.course_name,
                e.enrollment_date,
                e.enrollment_status,
                COALESCE(i.total_amount, 0) AS tuition_fee
            FROM enrollments e
            JOIN students s ON e.student_id = s.student_id
            JOIN users u ON s.user_id = u.user_id
            JOIN classes cl ON e.class_id = cl.class_id
            JOIN courses co ON cl.course_id = co.course_id
            LEFT JOIN invoices i ON e.enrollment_id = i.enrollment_id
            ORDER BY e.enrollment_date DESC
            LIMIT 5
        """)
    ).mappings().all()

    monthly_revenue_chart = db.session.execute(
        text("""
                SELECT
                    DATE_FORMAT(payment_date, '%Y-%m') AS month_key,
                    DATE_FORMAT(MIN(payment_date), '%m/%Y') AS month_label,
                    COALESCE(SUM(payment_amount), 0) AS revenue
                FROM payments
                WHERE payment_status = 'SUCCESS'
                AND payment_date >= DATE_SUB(
                    DATE_FORMAT(CURRENT_DATE(), '%Y-%m-01'),
                    INTERVAL 5 MONTH
                )
                GROUP BY DATE_FORMAT(payment_date, '%Y-%m')
                ORDER BY month_key
            """)
    ).mappings().all()

    return {
        "total_students": total_students,
        "active_courses": active_courses,
        "active_classes": active_classes,
        "monthly_revenue": monthly_revenue,
        "recent_enrollments": recent_enrollments,
        "monthly_revenue_chart": monthly_revenue_chart
    }
