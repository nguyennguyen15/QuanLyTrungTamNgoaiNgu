
from sqlalchemy import text
from ..extensions import db


def get_course_levels():
    return db.session.execute(
        text("""
            SELECT level_id, level_code, level_name, description, tuition_fee
            FROM course_levels
            ORDER BY level_id
        """)
    ).mappings().all()


def get_courses(keyword=None, level_id=None, status=None):
    conditions = []
    params = {}

    if keyword and keyword.strip():
        conditions.append(
            "(c.course_code LIKE :keyword OR c.course_name LIKE :keyword)"
        )
        params["keyword"] = f"%{keyword.strip()}%"

    if level_id:
        conditions.append("c.level_id = :level_id")
        params["level_id"] = int(level_id)

    if status in ("ACTIVE", "INACTIVE"):
        conditions.append("c.course_status = :status")
        params["status"] = status

    where_clause = ""
    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    query = text(f"""
        SELECT
            c.course_id,
            c.course_code,
            c.course_name,
            c.description,
            c.duration_hours,
            c.course_status,
            c.level_id,
            l.level_code,
            l.level_name,
            l.tuition_fee
        FROM courses c
        JOIN course_levels l ON c.level_id = l.level_id
        {where_clause}
        ORDER BY c.course_id DESC
    """)

    return db.session.execute(query, params).mappings().all()


def get_course_by_id(course_id):
    return db.session.execute(
        text("""
            SELECT
                c.course_id,
                c.course_code,
                c.course_name,
                c.description,
                c.duration_hours,
                c.course_status,
                c.level_id,
                l.level_code,
                l.level_name,
                l.tuition_fee
            FROM courses c
            JOIN course_levels l ON c.level_id = l.level_id
            WHERE c.course_id = :course_id
        """),
        {"course_id": course_id}
    ).mappings().first()


def create_course(course_code, course_name, level_id,
                  description, duration_hours, course_status):

    course_code = course_code.strip().upper()
    course_name = course_name.strip()
    description = description.strip() if description else None

    if not course_code or not course_name:
        raise ValueError("Mã và tên khóa học không được để trống.")

    try:
        level_id = int(level_id)
        duration_hours = int(duration_hours)
    except (ValueError, TypeError):
        raise ValueError("Cấp độ hoặc thời lượng không hợp lệ.")

    if duration_hours < 0:
        raise ValueError("Thời lượng không được âm.")

    if course_status not in ("ACTIVE", "INACTIVE"):
        raise ValueError("Trạng thái khóa học không hợp lệ.")

    level_exists = db.session.execute(
        text("SELECT COUNT(*) FROM course_levels WHERE level_id = :level_id"),
        {"level_id": level_id}
    ).scalar_one()

    if not level_exists:
        raise ValueError("Cấp độ khóa học không tồn tại.")

    duplicate = db.session.execute(
        text("SELECT COUNT(*) FROM courses WHERE course_code = :course_code"),
        {"course_code": course_code}
    ).scalar_one()

    if duplicate:
        raise ValueError("Mã khóa học đã tồn tại.")

    db.session.execute(
        text("""
            INSERT INTO courses (
                level_id,
                course_code,
                course_name,
                description,
                duration_hours,
                course_status
            )
            VALUES (
                :level_id,
                :course_code,
                :course_name,
                :description,
                :duration_hours,
                :course_status
            )
        """),
        {
            "level_id": level_id,
            "course_code": course_code,
            "course_name": course_name,
            "description": description,
            "duration_hours": duration_hours,
            "course_status": course_status
        }
    )

    db.session.commit()


def update_course(course_id, course_code, course_name, level_id,
                  description, duration_hours, course_status):

    course = get_course_by_id(course_id)

    if course is None:
        raise ValueError("Không tìm thấy khóa học.")

    course_code = course_code.strip().upper()
    course_name = course_name.strip()
    description = description.strip() if description else None

    if not course_code or not course_name:
        raise ValueError("Mã và tên khóa học không được để trống.")

    try:
        level_id = int(level_id)
        duration_hours = int(duration_hours)
    except (ValueError, TypeError):
        raise ValueError("Cấp độ hoặc thời lượng không hợp lệ.")

    if duration_hours < 0:
        raise ValueError("Thời lượng không được âm.")

    if course_status not in ("ACTIVE", "INACTIVE"):
        raise ValueError("Trạng thái khóa học không hợp lệ.")

    level_exists = db.session.execute(
        text("SELECT COUNT(*) FROM course_levels WHERE level_id = :level_id"),
        {"level_id": level_id}
    ).scalar_one()

    if not level_exists:
        raise ValueError("Cấp độ khóa học không tồn tại.")

    duplicate = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM courses
            WHERE course_code = :course_code
            AND course_id != :course_id
        """),
        {
            "course_code": course_code,
            "course_id": course_id
        }
    ).scalar_one()

    if duplicate:
        raise ValueError("Mã khóa học đã tồn tại.")

    db.session.execute(
        text("""
            UPDATE courses
            SET level_id = :level_id,
                course_code = :course_code,
                course_name = :course_name,
                description = :description,
                duration_hours = :duration_hours,
                course_status = :course_status
            WHERE course_id = :course_id
        """),
        {
            "course_id": course_id,
            "level_id": level_id,
            "course_code": course_code,
            "course_name": course_name,
            "description": description,
            "duration_hours": duration_hours,
            "course_status": course_status
        }
    )

    db.session.commit()


def delete_course(course_id):
    course = get_course_by_id(course_id)

    if course is None:
        raise ValueError("Không tìm thấy khóa học.")

    class_count = db.session.execute(
        text("SELECT COUNT(*) FROM classes WHERE course_id = :course_id"),
        {"course_id": course_id}
    ).scalar_one()

    if class_count:
        raise ValueError(
            "Không thể xóa khóa học đã có lớp học. "
            "Hãy chuyển trạng thái sang Ngừng hoạt động."
        )

    db.session.execute(
        text("DELETE FROM courses WHERE course_id = :course_id"),
        {"course_id": course_id}
    )

    db.session.commit()
