from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime

import numpy as np

from ghostfield.models import BBox, Detection, Zone


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _iou(a: BBox, b: BBox) -> float:
    ax2, ay2 = a.x + a.w, a.y + a.h
    bx2, by2 = b.x + b.w, b.y + b.h
    ix1, iy1 = max(a.x, b.x), max(a.y, b.y)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
    inter = iw * ih
    union = a.w * a.h + b.w * b.h - inter
    return inter / union if union > 0 else 0.0


def _appearance_similarity(left: list[float] | None, right: list[float] | None) -> float:
    if not left or not right or len(left) != len(right):
        return 0.5
    a = np.asarray(left, dtype=np.float32)
    b = np.asarray(right, dtype=np.float32)
    denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denominator <= 1e-8:
        return 0.5
    return max(0.0, min(1.0, float(np.dot(a, b) / denominator)))


@dataclass(slots=True)
class Track:
    id: str
    label: str
    bbox: BBox
    confidence: float
    first_seen: datetime
    last_seen: datetime
    appearance: list[float] | None = None
    zone: str | None = None
    missed: int = 0
    age: int = 1
    last_event_centroid: tuple[float, float] | None = None
    trail: list[tuple[int, int]] = field(default_factory=list)

    @property
    def centroid(self) -> tuple[float, float]:
        return self.bbox.centroid


@dataclass(slots=True)
class TrackEvent:
    kind: str
    track: Track
    from_zone: str | None = None
    to_zone: str | None = None
    distance: float = 0.0


@dataclass(slots=True)
class TrackerResult:
    tracks: list[Track]
    events: list[TrackEvent]


