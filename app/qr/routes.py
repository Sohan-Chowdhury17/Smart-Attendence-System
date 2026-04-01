"""
app/qr/routes.py - QR code generation and scan-based attendance backup
"""
import os
from datetime import datetime, timedelta
from io import BytesIO
import base64

from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, send_file
import bcrypt

import paths  # noqa: F401
import config
from database.db import query, execute
from app.auth.routes import login_required

qr_bp = Blueprint("qr", __name__, template_folder="../../templates")


def _make_token(session_id: int) -> str:
    """Create a time-signed token for QR verification."""
    from itsdangerous import URLSafeTimedSerializer
    s = URLSafeTimedSerializer(config.SECRET_KEY)
    return s.dumps({"session_id": session_id}, salt="qr-attendance")


def _verify_token(token: str) -> dict | None:
    """Verify QR token within expiry window. Returns payload or None."""
    from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
    s = URLSafeTimedSerializer(config.SECRET_KEY)
    try:
        payload = s.loads(
            token,
            salt="qr-attendance",
            max_age=config.QR_TOKEN_EXPIRY_MINUTES * 60
        )
        return payload
    except (SignatureExpired, BadSignature):
        return None


@qr_bp.route("/generate/<int:session_id>")
@login_required
def generate_qr(session_id):
    """Generate a QR code PNG for a session and return the page."""
    import qrcode

    sess = query("""
        SELECT s.*, sub.subject_name FROM sessions s
        JOIN subjects sub ON s.subject_id = sub.subject_id
        WHERE s.session_id = ?
    """, (session_id,), one=True)

    if not sess:
        flash("Session not found.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    token  = _make_token(session_id)
    scan_url = f"{request.host_url}qr/scan?token={token}"

    qr = qrcode.QRCode(version=1, box_size=8, border=4)
    qr.add_data(scan_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    qr_b64 = base64.b64encode(buf.getvalue()).decode()

    return render_template("qr/generate.html",
                           sess=sess, qr_b64=qr_b64,
                           scan_url=scan_url,
                           expiry=config.QR_TOKEN_EXPIRY_MINUTES)


@qr_bp.route("/scan", methods=["GET", "POST"])
def scan_qr():
    """Student scans QR, enters credentials, and marks attendance."""
    token = request.args.get("token") or request.form.get("token")
    error = None

    if not token:
        return render_template("qr/scan.html", error="Invalid QR code.", token=None)

    payload = _verify_token(token)
    if not payload:
        return render_template("qr/scan.html",
                               error="QR code has expired or is invalid.", token=token)

    session_id = payload["session_id"]
    sess = query("""
        SELECT s.*, sub.subject_name FROM sessions s
        JOIN subjects sub ON s.subject_id = sub.subject_id
        WHERE s.session_id = ?
    """, (session_id,), one=True)

    if not sess:
        return render_template("qr/scan.html", error="Session not found.", token=token)

    if request.method == "POST":
        roll_no  = request.form.get("roll_no", "").strip()
        email    = request.form.get("email", "").strip().lower()

        student = query(
            "SELECT * FROM students WHERE roll_no=? AND email=?",
            (roll_no, email), one=True
        )
        if not student:
            return render_template("qr/scan.html",
                                   error="Student not found. Check your roll number and email.",
                                   sess=sess, token=token)

        today = datetime.now().strftime("%Y-%m-%d")
        now   = datetime.now().strftime("%H:%M:%S")

        # Duplicate check
        existing = query(
            "SELECT attendance_id FROM attendance WHERE student_id=? AND session_id=? AND date=?",
            (student["student_id"], session_id, today), one=True
        )
        if existing:
            return render_template("qr/scan.html",
                                   success="Attendance already recorded for this session.",
                                   sess=sess, token=token)

        execute(
            """INSERT INTO attendance (student_id, session_id, date, time, status, confidence_score, marked_by)
               VALUES (?,?,?,?,?,?,?)""",
            (student["student_id"], session_id, today, now, "QR", 100.0, "qr_scan")
        )

        return render_template("qr/scan.html",
                               success=f"Attendance marked! Welcome, {student['name']}.",
                               sess=sess, token=token)

    return render_template("qr/scan.html", sess=sess, token=token)
