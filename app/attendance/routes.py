"""
app/attendance/routes.py - Attendance marking, live view, manual override
"""
import os
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify

import paths  # noqa: F401
from database.db import query, execute
from app.auth.routes import login_required, admin_required
from audit.logger import log_change

attendance_bp = Blueprint("attendance", __name__, template_folder="../../templates")


@attendance_bp.route("/live/<int:session_id>")
@login_required
def live_attendance(session_id):
    sess = query("""
        SELECT s.*, sub.subject_name, u.name AS teacher_name
        FROM sessions s
        JOIN subjects sub ON s.subject_id = sub.subject_id
        JOIN users u ON s.created_by = u.user_id
        WHERE s.session_id = ?
    """, (session_id,), one=True)

    if not sess:
        flash("Session not found.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    return render_template("attendance/live.html", sess=sess, session_id=session_id)


@attendance_bp.route("/mark", methods=["POST"])
@login_required
def mark_attendance():
    """
    API endpoint called by the face recognition JS frontend.
    Expects JSON: { student_id, session_id, confidence, method }
    """
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "No data received"}), 400

    student_id  = data.get("student_id")
    session_id  = data.get("session_id")
    confidence  = data.get("confidence", 0)
    method      = data.get("method", "face_recognition")

    if not student_id or not session_id:
        return jsonify({"success": False, "message": "Missing fields"}), 400

    # Verify session exists and is active
    sess = query("""
        SELECT s.*, sub.department, sub.year 
        FROM sessions s 
        JOIN subjects sub ON s.subject_id = sub.subject_id 
        WHERE s.session_id = ?
    """, (session_id,), one=True)
    if not sess:
        return jsonify({"success": False, "message": "Session not found"}), 404

    today = datetime.now().strftime("%Y-%m-%d")
    now   = datetime.now().strftime("%H:%M:%S")

    # Fetch student details for validation
    student = query("SELECT name, roll_no, department, year FROM students WHERE student_id=?", (student_id,), one=True)
    if not student:
        return jsonify({"success": False, "message": "Student not found"}), 404

    # Validation: Check if student belongs to this session's Dept & Year
    if student["department"] != sess["department"] or student["year"] != sess["year"]:
        return jsonify({
            "success": False, 
            "message": f"Unauthorized: {student['name']} is from {student['department']} Year {student['year']}, not this class.",
            "unauthorized": True
        })

    # Check duplicate
    existing = query(
        "SELECT attendance_id FROM attendance WHERE student_id=? AND session_id=? AND date=?",
        (student_id, session_id, today), one=True
    )
    if existing:
        return jsonify({
            "success": False,
            "message": f"{student['name']} attendance already recorded.",
            "duplicate": True
        })

    try:
        att_id = execute(
            """INSERT INTO attendance (student_id, session_id, date, time, status, confidence_score, marked_by, marked_by_user_id)
               VALUES (?,?,?,?,?,?,?,?)""",
            (student_id, session_id, today, now, "Present", confidence, method, session.get("user_id"))
        )

        return jsonify({
            "success": True,
            "message": f"Attendance marked for {student['name']}",
            "attendance_id": att_id,
            "student_name": student["name"],
            "roll_no": student["roll_no"],
            "time": now,
            "confidence": confidence
        })

    except Exception as e:
        return jsonify({"success": False, "message": f"DB error: {str(e)}"}), 500


@attendance_bp.route("/manual_new", methods=["POST"])
@login_required
def manual_new():
    """Create a new attendance record manually (for students not yet marked)."""
    student_id = request.form.get("student_id", type=int)
    session_id = request.form.get("session_id", type=int)
    new_status = request.form.get("new_status")
    reason     = request.form.get("reason", "").strip()

    if not all([student_id, session_id, new_status]):
        flash("Missing required fields.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    # Fetch both for validation
    sess = query("""
        SELECT sub.department, sub.year 
        FROM sessions s 
        JOIN subjects sub ON s.subject_id = sub.subject_id 
        WHERE s.session_id = ?
    """, (session_id,), one=True)
    
    student = query("SELECT name, department, year FROM students WHERE student_id=?", (student_id,), one=True)

    if not sess or not student:
        flash("Session or Student not found.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    if student["department"] != sess["department"] or student["year"] != sess["year"]:
        flash(f"Error: {student['name']} does not belong to this class ({sess['department']} Yr {sess['year']}).", "danger")
        return redirect(url_for("sessions.session_detail", session_id=session_id))

    today = datetime.now().strftime("%Y-%m-%d")
    now   = datetime.now().strftime("%H:%M:%S")

    try:
        att_id = execute(
            """INSERT INTO attendance (student_id, session_id, date, time, status, confidence_score, marked_by, marked_by_user_id)
               VALUES (?,?,?,?,?,?,?,?)""",
            (student_id, session_id, today, now, new_status, 0, "manual", session.get("user_id"))
        )
        
        log_change(
            attendance_id=att_id,
            changed_by=session.get("user_id"),
            original_status="Absent",
            new_status=new_status,
            reason=reason
        )
        
        flash(f"Attendance marked as '{new_status}' successfully.", "success")
    except Exception as e:
        flash(f"Error marking attendance: {str(e)}", "danger")

    return redirect(url_for("sessions.session_detail", session_id=session_id))


@attendance_bp.route("/manual/<int:attendance_id>", methods=["POST"])
@login_required
def manual_override(attendance_id):
    """Manually change attendance status (creates audit log)."""
    new_status = request.form.get("new_status")
    reason     = request.form.get("reason", "").strip()
    session_id = request.form.get("session_id", type=int)

    if new_status not in ("Present", "Absent"):
        flash("Invalid status.", "danger")
        return redirect(url_for("sessions.session_detail", session_id=session_id))

    existing = query("SELECT * FROM attendance WHERE attendance_id=?", (attendance_id,), one=True)
    if not existing:
        flash("Record not found.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    execute(
        "UPDATE attendance SET status=?, marked_by=?, marked_by_user_id=? WHERE attendance_id=?",
        (new_status, "manual", session.get("user_id"), attendance_id)
    )

    log_change(
        attendance_id=attendance_id,
        changed_by=session.get("user_id"),
        original_status=existing["status"],
        new_status=new_status,
        reason=reason
    )

    flash(f"Attendance updated to '{new_status}'.", "success")
    return redirect(url_for("sessions.session_detail", session_id=session_id or existing["session_id"]))