class PersistentTracker:
    """Small, dependency-light multi-object tracker for fixed-camera scenes.

    Association combines label compatibility, centroid distance, IoU, and appearance.
    It is a practical bootstrap tracker, not a substitute for a benchmarked MOT model.
    """

    def __init__(
        self,
        max_missed: int = 18,
        max_distance: float = 170.0,
        move_threshold: float = 28.0,
    ):
        self.max_missed = max_missed
        self.max_distance = max_distance
        self.move_threshold = move_threshold
        self.tracks: dict[str, Track] = {}
        self.dormant: dict[str, tuple[Track, datetime]] = {}
        self.dormant_ttl_seconds = 300.0
        self.next_id = 1

    def update(
        self,
        detections: list[Detection],
        zones: list[Zone],
        frame_width: int,
        frame_height: int,
    ) -> TrackerResult:
        now = _utcnow()
        self.dormant = {
            key: value for key, value in self.dormant.items()
            if (now - value[1]).total_seconds() <= self.dormant_ttl_seconds
        }
        events: list[TrackEvent] = []
        unmatched_tracks = set(self.tracks)
        unmatched_detections = set(range(len(detections)))
        candidates: list[tuple[float, str, int]] = []

        for track_id, track in self.tracks.items():
            for index, detection in enumerate(detections):
                distance = math.dist(track.centroid, detection.bbox.centroid)
                if distance > self.max_distance:
                    continue
                label_score = 1.0 if track.label == detection.label else 0.25
                appearance = _appearance_similarity(track.appearance, detection.appearance)
                overlap = _iou(track.bbox, detection.bbox)
                distance_score = max(0.0, 1.0 - distance / self.max_distance)
                score = 0.38 * distance_score + 0.24 * overlap + 0.28 * appearance + 0.10 * label_score
                candidates.append((score, track_id, index))

        for score, track_id, index in sorted(candidates, reverse=True):
            if score < 0.32 or track_id not in unmatched_tracks or index not in unmatched_detections:
                continue
            track = self.tracks[track_id]
            detection = detections[index]
            previous_centroid = track.centroid
            previous_zone = track.zone
            track.bbox = detection.bbox
            track.label = detection.label if detection.label != "motion-object" else track.label
            track.confidence = 0.65 * track.confidence + 0.35 * detection.confidence
            track.appearance = detection.appearance or track.appearance
            track.last_seen = now
            track.missed = 0
            track.age += 1
            track.zone = self._zone_for(track.centroid, zones, frame_width, frame_height)
            track.trail.append((int(track.centroid[0]), int(track.centroid[1])))
            track.trail = track.trail[-32:]
            unmatched_tracks.remove(track_id)
            unmatched_detections.remove(index)

            reference = track.last_event_centroid or previous_centroid
            moved = math.dist(reference, track.centroid)
            if moved >= self.move_threshold and track.age >= 2:
                events.append(TrackEvent(kind="moved", track=track, distance=moved))
                track.last_event_centroid = track.centroid
            if previous_zone != track.zone:
                if previous_zone is not None:
                    events.append(
                        TrackEvent(kind="left_zone", track=track, from_zone=previous_zone, to_zone=track.zone)
                    )
                if track.zone is not None:
                    events.append(
                        TrackEvent(kind="entered_zone", track=track, from_zone=previous_zone, to_zone=track.zone)
                    )

        for index in sorted(unmatched_detections):
            detection = detections[index]
            zone = self._zone_for(detection.bbox.centroid, zones, frame_width, frame_height)
            revived_id: str | None = None
            revived_score = 0.0
            for dormant_id, (candidate, _) in self.dormant.items():
                label_score = 1.0 if candidate.label == detection.label else 0.0
                appearance_score = _appearance_similarity(candidate.appearance, detection.appearance)
                distance = math.dist(candidate.centroid, detection.bbox.centroid)
                distance_score = max(0.0, 1.0 - distance / (self.max_distance * 2.5))
                score = 0.55 * label_score + 0.35 * appearance_score + 0.10 * distance_score
                if detection.label == "motion-object" and appearance_score < 0.84:
                    score = 0.0
                if score > revived_score:
                    revived_id, revived_score = dormant_id, score
            if revived_id is not None and revived_score >= 0.72:
                track, _ = self.dormant.pop(revived_id)
                track.bbox = detection.bbox
                track.label = detection.label if detection.label != "motion-object" else track.label
                track.confidence = 0.55 * track.confidence + 0.45 * detection.confidence
                track.appearance = detection.appearance or track.appearance
                track.last_seen = now
                track.missed = 0
                track.age += 1
                track.zone = zone
                track.last_event_centroid = detection.bbox.centroid
                track.trail.append((int(detection.bbox.centroid[0]), int(detection.bbox.centroid[1])))
                track.trail = track.trail[-32:]
                self.tracks[track.id] = track
                events.append(TrackEvent(kind="reappeared", track=track, to_zone=zone))
                if zone:
                    events.append(TrackEvent(kind="entered_zone", track=track, to_zone=zone))
                continue

            track_id = f"gf-{self.next_id:06d}"
            self.next_id += 1
            track = Track(
                id=track_id,
                label=detection.label,
                bbox=detection.bbox,
                confidence=detection.confidence,
                first_seen=now,
                last_seen=now,
                appearance=detection.appearance,
                zone=zone,
                last_event_centroid=detection.bbox.centroid,
                trail=[(int(detection.bbox.centroid[0]), int(detection.bbox.centroid[1]))],
            )
            self.tracks[track_id] = track
            events.append(TrackEvent(kind="appeared", track=track, to_zone=zone))
            if zone:
                events.append(TrackEvent(kind="entered_zone", track=track, to_zone=zone))

        for track_id in list(unmatched_tracks):
            track = self.tracks[track_id]
            track.missed += 1
            if track.missed > self.max_missed:
                events.append(TrackEvent(kind="disappeared", track=track, from_zone=track.zone))
                self.dormant[track_id] = (track, now)
                del self.tracks[track_id]

        return TrackerResult(tracks=list(self.tracks.values()), events=events)

    @staticmethod
    def _zone_for(
        centroid: tuple[float, float], zones: list[Zone], frame_width: int, frame_height: int
    ) -> str | None:
        for zone in zones:
            if zone.contains(centroid, frame_width, frame_height):
                return zone.id
        return None
