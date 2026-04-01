"""
app/students/routes.py - Student registration and management
"""
import os
import shutil
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify

import paths  # noqa: F401 - sets up sys.path
import config
from database.db import query, execute
from app.auth.routes import login_required, admin_required

students_bp = Blueprint("students", __name__, template_folder="../../templates")


@students_bp.route("/")
@login_required
def list_students():
    # Get filters
    streams = query("SELECT DISTINCT department FROM students ORDER BY department")
    selected_stream = request.args.get("stream", "").strip()
    selected_year = request.args.get("year", "").strip()
    search_query = request.args.get("search", "").strip()

    sql = """
        SELECT s.*, u.name AS registered_by_name
        FROM students s
        LEFT JOIN users u ON s.registered_by = u.user_id
        WHERE 1=1
    """
    params = []

    if selected_stream:
        sql += " AND s.department = ?"
        params.append(selected_stream)
        
    if selected_year and selected_year.isdigit():
        sql += " AND s.year = ?"
        params.append(int(selected_year))

    if search_query:
        sql += " AND (s.name LIKE ? OR s.roll_no LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%"])

    sql += " ORDER BY s.created_at DESC"
    students = query(sql, params)
    
    return render_template("students/list.html", 
                           students=students,
                           streams=streams,
                           selected_stream=selected_stream,
                           selected_year=selected_year,
                           search_query=search_query)


@students_bp.route("/register", methods=["GET", "POST"])
@admin_required
def register():
    if request.method == "POST":
        name        = request.form.get("name", "").strip()
        roll_no     = request.form.get("roll_no", "").strip()
        department  = request.form.get("department", "").strip()
        year        = request.form.get("year", "1")
        email       = request.form.get("email", "").strip().lower()
        phone       = request.form.get("phone", "").strip()
        consent     = 1 if request.form.get("consent") else 0

        if not all([name, roll_no, department, year, email]):
            flash("All fields are required.", "danger")
            return render_template("students/register.html")

        if not consent:
            flash("Student must give consent for biometric data collection.", "warning")
            return render_template("students/register.html")

        # Check duplicates
        existing = query("SELECT student_id FROM students WHERE roll_no=? OR email=?", (roll_no, email), one=True)
        if existing:
            flash("Roll number or email already registered.", "danger")
            return render_template("students/register.html")

        student_id = execute(
            "INSERT INTO students (name, roll_no, department, year, email, phone, consent_given, registered_by) VALUES (?,?,?,?,?,?,?,?)",
            (name, roll_no, department, int(year), email, phone, consent, session["user_id"])
        )
        flash(f"Student {name} registered (ID: {student_id}). Proceed to face capture.", "success")
        return redirect(url_for("students.capture_page", student_id=student_id))

    return render_template("students/register.html")

import base64

@students_bp.route("/<int:student_id>/capture_frame", methods=["POST"])
@admin_required
def capture_frame(student_id):
    """Receive a base64 encoded frame from the browser and save it to the dataset directory."""
    try:
        data = request.get_json()
        frame_b64 = data.get("frame_b64", "")
        frame_idx = data.get("frame_idx", 0)

        if not frame_b64:
            return jsonify({"success": False, "error": "No frame data"}), 400

        # Create dataset directory for the student
        dataset_dir = os.path.join(config.DATASET_DIR, str(student_id))
        os.makedirs(dataset_dir, exist_ok=True)

        # Decode base64 frame
        frame_bytes = base64.b64decode(frame_b64.split(",")[-1])

        # Save image
        img_path = os.path.join(dataset_dir, f"frame_{frame_idx:03d}.jpg")
        with open(img_path, "wb") as f:
            f.write(frame_bytes)

        num_captured = len(os.listdir(dataset_dir))
        return jsonify({
            "success": True, 
            "message": f"Saved frame {frame_idx}",
            "captured_count": num_captured,
            "required_count": config.IMAGES_PER_STUDENT
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@students_bp.route("/<int:student_id>/capture")
@admin_required
def capture_page(student_id):
    student = query("SELECT * FROM students WHERE student_id=?", (student_id,), one=True)
    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for("students.list_students"))
    return render_template("students/capture.html", student=student)


@students_bp.route("/<int:student_id>/train", methods=["POST"])
@admin_required
def train_student(student_id):
    """Trigger incremental encoding for this student."""
    try:
        from face_engine.trainer import train
        ok = train(force_retrain=False)
        if ok:
            execute("UPDATE students SET encoding_stored=1 WHERE student_id=?", (student_id,))
            flash("Face encoding trained successfully.", "success")
        else:
            flash("Training failed. Ensure images were captured.", "warning")
    except Exception as e:
        flash(f"Training error: {e}", "danger")
    return redirect(url_for("students.list_students"))


@students_bp.route("/<int:student_id>/delete-biometric", methods=["POST"])
@admin_required
def delete_biometric(student_id):
    """Delete face images and encodings for privacy."""
    # Remove dataset folder
    dataset_dir = os.path.join(config.DATASET_DIR, str(student_id))
    if os.path.exists(dataset_dir):
        shutil.rmtree(dataset_dir)

    # Remove from encodings
    try:
        from face_engine.trainer import remove_student_encoding
        remove_student_encoding(student_id)
    except Exception as e:
        flash(f"Encoding removal warning: {e}", "warning")

    execute("UPDATE students SET encoding_stored=0 WHERE student_id=?", (student_id,))
    flash("Biometric data deleted successfully.", "success")
    return redirect(url_for("students.list_students"))


@students_bp.route("/<int:student_id>/delete", methods=["POST"])
@admin_required
def delete_student(student_id):
    # Delete biometric first
    dataset_dir = os.path.join(config.DATASET_DIR, str(student_id))
    if os.path.exists(dataset_dir):
        shutil.rmtree(dataset_dir)
    try:
        from face_engine.trainer import remove_student_encoding
        remove_student_encoding(student_id)
    except Exception:
        pass

    execute("DELETE FROM attendance WHERE student_id=?", (student_id,))
    execute("DELETE FROM students WHERE student_id=?", (student_id,))
    flash("Student deleted successfully.", "success")
    return redirect(url_for("students.list_students"))
