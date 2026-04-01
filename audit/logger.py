"""
audit/logger.py - Audit trail for attendance modifications
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db import execute


def log_change(attendance_id: int, changed_by: int, original_status: str,
               new_status: str, reason: str = ""):
    """
    Insert an audit record whenever attendance is manually modified.

    Args:
        attendance_id   : ID of the modified attendance record
        changed_by      : user_id of the editor
        original_status : The status before change
        new_status      : The status after change
        reason          : Optional reason / note
    """
    execute(
        """INSERT INTO audit_log (attendance_id, changed_by, original_status, new_status, reason)
           VALUES (?,?,?,?,?)""",
        (attendance_id, changed_by, original_status, new_status, reason or "")
    )
