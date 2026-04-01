"""
app/reports/routes.py - Attendance reports, filters, CSV/Excel export, low-attendance alerts
"""
import os
from datetime import datetime, date, timedelta
from io import BytesIO
from flask import Blueprint, render_template, request, flash, session, Response, redirect, url_for

import paths  # noqa: F401
import config
from database.db import query
from app.auth.routes import login_required
import pandas as pd
from alerts.email_alerts import send_individual_alert

reports_bp = Blueprint("reports", __name__, template_folder="../../templates")


def _build_filter_query(role, user_id, student_id, subject_id, date_from, date_to, department=None, year=None):
    """Build the attendance query with optional filters."""
    sql = """
        SELECT a.attendance_id, a.date, a.time, a.status, a.confidence_score, a.marked_by,
               st.name AS student_name, st.roll_no, st.department, st.year,
               sub.subject_name, sub.subject_code,
               sess.room, sess.start_time
        FROM attendance a
        JOIN students st ON a.student_id = st.student_id
        JOIN sessions sess ON a.session_id = sess.session_id
        JOIN subjects sub ON sess.subject_id = sub.subject_id
        WHERE 1=1
    """
    params = []

    if role == "teacher":
        sql += " AND sub.teacher_id = ?"
        params.append(user_id)

    if student_id:
        sql += " AND a.student_id = ?"
        params.append(student_id)

    if subject_id:
        sql += " AND sub.subject_id = ?"
        params.append(subject_id)

    if date_from:
        sql += " AND a.date >= ?"
        params.append(date_from)

    if date_to:
        sql += " AND a.date <= ?"
        params.append(date_to)

    if department:
        sql += " AND st.department = ?"
        params.append(department)

    if year:
        sql += " AND st.year = ?"
        params.append(year)

    sql += " ORDER BY a.date DESC, a.time DESC"
    return sql, params


@reports_bp.route("/")
@login_required
def index():
    role    = session.get("user_role")
    user_id = session.get("user_id")

    # Filter params
    student_id  = request.args.get("student_id", type=int)
    subject_id  = request.args.get("subject_id", type=int)
    department  = request.args.get("department")
    year        = request.args.get("year", type=int)
    date_from   = request.args.get("date_from", (date.today() - timedelta(days=30)).isoformat())
    date_to     = request.args.get("date_to", date.today().isoformat())

    sql, params = _build_filter_query(role, user_id, student_id, subject_id, date_from, date_to, department, year)
    records = query(sql, params)

    # Dropdown data
    depts = query("SELECT DISTINCT department FROM students UNION SELECT DISTINCT department FROM subjects")
    years = [{"year": y} for y in range(1, 5)]

    # Dropdown data
    students = query("SELECT student_id, name, roll_no, department, year FROM students ORDER BY name")
    if role == "admin":
        subjects = query("SELECT subject_id, subject_name, subject_code, department, year FROM subjects ORDER BY subject_name")
    else:
        subjects = query("SELECT subject_id, subject_name, subject_code, department, year FROM subjects WHERE teacher_id=? ORDER BY subject_name", (user_id,))

    # Low attendance
    low_att = _get_low_attendance(role, user_id)

    return render_template("reports/index.html",
                           records=records, students=students, subjects=subjects,
                           depts=depts, years=years,
                           date_from=date_from, date_to=date_to,
                           sel_student=student_id, sel_subject=subject_id,
                           sel_dept=department, sel_year=year,
                           low_attendance=low_att)


def _get_low_attendance(role, user_id):
    """Return students with attendance < LOW_ATTENDANCE_THRESHOLD per subject."""
    sql = """
        SELECT st.student_id, sub.subject_id, st.name, st.roll_no, st.email, sub.subject_name,
               COUNT(CASE WHEN a.status='Present' OR a.status='QR' THEN 1 END) * 100.0 /
               COUNT(*) AS pct,
               COUNT(*) AS total
        FROM students st
        JOIN attendance a ON st.student_id = a.student_id
        JOIN sessions sess ON a.session_id = sess.session_id
        JOIN subjects sub ON sess.subject_id = sub.subject_id
        WHERE 1=1
    """
    params = []
    if role == "teacher":
        sql += " AND sub.teacher_id = ?"
        params.append(user_id)
    sql += """
        GROUP BY st.student_id, sub.subject_id
        HAVING pct < ?
        ORDER BY pct ASC
    """
    params.append(config.LOW_ATTENDANCE_THRESHOLD)
    return query(sql, params)


