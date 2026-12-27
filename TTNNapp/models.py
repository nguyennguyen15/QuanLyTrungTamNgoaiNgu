
from datetime import datetime, date
from sqlalchemy import (
    BigInteger, Date, DateTime, ForeignKey,
    String, Integer, Numeric, Text, text
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from decimal import Decimal
from .extensions import db


class Role(db.Model):
    __tablename__ = "roles"

    role_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    role_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    role_name: Mapped[str] = mapped_column(String(100), nullable=False)

    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(db.Model):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.role_id"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    account_status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"), nullable=False)

    role: Mapped[Role] = relationship(back_populates="users")


class Student(db.Model):
    __tablename__ = "students"
    student_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), unique=True, nullable=False)
    student_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    date_of_birth: Mapped[object | None] = mapped_column(Date)


class Teacher(db.Model):
    __tablename__ = "teachers"
    teacher_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), unique=True, nullable=False)
    teacher_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    specialization: Mapped[str | None] = mapped_column(String(150))


class Employee(db.Model):
    __tablename__ = "employees"
    employee_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), unique=True, nullable=False)
    employee_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    position: Mapped[str | None] = mapped_column(String(100))
class CourseLevel(db.Model):
    __tablename__ = "course_levels"

    level_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    level_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    level_name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    tuition_fee: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)

    courses: Mapped[list["Course"]] = relationship(back_populates="level")


class Course(db.Model):
    __tablename__ = "courses"

    course_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("course_levels.level_id"), nullable=False)
    course_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    course_name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    duration_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    course_status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")

    level: Mapped["CourseLevel"] = relationship(back_populates="courses")
class AcademicTerm(db.Model):
    __tablename__ = "academic_terms"

    term_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    term_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    term_name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    term_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PLANNED")

    grading_schemes: Mapped[list["GradingScheme"]] = relationship(back_populates="term")
    classes: Mapped[list["Class"]] = relationship(back_populates="term")


class GradingScheme(db.Model):
    __tablename__ = "grading_schemes"

    scheme_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    term_id: Mapped[int] = mapped_column(ForeignKey("academic_terms.term_id"), nullable=False)
    level_id: Mapped[int] = mapped_column(ForeignKey("course_levels.level_id"), nullable=False)
    scheme_name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"), nullable=False)

    term: Mapped["AcademicTerm"] = relationship(back_populates="grading_schemes")
    level: Mapped["CourseLevel"] = relationship()
    classes: Mapped[list["Class"]] = relationship(back_populates="scheme")


class Class(db.Model):
    __tablename__ = "classes"

    class_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.course_id"), nullable=False)
    term_id: Mapped[int] = mapped_column(ForeignKey("academic_terms.term_id"), nullable=False)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.teacher_id"), nullable=False)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("grading_schemes.scheme_id"), nullable=False)
    class_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    class_name: Mapped[str] = mapped_column(String(150), nullable=False)
    max_students: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    class_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PLANNED")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"), nullable=False)

    course: Mapped["Course"] = relationship()
    term: Mapped["AcademicTerm"] = relationship(back_populates="classes")
    teacher: Mapped["Teacher"] = relationship()
    scheme: Mapped["GradingScheme"] = relationship(back_populates="classes")
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="class_record")


class Enrollment(db.Model):
    __tablename__ = "enrollments"

    enrollment_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.student_id"), nullable=False)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.class_id"), nullable=False)
    registered_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    enrollment_date: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"), nullable=False)
    enrollment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    note: Mapped[str | None] = mapped_column(String(255))

    class_record: Mapped["Class"] = relationship(back_populates="enrollments")
class Invoice(db.Model):
    __tablename__ = "invoices"

    invoice_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.enrollment_id"), unique=True, nullable=False)
    invoice_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    issue_date: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"), nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date)
    tuition_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    invoice_status: Mapped[str] = mapped_column(String(20), nullable=False, default="UNPAID")
    note: Mapped[str | None] = mapped_column(String(255))

    payments: Mapped[list["Payment"]] = relationship(back_populates="invoice")


class Payment(db.Model):
    __tablename__ = "payments"

    payment_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.invoice_id"), nullable=False)
    payment_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(30), nullable=False)
    payment_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    provider_name: Mapped[str | None] = mapped_column(String(50))
    provider_transaction_code: Mapped[str | None] = mapped_column(String(150))
    received_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    payment_date: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"), nullable=False)

    invoice: Mapped["Invoice"] = relationship(back_populates="payments")