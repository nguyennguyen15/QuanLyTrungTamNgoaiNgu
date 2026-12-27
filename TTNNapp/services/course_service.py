
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from ..extensions import db
from ..models import Course, CourseLevel


def get_course_levels():
    levels = CourseLevel.query.order_by(CourseLevel.level_id).all()

    return [
        {
            "level_id": level.level_id,
            "level_code": level.level_code,
            "level_name": level.level_name,
            "description": level.description,
            "tuition_fee": level.tuition_fee
        }
        for level in levels
    ]


def get_courses(keyword=None, level_id=None, status=None):
    query = Course.query.join(CourseLevel)

    if keyword:
        query = query.filter(
            or_(
                Course.course_code.contains(keyword.strip()),
                Course.course_name.contains(keyword.strip())
            )
        )

    if level_id:
        query = query.filter(Course.level_id.__eq__(int(level_id)))

    if status in ("ACTIVE", "INACTIVE"):
        query = query.filter(Course.course_status.__eq__(status))

    courses = query.order_by(Course.course_id.desc()).all()

    return [
        {
            "course_id": course.course_id,
            "course_code": course.course_code,
            "course_name": course.course_name,
            "description": course.description,
            "duration_hours": course.duration_hours,
            "course_status": course.course_status,
            "level_id": course.level_id,
            "level_code": course.level.level_code,
            "level_name": course.level.level_name,
            "tuition_fee": course.level.tuition_fee
        }
        for course in courses
    ]


def get_course_by_id(course_id):
    course = Course.query.get(course_id)

    if course is None:
        return None

    return {
        "course_id": course.course_id,
        "course_code": course.course_code,
        "course_name": course.course_name,
        "description": course.description,
        "duration_hours": course.duration_hours,
        "course_status": course.course_status,
        "level_id": course.level_id,
        "level_code": course.level.level_code,
        "level_name": course.level.level_name,
        "tuition_fee": course.level.tuition_fee
    }


def create_course(course_code, course_name, level_id,
                  description, duration_hours, course_status):

    course_code = (course_code or "").strip().upper()
    course_name = (course_name or "").strip()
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

    level = CourseLevel.query.get(level_id)

    if level is None:
        raise ValueError("Cấp độ khóa học không tồn tại.")

    duplicate = Course.query.filter(
        Course.course_code.__eq__(course_code)
    ).first()

    if duplicate:
        raise ValueError("Mã khóa học đã tồn tại.")

    course = Course(
        course_code=course_code,
        course_name=course_name,
        level_id=level_id,
        description=description,
        duration_hours=duration_hours,
        course_status=course_status
    )

    try:
        db.session.add(course)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ValueError("Không thể thêm khóa học. Vui lòng kiểm tra lại dữ liệu.")


def update_course(course_id, course_code, course_name, level_id,
                  description, duration_hours, course_status):

    course = Course.query.get(course_id)

    if course is None:
        raise ValueError("Không tìm thấy khóa học.")

    course_code = (course_code or "").strip().upper()
    course_name = (course_name or "").strip()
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

    level = CourseLevel.query.get(level_id)

    if level is None:
        raise ValueError("Cấp độ khóa học không tồn tại.")

    duplicate = Course.query.filter(
        Course.course_code.__eq__(course_code),
        Course.course_id != course_id
    ).first()

    if duplicate:
        raise ValueError("Mã khóa học đã tồn tại.")

    course.course_code = course_code
    course.course_name = course_name
    course.level_id = level_id
    course.description = description
    course.duration_hours = duration_hours
    course.course_status = course_status

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ValueError("Không thể cập nhật khóa học.")


def delete_course(course_id):
    course = Course.query.get(course_id)

    if course is None:
        raise ValueError("Không tìm thấy khóa học.")

    try:
        db.session.delete(course)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ValueError(
            "Không thể xóa khóa học đã có lớp học. "
            "Hãy chuyển trạng thái sang Ngừng hoạt động."
        )
