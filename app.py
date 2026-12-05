import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, make_response, send_from_directory
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from uuid import uuid4

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-demo-secret-key")
DB_NAME = "suggestions.db"
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
app.config["MAX_CONTENT_LENGTH"] = MAX_IMAGE_SIZE + 1024 * 1024
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "Admin123!"  # Demo only: change before any real deployment.


def get_db():
    connection = sqlite3.connect(DB_NAME)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                location TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Submitted',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                image_filename TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        # Safe migration for existing databases created before image uploads.
        columns = {row[1] for row in db.execute("PRAGMA table_info(complaints)").fetchall()}
        if "image_filename" not in columns:
            db.execute("ALTER TABLE complaints ADD COLUMN image_filename TEXT")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            flash("Please log in as an administrator.")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 6:
            flash("Enter all details. Password must be at least 6 characters.")
            return render_template("register.html")
        try:
            with get_db() as db:
                db.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                    (name, email, generate_password_hash(password))
                )
            flash("Registration successful. Please log in.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email is already registered.")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as db:
            user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.")
    return render_template("login.html")


@app.route("/dashboard")
@login_required
def dashboard():
    with get_db() as db:
        complaints = db.execute(
            "SELECT * FROM complaints WHERE user_id = ? ORDER BY created_at DESC",
            (session["user_id"],)
        ).fetchall()
    return render_template("dashboard.html", complaints=complaints)


@app.route("/complaint", methods=["GET", "POST"])
@login_required
def complaint():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        location = request.form.get("location", "").strip()
        description = request.form.get("description", "").strip()
        image = request.files.get("image")
        if not title or not location or not description:
            flash("Please complete all complaint fields.")
        else:
            image_filename = None
            if image and image.filename:
                original_name = secure_filename(image.filename)
                extension = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
                if extension not in ALLOWED_IMAGE_EXTENSIONS:
                    flash("Upload an image in JPG, JPEG, PNG or WEBP format.")
                    return render_template("complaint.html")
                image.stream.seek(0, os.SEEK_END)
                image_size = image.stream.tell()
                image.stream.seek(0)
                if image_size > MAX_IMAGE_SIZE:
                    flash("Image size must be 5 MB or less.")
                    return render_template("complaint.html")
                image_filename = f"{uuid4().hex}.{extension}"
                image.save(os.path.join(UPLOAD_FOLDER, image_filename))
            with get_db() as db:
                db.execute(
                    "INSERT INTO complaints (user_id, title, location, description, image_filename) VALUES (?, ?, ?, ?, ?)",
                    (session["user_id"], title, location, description, image_filename)
                )
            flash("Your complaint has been submitted.")
            return redirect(url_for("dashboard"))
    return render_template("complaint.html")


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    if not (session.get("user_id") or session.get("is_admin")):
        flash("Please log in to view complaint images.")
        return redirect(url_for("login"))
    if not session.get("is_admin"):
        with get_db() as db:
            owned = db.execute(
                "SELECT 1 FROM complaints WHERE image_filename = ? AND user_id = ?",
                (filename, session.get("user_id"))
            ).fetchone()
        if not owned:
            return "Not found", 404
    return send_from_directory(UPLOAD_FOLDER, filename)


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
            session.clear()
            session["is_admin"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Incorrect administrator credentials.")
    return render_template("admin_login.html")


@app.route("/admin")
@admin_required
def admin_dashboard():
    with get_db() as db:
        complaints = db.execute("""
            SELECT complaints.*, users.name AS citizen_name, users.email AS citizen_email
            FROM complaints JOIN users ON complaints.user_id = users.id
            ORDER BY complaints.created_at DESC
        """).fetchall()
    return render_template("admin.html", complaints=complaints)


@app.route("/admin/reports/<status>")
@admin_required
def download_report(status):
    """Create a downloadable PDF report for one complaint status or all complaints."""
    report_options = {
        "all": ("All Complaints", None),
        "submitted": ("Submitted", "Submitted"),
        "under-review": ("Under Review", "Under Review"),
        "in-progress": ("In Progress", "In Progress"),
        "resolved": ("Resolved / Solved", "Resolved"),
    }
    if status not in report_options:
        flash("That report type is not available.")
        return redirect(url_for("admin_dashboard"))

    report_title, db_status = report_options[status]
    query = """SELECT complaints.id, complaints.title, complaints.location,
                      complaints.description, complaints.status, complaints.created_at,
                      users.name AS citizen_name, users.email AS citizen_email
               FROM complaints JOIN users ON complaints.user_id = users.id"""
    params = ()
    if db_status:
        query += " WHERE complaints.status = ?"
        params = (db_status,)
    query += " ORDER BY complaints.created_at DESC"

    with get_db() as db:
        rows = db.execute(query, params).fetchall()

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=landscape(A4), rightMargin=12*mm, leftMargin=12*mm,
        topMargin=14*mm, bottomMargin=14*mm
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle", parent=styles["Title"], alignment=TA_CENTER,
        textColor=colors.HexColor("#183b56"), spaceAfter=6
    )
    small_style = ParagraphStyle("Cell", parent=styles["BodyText"], fontSize=7, leading=9)
    story = [Paragraph("CivicVoice - " + escape(report_title) + " Report", title_style),
             Paragraph("Generated on: " + escape(__import__("datetime").datetime.now().strftime("%d-%m-%Y %H:%M")), styles["Normal"]),
             Paragraph("Total complaints: " + str(len(rows)), styles["Normal"]), Spacer(1, 8)]

    data = [["ID", "Citizen", "Title", "Location", "Description", "Status", "Date"]]
    for row in rows:
        data.append([
            str(row["id"]),
            Paragraph(escape(row["citizen_name"] or "") + "<br/>" + escape(row["citizen_email"] or ""), small_style),
            Paragraph(escape(row["title"] or ""), small_style),
            Paragraph(escape(row["location"] or ""), small_style),
            Paragraph(escape(row["description"] or ""), small_style),
            Paragraph(escape(row["status"] or ""), small_style),
            Paragraph(escape(row["created_at"] or ""), small_style),
        ])

    if len(data) == 1:
        story.append(Paragraph("No complaints found for this report.", styles["Normal"]))
    else:
        table = Table(data, repeatRows=1, colWidths=[12*mm, 35*mm, 32*mm, 30*mm, 78*mm, 25*mm, 28*mm])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183b56")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(table)

    doc.build(story)
    pdf = make_response(buffer.getvalue())
    pdf.headers["Content-Type"] = "application/pdf"
    pdf.headers["Content-Disposition"] = f"attachment; filename=civicvoice_{status}_report.pdf"
    return pdf


@app.route("/admin/update/<int:complaint_id>", methods=["POST"])
@admin_required
def update_status(complaint_id):
    status = request.form.get("status")
    allowed = {"Submitted", "Under Review", "In Progress", "Resolved"}
    if status in allowed:
        with get_db() as db:
            db.execute("UPDATE complaints SET status = ? WHERE id = ?", (status, complaint_id))
        flash("Complaint status updated.")
    return redirect(url_for("admin_dashboard"))


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("home"))


if __name__ == "__main__":
    init_db()
    # 0.0.0.0 allows other devices on the same local network to try connecting.
    # For local laptop use, open http://127.0.0.1:5000
    app.run(host="0.0.0.0", port=5000, debug=True)
