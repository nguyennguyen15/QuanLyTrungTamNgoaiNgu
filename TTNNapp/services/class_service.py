
from datetime import date

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from ..extensions import db


CLASS_STATUSES = ("PLANNED", "OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED")
ACTIVE_ENROLLMENT_STATUSES = ("CONFIRMED", "STUDYING")


def get_class_options():
    courses = db.session.execute(
        text("""
            SELECT
                c.course_id,
                c.course_code,
                c.course_name,
                c.level_id,
                l.level_name,
                c.course_status
            FROM courses c
            JOIN course_levels l ON c.level_id = l.level_id
            ORDER BY c.course_name
        """)
    ).mappings().all()

    terms = db.session.execute(
        text("""
            SELECT term_id, term_code, term_name, start_date, end_date, term_status
            FROM academic_terms
            ORDER BY start_date DESC
        """)
    ).mappings().all()

    teachers = db.session.execute(
        text("""
            SELECT
                t.teacher_id,
                t.teacher_code,
                u.full_name,
                t.specialization
            FROM teachers t
            JOIN users u ON t.user_id = u.user_id
            WHERE u.account_status = 'ACTIVE'
            ORDER BY u.full_name
        """)
    ).mappings().all()

    schemes = db.session.execute(
        text("""
            SELECT
                gs.scheme_id,
                gs.scheme_name,
                gs.term_id,
                gs.level_id,
                at.term_name,
                cl.level_name
            FROM grading_schemes gs
            JOIN academic_terms at ON gs.term_id = at.term_id
            JOIN course_levels cl ON gs.level_id = cl.level_id
            ORDER BY at.start_date DESC, cl.level_name
        """)
    ).mappings().all()

    return {
        "courses": courses,
        "terms": terms,
        "teachers": teachers,
        "schemes": schemes
    }


def get_classes(keyword=None, term_id=None, course_id=None, status=None):
    conditions = []
    params = {}

    if keyword and keyword.strip():
        conditions.append("""
            (
                c.class_code LIKE :keyword
                OR c.class_name LIKE :keyword
                OR co.course_name LIKE :keyword
                OR u.full_name LIKE :keyword
            )
        """)
        params["keyword"] = f"%{keyword.strip()}%"

    if term_id:
        conditions.append("c.term_id = :term_id")
        params["term_id"] = int(term_id)

    if course_id:
        conditions.append("c.course_id = :course_id")
        params["course_id"] = int(course_id)

    if status in CLASS_STATUSES:
        conditions.append("c.class_status = :status")
        params["status"] = status

    where_clause = ""
    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    return db.session.execute(
        text(f"""
            SELECT
                c.class_id,
                c.class_code,
                c.class_name,
                c.course_id,
                c.term_id,
                c.teacher_id,
                c.scheme_id,
                c.max_students,
                c.start_date,
                c.end_date,
                c.class_status,
                co.course_code,
                co.course_name,
                cl.level_name,
                at.term_code,
                at.term_name,
                t.teacher_code,
                u.full_name AS teacher_name,
                COUNT(e.enrollment_id) AS current_students
            FROM classes c
            JOIN courses co ON c.course_id = co.course_id
            JOIN course_levels cl ON co.level_id = cl.level_id
            JOIN academic_terms at ON c.term_id = at.term_id
            JOIN teachers t ON c.teacher_id = t.teacher_id
            JOIN users u ON t.user_id = u.user_id
            LEFT JOIN enrollments e
                ON c.class_id = e.class_id
                AND e.enrollment_status IN ('CONFIRMED', 'STUDYING')
            {where_clause}
            GROUP BY c.class_id
            ORDER BY c.created_at DESC
        """),
        params
    ).mappings().all()


def get_class_by_id(class_id):
    return db.session.execute(
        text("""
            SELECT
                c.class_id,
                c.class_code,
                c.class_name,
                c.course_id,
                c.term_id,
                c.teacher_id,
                c.scheme_id,
                c.max_students,
                c.start_date,
                c.end_date,
                c.class_status,
                co.course_code,
                co.course_name,
                co.level_id,
                cl.level_name,
                at.term_name,
                t.teacher_code,
                u.full_name AS teacher_name,
                COUNT(e.enrollment_id) AS current_students
            FROM classes c
            JOIN courses co ON c.course_id = co.course_id
            JOIN course_levels cl ON co.level_id = cl.level_id
            JOIN academic_terms at ON c.term_id = at.term_id
            JOIN teachers t ON c.teacher_id = t.teacher_id
            JOIN users u ON t.user_id = u.user_id
            LEFT JOIN enrollments e
                ON c.class_id = e.class_id
                AND e.enrollment_status IN ('CONFIRMED', 'STUDYING')
            WHERE c.class_id = :class_id
            GROUP BY c.class_id
        """),
        {"class_id": class_id}
    ).mappings().first()


