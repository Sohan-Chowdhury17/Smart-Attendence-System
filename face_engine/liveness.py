"""
face_engine/liveness.py - Blink-based liveness detection using Eye Aspect Ratio (EAR)
"""
import numpy as np
from collections import deque


def eye_aspect_ratio(eye_landmarks) -> float:
    """
    Compute EAR given 6 (x,y) landmark points of an eye.
    EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)
    """
    def dist(a, b):
        return np.linalg.norm(np.array(a) - np.array(b))

    A = dist(eye_landmarks[1], eye_landmarks[5])
    B = dist(eye_landmarks[2], eye_landmarks[4])
    C = dist(eye_landmarks[0], eye_landmarks[3])
    return (A + B) / (2.0 * C) if C > 0 else 0.0


class LivenessDetector:
    """
    Maintains per-face blink state across frames.
    Usage:
        detector = LivenessDetector()
        for frame in video:
            result = detector.update(face_id, left_eye_pts, right_eye_pts)
            if result['is_live']: ...
    """

    def __init__(self, ear_threshold=0.25, consec_frames=2, required_blinks=2):
        self.ear_threshold   = ear_threshold
        self.consec_frames   = consec_frames
        self.required_blinks = required_blinks
        # Per-face state
        self._state: dict[str, dict] = {}

    def _init_face(self, face_id):
        self._state[face_id] = {
            "blink_count":  0,
            "frame_counter": 0,
            "ear_history": deque(maxlen=10),
        }

    def update(self, face_id: str, left_eye, right_eye) -> dict:
        """
        Update blink state for a given face.

        Args:
            face_id  : Unique identifier for this face in the frame (e.g. 'face_0')
            left_eye : list of 6 (x,y) tuples for left eye landmarks
            right_eye: list of 6 (x,y) tuples for right eye landmarks

        Returns:
            dict with keys: ear, blink_count, is_live
        """
        if face_id not in self._state:
            self._init_face(face_id)

        state = self._state[face_id]
        left_ear  = eye_aspect_ratio(left_eye)
        right_ear = eye_aspect_ratio(right_eye)
        ear = (left_ear + right_ear) / 2.0
        state["ear_history"].append(ear)

        if ear < self.ear_threshold:
            state["frame_counter"] += 1
        else:
            if state["frame_counter"] >= self.consec_frames:
                state["blink_count"] += 1
            state["frame_counter"] = 0

        return {
            "ear":         round(ear, 4),
            "blink_count": state["blink_count"],
            "is_live":     state["blink_count"] >= self.required_blinks,
        }

    def reset(self, face_id: str):
        """Reset blink state for a face (call after successful recognition)."""
        if face_id in self._state:
            del self._state[face_id]

    def get_status(self, face_id: str) -> dict:
        if face_id not in self._state:
            return {"blink_count": 0, "is_live": False}
        s = self._state[face_id]
        return {
            "blink_count": s["blink_count"],
            "is_live": s["blink_count"] >= self.required_blinks,
        }


# ── dlib landmark index helpers ───────────────────────────────────────────────
# dlib 68-point model: left eye = [36:42], right eye = [42:48]
LEFT_EYE_IDX  = list(range(36, 42))
RIGHT_EYE_IDX = list(range(42, 48))


def extract_eye_points(shape, eye_indices):
    """Extract (x,y) tuples for given landmark indices from dlib shape."""
    return [(shape.part(i).x, shape.part(i).y) for i in eye_indices]
