from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from secrets import token_hex

from sqlalchemy import or_, func
from sqlalchemy.orm import aliased
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import (
    User,
    Student,
    Teacher,
    Enrollment,
    Class,
    Course,
    CourseLevel,
    Invoice,
    Payment
)


PAYMENT_METHODS = ("CASH", "BANK_TRANSFER", "ONLINE")


def get_enrollments_without_invoice():
    results = db.session.query(
        Enrollment,
        Student.student_code,
        User.full_name,
        Class.class_code,
        Course.course_name,
        CourseLevel.tuition_fee
    ).join(
        Student, Enrollment.student_id == Student.student_id
    ).join(
        User, Student.user_id == User.user_id
    ).join(
        Class, Enrollment.class_id == Class.class_id
    ).join(
        Course, Class.course_id == Course.course_id
    ).join(
        CourseLevel, Course.level_id == CourseLevel.level_id
    ).outerjoin(
        Invoice, Enrollment.enrollment_id == Invoice.enrollment_id
    ).filter(
        Enrollment.enrollment_status.in_(("CONFIRMED", "STUDYING")),
        Invoice.invoice_id.is_(None)
    ).order_by(
        Enrollment.enrollment_date.desc()
    ).all()

    return [
        {
            "enrollment_id": enrollment.enrollment_id,
            "enrollment_status": enrollment.enrollment_status,
            "student_code": student_code,
            "full_name": full_name,
            "class_code": class_code,
            "course_name": course_name,
            "tuition_fee": tuition_fee
        }
        for enrollment, student_code, full_name, class_code, course_name, tuition_fee in results
    ]


def get_invoices(keyword=None, status=None):
    payment_summary = db.session.query(
        Payment.invoice_id.label("invoice_id"),
        func.sum(Payment.payment_amount).label("paid_amount"),
        func.max(Payment.payment_date).label("latest_payment_date")
    ).filter(
        Payment.payment_status == "SUCCESS"
    ).group_by(
        Payment.invoice_id
    ).subquery()

    query = db.session.query(
        Invoice,
        Student.student_code,
        User.full_name,
        Course.course_name,
        func.coalesce(payment_summary.c.paid_amount, 0).label("paid_amount"),
        payment_summary.c.latest_payment_date
    ).join(
        Enrollment, Invoice.enrollment_id == Enrollment.enrollment_id
    ).join(
        Student, Enrollment.student_id == Student.student_id
    ).join(
        User, Student.user_id == User.user_id
    ).join(
        Class, Enrollment.class_id == Class.class_id
    ).join(
        Course, Class.course_id == Course.course_id
    ).outerjoin(
        payment_summary, Invoice.invoice_id == payment_summary.c.invoice_id
    )

    if keyword and keyword.strip():
        keyword = keyword.strip()

        query = query.filter(
            or_(
                Invoice.invoice_code.contains(keyword),
                User.full_name.contains(keyword),
                Student.student_code.contains(keyword),
                Course.course_name.contains(keyword)
            )
        )

    if status:
        query = query.filter(
            Invoice.invoice_status == status
        )

    results = query.order_by(
        Invoice.issue_date.desc()
    ).all()

    return [
        {
            "invoice_id": invoice.invoice_id,
            "invoice_code": invoice.invoice_code,
            "issue_date": invoice.issue_date,
            "due_date": invoice.due_date,
            "tuition_amount": invoice.tuition_amount,
            "discount_amount": invoice.discount_amount,
            "total_amount": invoice.total_amount,
            "invoice_status": invoice.invoice_status,
            "student_code": student_code,
            "full_name": full_name,
            "course_name": course_name,
            "paid_amount": paid_amount,
            "latest_payment_date": latest_payment_date
        }
        for invoice, student_code, full_name, course_name, paid_amount, latest_payment_date in results
    ]


