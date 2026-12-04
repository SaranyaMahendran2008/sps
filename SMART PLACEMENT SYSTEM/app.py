
import os
import uuid

from datetime import datetime, date

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    send_from_directory
)

from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from models import db, Student, Recruiter, Job, JobApplication


# --------------------------------------------------
# FLASK CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "sps_secret_key_change_later")

database_url = os.getenv("DATABASE_URL")

if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    # /tmp is writable on Vercel. Use a hosted database for production data.
    if os.getenv("VERCEL"):
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:////tmp/sps_database.db"
    else:
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

if os.getenv("VERCEL"):
    UPLOAD_FOLDER = os.path.join("/tmp", "sps_uploads", "resumes")
else:
    UPLOAD_FOLDER = os.path.join(
        app.root_path,
        "static",
        "uploads",
        "resumes"
    )

ALLOWED_EXTENSIONS = {"pdf", "doc", "docx"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db.init_app(app)

with app.app_context():
    db.create_all()


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def check_job_eligibility(student, job):

    if job.required_cgpa is not None:
        if student.cgpa is None or student.cgpa < job.required_cgpa:
            return False

    if job.graduation_year is not None:
        if (
            student.graduation_year is None
            or student.graduation_year != job.graduation_year
        ):
            return False

    return True


# --------------------------------------------------
# HOME PAGE
# --------------------------------------------------

@app.route("/")
def home():
    return render_template("index.html")


# --------------------------------------------------
# STUDENT REGISTRATION
# --------------------------------------------------

@app.route("/student-register", methods=["GET", "POST"])
def student_register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        register_number = request.form.get("register_number", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()

        department = request.form.get("department", "").strip()
        year = request.form.get("year", "").strip()

        cgpa_value = request.form.get("cgpa", "").strip()
        graduation_year_value = request.form.get("graduation_year", "").strip()

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not all([
            full_name,
            register_number,
            email,
            phone,
            username,
            password
        ]):
            flash("Please fill in all required fields.", "danger")
            return render_template("student_register.html")

        if Student.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
            return render_template("student_register.html")

        if Student.query.filter_by(register_number=register_number).first():
            flash("Register number already exists.", "danger")
            return render_template("student_register.html")

        if Student.query.filter_by(username=username).first():
            flash("Username already exists.", "danger")
            return render_template("student_register.html")

        try:
            cgpa = float(cgpa_value) if cgpa_value else None
            graduation_year = (
                int(graduation_year_value)
                if graduation_year_value else None
            )

            if cgpa is not None and not 0 <= cgpa <= 10:
                raise ValueError

        except ValueError:
            flash("Please enter a valid CGPA and graduation year.", "danger")
            return render_template("student_register.html")

        student = Student(
            full_name=full_name,
            register_number=register_number,
            email=email,
            phone=phone,
            department=department,
            year=year,
            cgpa=cgpa,
            graduation_year=graduation_year,
            username=username,
            password_hash=generate_password_hash(password)
        )

        db.session.add(student)
        db.session.commit()

        flash("Student registration successful! Please log in.", "success")

        return redirect(url_for("student_login"))

    return render_template("student_register.html")


# --------------------------------------------------
# STUDENT LOGIN
# --------------------------------------------------

@app.route("/student-login", methods=["GET", "POST"])
def student_login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        student = Student.query.filter_by(username=username).first()

        if student and check_password_hash(student.password_hash, password):

            session.clear()
            session["student_id"] = student.id

            flash("Login successful!", "success")

            return redirect(url_for("student_dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("student_login.html")


# --------------------------------------------------
# STUDENT DASHBOARD
# --------------------------------------------------

@app.route("/student-dashboard")
def student_dashboard():

    if "student_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(session["student_id"])

    return render_template(
        "student_dashboard.html",
        student=student
    )


# --------------------------------------------------
# STUDENT PROFILE
# --------------------------------------------------

@app.route("/student-profile")
def student_profile():

    if "student_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(session["student_id"])

    return render_template(
        "student_profile.html",
        student=student
    )


# --------------------------------------------------
# EDIT STUDENT PROFILE
# --------------------------------------------------

@app.route("/student-edit-profile", methods=["GET", "POST"])
def student_edit_profile():

    if "student_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(session["student_id"])

    if request.method == "POST":

        student.full_name = request.form.get("full_name", "").strip()
        student.phone = request.form.get("phone", "").strip()
        student.department = request.form.get("department", "").strip()
        student.year = request.form.get("year", "").strip()

        cgpa_value = request.form.get("cgpa", "").strip()
        graduation_year_value = request.form.get("graduation_year", "").strip()

        try:
            student.cgpa = float(cgpa_value) if cgpa_value else None

            student.graduation_year = (
                int(graduation_year_value)
                if graduation_year_value else None
            )

            if student.cgpa is not None and not 0 <= student.cgpa <= 10:
                raise ValueError

        except ValueError:
            flash("Please enter valid CGPA and graduation year values.", "danger")

            return render_template(
                "student_edit_profile.html",
                student=student
            )

        db.session.commit()

        flash("Profile updated successfully!", "success")

        return redirect(url_for("student_profile"))

    return render_template(
        "student_edit_profile.html",
        student=student
    )


# --------------------------------------------------
# STUDENT RESUME UPLOAD
# --------------------------------------------------

@app.route("/student-resume", methods=["GET", "POST"])
def student_resume():

    if "student_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(session["student_id"])

    if request.method == "POST":

        if "resume" not in request.files:
            flash("Please select a resume file.", "danger")
            return redirect(url_for("student_resume"))

        file = request.files["resume"]

        if file.filename == "":
            flash("No file selected.", "danger")
            return redirect(url_for("student_resume"))

        if not allowed_file(file.filename):
            flash("Only PDF, DOC, and DOCX files are allowed.", "danger")
            return redirect(url_for("student_resume"))

        original_filename = secure_filename(file.filename)

        extension = original_filename.rsplit(".", 1)[1].lower()

        unique_filename = (
            str(uuid.uuid4()) + "." + extension
        )

        file.save(os.path.join(UPLOAD_FOLDER, unique_filename))

        old_filename = student.resume_filename

        student.resume_filename = unique_filename

        try:
            db.session.commit()

        except Exception:
            db.session.rollback()

            new_path = os.path.join(UPLOAD_FOLDER, unique_filename)

            if os.path.exists(new_path):
                os.remove(new_path)

            flash("Could not save the resume. Please try again.", "danger")
            return redirect(url_for("student_resume"))

        if old_filename:
            old_path = os.path.join(UPLOAD_FOLDER, old_filename)

            if os.path.exists(old_path):
                os.remove(old_path)

        flash("Resume uploaded successfully!", "success")

        return redirect(url_for("student_resume"))

    return render_template(
        "student_resume.html",
        student=student
    )


# --------------------------------------------------
# STUDENT VIEW AVAILABLE JOBS
# --------------------------------------------------

@app.route("/student-jobs")
def student_jobs():

    if "student_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(session["student_id"])

    search = request.args.get("search", "").strip()
    location = request.args.get("location", "").strip()
    job_type = request.args.get("job_type", "").strip()

    query = Job.query.filter(
        (Job.deadline == None) |
        (Job.deadline >= date.today())
    )

    if search:
        query = query.filter(
            (Job.job_title.ilike(f"%{search}%")) |
            (Job.company_name.ilike(f"%{search}%"))
        )

    if location:
        query = query.filter(
            Job.location.ilike(f"%{location}%")
        )

    if job_type:
        query = query.filter(
            Job.job_type.ilike(job_type)
        )

    jobs = query.order_by(Job.created_at.desc()).all()

    applications = JobApplication.query.filter_by(
        student_id=student.id
    ).all()

    applied_job_ids = [
        application.job_id for application in applications
    ]

    job_eligibility = {
        job.id: check_job_eligibility(student, job)
        for job in jobs
    }

    return render_template(
        "student_jobs.html",
        student=student,
        jobs=jobs,
        applied_job_ids=applied_job_ids,
        job_eligibility=job_eligibility,
        search=search,
        location=location,
        job_type=job_type
    )


# --------------------------------------------------
# APPLY FOR JOB
# --------------------------------------------------

@app.route("/apply-job/<int:job_id>", methods=["POST"])
def apply_job(job_id):

    if "student_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(session["student_id"])
    job = Job.query.get_or_404(job_id)

    if job.deadline and job.deadline < date.today():
        flash("The application deadline has passed.", "danger")
        return redirect(url_for("student_jobs"))

    if not check_job_eligibility(student, job):
        flash("You are not eligible for this job.", "danger")
        return redirect(url_for("student_jobs"))

    existing_application = JobApplication.query.filter_by(
        student_id=student.id,
        job_id=job.id
    ).first()

    if existing_application:
        flash("You have already applied for this job.", "warning")
        return redirect(url_for("student_jobs"))

    application = JobApplication(
        student_id=student.id,
        job_id=job.id,
        status="Applied"
    )

    db.session.add(application)
    db.session.commit()

    flash("Job application submitted successfully!", "success")

    return redirect(url_for("student_applications"))


# --------------------------------------------------
# STUDENT APPLICATIONS
# --------------------------------------------------

@app.route("/student-applications")
def student_applications():

    if "student_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(session["student_id"])

    applications = JobApplication.query.filter_by(
        student_id=student.id
    ).order_by(JobApplication.applied_at.desc()).all()

    return render_template(
        "student_applications.html",
        student=student,
        applications=applications
    )


# --------------------------------------------------
# STUDENT LOGOUT
# --------------------------------------------------

@app.route("/student-logout")
def student_logout():

    session.clear()

    flash("You have been logged out.", "success")

    return redirect(url_for("home"))


# --------------------------------------------------
# RECRUITER REGISTRATION
# --------------------------------------------------

@app.route("/recruiter-register", methods=["GET", "POST"])
def recruiter_register():

    if request.method == "POST":

        company_name = request.form.get("company_name", "").strip()
        website = request.form.get("website", "").strip()
        company_email = request.form.get("company_email", "").strip()
        industry = request.form.get("industry", "").strip()

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not all([
            company_name,
            company_email,
            username,
            password
        ]):
            flash("Please fill in all required fields.", "danger")
            return render_template("recruiter_register.html")

        if Recruiter.query.filter_by(company_email=company_email).first():
            flash("Company email already registered.", "danger")
            return render_template("recruiter_register.html")

        if Recruiter.query.filter_by(username=username).first():
            flash("Username already exists.", "danger")
            return render_template("recruiter_register.html")

        recruiter = Recruiter(
            company_name=company_name,
            website=website,
            company_email=company_email,
            industry=industry,
            username=username,
            password_hash=generate_password_hash(password)
        )

        db.session.add(recruiter)
        db.session.commit()

        flash("Company registration successful! Please log in.", "success")

        return redirect(url_for("recruiter_login"))

    return render_template("recruiter_register.html")


# --------------------------------------------------
# RECRUITER LOGIN
# --------------------------------------------------

@app.route("/recruiter-login", methods=["GET", "POST"])
def recruiter_login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        recruiter = Recruiter.query.filter_by(
            username=username
        ).first()

        if recruiter and check_password_hash(
            recruiter.password_hash,
            password
        ):

            session.clear()
            session["recruiter_id"] = recruiter.id

            flash("Login successful!", "success")

            return redirect(url_for("recruiter_dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("recruiter_login.html")


# --------------------------------------------------
# RECRUITER DASHBOARD WITH STATISTICS
# --------------------------------------------------

@app.route("/recruiter-dashboard")
def recruiter_dashboard():

    if "recruiter_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("recruiter_login"))

    recruiter = Recruiter.query.get_or_404(
        session["recruiter_id"]
    )

    jobs = Job.query.filter_by(
        recruiter_id=recruiter.id
    ).order_by(Job.created_at.desc()).all()

    total_jobs = len(jobs)

    total_applications = (
        JobApplication.query
        .join(Job)
        .filter(Job.recruiter_id == recruiter.id)
        .count()
    )

    shortlisted_count = (
        JobApplication.query
        .join(Job)
        .filter(
            Job.recruiter_id == recruiter.id,
            JobApplication.status == "Shortlisted"
        )
        .count()
    )

    selected_count = (
        JobApplication.query
        .join(Job)
        .filter(
            Job.recruiter_id == recruiter.id,
            JobApplication.status == "Selected"
        )
        .count()
    )

    rejected_count = (
        JobApplication.query
        .join(Job)
        .filter(
            Job.recruiter_id == recruiter.id,
            JobApplication.status == "Rejected"
        )
        .count()
    )

    return render_template(
        "recruiter_dashboard.html",
        recruiter=recruiter,
        jobs=jobs,
        total_jobs=total_jobs,
        total_applications=total_applications,
        shortlisted_count=shortlisted_count,
        selected_count=selected_count,
        rejected_count=rejected_count
    )


# --------------------------------------------------
# POST A NEW JOB
# --------------------------------------------------

@app.route("/post-job", methods=["GET", "POST"])
def post_job():

    if "recruiter_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("recruiter_login"))

    recruiter = Recruiter.query.get_or_404(
        session["recruiter_id"]
    )

    if request.method == "POST":

        job_title = request.form.get("job_title", "").strip()
        job_description = request.form.get("job_description", "").strip()

        location = request.form.get("location", "").strip()
        job_type = request.form.get("job_type", "").strip()
        salary = request.form.get("salary", "").strip()

        eligibility = request.form.get("eligibility", "").strip()

        required_cgpa_value = request.form.get(
            "required_cgpa", ""
        ).strip()

        graduation_year_value = request.form.get(
            "graduation_year", ""
        ).strip()

        deadline_value = request.form.get("deadline", "").strip()

        if not job_title or not job_description:
            flash("Job title and description are required.", "danger")

            return render_template(
                "post_job.html",
                recruiter=recruiter,
                today=date.today().isoformat()
            )

        try:

            required_cgpa = (
                float(required_cgpa_value)
                if required_cgpa_value else None
            )

            graduation_year = (
                int(graduation_year_value)
                if graduation_year_value else None
            )

            deadline = (
                datetime.strptime(
                    deadline_value,
                    "%Y-%m-%d"
                ).date()
                if deadline_value else None
            )

            if required_cgpa is not None and not 0 <= required_cgpa <= 10:
                raise ValueError

            if deadline and deadline < date.today():
                flash("Deadline cannot be in the past.", "danger")

                return render_template(
                    "post_job.html",
                    recruiter=recruiter,
                    today=date.today().isoformat()
                )

        except ValueError:

            flash("Please enter valid job details.", "danger")

            return render_template(
                "post_job.html",
                recruiter=recruiter,
                today=date.today().isoformat()
            )

        job = Job(
            recruiter_id=recruiter.id,
            job_title=job_title,
            company_name=recruiter.company_name,
            job_description=job_description,
            location=location,
            job_type=job_type,
            salary=salary,
            eligibility=eligibility,
            required_cgpa=required_cgpa,
            graduation_year=graduation_year,
            deadline=deadline
        )

        db.session.add(job)
        db.session.commit()

        flash("Job posted successfully!", "success")

        return redirect(url_for("recruiter_dashboard"))

    return render_template(
        "post_job.html",
        recruiter=recruiter,
        today=date.today().isoformat()
    )


# --------------------------------------------------
# EDIT AN EXISTING JOB
# --------------------------------------------------

@app.route("/edit-job/<int:job_id>", methods=["GET", "POST"])
def edit_job(job_id):

    if "recruiter_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("recruiter_login"))

    recruiter_id = session["recruiter_id"]

    job = Job.query.filter_by(
        id=job_id,
        recruiter_id=recruiter_id
    ).first_or_404()

    if request.method == "POST":

        job.job_title = request.form.get(
            "job_title", ""
        ).strip()

        job.job_description = request.form.get(
            "job_description", ""
        ).strip()

        job.location = request.form.get(
            "location", ""
        ).strip()

        job.job_type = request.form.get(
            "job_type", ""
        ).strip()

        job.salary = request.form.get(
            "salary", ""
        ).strip()

        job.eligibility = request.form.get(
            "eligibility", ""
        ).strip()

        required_cgpa = request.form.get(
            "required_cgpa", ""
        ).strip()

        graduation_year = request.form.get(
            "graduation_year", ""
        ).strip()

        deadline = request.form.get(
            "deadline", ""
        ).strip()

        if not job.job_title or not job.job_description:

            flash("Job title and description are required.", "danger")

            return render_template(
                "edit_job.html",
                job=job
            )

        try:

            job.required_cgpa = (
                float(required_cgpa)
                if required_cgpa else None
            )

            job.graduation_year = (
                int(graduation_year)
                if graduation_year else None
            )

            job.deadline = (
                datetime.strptime(
                    deadline,
                    "%Y-%m-%d"
                ).date()
                if deadline else None
            )

            if job.required_cgpa is not None:
                if not 0 <= job.required_cgpa <= 10:
                    raise ValueError

        except ValueError:

            flash(
                "Please enter valid CGPA, graduation year, and deadline values.",
                "danger"
            )

            return render_template(
                "edit_job.html",
                job=job
            )

        db.session.commit()

        flash("Job updated successfully!", "success")

        return redirect(url_for("recruiter_dashboard"))

    return render_template(
        "edit_job.html",
        job=job
    )


# --------------------------------------------------
# DELETE A JOB
# --------------------------------------------------

@app.route("/delete-job/<int:job_id>", methods=["POST"])
def delete_job(job_id):

    if "recruiter_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("recruiter_login"))

    job = Job.query.filter_by(
        id=job_id,
        recruiter_id=session["recruiter_id"]
    ).first_or_404()

    # Delete applications associated with this job first.
    JobApplication.query.filter_by(
        job_id=job.id
    ).delete()

    db.session.delete(job)
    db.session.commit()

    flash(
        "Job and its applications deleted successfully.",
        "success"
    )

    return redirect(url_for("recruiter_dashboard"))


# --------------------------------------------------
# RECRUITER VIEW APPLICATIONS
# --------------------------------------------------

@app.route("/recruiter-applications")
def recruiter_applications():

    if "recruiter_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("recruiter_login"))

    recruiter_id = session["recruiter_id"]

    applications = (
        JobApplication.query
        .join(Job)
        .filter(Job.recruiter_id == recruiter_id)
        .order_by(JobApplication.applied_at.desc())
        .all()
    )

    return render_template(
        "recruiter_applications.html",
        applications=applications
    )


# --------------------------------------------------
# UPDATE APPLICATION STATUS
# --------------------------------------------------

@app.route(
    "/update-application-status/<int:application_id>",
    methods=["POST"]
)
def update_application_status(application_id):

    if "recruiter_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("recruiter_login"))

    application = JobApplication.query.get_or_404(
        application_id
    )

    if application.job.recruiter_id != session["recruiter_id"]:
        flash("You are not authorized to update this application.", "danger")
        return redirect(url_for("recruiter_applications"))

    new_status = request.form.get("status", "").strip()

    allowed_statuses = [
        "Applied",
        "Shortlisted",
        "Rejected",
        "Selected"
    ]

    if new_status not in allowed_statuses:
        flash("Invalid application status.", "danger")
        return redirect(url_for("recruiter_applications"))

    application.status = new_status

    db.session.commit()

    flash("Application status updated successfully!", "success")

    return redirect(url_for("recruiter_applications"))


# --------------------------------------------------
# RECRUITER VIEW STUDENT RESUME
# --------------------------------------------------

@app.route("/recruiter-resume/<int:student_id>")
def recruiter_resume(student_id):

    if "recruiter_id" not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for("recruiter_login"))

    recruiter_id = session["recruiter_id"]

    student = Student.query.get_or_404(student_id)

    # Confirm that this recruiter has received an application
    # from this student for one of their jobs.
    application = (
        JobApplication.query
        .join(Job)
        .filter(
            JobApplication.student_id == student.id,
            Job.recruiter_id == recruiter_id
        )
        .first()
    )

    if not application:
        flash("You are not authorized to view this resume.", "danger")
        return redirect(url_for("recruiter_applications"))

    if not student.resume_filename:
        flash("This student has not uploaded a resume.", "warning")
        return redirect(url_for("recruiter_applications"))

    return send_from_directory(
        UPLOAD_FOLDER,
        student.resume_filename,
        as_attachment=False
    )


# --------------------------------------------------
# RECRUITER LOGOUT
# --------------------------------------------------

@app.route("/recruiter-logout")
def recruiter_logout():

    session.clear()

    flash("You have been logged out.", "success")

    return redirect(url_for("home"))


# --------------------------------------------------
# FILE SIZE ERROR
# --------------------------------------------------

@app.errorhandler(413)
def file_too_large(error):

    flash("File is too large. Maximum allowed size is 5 MB.", "danger")

    if "student_id" in session:
        return redirect(url_for("student_resume"))

    return redirect(url_for("home"))


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)
