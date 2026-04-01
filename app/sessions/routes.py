"""
app/sessions/routes.py - Class session and timetable management
"""
import os
from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, session

import paths  # noqa: F401
from database.db import query, execute
from app.auth.routes import login_required, admin_required

sessions_bp = Blueprint("sessions", __name__, template_folder="../../templates")


def _is_session_active(sess) -> bool:
    """Check if a session is currently active based on date and time."""
    today = date.today().isoformat()
    now   = datetime.now().strftime("%H:%M")
    return (
        sess["session_date"] == today and
        sess["start_time"] <= now <= sess["end_time"]
    )


@sessions_bp.route("/")
@login_required
def list_sessions():
    role = session.get("user_role")
    user_id = session.get("user_id")
    
    # Get all available streams/departments for the filter dropdown
    streams = query("SELECT DISTINCT department FROM subjects ORDER BY department")
    selected_stream = request.args.get("stream", "").strip()
    selected_year = request.args.get("year", "").strip()

    # Base queries depending on role
    if role == "admin":
        sql = """
            SELECT s.*, sub.subject_name, sub.subject_code, sub.department, sub.year, u.name AS teacher_name
            FROM sessions s
            JOIN subjects sub ON s.subject_id = sub.subject_id
            JOIN users u ON s.created_by = u.user_id
            WHERE 1=1
        """
        params = []
    else:
        sql = """
            SELECT s.*, sub.subject_name, sub.subject_code, sub.department, sub.year, u.name AS teacher_name
            FROM sessions s
            JOIN subjects sub ON s.subject_id = sub.subject_id
            JOIN users u ON s.created_by = u.user_id
            WHERE sub.teacher_id = ?
        """
        params = [user_id]
        
    # Apply stream filter if provided
    if selected_stream:
        sql += " AND sub.department = ?"
        params.append(selected_stream)
        
    # Apply year filter if provided
    if selected_year and selected_year.isdigit():
        sql += " AND sub.year = ?"
        params.append(int(selected_year))

    sql += " ORDER BY s.session_date DESC, s.start_time DESC"
    sessions_list = query(sql, params)

    # Annotate active status
    enriched = []
    for s in sessions_list:
        d = dict(s)
        d["is_active"] = _is_session_active(s)
        enriched.append(d)

    return render_template("sessions/manage.html", 
                           sessions=enriched, 
                           streams=streams, 
                           selected_stream=selected_stream,
                           selected_year=selected_year)


@sessions_bp.route("/create_subject", methods=["GET", "POST"])
@admin_required
def create_subject():
    """Admin-only route to create new subjects and assign to teachers."""
    if request.method == "POST":
        subject_name = request.form.get("subject_name", "").strip()
        subject_code = request.form.get("subject_code", "").strip()
        department   = request.form.get("department", "").strip()
        year         = request.form.get("year", "1")
        teacher_id   = request.form.get("teacher_id")

        if not all([subject_name, subject_code, department, year, teacher_id]):
            flash("All fields are required.", "danger")
            return redirect(url_for("sessions.create_subject"))

        existing = query("SELECT subject_id FROM subjects WHERE subject_code=?", (subject_code,), one=True)
        if existing:
            flash(f"Subject code '{subject_code}' already exists.", "danger")
            return redirect(url_for("sessions.create_subject"))

        new_id = execute(
            "INSERT INTO subjects (subject_name, subject_code, department, year, teacher_id) VALUES (?,?,?,?,?)",
            (subject_name, subject_code, department, int(year), int(teacher_id))
        )
        flash(f"Subject '{subject_name}' (Year {year}) created and assigned to teacher successfully!", "success")
        return redirect(url_for("sessions.create_subject"))

    teachers = query("SELECT user_id, name, email FROM users WHERE role='teacher' AND is_active=1 ORDER BY name")
    return render_template("sessions/create_subject.html", teachers=teachers)


@sessions_bp.route("/create", methods=["GET", "POST"])
@login_required
def create_session():
    role = session.get("user_role")
    user_id = session.get("user_id")

    if role == "admin":
        subjects = query("SELECT sub.*, u.name AS teacher_name FROM subjects sub JOIN users u ON sub.teacher_id=u.user_id")
    else:
        subjects = query("SELECT sub.*, u.name AS teacher_name FROM subjects sub JOIN users u ON sub.teacher_id=u.user_id WHERE sub.teacher_id=?", (user_id,))

    if request.method == "POST":
        subject_id   = request.form.get("subject_id")
        room         = request.form.get("room", "").strip()
        session_date = request.form.get("session_date")
        start_time   = request.form.get("start_time")
        end_time     = request.form.get("end_time")

        if not all([subject_id, room, session_date, start_time, end_time]):
            flash("All fields are required.", "danger")
            return render_template("sessions/create.html", subjects=subjects)

        if end_time <= start_time:
            flash("End time must be after start time.", "danger")
            return render_template("sessions/create.html", subjects=subjects)

        sess_id = execute(
            "INSERT INTO sessions (subject_id, room, session_date, start_time, end_time, created_by) VALUES (?,?,?,?,?,?)",
            (int(subject_id), room, session_date, start_time, end_time, user_id)
        )
        flash(f"Session created successfully (ID: {sess_id}).", "success")
        return redirect(url_for("sessions.list_sessions"))

    streams = query("SELECT DISTINCT department FROM subjects ORDER BY department")
    return render_template("sessions/create.html", subjects=subjects, streams=streams,
                           today=date.today().isoformat())


@sessions_bp.route("/<int:session_id>")
@login_required
def session_detail(session_id):
    sess = query("""
        SELECT s.*, sub.subject_name, sub.subject_code, sub.department, sub.year, u.name AS teacher_name
        FROM sessions s
        JOIN subjects sub ON s.subject_id = sub.subject_id
        JOIN users u ON s.created_by = u.user_id
        WHERE s.session_id = ?
    """, (session_id,), one=True)

    if not sess:
        flash("Session not found.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    attendance_records = query("""
        SELECT a.*, st.name AS student_name, st.roll_no
        FROM attendance a
        JOIN students st ON a.student_id = st.student_id
        WHERE a.session_id = ?
        ORDER BY a.time
    """, (session_id,))

    # Create a mapping of student_id -> attendance_record
    marked_students = {a["student_id"]: dict(a) for a in attendance_records}

    # Fetch "Expected" students (all in the same dept and year)
    roster_students = query("""
        SELECT student_id, name, roll_no, email
        FROM students 
        WHERE department = ? AND year = ?
        ORDER BY roll_no ASC
    """, (sess["department"], sess["year"]))

    # Merge: If student in roster is not in marked_students, treat as absent
    final_attendance = []
    for s in roster_students:
        record = marked_students.get(s["student_id"])
        if record:
            final_attendance.append(record)
        else:
            final_attendance.append({
                "student_id": s["student_id"],
                "student_name": s["name"],
                "roll_no": s["roll_no"],
                "status": "Absent",
                "time": "—",
                "confidence_score": 0,
                "marked_by": "—",
                "attendance_id": None
            })

    is_active = _is_session_active(sess)
    return render_template("sessions/detail.html",
                           sess=sess, attendance=final_attendance, is_active=is_active)


@sessions_bp.route("/<int:session_id>/delete", methods=["POST"])
@admin_required
def delete_session(session_id):
    execute("DELETE FROM attendance WHERE session_id=?", (session_id,))
    execute("DELETE FROM sessions WHERE session_id=?", (session_id,))
    flash("Session deleted.", "success")
    return redirect(url_for("sessions.list_sessions"))
