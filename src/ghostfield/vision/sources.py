from __future__ import annotations

import time
from pathlib import Path

import cv2

from ghostfield.vision.base import FramePacket


class OpenCVSource:
    def __init__(self, source: int | str, width: int, height: int, name: str):
        self.source = source
        self.width = width
        self.height = height
        self.name = name
        self.capture: cv2.VideoCapture | None = None

    def open(self) -> None:
        self.capture = cv2.VideoCapture(self.source)
        if not self.capture.isOpened():
            raise RuntimeError(f"Unable to open video source: {self.source}")
        if isinstance(self.source, int):
            self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    def read(self) -> FramePacket | None:
        if self.capture is None:
            raise RuntimeError("Source is not open")
        ok, frame = self.capture.read()
        if not ok:
            return None
        if frame.shape[1] != self.width or frame.shape[0] != self.height:
            frame = cv2.resize(frame, (self.width, self.height), interpolation=cv2.INTER_AREA)
        return FramePacket(frame=frame, source_time=time.time())

    def close(self) -> None:
        if self.capture is not None:
            self.capture.release()
            self.capture = None


def build_source(kind: str, camera_index: int, video_path: str | None, width: int, height: int):
    normalized = kind.lower().strip()
    if normalized == "synthetic":
        from ghostfield.vision.synthetic import SyntheticSource

        return SyntheticSource(width=width, height=height)
    if normalized == "camera":
        return OpenCVSource(camera_index, width, height, f"camera:{camera_index}")
    if normalized == "video":
        if not video_path:
            raise ValueError("GHOSTFIELD_VIDEO_PATH or --video is required for video mode")
        path = Path(video_path)
        if not path.exists():
            raise FileNotFoundError(path)
        return OpenCVSource(str(path), width, height, f"video:{path.name}")
    raise ValueError(f"Unsupported source kind: {kind}")
