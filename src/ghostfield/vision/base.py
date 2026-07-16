from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from ghostfield.models import Detection


@dataclass(slots=True)
class FramePacket:
    frame: np.ndarray
    detections: list[Detection] | None = None
    source_time: float | None = None


class FrameSource(Protocol):
    name: str

    def open(self) -> None: ...

    def read(self) -> FramePacket | None: ...

    def close(self) -> None: ...


class Detector(Protocol):
    name: str

    def detect(self, frame: np.ndarray) -> list[Detection]: ...
