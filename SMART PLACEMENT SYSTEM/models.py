
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    full_name = db.Column(db.String(100), nullable=False)
    register_number = db.Column(db.String(30), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(10), nullable=False)

    department = db.Column(db.String(100))
    year = db.Column(db.String(30))
    cgpa = db.Column(db.Float)
    graduation_year = db.Column(db.Integer)

    skills = db.Column(db.Text)

    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    resume_filename = db.Column(db.String(255), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Recruiter(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    company_name = db.Column(db.String(150), nullable=False)
    website = db.Column(db.String(200))
    company_email = db.Column(db.String(120), unique=True, nullable=False)
    industry = db.Column(db.String(100))

    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    recruiter_id = db.Column(
        db.Integer,
        db.ForeignKey("recruiter.id"),
        nullable=False
    )

    job_title = db.Column(db.String(150), nullable=False)
    company_name = db.Column(db.String(150), nullable=False)
    job_description = db.Column(db.Text, nullable=False)

    location = db.Column(db.String(150))
    job_type = db.Column(db.String(50))
    salary = db.Column(db.String(100))

    eligibility = db.Column(db.Text)
    required_skills = db.Column(db.Text)

    required_cgpa = db.Column(db.Float)
    graduation_year = db.Column(db.Integer)

    deadline = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    recruiter = db.relationship("Recruiter", backref="jobs")


class JobApplication(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("student.id"),
        nullable=False
    )

    job_id = db.Column(
        db.Integer,
        db.ForeignKey("job.id"),
        nullable=False
    )

    status = db.Column(db.String(50), default="Applied")
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)

    student = db.relationship("Student", backref="applications")
    job = db.relationship("Job", backref="applications")

    __table_args__ = (
        db.UniqueConstraint(
            "student_id",
            "job_id",
            name="unique_student_job_application"
        ),
    )
