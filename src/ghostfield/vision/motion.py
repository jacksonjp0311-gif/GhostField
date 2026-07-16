from __future__ import annotations

import cv2
import numpy as np

from ghostfield.models import BBox, Detection


class MotionDetector:
    """Static-camera foreground detector using MOG2 plus contour filtering.

    This detector intentionally labels regions as motion objects. It does not claim
    semantic recognition. Replace it with a detector plugin for named classes.
    """

    name = "opencv-mog2"

    def __init__(self, min_area: int = 900, history: int = 300, var_threshold: float = 24.0):
        self.min_area = min_area
        self.subtractor = cv2.createBackgroundSubtractorMOG2(
            history=history,
            varThreshold=var_threshold,
            detectShadows=True,
        )
        self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    def detect(self, frame: np.ndarray) -> list[Detection]:
        mask = self.subtractor.apply(frame)
        mask[mask == 127] = 0
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.kernel, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.kernel, iterations=2)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        detections: list[Detection] = []
        frame_area = frame.shape[0] * frame.shape[1]
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < self.min_area or area > frame_area * 0.85:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            if w < 12 or h < 12:
                continue
            roi = frame[y : y + h, x : x + w]
            appearance = self._histogram(roi)
            confidence = min(0.95, 0.35 + area / max(frame_area * 0.08, 1.0))
            detections.append(
                Detection(
                    bbox=BBox(x=int(x), y=int(y), w=int(w), h=int(h)),
                    label="motion-object",
                    confidence=float(confidence),
                    appearance=appearance,
                    metadata={"area": float(area), "detector": self.name},
                )
            )
        return detections

    @staticmethod
    def _histogram(roi: np.ndarray) -> list[float] | None:
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [12, 8], [0, 180, 0, 256])
        cv2.normalize(hist, hist)
        return hist.flatten().astype(float).tolist()
