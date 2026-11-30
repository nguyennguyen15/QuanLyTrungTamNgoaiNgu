from decimal import Decimal, InvalidOperation
from sqlalchemy import text
from ..extensions import db


def update_level_tuition(level_id, tuition_fee):
    try:
        tuition_fee = Decimal(str(tuition_fee).strip())
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Học phí không hợp lệ.")

    if not tuition_fee.is_finite() or tuition_fee < 0:
        raise ValueError("Học phí phải là số không âm.")

    if tuition_fee > Decimal("9999999999.99"):
        raise ValueError("Học phí vượt quá giới hạn cho phép.")

    tuition_fee = tuition_fee.quantize(Decimal("0.01"))

    level = db.session.execute(
        text("""
            SELECT level_id
            FROM course_levels
            WHERE level_id = :level_id
        """),
        {"level_id": level_id}
    ).first()

    if level is None:
        raise ValueError("Không tìm thấy cấp độ khóa học.")

    try:
        db.session.execute(
            text("""
                UPDATE course_levels
                SET tuition_fee = :tuition_fee
                WHERE level_id = :level_id
            """),
            {
                "level_id": level_id,
                "tuition_fee": tuition_fee
            }
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise ValueError("Không thể cập nhật học phí.")