def _validate_class_data(
    class_code,
    class_name,
    course_id,
    term_id,
    teacher_id,
    scheme_id,
    max_students,
    start_date,
    end_date,
    class_status
):
    class_code = class_code.strip().upper()
    class_name = class_name.strip()

    if not class_code or not class_name:
        raise ValueError("Mã lớp và tên lớp không được để trống.")

    try:
        course_id = int(course_id)
        term_id = int(term_id)
        teacher_id = int(teacher_id)
        scheme_id = int(scheme_id)
        max_students = int(max_students)
    except (ValueError, TypeError):
        raise ValueError("Thông tin khóa học, học kỳ, giáo viên hoặc sĩ số không hợp lệ.")

    if max_students <= 0:
        raise ValueError("Sĩ số tối đa phải lớn hơn 0.")

    if class_status not in CLASS_STATUSES:
        raise ValueError("Trạng thái lớp học không hợp lệ.")

    try:
        start_date = date.fromisoformat(start_date)
        end_date = date.fromisoformat(end_date)
    except (ValueError, TypeError):
        raise ValueError("Ngày bắt đầu hoặc ngày kết thúc không hợp lệ.")

    if start_date > end_date:
        raise ValueError("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")

    course = db.session.execute(
        text("""
            SELECT level_id
            FROM courses
            WHERE course_id = :course_id
        """),
        {"course_id": course_id}
    ).mappings().first()

    if course is None:
        raise ValueError("Khóa học không tồn tại.")

    term_exists = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM academic_terms
            WHERE term_id = :term_id
        """),
        {"term_id": term_id}
    ).scalar_one()

    if not term_exists:
        raise ValueError("Học kỳ không tồn tại.")

    teacher_exists = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM teachers t
            JOIN users u ON t.user_id = u.user_id
            WHERE t.teacher_id = :teacher_id
            AND u.account_status = 'ACTIVE'
        """),
        {"teacher_id": teacher_id}
    ).scalar_one()

    if not teacher_exists:
        raise ValueError("Giáo viên không tồn tại hoặc tài khoản đã bị khóa.")

    scheme_exists = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM grading_schemes
            WHERE scheme_id = :scheme_id
            AND term_id = :term_id
            AND level_id = :level_id
        """),
        {
            "scheme_id": scheme_id,
            "term_id": term_id,
            "level_id": course["level_id"]
        }
    ).scalar_one()

    if not scheme_exists:
        raise ValueError("Thang điểm không phù hợp với khóa học và học kỳ đã chọn.")

    return {
        "class_code": class_code,
        "class_name": class_name,
        "course_id": course_id,
        "term_id": term_id,
        "teacher_id": teacher_id,
        "scheme_id": scheme_id,
        "max_students": max_students,
        "start_date": start_date,
        "end_date": end_date,
        "class_status": class_status
    }


def create_class(
    class_code,
    class_name,
    course_id,
    term_id,
    teacher_id,
    scheme_id,
    max_students,
    start_date,
    end_date,
    class_status
):
    data = _validate_class_data(
        class_code,
        class_name,
        course_id,
        term_id,
        teacher_id,
        scheme_id,
        max_students,
        start_date,
        end_date,
        class_status
    )

    duplicate = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM classes
            WHERE class_code = :class_code
        """),
        {"class_code": data["class_code"]}
    ).scalar_one()

    if duplicate:
        raise ValueError("Mã lớp đã tồn tại.")

    db.session.execute(
        text("""
            INSERT INTO classes (
                course_id,
                term_id,
                teacher_id,
                scheme_id,
                class_code,
                class_name,
                max_students,
                start_date,
                end_date,
                class_status
            )
            VALUES (
                :course_id,
                :term_id,
                :teacher_id,
                :scheme_id,
                :class_code,
                :class_name,
                :max_students,
                :start_date,
                :end_date,
                :class_status
            )
        """),
        data
    )

    db.session.commit()


def update_class(
    class_id,
    class_code,
    class_name,
    course_id,
    term_id,
    teacher_id,
    scheme_id,
    max_students,
    start_date,
    end_date,
    class_status
):
    current_class = get_class_by_id(class_id)

    if current_class is None:
        raise ValueError("Không tìm thấy lớp học.")

    data = _validate_class_data(
        class_code,
        class_name,
        course_id,
        term_id,
        teacher_id,
        scheme_id,
        max_students,
        start_date,
        end_date,
        class_status
    )

    if data["max_students"] < current_class["current_students"]:
        raise ValueError(
            "Sĩ số tối đa không thể nhỏ hơn số học viên hiện tại."
        )

    duplicate = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM classes
            WHERE class_code = :class_code
            AND class_id != :class_id
        """),
        {
            "class_code": data["class_code"],
            "class_id": class_id
        }
    ).scalar_one()

    if duplicate:
        raise ValueError("Mã lớp đã được sử dụng.")

    data["class_id"] = class_id

    db.session.execute(
        text("""
            UPDATE classes
            SET course_id = :course_id,
                term_id = :term_id,
                teacher_id = :teacher_id,
                scheme_id = :scheme_id,
                class_code = :class_code,
                class_name = :class_name,
                max_students = :max_students,
                start_date = :start_date,
                end_date = :end_date,
                class_status = :class_status
            WHERE class_id = :class_id
        """),
        data
    )

    db.session.commit()


def delete_class(class_id):
    current_class = get_class_by_id(class_id)

    if current_class is None:
        raise ValueError("Không tìm thấy lớp học.")

    enrollment_count = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM enrollments
            WHERE class_id = :class_id
        """),
        {"class_id": class_id}
    ).scalar_one()

    if enrollment_count:
        raise ValueError(
            "Không thể xóa lớp đã có hồ sơ đăng ký. "
            "Bạn có thể chuyển trạng thái lớp sang Đã hủy."
        )

    try:
        db.session.execute(
            text("""
                DELETE FROM classes
                WHERE class_id = :class_id
            """),
            {"class_id": class_id}
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ValueError(
            "Không thể xóa lớp vì đang có dữ liệu liên quan trong hệ thống."
        )
