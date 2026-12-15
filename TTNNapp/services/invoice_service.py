from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from secrets import token_hex
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from ..extensions import db

PAYMENT_METHODS = ("CASH", "BANK_TRANSFER", "ONLINE")


def get_enrollments_without_invoice():
    result = db.session.execute(
        text("""
            SELECT
                e.enrollment_id,
                e.enrollment_status,
                s.student_code,
                u.full_name,
                c.class_code,
                co.course_name,
                cl.tuition_fee
            FROM enrollments e
            JOIN students s ON e.student_id = s.student_id
            JOIN users u ON s.user_id = u.user_id
            JOIN classes c ON e.class_id = c.class_id
            JOIN courses co ON c.course_id = co.course_id
            JOIN course_levels cl ON co.level_id = cl.level_id
            LEFT JOIN invoices i ON e.enrollment_id = i.enrollment_id
            WHERE e.enrollment_status IN ('CONFIRMED', 'STUDYING')
              AND i.invoice_id IS NULL
            ORDER BY e.enrollment_date DESC
        """)
    )
    return result.mappings().all()


def get_invoices(keyword=None, status=None):
    conditions = []
    params = {}

    if keyword:
        conditions.append("""
            (
                i.invoice_code LIKE :keyword
                OR u.full_name LIKE :keyword
                OR s.student_code LIKE :keyword
                OR co.course_name LIKE :keyword
            )
        """)
        params["keyword"] = f"%{keyword.strip()}%"

    if status:
        conditions.append("i.invoice_status = :status")
        params["status"] = status

    where_clause = ""

    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    query = f"""
        SELECT
            i.invoice_id,
            i.invoice_code,
            i.issue_date,
            i.due_date,
            i.tuition_amount,
            i.discount_amount,
            i.total_amount,
            i.invoice_status,
            s.student_code,
            u.full_name,
            co.course_name,
            COALESCE(p.paid_amount, 0) AS paid_amount,
            p.latest_payment_date
        FROM invoices i
        JOIN enrollments e ON i.enrollment_id = e.enrollment_id
        JOIN students s ON e.student_id = s.student_id
        JOIN users u ON s.user_id = u.user_id
        JOIN classes c ON e.class_id = c.class_id
        JOIN courses co ON c.course_id = co.course_id
        LEFT JOIN (
            SELECT
                invoice_id,
                SUM(payment_amount) AS paid_amount,
                MAX(payment_date) AS latest_payment_date
            FROM payments
            WHERE payment_status = 'SUCCESS'
            GROUP BY invoice_id
        ) p ON i.invoice_id = p.invoice_id
        {where_clause}
        ORDER BY i.issue_date DESC
    """

    result = db.session.execute(text(query), params)
    return result.mappings().all()


def create_invoice(enrollment_id, created_by_user_id, discount_amount=0, due_date=None, note=None):
    enrollment = db.session.execute(
        text("""
            SELECT
                e.enrollment_id,
                e.enrollment_status,
                cl.tuition_fee
            FROM enrollments e
            JOIN classes c ON e.class_id = c.class_id
            JOIN courses co ON c.course_id = co.course_id
            JOIN course_levels cl ON co.level_id = cl.level_id
            WHERE e.enrollment_id = :enrollment_id
        """),
        {"enrollment_id": enrollment_id}
    ).mappings().first()

    if enrollment is None:
        raise ValueError("Không tìm thấy đăng ký học.")

    if enrollment["enrollment_status"] not in ("CONFIRMED", "STUDYING"):
        raise ValueError("Đăng ký học chưa được xác nhận.")

    existing = db.session.execute(
        text("""
            SELECT invoice_id
            FROM invoices
            WHERE enrollment_id = :enrollment_id
        """),
        {"enrollment_id": enrollment_id}
    ).first()

    if existing:
        raise ValueError("Đăng ký này đã có hóa đơn.")

    try:
        discount_amount = Decimal(str(discount_amount))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Mức giảm giá không hợp lệ.")

    tuition_amount = Decimal(str(enrollment["tuition_fee"]))

    if not discount_amount.is_finite():
        raise ValueError("Mức giảm giá không hợp lệ.")

    if discount_amount < 0 or discount_amount > tuition_amount:
        raise ValueError("Mức giảm giá không hợp lệ.")

    total_amount = tuition_amount - discount_amount

    if due_date:
        try:
            due_date = date.fromisoformat(due_date)
        except (ValueError, TypeError):
            raise ValueError("Ngày đến hạn không hợp lệ.")

    invoice_code = (
        "HD"
        + datetime.now().strftime("%Y%m%d%H%M%S")
        + "-"
        + str(enrollment_id)
    )

    try:
        result = db.session.execute(
            text("""
                INSERT INTO invoices (
                    enrollment_id,
                    invoice_code,
                    created_by_user_id,
                    due_date,
                    tuition_amount,
                    discount_amount,
                    total_amount,
                    invoice_status,
                    note
                )
                VALUES (
                    :enrollment_id,
                    :invoice_code,
                    :created_by_user_id,
                    :due_date,
                    :tuition_amount,
                    :discount_amount,
                    :total_amount,
                    'UNPAID',
                    :note
                )
            """),
            {
                "enrollment_id": enrollment_id,
                "invoice_code": invoice_code,
                "created_by_user_id": created_by_user_id,
                "due_date": due_date,
                "tuition_amount": tuition_amount,
                "discount_amount": discount_amount,
                "total_amount": total_amount,
                "note": note.strip() if note else None
            }
        )

        invoice_id = result.lastrowid
        db.session.commit()
        return invoice_id

    except IntegrityError as error:
        db.session.rollback()
        raise ValueError("Không thể tạo hóa đơn cho đăng ký này.") from error


