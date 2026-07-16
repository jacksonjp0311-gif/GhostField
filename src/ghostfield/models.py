from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class EntityStatus(StrEnum):
    ACTIVE = "active"
    MISSING = "missing"
    ARCHIVED = "archived"


class TransitionType(StrEnum):
    APPEARED = "appeared"
    REAPPEARED = "reappeared"
    MOVED = "moved"
    DISAPPEARED = "disappeared"
    ENTERED_ZONE = "entered_zone"
    LEFT_ZONE = "left_zone"
    SYSTEM = "system"


class BBox(BaseModel):
    x: int
    y: int
    w: int
    h: int

    @property
    def centroid(self) -> tuple[float, float]:
        return self.x + self.w / 2.0, self.y + self.h / 2.0


class Detection(BaseModel):
    bbox: BBox
    label: str = "motion-object"
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    appearance: list[float] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Zone(BaseModel):
    id: str
    name: str
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)
    x2: float = Field(ge=0.0, le=1.0)
    y2: float = Field(ge=0.0, le=1.0)

    def contains(self, point: tuple[float, float], width: int, height: int) -> bool:
        px, py = point
        return self.x1 * width <= px <= self.x2 * width and self.y1 * height <= py <= self.y2 * height


class EntityRecord(BaseModel):
    id: str
    label: str
    status: EntityStatus
    confidence: float
    first_seen: datetime
    last_seen: datetime
    zone: str | None = None
    bbox: BBox | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class TransitionRecord(BaseModel):
    id: int | None = None
    timestamp: datetime = Field(default_factory=utc_now)
    entity_id: str | None = None
    event_type: TransitionType
    from_zone: str | None = None
    to_zone: str | None = None
    confidence: float = 0.5
    summary: str
    evidence_path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ObservationRecord(BaseModel):
    timestamp: datetime = Field(default_factory=utc_now)
    entity_id: str
    bbox: BBox
    confidence: float
    zone: str | None = None
    evidence_path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class QueryResponse(BaseModel):
    answer: str
    evidence: list[TransitionRecord] = Field(default_factory=list)
    confidence: float = 0.5


class RuntimeStatus(BaseModel):
    running: bool
    source: str
    frames_processed: int
    active_entities: int
    last_frame_at: datetime | None
    started_at: datetime | None
    database_path: str
    evidence_directory: str
