import os
from dotenv import load_dotenv

# Load .env file if it exists
load_dotenv()

# ─── Flask ──────────────────────────────────────────────────────────────────
SECRET_KEY = os.environ.get("SECRET_KEY", "smart-attendance-secret-key-2024")
DEBUG = True
SESSION_TIMEOUT_MINUTES = 30
MAX_LOGIN_ATTEMPTS = 5
LOGIN_LOCKOUT_MINUTES = 15

# ─── Database ────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "database", "attendance.db")
SCHEMA_PATH   = os.path.join(BASE_DIR, "database", "schema.sql")

# ─── Face Recognition ────────────────────────────────────────────────────────
DATASET_DIR       = os.path.join(BASE_DIR, "dataset")
ENCODINGS_PATH    = os.path.join(BASE_DIR, "encodings", "encodings.pkl")
IMAGES_PER_STUDENT = 30
RECOGNITION_THRESHOLD = 0.45   # lower distance = better match  (0.45 ≈ 70% confidence)
EAR_THRESHOLD     = 0.25       # eye-aspect-ratio for blink
EAR_CONSEC_FRAMES = 1          # consecutive frames eye must be below threshold
BLINK_COUNT_REQUIRED = 2       # blinks required to pass liveness

# ─── QR Attendance ───────────────────────────────────────────────────────────
QR_TOKEN_EXPIRY_MINUTES = 30   # QR code valid for 30 minutes

# ─── Email (SMTP) ────────────────────────────────────────────────────────────
MAIL_SERVER   = "smtp.gmail.com"
MAIL_PORT     = 587
MAIL_USE_TLS  = True
MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
MAIL_FROM     = os.environ.get("MAIL_USERNAME")

# ─── Low Attendance Threshold ─────────────────────────────────────────────────
LOW_ATTENDANCE_THRESHOLD = 75  # percent

# ─── Logging ─────────────────────────────────────────────────────────────────
LOGS_DIR = os.path.join(BASE_DIR, "logs")
