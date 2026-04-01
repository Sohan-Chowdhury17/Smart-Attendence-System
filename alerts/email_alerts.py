"""
alerts/email_alerts.py - Low attendance email alerts using smtplib
Run: python alerts/email_alerts.py
Or call check_and_send_alerts() from a scheduler.
"""
import os, sys, smtplib, ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from database.db import query, execute


ALERT_EMAIL_TEMPLATE = """\
Dear {student_name},

This is an automated attendance alert from SmartAttend - {college_name}.

Your current attendance in {subject_name} is {pct:.1f}%,
which is below the minimum required attendance of {threshold}%.

Please ensure regular attendance to avoid academic penalties.

Current Status:
  Subject   : {subject_name}
  Attendance: {pct:.1f}% ({present}/{total} classes)
  Threshold : {threshold}%

If you believe this is an error, please contact your teacher.

Regards,
SmartAttend Automated System
"""


def _send_email(to_email: str, subject: str, body: str) -> bool:
    """Send email via SMTP. Returns True on success."""
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = config.MAIL_FROM
        msg["To"]      = to_email
        msg.attach(MIMEText(body, "plain"))

        context = ssl.create_default_context()
        with smtplib.SMTP(config.MAIL_SERVER, config.MAIL_PORT) as server:
            server.ehlo()
            server.starttls(context=context)
            server.login(config.MAIL_USERNAME, config.MAIL_PASSWORD)
            server.sendmail(config.MAIL_FROM, to_email, msg.as_string())
        return True
    except Exception as e:
        print(f"[Email] Failed to send to {to_email}: {e}")
        return False


def send_individual_alert(student_id: int, subject_id: int, user_id: int) -> bool:
    """
    Fetch student attendance stats for a specific subject and send an alert.
    Records the alert in attendance_alerts table.
    """
    row = query("""
        SELECT st.name AS student_name, st.email,
               sub.subject_name,
               COUNT(CASE WHEN a.status IN ('Present','QR') THEN 1 END) AS present,
               COUNT(*) AS total,
               COUNT(CASE WHEN a.status IN ('Present','QR') THEN 1 END) * 100.0 / COUNT(*) AS pct
        FROM students st
        JOIN attendance a ON st.student_id = a.student_id
        JOIN sessions sess ON a.session_id = sess.session_id
        JOIN subjects sub ON sess.subject_id = sub.subject_id
        WHERE st.student_id = ? AND sub.subject_id = ?
        GROUP BY st.student_id, sub.subject_id
    """, (student_id, subject_id), one=True)

    if not row:
        return False

    body = ALERT_EMAIL_TEMPLATE.format(
        student_name = row["student_name"],
        college_name = "SmartAttend College",
        subject_name = row["subject_name"],
        pct          = row["pct"],
        threshold    = config.LOW_ATTENDANCE_THRESHOLD,
        present      = row["present"],
        total        = row["total"],
    )
    subject_line = f"[SmartAttend] Low Attendance Alert - {row['subject_name']}"
    
    success = _send_email(row["email"], subject_line, body)
    
    if success:
        execute("""
            INSERT INTO attendance_alerts (student_id, subject_id, sent_by)
            VALUES (?, ?, ?)
        """, (student_id, subject_id, user_id))
        
    return success


def check_and_send_alerts(dry_run: bool = False) -> list:
    """
    Query students with attendance below threshold and send emails.
    Returns list of dicts describing alerts sent.
    """
    rows = query("""
        SELECT st.name AS student_name, st.email,
               sub.subject_name,
               COUNT(CASE WHEN a.status IN ('Present','QR') THEN 1 END) AS present,
               COUNT(*) AS total,
               COUNT(CASE WHEN a.status IN ('Present','QR') THEN 1 END) * 100.0 / COUNT(*) AS pct
        FROM students st
        JOIN attendance a ON st.student_id = a.student_id
        JOIN sessions sess ON a.session_id = sess.session_id
        JOIN subjects sub ON sess.subject_id = sub.subject_id
        GROUP BY st.student_id, sub.subject_id
        HAVING pct < ?
    """, (config.LOW_ATTENDANCE_THRESHOLD,))

    alerts_sent = []
    for row in rows:
        body = ALERT_EMAIL_TEMPLATE.format(
            student_name = row["student_name"],
            college_name = "SmartAttend College",
            subject_name = row["subject_name"],
            pct          = row["pct"],
            threshold    = config.LOW_ATTENDANCE_THRESHOLD,
            present      = row["present"],
            total        = row["total"],
        )
        subject_line = f"[SmartAttend] Low Attendance Alert - {row['subject_name']}"
        print(f"[Email] Sending alert to {row['email']} for {row['subject_name']} ({row['pct']:.1f}%)")

        if not dry_run:
            _send_email(row["email"], subject_line, body)

        alerts_sent.append({
            "student":  row["student_name"],
            "email":    row["email"],
            "subject":  row["subject_name"],
            "pct":      round(row["pct"], 1),
            "sent":     not dry_run,
        })

    print(f"[Email] {len(alerts_sent)} alerts {'(dry run)' if dry_run else 'sent'}.")
    return alerts_sent


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Print without sending")
    args = parser.parse_args()
    results = check_and_send_alerts(dry_run=args.dry_run)
    for r in results:
        print(r)
