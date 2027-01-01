
import os
import uuid
from datetime import date

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
)
from werkzeug.exceptions import RequestEntityTooLarge
from supabase import create_client


# --------------------------------------------------
# FLASK CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "local-development-key-change-before-deployment"
)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB per file

# Allow two 10 MB files plus a little form overhead.
app.config["MAX_CONTENT_LENGTH"] = (
    2 * MAX_FILE_SIZE + 1024 * 1024
)


# --------------------------------------------------
# SUPABASE CONFIGURATION
# --------------------------------------------------

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
BUCKET_NAME = os.environ.get("SUPABASE_BUCKET", "marksheets")

supabase = None

if SUPABASE_URL and SUPABASE_KEY:
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def get_supabase():
    """Return the Supabase client or show a clear configuration error."""
    if supabase is None:
        raise RuntimeError(
            "Supabase is not configured. Set SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY as environment variables."
        )
    return supabase


# --------------------------------------------------
# COLLEGE LIST
# --------------------------------------------------

COLLEGES = [
    "Anna University",
    "Bharathiar University",
    "Bharathidasan University",
    "University of Madras",
    "Periyar University",
    "Alagappa University",
    "Tamil Nadu Agricultural University",
    "K S Rangasamy College of Technology",
    "Kongu Engineering College",
    "PSG College of Technology",
    "Coimbatore Institute of Technology",
    "Sri Krishna College of Engineering and Technology",
    "Kumaraguru College of Technology",
    "Rathinam Technical Campus",
    "SRM Institute of Science and Technology",
    "Sathyabama Institute of Science and Technology",
    "VIT",
    "Saveetha Engineering College",
    "Panimalar Engineering College",
    "Bangalore University",
    "Visvesvaraya Technological University",
    "Christ University",
    "PES University",
    "RV College of Engineering",
    "BMS College of Engineering",
    "MS Ramaiah Institute of Technology",
    "Dayananda Sagar College of Engineering",
    "Jain University",
    "Other",
]


# --------------------------------------------------
# FILE VALIDATION AND SUPABASE STORAGE
# --------------------------------------------------

ALLOWED_FILE_TYPES = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
}


def upload_marksheet(file_storage, student_folder, document_name):
    """
    Validate and upload one marksheet to the private Supabase bucket.
    Returns the stored object path, not a public URL.
    """

    if not file_storage or not file_storage.filename:
        raise ValueError(f"Please upload the {document_name}.")

    extension = os.path.splitext(file_storage.filename)[1].lower()

    if extension not in ALLOWED_FILE_TYPES:
        raise ValueError(
            f"{document_name} must be a PDF, JPG, JPEG or PNG file."
        )

    content_type, file_signature = ALLOWED_FILE_TYPES[extension]

    file_bytes = file_storage.stream.read(MAX_FILE_SIZE + 1)

    if not file_bytes:
        raise ValueError(f"The {document_name} file is empty.")

    if len(file_bytes) > MAX_FILE_SIZE:
        raise ValueError(f"{document_name} must not exceed 10 MB.")

    if not file_bytes.startswith(file_signature):
        raise ValueError(
            f"The {document_name} file does not match its file extension."
        )

    object_path = (
        f"students/{student_folder}/"
        f"{document_name}{extension}"
    )

    client = get_supabase()

    client.storage.from_(BUCKET_NAME).upload(
        object_path,
        file_bytes,
        file_options={
            "content-type": content_type,
            "upsert": "false",
        },
    )

    return object_path


def remove_uploaded_files(paths):
    """Best-effort cleanup if a later upload or database insert fails."""
    if not paths or supabase is None:
        return

    try:
        supabase.storage.from_(BUCKET_NAME).remove(paths)
    except Exception:
        app.logger.exception("Could not clean up uploaded files.")


# --------------------------------------------------
# REGISTRATION PAGE
# --------------------------------------------------

@app.route("/", methods=["GET", "POST"])
@app.route("/register", methods=["GET", "POST"])
@app.route("/submit", methods=["GET", "POST"])
def register():

    if request.method == "GET":
        return render_template(
            "register.html",
            colleges=COLLEGES
        )

    uploaded_paths = []

    try:
        # Collect form information.
        full_name = request.form.get("full_name", "").strip()
        dob = request.form.get("dob", "").strip()
        gender = request.form.get("gender", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        college = request.form.get("college", "").strip()
        other_college = request.form.get("other_college", "").strip()
        course = request.form.get("course", "").strip()

        # Basic required-field validation.
        required_fields = {
            "Full name": full_name,
            "Date of birth": dob,
            "Gender": gender,
            "Email": email,
            "Phone": phone,
            "Address": address,
            "College": college,
            "Course": course,
        }

        for field_name, value in required_fields.items():
            if not value:
                raise ValueError(f"{field_name} is required.")

        # Validate the date format.
        try:
            date.fromisoformat(dob)
        except ValueError:
            raise ValueError("Please enter a valid date of birth.")

        # Handle the Other college option.
        college_name = (
            other_college if college == "Other" else college
        )

        if not college_name:
            raise ValueError("Please enter your college name.")

        # Create a unique folder for this student's documents.
        student_folder = str(uuid.uuid4())

        # Upload the two marksheets.
        tenth_path = upload_marksheet(
            request.files.get("tenth_marksheet"),
            student_folder,
            "10th_marksheet",
        )
        uploaded_paths.append(tenth_path)

        twelfth_path = upload_marksheet(
            request.files.get("twelfth_marksheet"),
            student_folder,
            "12th_marksheet",
        )
        uploaded_paths.append(twelfth_path)

        # Insert the student record into Supabase.
        student_data = {
            "full_name": full_name,
            "date_of_birth": dob,
            "gender": gender,
            "email": email,
            "phone": phone,
            "address": address,
            "college_name": college_name,
            "course": course,
            "tenth_marksheet": tenth_path,
            "twelfth_marksheet": twelfth_path,
        }

        get_supabase().table("students").insert(
            student_data
        ).execute()

        flash(
            "Student registration completed successfully!",
            "success"
        )

        return redirect(url_for("register"))

    except ValueError as error:
        remove_uploaded_files(uploaded_paths)
        flash(str(error), "error")

    except Exception:
        remove_uploaded_files(uploaded_paths)
        app.logger.exception("Student registration failed.")
        flash(
            "Registration failed. Please check your details and try again.",
            "error"
        )

    return render_template(
        "register.html",
        colleges=COLLEGES
    )


# --------------------------------------------------
# HEALTH CHECK FOR RENDER
# --------------------------------------------------

@app.route("/health")
def health():
    return jsonify({"status": "ok"}), 200


# --------------------------------------------------
# FILE SIZE ERROR HANDLER
# --------------------------------------------------

@app.errorhandler(RequestEntityTooLarge)
def file_too_large(error):
    flash(
        "The uploaded files are too large. Each marksheet must be 10 MB or less.",
        "error"
    )
    return render_template(
        "register.html",
        colleges=COLLEGES
    ), 413


# --------------------------------------------------
# LOCAL DEVELOPMENT SERVER
# --------------------------------------------------

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