def create_invoice(enrollment_id, created_by_user_id, discount_amount=0, due_date=None, note=None):
    result = db.session.query(
        Enrollment,
        CourseLevel.tuition_fee
    ).join(
        Class, Enrollment.class_id == Class.class_id
    ).join(
        Course, Class.course_id == Course.course_id
    ).join(
        CourseLevel, Course.level_id == CourseLevel.level_id
    ).filter(
        Enrollment.enrollment_id == enrollment_id
    ).first()

    if result is None:
        raise ValueError("Không tìm thấy đăng ký học.")

    enrollment, tuition_fee = result

    if enrollment.enrollment_status not in ("CONFIRMED", "STUDYING"):
        raise ValueError("Đăng ký học chưa được xác nhận.")

    existing = Invoice.query.filter_by(
        enrollment_id=enrollment_id
    ).first()

    if existing:
        raise ValueError("Đăng ký này đã có hóa đơn.")

    try:
        discount_amount = Decimal(str(discount_amount))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Mức giảm giá không hợp lệ.")

    tuition_amount = Decimal(str(tuition_fee))

    if not discount_amount.is_finite():
        raise ValueError("Mức giảm giá không hợp lệ.")

    discount_amount = discount_amount.quantize(Decimal("0.01"))

    if discount_amount < 0 or discount_amount > tuition_amount:
        raise ValueError("Mức giảm giá không hợp lệ.")

    total_amount = tuition_amount - discount_amount

    if due_date:
        try:
            if isinstance(due_date, date):
                due_date = due_date
            else:
                due_date = date.fromisoformat(due_date)
        except (ValueError, TypeError):
            raise ValueError("Ngày đến hạn không hợp lệ.")
    else:
        due_date = None

    invoice_code = (
        "HD"
        + datetime.now().strftime("%Y%m%d%H%M%S")
        + "-"
        + str(enrollment_id)
    )

    new_invoice = Invoice(
        enrollment_id=enrollment_id,
        invoice_code=invoice_code,
        created_by_user_id=created_by_user_id,
        due_date=due_date,
        tuition_amount=tuition_amount,
        discount_amount=discount_amount,
        total_amount=total_amount,
        invoice_status="UNPAID",
        note=note.strip() if note else None
    )

    try:
        db.session.add(new_invoice)
        db.session.flush()
        invoice_id = new_invoice.invoice_id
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

    if not payment_amount.is_finite():
        raise ValueError("Số tiền thanh toán không hợp lệ.")

    payment_amount = payment_amount.quantize(Decimal("0.01"))

    if payment_amount <= 0:
        raise ValueError("Số tiền thanh toán phải lớn hơn 0.")

    payment_method = (payment_method or "").strip().upper()

    if payment_method not in PAYMENT_METHODS:
        raise ValueError("Phương thức thanh toán không hợp lệ.")

    try:
        invoice = Invoice.query.filter_by(
            invoice_id=invoice_id
        ).with_for_update().first()

        if invoice is None:
            raise ValueError("Không tìm thấy hóa đơn.")

        if invoice.invoice_status not in ("UNPAID", "PARTIALLY_PAID"):
            raise ValueError("Hóa đơn không thể tiếp tục thanh toán.")

        paid_before = db.session.query(
            func.coalesce(func.sum(Payment.payment_amount), 0)
        ).filter(
            Payment.invoice_id == invoice_id,
            Payment.payment_status == "SUCCESS"
        ).scalar()

        paid_before = Decimal(str(paid_before or 0))
        remaining = Decimal(str(invoice.total_amount)) - paid_before

        if payment_amount > remaining:
            raise ValueError("Số tiền thanh toán vượt quá số tiền còn nợ.")

        paid_total = paid_before + payment_amount

        new_status = (
            "PAID"
            if paid_total >= Decimal(str(invoice.total_amount))
            else "PARTIALLY_PAID"
        )

        payment_code = (
            "TT"
            + datetime.now().strftime("%Y%m%d%H%M%S")
            + token_hex(3).upper()
        )

        new_payment = Payment(
            invoice_id=invoice_id,
            payment_code=payment_code,
            payment_method=payment_method,
            payment_amount=payment_amount,
            payment_status="SUCCESS",
            received_by_user_id=received_by_user_id,
            payment_date=datetime.now()
        )

        invoice.invoice_status = new_status

        db.session.add(new_payment)
        db.session.commit()

    except Exception:
        db.session.rollback()
        raise


def get_payment_history(keyword=None):
    receiver = aliased(User)

    query = db.session.query(
        Payment,
        Invoice.invoice_code,
        User.full_name,
        Student.student_code,
        Course.course_name,
        receiver.full_name.label("receiver_name")
    ).join(
        Invoice, Payment.invoice_id == Invoice.invoice_id
    ).join(
        Enrollment, Invoice.enrollment_id == Enrollment.enrollment_id
    ).join(
        Student, Enrollment.student_id == Student.student_id
    ).join(
        User, Student.user_id == User.user_id
    ).join(
        Class, Enrollment.class_id == Class.class_id
    ).join(
        Course, Class.course_id == Course.course_id
    ).outerjoin(
        receiver, Payment.received_by_user_id == receiver.user_id
    )

    if keyword and keyword.strip():
        keyword = keyword.strip()

        query = query.filter(
            or_(
                Payment.payment_code.contains(keyword),
                Invoice.invoice_code.contains(keyword),
                User.full_name.contains(keyword),
                Student.student_code.contains(keyword),
                Course.course_name.contains(keyword)
            )
        )

    results = query.order_by(
        Payment.payment_date.desc(),
        Payment.created_at.desc()
    ).all()

    return [
        {
            "payment_id": payment.payment_id,
            "payment_code": payment.payment_code,
            "payment_method": payment.payment_method,
            "payment_amount": payment.payment_amount,
            "payment_status": payment.payment_status,
            "payment_date": payment.payment_date,
            "created_at": payment.created_at,
            "invoice_code": invoice_code,
            "full_name": full_name,
            "student_code": student_code,
            "course_name": course_name,
            "receiver_name": receiver_name
        }
        for payment, invoice_code, full_name, student_code, course_name, receiver_name in results
    ]