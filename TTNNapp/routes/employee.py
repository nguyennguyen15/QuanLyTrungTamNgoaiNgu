from flask import Blueprint, flash, redirect, render_template, request, url_for, session
from ..decorators import role_required
from ..services.invoice_service import (
    get_enrollments_without_invoice,
    get_invoices,
    create_invoice,
    record_payment
)
from ..services.invoice_service import (
    get_enrollments_without_invoice,
    get_invoices,
    create_invoice,
    record_payment,
    get_payment_history
)
bp = Blueprint("employee", __name__, url_prefix="/employee")


@bp.route("/invoices", methods=["GET", "POST"])
@role_required("STAFF")
def invoices():
    if request.method == "POST":
        try:
            create_invoice(
                request.form["enrollment_id"],
                session["user_id"],
                request.form.get("discount_amount", 0),
                request.form.get("due_date"),
                request.form.get("note")
            )
            flash("Tạo hóa đơn thành công.", "success")
        except ValueError as error:
            flash(str(error), "danger")

        return redirect(url_for("employee.invoices"))

    keyword = request.args.get("q", "")
    status = request.args.get("status", "")

    if status not in ("UNPAID", "PARTIALLY_PAID", "PAID", "CANCELLED"):
        status = ""

    invoice_list = get_invoices(
        keyword=keyword,
        status=status
    )

    enrollments = get_enrollments_without_invoice()

    return render_template(
        "employee/invoices.html",
        invoices=invoice_list,
        enrollments=enrollments,
        keyword=keyword,
        selected_status=status
    )


@bp.post("/invoices/<int:invoice_id>/pay")
@role_required("STAFF")
def pay_invoice(invoice_id):
    try:
        record_payment(
            invoice_id,
            request.form["payment_amount"],
            request.form["payment_method"],
            session["user_id"]
        )
        flash("Ghi nhận thanh toán thành công.", "success")
    except ValueError as error:
        flash(str(error), "danger")

    return redirect(url_for("employee.invoices"))
@bp.get("/payments")
@role_required("STAFF")
def payment_history():
    keyword = request.args.get("q", "")

    payments = get_payment_history(keyword=keyword)

    return render_template(
        "employee/payment_history.html",
        payments=payments,
        keyword=keyword
    )