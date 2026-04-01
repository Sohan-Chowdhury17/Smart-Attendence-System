-- Smart Attendance System - Database Schema
-- SQLite compatible

PRAGMA foreign_keys = ON;

-- ─── Users (Admin & Teachers) ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK(role IN ('admin', 'teacher')),
    department    TEXT,    -- Applicable for teachers
    qualification TEXT,    -- Applicable for teachers
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ─── Students ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS students (
    student_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT    NOT NULL,
    roll_no           TEXT    NOT NULL UNIQUE,
    department        TEXT    NOT NULL,
    year              INTEGER NOT NULL,
    email             TEXT    NOT NULL UNIQUE,
    phone             TEXT,
    photo_path        TEXT,
    encoding_stored   INTEGER NOT NULL DEFAULT 0,
    consent_given     INTEGER NOT NULL DEFAULT 0,
    registered_by     INTEGER REFERENCES users(user_id),
    created_at        TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ─── Subjects ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS subjects (
    subject_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_name TEXT    NOT NULL,
    subject_code TEXT    NOT NULL UNIQUE,
    department   TEXT    NOT NULL,
    year         INTEGER NOT NULL DEFAULT 1,
    teacher_id   INTEGER NOT NULL REFERENCES users(user_id)
);

-- ─── Sessions (Timetable entries) ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS sessions (
    session_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id   INTEGER NOT NULL REFERENCES subjects(subject_id),
    room         TEXT    NOT NULL,
    session_date TEXT    NOT NULL,  -- YYYY-MM-DD
    start_time   TEXT    NOT NULL,  -- HH:MM
    end_time     TEXT    NOT NULL,  -- HH:MM
    created_by   INTEGER NOT NULL REFERENCES users(user_id),
    created_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ─── Attendance ───────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS attendance (
    attendance_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id       INTEGER NOT NULL REFERENCES students(student_id),
    session_id       INTEGER NOT NULL REFERENCES sessions(session_id),
    date             TEXT    NOT NULL,   -- YYYY-MM-DD
    time             TEXT    NOT NULL,   -- HH:MM:SS
    status           TEXT    NOT NULL CHECK(status IN ('Present', 'Absent', 'QR')),
    confidence_score REAL    DEFAULT 0,
    marked_by        TEXT    NOT NULL DEFAULT 'face_recognition',
    marked_by_user_id INTEGER REFERENCES users(user_id),
    UNIQUE(student_id, session_id, date)
);

-- ─── Audit Log ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_log (
    log_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    attendance_id   INTEGER NOT NULL REFERENCES attendance(attendance_id),
    changed_by      INTEGER NOT NULL REFERENCES users(user_id),
    original_status TEXT    NOT NULL,
    new_status      TEXT    NOT NULL,
    reason          TEXT,
    timestamp       TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ─── Login Attempts (brute-force protection) ──────────────────────────────────
CREATE TABLE IF NOT EXISTS login_attempts (
    attempt_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    email       TEXT NOT NULL,
    ip_address  TEXT,
    success     INTEGER NOT NULL DEFAULT 0,
    attempted_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ─── Indexes ──────────────────────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_attendance_student  ON attendance(student_id);
CREATE INDEX IF NOT EXISTS idx_attendance_session  ON attendance(session_id);
CREATE INDEX IF NOT EXISTS idx_attendance_date     ON attendance(date);
CREATE INDEX IF NOT EXISTS idx_sessions_date       ON sessions(session_date);
CREATE INDEX IF NOT EXISTS idx_audit_attendance    ON audit_log(attendance_id);
