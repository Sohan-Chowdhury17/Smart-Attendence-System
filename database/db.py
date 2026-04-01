"""
database/db.py - SQLite connection manager
"""
import sqlite3
import os
import sys

# Allow imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config


def get_db():
    """Return a new SQLite connection with row_factory set."""
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create all tables from schema.sql (idempotent)."""
    os.makedirs(os.path.dirname(config.DATABASE_PATH), exist_ok=True)
    with open(config.SCHEMA_PATH, "r") as f:
        schema = f.read()
    conn = get_db()
    conn.executescript(schema)
    conn.commit()
    conn.close()
    print("[DB] Database initialized.")


def query(sql, args=(), one=False):
    """Execute a SELECT and return rows."""
    conn = get_db()
    cur = conn.execute(sql, args)
    rv = cur.fetchall()
    conn.close()
    return (rv[0] if rv else None) if one else rv


def execute(sql, args=()):
    """Execute INSERT/UPDATE/DELETE; return lastrowid."""
    conn = get_db()
    cur = conn.execute(sql, args)
    conn.commit()
    last_id = cur.lastrowid
    conn.close()
    return last_id


def executemany(sql, args_list):
    """Execute INSERT for multiple rows."""
    conn = get_db()
    conn.executemany(sql, args_list)
    conn.commit()
    conn.close()
