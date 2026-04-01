"""
app/api/routes.py - REST API for real-time dashboard, frame recognition
"""
import os, base64
import numpy as np
from flask import Blueprint, request, jsonify, session

import paths  # noqa: F401
from database.db import query
from app.auth.routes import login_required

api_bp = Blueprint("api", __name__)


@api_bp.route("/session/<int:session_id>/attendance")
@login_required
def session_attendance(session_id):
    """Return real-time attendance list for dashboard polling (full roster)."""
    # Fetch session info
    sess = query("""
        SELECT sub.department, sub.year 
        FROM sessions s 
        JOIN subjects sub ON s.subject_id = sub.subject_id 
        WHERE s.session_id = ?
    """, (session_id,), one=True)
    
    if not sess:
        return jsonify([])

    # Fetch marked students
    records = query("""
        SELECT a.attendance_id, a.student_id, a.time, a.status, a.confidence_score, a.marked_by,
               st.name AS student_name, st.roll_no
        FROM attendance a
        JOIN students st ON a.student_id = st.student_id
        WHERE a.session_id = ?
        ORDER BY a.time DESC
    """, (session_id,))
    
    marked_map = {r["student_id"]: dict(r) for r in records}

    # Fetch total roster
    roster = query("""
        SELECT student_id, name AS student_name, roll_no
        FROM students 
        WHERE department = ? AND year = ?
        ORDER BY roll_no ASC
    """, (sess["department"], sess["year"]))

    # Merge
    final = []
    for s in roster:
        if s["student_id"] in marked_map:
            final.append(marked_map[s["student_id"]])
        else:
            final.append({
                "student_id": s["student_id"],
                "student_name": s["student_name"],
                "roll_no": s["roll_no"],
                "status": "Absent",
                "time": "—",
                "confidence_score": 0,
                "marked_by": "—"
            })
            
    # Return sorted by status (Present first) or stick to roster order? 
    # Usually present first is better for live feedback.
    final.sort(key=lambda x: (0 if x["status"] in ("Present", "QR") else 1, x["student_name"]))
    
    return jsonify(final)


@api_bp.route("/session/<int:session_id>/stats")
@login_required
def session_stats(session_id):
    """Return present/absent counts for a session restricted to its roster."""
    sess = query("""
        SELECT sub.department, sub.year 
        FROM sessions s 
        JOIN subjects sub ON s.subject_id = sub.subject_id 
        WHERE s.session_id = ?
    """, (session_id,), one=True)
    
    if not sess:
        return jsonify({"present":0, "absent":0, "total":0})

    present = query(
        "SELECT COUNT(*) AS cnt FROM attendance WHERE session_id=? AND (status='Present' OR status='QR')",
        (session_id,)
    )[0]["cnt"]

    total_roster = query(
        "SELECT COUNT(*) AS cnt FROM students WHERE department = ? AND year = ?",
        (sess["department"], sess["year"])
    )[0]["cnt"]

    absent = max(0, total_roster - present)

    return jsonify({
        "present": present,
        "absent":  absent,
        "total":   total_roster,
    })


@api_bp.route("/frame", methods=["POST"])
@login_required
def process_frame():
    """
    Receives a base64-encoded frame, runs face recognition + liveness.
    Returns list of recognition results.
    Body JSON: { frame_b64: str, session_id: int }
    """
    import cv2
    try:
        data       = request.get_json()
        frame_b64  = data.get("frame_b64", "")
        session_id = data.get("session_id")

        if not frame_b64:
            return jsonify({"error": "No frame data"}), 400

        # Decode base64 → numpy array → OpenCV frame
        frame_bytes = base64.b64decode(frame_b64.split(",")[-1])  # strip data URI prefix
        nparr = np.frombuffer(frame_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if frame is None:
            return jsonify({"error": "Could not decode frame"}), 400

        from face_engine.recognizer import get_recognizer
        recognizer = get_recognizer()
        results = recognizer.recognize_frame(frame)

        # For recognized+live faces, mark attendance automatically
        from datetime import datetime
        from database.db import execute, query as db_query
        
        today = datetime.now().strftime("%Y-%m-%d")
        now   = datetime.now().strftime("%H:%M:%S")

        for r in results:
            if r.get("student_id") and r.get("is_live") and not r.get("unknown") and session_id:
                # Fetch student details for validation
                student = db_query("SELECT name, roll_no, department, year FROM students WHERE student_id=?", (r["student_id"],), one=True)
                
                # Fetch session details for validation
                sess_info = db_query("""
                    SELECT sub.department, sub.year 
                    FROM sessions s 
                    JOIN subjects sub ON s.subject_id = sub.subject_id 
                    WHERE s.session_id = ?
                """, (session_id,), one=True)
                
                if student and sess_info:
                    # Validate: Student must be in the same Dept and Year
                    if student["department"] == sess_info["department"] and student["year"] == sess_info["year"]:
                        try:
                            att_id = execute(
                                """INSERT INTO attendance (student_id,session_id,date,time,status,confidence_score,marked_by)
                                   VALUES (?,?,?,?,?,?,?)""",
                                (r["student_id"], session_id, today, now, "Present", r["confidence"], "face_recognition")
                            )
                            r["attendance_result"] = {
                                "success": True,
                                "student_name": student["name"],
                                "roll_no": student["roll_no"],
                            }
                        except Exception as ex:
                            r["attendance_result"] = {"success": False, "message": str(ex)}
                    else:
                        r["attendance_result"] = {
                            "success": False, 
                            "message": f"Unauthorized: {student['name']} is from {student['department']} Yr {student['year']}",
                        }
                else:
                    r["attendance_result"] = {"success": False, "message": "Record validation failed"}
                    
                # Reset liveness state so it doesn't stay 'live' forever and spam DB
                recognizer.liveness.reset(r["face_id"])

        return jsonify(results)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@api_bp.route("/train", methods=["POST"])
@login_required
def trigger_training():
    """Trigger face encoding training (admin/teacher only)."""
    if session.get("user_role") not in ("admin", "teacher"):
        return jsonify({"error": "Unauthorized"}), 403
    try:
        from face_engine.trainer import train
        ok = train(force_retrain=False)
        return jsonify({"success": ok, "message": "Training complete" if ok else "Training failed"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
