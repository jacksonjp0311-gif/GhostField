from __future__ import annotations

import math
import time
from dataclasses import dataclass

import cv2
import numpy as np

from ghostfield.models import BBox, Detection
from ghostfield.vision.base import FramePacket


@dataclass(slots=True)
class SyntheticObject:
    label: str
    color: tuple[int, int, int]
    size: tuple[int, int]
    base: tuple[float, float]
    phase: float


class SyntheticSource:
    """Deterministic scene used for first-run demos and automated verification."""

    name = "synthetic-lab"

    def __init__(self, width: int = 960, height: int = 540):
        self.width = width
        self.height = height
        self.started = time.monotonic()
        self.frame_index = 0
        self.objects = [
            SyntheticObject("red-screwdriver", (42, 55, 240), (120, 38), (0.17, 0.32), 0.0),
            SyntheticObject("blue-drive", (235, 135, 40), (72, 72), (0.52, 0.56), 1.7),
            SyntheticObject("yellow-meter", (40, 210, 240), (92, 110), (0.78, 0.34), 3.1),
        ]

    def open(self) -> None:
        self.started = time.monotonic()

    def close(self) -> None:
        return None

    def read(self) -> FramePacket:
        t = time.monotonic() - self.started
        self.frame_index += 1
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        frame[:] = (12, 16, 24)
        self._draw_environment(frame)

        detections: list[Detection] = []
        for index, obj in enumerate(self.objects):
            visible = not (index == 1 and 12.0 < (t % 28.0) < 19.0)
            if not visible:
                continue
            x_norm, y_norm = obj.base
            if index == 0:
                x_norm += 0.10 * math.sin(t * 0.55 + obj.phase)
            elif index == 1:
                y_norm += 0.13 * math.sin(t * 0.42 + obj.phase)
            else:
                x_norm += 0.035 * math.sin(t * 0.22 + obj.phase)
            w, h = obj.size
            x = int(x_norm * self.width - w / 2)
            y = int(y_norm * self.height - h / 2)
            x = max(4, min(self.width - w - 4, x))
            y = max(4, min(self.height - h - 4, y))
            bbox = BBox(x=x, y=y, w=w, h=h)
            cv2.rectangle(frame, (x, y), (x + w, y + h), obj.color, -1, cv2.LINE_AA)
            cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 255, 255), 2, cv2.LINE_AA)
            cv2.putText(
                frame,
                obj.label,
                (x, max(18, y - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                (225, 235, 245),
                1,
                cv2.LINE_AA,
            )
            detections.append(
                Detection(
                    bbox=bbox,
                    label=obj.label,
                    confidence=0.99,
                    appearance=[c / 255.0 for c in obj.color],
                    metadata={"synthetic_key": obj.label},
                )
            )
        return FramePacket(frame=frame, detections=detections, source_time=t)

    def _draw_environment(self, frame: np.ndarray) -> None:
        cv2.rectangle(frame, (20, 72), (self.width - 20, self.height - 28), (24, 31, 43), -1)
        for x in (self.width // 3, 2 * self.width // 3):
            cv2.line(frame, (x, 72), (x, self.height - 28), (53, 65, 80), 1)
        cv2.putText(frame, "GHOSTFIELD SYNTHETIC LAB", (26, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (210, 230, 245), 2)
        cv2.putText(frame, "named-object truth feed", (27, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (125, 157, 178), 1)
