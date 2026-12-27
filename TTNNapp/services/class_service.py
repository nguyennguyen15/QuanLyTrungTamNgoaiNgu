from datetime import date

from sqlalchemy import or_, func
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import (
    AcademicTerm,
    Class,
    Course,
    CourseLevel,
    Enrollment,
    GradingScheme,
    Teacher,
    User
)


CLASS_STATUSES = ("PLANNED", "OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED")
ACTIVE_ENROLLMENT_STATUSES = ("CONFIRMED", "STUDYING")


def get_class_options():
    courses = Course.query.join(CourseLevel).order_by(Course.course_name).all()

    terms = AcademicTerm.query.order_by(
        AcademicTerm.start_date.desc()
    ).all()

    teachers = db.session.query(
        Teacher,
        User.full_name
    ).join(
        User, Teacher.user_id == User.user_id
    ).filter(
        User.account_status == "ACTIVE"
    ).order_by(
        User.full_name
    ).all()

    schemes = db.session.query(
        GradingScheme,
        AcademicTerm.term_name,
        CourseLevel.level_name
    ).join(
        AcademicTerm, GradingScheme.term_id == AcademicTerm.term_id
    ).join(
        CourseLevel, GradingScheme.level_id == CourseLevel.level_id
    ).order_by(
        AcademicTerm.start_date.desc(),
        CourseLevel.level_name
    ).all()

    return {
        "courses": [
            {
                "course_id": course.course_id,
                "course_code": course.course_code,
                "course_name": course.course_name,
                "level_id": course.level_id,
                "level_name": course.level.level_name,
                "course_status": course.course_status
            }
            for course in courses
        ],
        "terms": [
            {
                "term_id": term.term_id,
                "term_code": term.term_code,
                "term_name": term.term_name,
                "start_date": term.start_date,
                "end_date": term.end_date,
                "term_status": term.term_status
            }
            for term in terms
        ],
        "teachers": [
            {
                "teacher_id": teacher.teacher_id,
                "teacher_code": teacher.teacher_code,
                "full_name": full_name,
                "specialization": teacher.specialization
            }
            for teacher, full_name in teachers
        ],
        "schemes": [
            {
                "scheme_id": scheme.scheme_id,
                "scheme_name": scheme.scheme_name,
                "term_id": scheme.term_id,
                "level_id": scheme.level_id,
                "term_name": term_name,
                "level_name": level_name
            }
            for scheme, term_name, level_name in schemes
        ]
    }


def _get_class_query():
    return db.session.query(
        Class,
        Course.course_code,
        Course.course_name,
        CourseLevel.level_name,
        AcademicTerm.term_code,
        AcademicTerm.term_name,
        Teacher.teacher_code,
        User.full_name
    ).join(
        Course, Class.course_id == Course.course_id
    ).join(
        CourseLevel, Course.level_id == CourseLevel.level_id
    ).join(
        AcademicTerm, Class.term_id == AcademicTerm.term_id
    ).join(
        Teacher, Class.teacher_id == Teacher.teacher_id
    ).join(
        User, Teacher.user_id == User.user_id
    )


def _get_current_student_counts(class_ids):
    if not class_ids:
        return {}

    results = db.session.query(
        Enrollment.class_id,
        func.count(Enrollment.enrollment_id)
    ).filter(
        Enrollment.class_id.in_(class_ids),
        Enrollment.enrollment_status.in_(ACTIVE_ENROLLMENT_STATUSES)
    ).group_by(
        Enrollment.class_id
    ).all()

    return {
        class_id: count
        for class_id, count in results
    }


def _class_to_dict(row, current_students):
    current_class, course_code, course_name, level_name, term_code, term_name, teacher_code, teacher_name = row

    return {
        "class_id": current_class.class_id,
        "class_code": current_class.class_code,
        "class_name": current_class.class_name,
        "course_id": current_class.course_id,
        "term_id": current_class.term_id,
        "teacher_id": current_class.teacher_id,
        "scheme_id": current_class.scheme_id,
        "max_students": current_class.max_students,
        "start_date": current_class.start_date,
        "end_date": current_class.end_date,
        "class_status": current_class.class_status,
        "course_code": course_code,
        "course_name": course_name,
        "level_name": level_name,
        "term_code": term_code,
        "term_name": term_name,
        "teacher_code": teacher_code,
        "teacher_name": teacher_name,
        "current_students": current_students
    }


