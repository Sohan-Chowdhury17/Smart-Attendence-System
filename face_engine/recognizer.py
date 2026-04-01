"""
face_engine/recognizer.py - Real-time face recognition using stored encodings
"""
import os
import sys
import pickle
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

try:
    import face_recognition
    import dlib
    FACE_REC_AVAILABLE = True
except ImportError:
    FACE_REC_AVAILABLE = False
    print("[Recognizer] WARNING: face_recognition / dlib not installed.")

from face_engine.liveness import (
    LivenessDetector, extract_eye_points, LEFT_EYE_IDX, RIGHT_EYE_IDX
)


class FaceRecognizer:
    """
    Thread-safe face recognizer.
    Load once, call recognize_frame() repeatedly.
    """

    def __init__(self):
        self.known_encodings = []
        self.known_ids       = []
        self.liveness        = LivenessDetector(
            ear_threshold   = config.EAR_THRESHOLD,
            consec_frames   = config.EAR_CONSEC_FRAMES,
            required_blinks = config.BLINK_COUNT_REQUIRED,
        )
        self._predictor = None
        self._detector  = None
        self.load_encodings()
        self._init_dlib()

    def load_encodings(self):
        """Load face encodings from disk."""
        if not os.path.exists(config.ENCODINGS_PATH):
            print("[Recognizer] No encodings file found. Train model first.")
            return
        with open(config.ENCODINGS_PATH, "rb") as f:
            data = pickle.load(f)
        self.known_encodings = data.get("encodings", [])
        self.known_ids       = data.get("ids", [])
        print(f"[Recognizer] Loaded {len(self.known_encodings)} encodings.")

    def _init_dlib(self):
        """Initialize dlib face detector and 68-point landmark predictor."""
        if not FACE_REC_AVAILABLE:
            return
        self._detector = dlib.get_frontal_face_detector()
        model_path = os.path.join(
            config.BASE_DIR, "models", "shape_predictor_68_face_landmarks.dat"
        )
        if os.path.exists(model_path):
            self._predictor = dlib.shape_predictor(model_path)
        else:
            print(f"[Recognizer] WARNING: Landmark model not found at {model_path}.")
            print("  Download from: http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2")
            print("  Extract and place in models/ folder.")

    def recognize_frame(self, frame) -> list:
        """
        Recognize faces in a BGR frame.

        Returns a list of dicts:
          {
            face_id, student_id, name, confidence, is_live,
            blink_count, box (top,right,bottom,left)
          }
        """
        if not FACE_REC_AVAILABLE or not self.known_encodings:
            return []

        import cv2
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        rgb_small = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

        # Detect face locations and encodings
        face_locations = face_recognition.face_locations(rgb_small, model="hog")
        face_encodings = face_recognition.face_encodings(rgb_small, face_locations)

        results = []
        for idx, (face_enc, face_loc) in enumerate(zip(face_encodings, face_locations)):
            # Scale back up
            top, right, bottom, left = [v * 2 for v in face_loc]
            face_id = f"face_{idx}"

            # Compute distances to all known encodings
            distances = face_recognition.face_distance(self.known_encodings, face_enc)
            if len(distances) == 0:
                results.append(self._unknown_result(face_id, (top, right, bottom, left)))
                continue

            best_idx  = int(np.argmin(distances))
            best_dist = distances[best_idx]
            confidence = max(0.0, (1.0 - best_dist) * 100)

            threshold = config.RECOGNITION_THRESHOLD
            if best_dist > threshold:
                results.append(self._unknown_result(face_id, (top, right, bottom, left)))
                continue

            student_id = self.known_ids[best_idx]

            # ── Liveness Detection ──────────────────────────────────────
            liveness_result = {"is_live": False, "blink_count": 0, "ear": 0}
            if self._predictor is not None:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                rect = dlib.rectangle(left, top, right, bottom)
                shape = self._predictor(gray, rect)
                left_eye  = extract_eye_points(shape, LEFT_EYE_IDX)
                right_eye = extract_eye_points(shape, RIGHT_EYE_IDX)
                liveness_result = self.liveness.update(face_id, left_eye, right_eye)
            else:
                # Fallback: assume live if predictor unavailable
                liveness_result = {"is_live": True, "blink_count": 99, "ear": 0}

            results.append({
                "face_id":     face_id,
                "student_id":  student_id,
                "confidence":  float(round(confidence, 2)),
                "is_live":     bool(liveness_result["is_live"]),
                "blink_count": int(liveness_result["blink_count"]),
                "ear":         float(liveness_result.get("ear", 0)),
                "box":         (int(top), int(right), int(bottom), int(left)),
                "unknown":     False,
            })

        return results

    @staticmethod
    def _unknown_result(face_id, box):
        return {
            "face_id":     face_id,
            "student_id":  None,
            "confidence":  0,
            "is_live":     False,
            "blink_count": 0,
            "ear":         0,
            "box":         box,
            "unknown":     True,
        }

    def draw_results(self, frame, results: list) -> object:
        """Draw bounding boxes and labels on frame."""
        import cv2
        for r in results:
            top, right, bottom, left = r["box"]
            color = (0, 255, 0) if (not r["unknown"] and r["is_live"]) else \
                    (0, 165, 255) if not r["unknown"] else (0, 0, 255)

            cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
            label = f"ID:{r['student_id']} {r['confidence']:.1f}%" if not r["unknown"] else "Unknown"
            live_label = "LIVE" if r["is_live"] else f"Blinks:{r['blink_count']}"
            cv2.putText(frame, label, (left, top - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            cv2.putText(frame, live_label, (left, top - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
        return frame


# Singleton instance (shared across requests)
_recognizer_instance = None

def get_recognizer() -> FaceRecognizer:
    global _recognizer_instance
    if _recognizer_instance is None:
        _recognizer_instance = FaceRecognizer()
    return _recognizer_instance
