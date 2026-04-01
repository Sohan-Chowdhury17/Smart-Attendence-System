"""
face_engine/trainer.py - Generate and store face encodings
Usage: python face_engine/trainer.py
Supports incremental training (only re-encodes new students).
"""
import os
import sys
import pickle

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

try:
    import face_recognition
    FACE_REC_AVAILABLE = True
except ImportError:
    FACE_REC_AVAILABLE = False
    print("[Trainer] WARNING: face_recognition not installed. Using dummy encoder.")


def load_existing_encodings() -> tuple:
    """Load existing encodings from pickle file."""
    if os.path.exists(config.ENCODINGS_PATH):
        with open(config.ENCODINGS_PATH, "rb") as f:
            data = pickle.load(f)
        return data.get("encodings", []), data.get("ids", [])
    return [], []


def save_encodings(encodings: list, student_ids: list):
    """Save encodings to pickle file."""
    os.makedirs(os.path.dirname(config.ENCODINGS_PATH), exist_ok=True)
    with open(config.ENCODINGS_PATH, "wb") as f:
        pickle.dump({"encodings": encodings, "ids": student_ids}, f)
    print(f"[Trainer] Saved {len(encodings)} encodings to {config.ENCODINGS_PATH}")


def train(force_retrain: bool = False):
    """
    Generate face encodings for all students in dataset directory.
    If force_retrain=False, skips students already encoded.
    """
    if not FACE_REC_AVAILABLE:
        print("[Trainer] face_recognition not available. Cannot train.")
        return False

    print("[Trainer] Starting training...")

    existing_encodings, existing_ids = load_existing_encodings()
    already_encoded = set(existing_ids) if not force_retrain else set()

    new_encodings = list(existing_encodings) if not force_retrain else []
    new_ids       = list(existing_ids)       if not force_retrain else []

    if not os.path.exists(config.DATASET_DIR):
        print(f"[Trainer] Dataset directory not found: {config.DATASET_DIR}")
        return False

    student_dirs = [
        d for d in os.listdir(config.DATASET_DIR)
        if os.path.isdir(os.path.join(config.DATASET_DIR, d))
    ]

    if not student_dirs:
        print("[Trainer] No student directories found in dataset.")
        return False

    total_encoded = 0
    for student_dir in student_dirs:
        try:
            student_id = int(student_dir)
        except ValueError:
            continue

        if student_id in already_encoded:
            print(f"[Trainer] Skipping student {student_id} (already encoded).")
            continue

        img_dir = os.path.join(config.DATASET_DIR, student_dir)
        images  = [f for f in os.listdir(img_dir) if f.lower().endswith((".jpg", ".png", ".jpeg"))]

        student_encoded = 0
        for img_file in images:
            img_path = os.path.join(img_dir, img_file)
            image    = face_recognition.load_image_file(img_path)
            encs     = face_recognition.face_encodings(image)

            if encs:
                new_encodings.append(encs[0])
                new_ids.append(student_id)
                student_encoded += 1

        print(f"[Trainer] Student {student_id}: {student_encoded}/{len(images)} images encoded.")
        total_encoded += student_encoded

    save_encodings(new_encodings, new_ids)
    print(f"[Trainer] Training complete. Total encodings: {len(new_encodings)}")

    # Update encoding_stored flag in DB
    try:
        from database.db import execute
        for sid in set(student_dirs):
            try:
                execute(
                    "UPDATE students SET encoding_stored = 1 WHERE student_id = ?",
                    (int(sid),)
                )
            except Exception:
                pass
    except Exception as e:
        print(f"[Trainer] DB update skipped: {e}")

    return True


def remove_student_encoding(student_id: int):
    """Remove a specific student's encodings (privacy deletion)."""
    encodings, ids = load_existing_encodings()
    filtered_enc = [e for e, i in zip(encodings, ids) if i != student_id]
    filtered_ids = [i for i in ids if i != student_id]
    save_encodings(filtered_enc, filtered_ids)
    print(f"[Trainer] Removed encodings for student {student_id}.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Retrain all from scratch")
    args = parser.parse_args()
    train(force_retrain=args.force)