def get_classes(keyword=None, term_id=None, course_id=None, status=None):
    query = _get_class_query()

    if keyword and keyword.strip():
        keyword = keyword.strip()

        query = query.filter(
            or_(
                Class.class_code.contains(keyword),
                Class.class_name.contains(keyword),
                Course.course_name.contains(keyword),
                User.full_name.contains(keyword)
            )
        )

    if term_id:
        query = query.filter(
            Class.term_id.__eq__(int(term_id))
        )

    if course_id:
        query = query.filter(
            Class.course_id.__eq__(int(course_id))
        )

    if status in CLASS_STATUSES:
        query = query.filter(
            Class.class_status.__eq__(status)
        )

    rows = query.order_by(
        Class.created_at.desc()
    ).all()

    class_ids = [
        row[0].class_id
        for row in rows
    ]

    student_counts = _get_current_student_counts(class_ids)

    return [
        _class_to_dict(
            row,
            student_counts.get(row[0].class_id, 0)
        )
        for row in rows
    ]


def get_class_by_id(class_id):
    row = _get_class_query().filter(
        Class.class_id == class_id
    ).first()

    if row is None:
        return None

    student_counts = _get_current_student_counts([class_id])

    return _class_to_dict(
        row,
        student_counts.get(class_id, 0)
    )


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

    course = Course.query.get(course_id)

    if course is None:
        raise ValueError("Khóa học không tồn tại.")

    term = AcademicTerm.query.get(term_id)

    if term is None:
        raise ValueError("Học kỳ không tồn tại.")

    teacher = db.session.query(
        Teacher
    ).join(
        User, Teacher.user_id == User.user_id
    ).filter(
        Teacher.teacher_id == teacher_id,
        User.account_status == "ACTIVE"
    ).first()

    if teacher is None:
        raise ValueError("Giáo viên không tồn tại hoặc tài khoản đã bị khóa.")

    scheme = GradingScheme.query.filter(
        GradingScheme.scheme_id == scheme_id,
        GradingScheme.term_id == term_id,
        GradingScheme.level_id == course.level_id
    ).first()

    if scheme is None:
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

    duplicate = Class.query.filter(
        Class.class_code == data["class_code"]
    ).first()

    if duplicate:
        raise ValueError("Mã lớp đã tồn tại.")

    new_class = Class(**data)

    try:
        db.session.add(new_class)
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ValueError("Không thể tạo lớp học do dữ liệu đã tồn tại hoặc không hợp lệ.") from exc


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
    current_class = Class.query.get(class_id)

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

    student_counts = _get_current_student_counts([class_id])
    current_students = student_counts.get(class_id, 0)

    if data["max_students"] < current_students:
        raise ValueError(
            "Sĩ số tối đa không thể nhỏ hơn số học viên hiện tại."
        )

    duplicate = Class.query.filter(
        Class.class_code == data["class_code"],
        Class.class_id != class_id
    ).first()

    if duplicate:
        raise ValueError("Mã lớp đã được sử dụng.")

    for key, value in data.items():
        setattr(current_class, key, value)

    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ValueError("Không thể cập nhật lớp học do dữ liệu không hợp lệ.") from exc


def delete_class(class_id):
    current_class = Class.query.get(class_id)

    if current_class is None:
        raise ValueError("Không tìm thấy lớp học.")

    enrollment_count = Enrollment.query.filter_by(
        class_id=class_id
    ).count()

    if enrollment_count:
        raise ValueError(
            "Không thể xóa lớp đã có hồ sơ đăng ký. "
            "Bạn có thể chuyển trạng thái lớp sang Đã hủy."
        )

    try:
        db.session.delete(current_class)
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ValueError(
            "Không thể xóa lớp vì đang có dữ liệu liên quan trong hệ thống."
        ) from exc