@reports_bp.route("/send-alerts", methods=["POST"])
@login_required
def send_batch_alerts():
    """Send individual email alerts to selected students."""
    user_id = session.get("user_id")
    selected_items = request.form.getlist("selected_alerts")  # Format: "student_id:subject_id"
    
    if not selected_items:
        flash("No students selected.", "warning")
        return redirect(url_for("reports.index"))

    success_count = 0
    fail_count = 0
    
    for item in selected_items:
        try:
            sid_str, subid_str = item.split(":")
            sid, subid = int(sid_str), int(subid_str)
            if send_individual_alert(sid, subid, user_id):
                success_count += 1
            else:
                fail_count += 1
        except Exception as e:
            print(f"[Alerts] Error processing {item}: {e}")
            fail_count += 1

    if success_count > 0:
        flash(f"Successfully sent {success_count} alerts.", "success")
    if fail_count > 0:
        flash(f"Failed to send {fail_count} alerts. Check SMTP configuration.", "danger")
        
    return redirect(url_for("reports.index"))


@reports_bp.route("/export/csv")
@login_required
def export_csv():
    role    = session.get("user_role")
    user_id = session.get("user_id")

    student_id = request.args.get("student_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    department = request.args.get("department")
    year       = request.args.get("year", type=int)
    date_from  = request.args.get("date_from")
    date_to    = request.args.get("date_to")

    sql, params = _build_filter_query(role, user_id, student_id, subject_id, date_from, date_to, department, year)
    records = query(sql, params)

    df = pd.DataFrame([dict(r) for r in records])
    output = BytesIO()
    df.to_csv(output, index=False)
    output.seek(0)

    filename = f"attendance_report_{date.today().isoformat()}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"}
    )


@reports_bp.route("/export/excel")
@login_required
def export_excel():
    role    = session.get("user_role")
    user_id = session.get("user_id")

    student_id = request.args.get("student_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    department = request.args.get("department")
    year       = request.args.get("year", type=int)
    date_from  = request.args.get("date_from")
    date_to    = request.args.get("date_to")

    sql, params = _build_filter_query(role, user_id, student_id, subject_id, date_from, date_to, department, year)
    records = query(sql, params)

    df = pd.DataFrame([dict(r) for r in records])
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Attendance")
    output.seek(0)

    filename = f"attendance_report_{date.today().isoformat()}.xlsx"
    return Response(
        output.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment;filename={filename}"}
    )


@reports_bp.route("/audit-log")
@login_required
def audit_log():
    department = request.args.get("department")
    year       = request.args.get("year", type=int)

    sql = """
        SELECT al.*, u.name AS changed_by_name,
               st.name AS student_name, st.roll_no,
               sub.subject_name, a.date, a.session_id,
               st.department, st.year
        FROM audit_log al
        JOIN users u ON al.changed_by = u.user_id
        JOIN attendance a ON al.attendance_id = a.attendance_id
        JOIN students st ON a.student_id = st.student_id
        JOIN sessions sess ON a.session_id = sess.session_id
        JOIN subjects sub ON sess.subject_id = sub.subject_id
        WHERE 1=1
    """
    params = []

    if department:
        sql += " AND st.department = ?"
        params.append(department)

    if year:
        sql += " AND st.year = ?"
        params.append(year)

    sql += " ORDER BY al.timestamp DESC LIMIT 500"
    logs = query(sql, params)

    depts = query("SELECT DISTINCT department FROM students UNION SELECT DISTINCT department FROM subjects")
    years = [{"year": y} for y in range(1, 5)]

    return render_template("reports/audit_log.html", 
                           logs=logs, depts=depts, years=years,
                           sel_dept=department, sel_year=year)