def record_payment(invoice_id, payment_amount, payment_method, received_by_user_id):
    try:
        payment_amount = Decimal(str(payment_amount))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Số tiền thanh toán không hợp lệ.")

    if not payment_amount.is_finite() or payment_amount <= 0:
        raise ValueError("Số tiền thanh toán phải lớn hơn 0.")

    payment_amount = payment_amount.quantize(Decimal("0.01"))
    payment_method = (payment_method or "").strip().upper()

    if payment_method not in PAYMENT_METHODS:
        raise ValueError("Phương thức thanh toán không hợp lệ.")

    try:
        invoice = db.session.execute(
            text("""
                SELECT invoice_id, total_amount, invoice_status
                FROM invoices
                WHERE invoice_id = :invoice_id
                FOR UPDATE
            """),
            {"invoice_id": invoice_id}
        ).mappings().first()

        if invoice is None:
            raise ValueError("Không tìm thấy hóa đơn.")

        if invoice["invoice_status"] not in ("UNPAID", "PARTIALLY_PAID"):
            raise ValueError("Hóa đơn không thể tiếp tục thanh toán.")

        paid_before = db.session.execute(
            text("""
                SELECT COALESCE(SUM(payment_amount), 0)
                FROM payments
                WHERE invoice_id = :invoice_id
                  AND payment_status = 'SUCCESS'
            """),
            {"invoice_id": invoice_id}
        ).scalar_one()

        remaining = Decimal(str(invoice["total_amount"])) - Decimal(str(paid_before))

        if payment_amount > remaining:
            raise ValueError("Số tiền thanh toán vượt quá số tiền còn nợ.")

        paid_total = Decimal(str(paid_before)) + payment_amount

        new_status = (
            "PAID"
            if paid_total >= Decimal(str(invoice["total_amount"]))
            else "PARTIALLY_PAID"
        )

        payment_code = (
            "TT"
            + datetime.now().strftime("%Y%m%d%H%M%S")
            + token_hex(3).upper()
        )

        db.session.execute(
            text("""
                INSERT INTO payments (
                    invoice_id,
                    payment_code,
                    payment_method,
                    payment_amount,
                    payment_status,
                    received_by_user_id,
                    payment_date
                )
                VALUES (
                    :invoice_id,
                    :payment_code,
                    :payment_method,
                    :payment_amount,
                    'SUCCESS',
                    :received_by_user_id,
                    NOW()
                )
            """),
            {
                "invoice_id": invoice_id,
                "payment_code": payment_code,
                "payment_method": payment_method,
                "payment_amount": payment_amount,
                "received_by_user_id": received_by_user_id
            }
        )

        db.session.execute(
            text("""
                UPDATE invoices
                SET invoice_status = :invoice_status
                WHERE invoice_id = :invoice_id
            """),
            {
                "invoice_id": invoice_id,
                "invoice_status": new_status
            }
        )

        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
def get_payment_history(keyword=None):
    conditions = []
    params = {}

    if keyword:
        conditions.append("""
            (
                p.payment_code LIKE :keyword
                OR i.invoice_code LIKE :keyword
                OR u.full_name LIKE :keyword
                OR s.student_code LIKE :keyword
                OR co.course_name LIKE :keyword
            )
        """)
        params["keyword"] = f"%{keyword.strip()}%"

    where_clause = ""

    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    query = f"""
        SELECT
            p.payment_id,
            p.payment_code,
            p.payment_method,
            p.payment_amount,
            p.payment_status,
            p.payment_date,
            p.created_at,
            i.invoice_code,
            u.full_name,
            s.student_code,
            co.course_name,
            receiver.full_name AS receiver_name
        FROM payments p
        JOIN invoices i ON p.invoice_id = i.invoice_id
        JOIN enrollments e ON i.enrollment_id = e.enrollment_id
        JOIN students s ON e.student_id = s.student_id
        JOIN users u ON s.user_id = u.user_id
        JOIN classes c ON e.class_id = c.class_id
        JOIN courses co ON c.course_id = co.course_id
        LEFT JOIN users receiver ON p.received_by_user_id = receiver.user_id
        {where_clause}
        ORDER BY p.payment_date DESC, p.created_at DESC
    """

    result = db.session.execute(text(query), params)
    return result.mappings().all()