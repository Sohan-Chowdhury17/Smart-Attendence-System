"""
app.py - Flask application factory and entry point
"""
import os
import sys
from datetime import datetime
from flask import Flask, session, redirect, url_for, request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
from database.db import init_db


def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = config.SECRET_KEY
    app.config["SESSION_PERMANENT"] = False

    # ── Initialize Database ──────────────────────────────────────────────
    with app.app_context():
        init_db()

    # ── Session Timeout Middleware ────────────────────────────────────────
    @app.before_request
    def check_session_timeout():
        # Skip static files and auth routes
        if request.endpoint and (
            request.endpoint.startswith("static") or
            request.endpoint.startswith("auth.")
        ):
            return

        if "user_id" in session:
            last_activity = session.get("last_activity")
            if last_activity:
                last_dt = datetime.fromisoformat(last_activity)
                elapsed = (datetime.utcnow() - last_dt).total_seconds() / 60
                if elapsed > config.SESSION_TIMEOUT_MINUTES:
                    session.clear()
                    return redirect(url_for("auth.login", timeout=1))
            session["last_activity"] = datetime.utcnow().isoformat()

    # ── Context Processors ────────────────────────────────────────────────
    @app.context_processor
    def inject_globals():
        return {
            "current_year": datetime.now().year,
            "app_name": "SmartAttend"
        }

    # ── Register Blueprints ───────────────────────────────────────────────
    from app.auth.routes      import auth_bp
    from app.students.routes  import students_bp
    from app.sessions.routes  import sessions_bp
    from app.attendance.routes import attendance_bp
    from app.qr.routes        import qr_bp
    from app.reports.routes   import reports_bp
    from app.api.routes       import api_bp

    app.register_blueprint(auth_bp,       url_prefix="/auth")
    app.register_blueprint(students_bp,   url_prefix="/students")
    app.register_blueprint(sessions_bp,   url_prefix="/sessions")
    app.register_blueprint(attendance_bp, url_prefix="/attendance")
    app.register_blueprint(qr_bp,         url_prefix="/qr")
    app.register_blueprint(reports_bp,    url_prefix="/reports")
    app.register_blueprint(api_bp,        url_prefix="/api")

    # ── Root redirect ─────────────────────────────────────────────────────
    @app.route("/")
    def index():
        if "user_id" in session:
            return redirect(url_for("sessions.list_sessions"))
        return redirect(url_for("auth.login"))

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=config.DEBUG, host="0.0.0.0", port=5000)
