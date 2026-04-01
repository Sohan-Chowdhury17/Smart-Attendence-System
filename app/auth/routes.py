"""
app/auth/routes.py - Authentication blueprint (login, logout, rate limiting)
"""
import bcrypt
from datetime import datetime, timedelta
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, session, flash
)
import paths  # noqa: F401 - sets up sys.path
import config
from database.db import query, execute

auth_bp = Blueprint("auth", __name__, template_folder="../../templates")


def _count_recent_attempts(email: str) -> int:
    """Count failed login attempts in the last LOCKOUT window."""
    cutoff = (datetime.utcnow() - timedelta(minutes=config.LOGIN_LOCKOUT_MINUTES)).isoformat()
    rows = query(
        "SELECT COUNT(*) AS cnt FROM login_attempts WHERE email=? AND success=0 AND attempted_at>?",
        (email, cutoff)
    )
    return rows[0]["cnt"] if rows else 0


def _log_attempt(email: str, success: bool, ip: str):
    execute(
        "INSERT INTO login_attempts (email, ip_address, success) VALUES (?,?,?)",
        (email, ip, 1 if success else 0)
    )


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("sessions.list_sessions"))

    timeout = request.args.get("timeout")
    if timeout:
        flash("Session expired due to inactivity. Please log in again.", "warning")

    if request.method == "POST":
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()
        ip       = request.remote_addr

        # Rate limiting check
        attempts = _count_recent_attempts(email)
        if attempts >= config.MAX_LOGIN_ATTEMPTS:
            flash(f"Too many failed attempts. Try again in {config.LOGIN_LOCKOUT_MINUTES} minutes.", "danger")
            return render_template("auth/login.html", attempts=attempts)

        user = query("SELECT * FROM users WHERE email=? AND is_active=1", (email,), one=True)

        if user and bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
            _log_attempt(email, True, ip)
            session.clear()
            session["user_id"]   = user["user_id"]
            session["user_name"] = user["name"]
            session["user_role"] = user["role"]
            session["user_email"] = user["email"]
            session["last_activity"] = datetime.utcnow().isoformat()
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("sessions.list_sessions"))
        else:
            _log_attempt(email, False, ip)
            remaining = config.MAX_LOGIN_ATTEMPTS - attempts - 1
            flash(f"Invalid email or password. {remaining} attempts remaining.", "danger")
            return render_template("auth/login.html", attempts=attempts + 1)

    return render_template("auth/login.html", attempts=0)


@auth_bp.route("/register_teacher", methods=["GET", "POST"])
def register_teacher():
    """Admin-only route to create new teacher accounts."""
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    if session.get("user_role") != "admin":
        flash("Admin access required to register teachers.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()
        department = request.form.get("department", "").strip()
        qualification = request.form.get("qualification", "").strip()

        if not all([name, email, password, department, qualification]):
            flash("All fields are required.", "danger")
            depts = query("SELECT DISTINCT department FROM students UNION SELECT DISTINCT department FROM subjects")
            return render_template("auth/register_teacher.html", depts=depts)

        # Check duplicate
        existing = query("SELECT user_id FROM users WHERE email=?", (email,), one=True)
        if existing:
            flash("That email is already registered to a user.", "danger")
            depts = query("SELECT DISTINCT department FROM students UNION SELECT DISTINCT department FROM subjects")
            return render_template("auth/register_teacher.html", depts=depts)

        # Hash password and insert
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        new_id = execute(
            "INSERT INTO users (name, email, password_hash, role, department, qualification) VALUES (?, ?, ?, 'teacher', ?, ?)",
            (name, email, hashed, department, qualification)
        )
        flash(f"Teacher {name} registered successfully! They can now log in.", "success")
        return redirect(url_for("auth.list_teachers"))

    depts = query("SELECT DISTINCT department FROM students UNION SELECT DISTINCT department FROM subjects")
    return render_template("auth/register_teacher.html", depts=depts)

@auth_bp.route("/teachers")
def list_teachers():
    """Admin-only route to list all teachers."""
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    if session.get("user_role") != "admin":
        flash("Admin access required.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    sel_dept = request.args.get("department")
    sql = "SELECT * FROM users WHERE role='teacher'"
    params = []
    
    if sel_dept:
        sql += " AND department = ?"
        params.append(sel_dept)
        
    sql += " ORDER BY created_at DESC"
    teachers = query(sql, params)
    depts = query("SELECT DISTINCT department FROM students UNION SELECT DISTINCT department FROM subjects")
    
    return render_template("auth/teachers.html", teachers=teachers, depts=depts, sel_dept=sel_dept)

@auth_bp.route("/teachers/<int:teacher_id>/edit", methods=["GET", "POST"])
def edit_teacher(teacher_id):
    """Admin-only route to edit a teacher's information."""
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    if session.get("user_role") != "admin":
        flash("Admin access required.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    teacher = query("SELECT * FROM users WHERE user_id=? AND role='teacher'", (teacher_id,), one=True)
    if not teacher:
        flash("Teacher not found.", "danger")
        return redirect(url_for("auth.list_teachers"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        department = request.form.get("department", "").strip()
        qualification = request.form.get("qualification", "").strip()

        if not all([name, email, department, qualification]):
            flash("All fields are required.", "danger")
            depts = query("SELECT DISTINCT department FROM students UNION SELECT DISTINCT department FROM subjects")
            return render_template("auth/edit_teacher.html", teacher=teacher, depts=depts)

        # check duplicate email
        existing = query("SELECT user_id FROM users WHERE email=? AND user_id!=?", (email, teacher_id), one=True)
        if existing:
            flash("That email is already used by another account.", "danger")
            depts = query("SELECT DISTINCT department FROM students UNION SELECT DISTINCT department FROM subjects")
            return render_template("auth/edit_teacher.html", teacher=teacher, depts=depts)

        execute("UPDATE users SET name=?, email=?, department=?, qualification=? WHERE user_id=?", 
                (name, email, department, qualification, teacher_id))
        flash(f"Teacher {name} updated successfully.", "success")
        return redirect(url_for("auth.list_teachers"))

    depts = query("SELECT DISTINCT department FROM students UNION SELECT DISTINCT department FROM subjects")
    return render_template("auth/edit_teacher.html", teacher=teacher, depts=depts)


@auth_bp.route("/teachers/<int:teacher_id>/delete", methods=["POST"])
def delete_teacher(teacher_id):
    """Admin-only route to delete a teacher and reassociate their subjects to admin."""
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    if session.get("user_role") != "admin":
        flash("Admin access required.", "danger")
        return redirect(url_for("sessions.list_sessions"))

    # Re-assign this teacher's subjects to the current admin deleting them to preserve DB integrity
    admin_id = session.get("user_id")
    execute("UPDATE subjects SET teacher_id=? WHERE teacher_id=?", (admin_id, teacher_id))
    
    # Delete the user
    execute("DELETE FROM users WHERE user_id=? AND role='teacher'", (teacher_id,))
    flash("Teacher deleted successfully. Their subjects have been temporarily reassigned to you.", "success")
    return redirect(url_for("auth.list_teachers"))


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


def login_required(f):
    """Decorator: require login."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    """Decorator: require admin role."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        if session.get("user_role") != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("sessions.list_sessions"))
        return f(*args, **kwargs)
    return decorated
