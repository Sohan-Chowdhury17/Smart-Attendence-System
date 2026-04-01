"""
database/seed.py - Insert sample test data
Run once: python database/seed.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt
from database.db import init_db, execute, query


def seed():
    init_db()

    # Check if already seeded
    users = query("SELECT COUNT(*) AS cnt FROM users")
    if users and users[0]["cnt"] > 0:
        print("[Seed] Data already seeded. Skipping.")
        return

    print("[Seed] Seeding sample data...")

    # ── Users ──────────────────────────────────────────────────────────────
    def hash_pw(pw):
        return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

    admin_id = execute(
        "INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
        ("Admin User", "admin@college.edu", hash_pw("admin123"), "admin")
    )
    t1_id = execute(
        "INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
        ("Dr. Priya Sharma", "priya@college.edu", hash_pw("teacher123"), "teacher")
    )
    t2_id = execute(
        "INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
        ("Prof. Arjun Mehta", "arjun@college.edu", hash_pw("teacher123"), "teacher")
    )

    # ── Students ───────────────────────────────────────────────────────────
    s1 = execute(
        "INSERT INTO students (name, roll_no, department, year, email, phone, consent_given, registered_by) VALUES (?,?,?,?,?,?,?,?)",
        ("Rahul Kumar", "CSE2021001", "CSE", 3, "rahul@student.edu", "9876543210", 1, admin_id)
    )
    s2 = execute(
        "INSERT INTO students (name, roll_no, department, year, email, phone, consent_given, registered_by) VALUES (?,?,?,?,?,?,?,?)",
        ("Ananya Singh", "CSE2021002", "CSE", 3, "ananya@student.edu", "9876543211", 1, admin_id)
    )
    s3 = execute(
        "INSERT INTO students (name, roll_no, department, year, email, phone, consent_given, registered_by) VALUES (?,?,?,?,?,?,?,?)",
        ("Vikram Patel", "CSE2021003", "CSE", 3, "vikram@student.edu", "9876543212", 1, admin_id)
    )
    s4 = execute(
        "INSERT INTO students (name, roll_no, department, year, email, phone, consent_given, registered_by) VALUES (?,?,?,?,?,?,?,?)",
        ("Meera Joshi", "ECE2021001", "ECE", 2, "meera@student.edu", "9876543213", 1, admin_id)
    )
    s5 = execute(
        "INSERT INTO students (name, roll_no, department, year, email, phone, consent_given, registered_by) VALUES (?,?,?,?,?,?,?,?)",
        ("Arjun Das", "CSE2021004", "CSE", 3, "arjun.s@student.edu", "9876543214", 1, admin_id)
    )

    # ── Subjects ───────────────────────────────────────────────────────────
    sub1 = execute(
        "INSERT INTO subjects (subject_name, subject_code, department, teacher_id) VALUES (?,?,?,?)",
        ("Machine Learning", "CSE601", "CSE", t1_id)
    )
    sub2 = execute(
        "INSERT INTO subjects (subject_name, subject_code, department, teacher_id) VALUES (?,?,?,?)",
        ("Data Structures", "CSE301", "CSE", t2_id)
    )
    sub3 = execute(
        "INSERT INTO subjects (subject_name, subject_code, department, teacher_id) VALUES (?,?,?,?)",
        ("Database Systems", "CSE401", "CSE", t1_id)
    )

    # ── Sessions ───────────────────────────────────────────────────────────
    execute(
        "INSERT INTO sessions (subject_id, room, session_date, start_time, end_time, created_by) VALUES (?,?,?,?,?,?)",
        (sub1, "102", "2026-03-14", "09:00", "10:00", t1_id)
    )
    execute(
        "INSERT INTO sessions (subject_id, room, session_date, start_time, end_time, created_by) VALUES (?,?,?,?,?,?)",
        (sub2, "205", "2026-03-14", "10:00", "11:00", t2_id)
    )
    execute(
        "INSERT INTO sessions (subject_id, room, session_date, start_time, end_time, created_by) VALUES (?,?,?,?,?,?)",
        (sub3, "301", "2026-03-14", "11:00", "12:00", t1_id)
    )

    print("[Seed] Done!")
    print("-" * 40)
    print("Admin login  : admin@college.edu  / admin123")
    print("Teacher login: priya@college.edu  / teacher123")
    print("Teacher login: arjun@college.edu  / teacher123")
    print("-" * 40)


if __name__ == "__main__":
    seed()
