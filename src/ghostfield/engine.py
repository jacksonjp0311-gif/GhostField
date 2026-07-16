from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime

import cv2
import numpy as np

from ghostfield.config import Settings
from ghostfield.models import (
    EntityRecord,
    EntityStatus,
    ObservationRecord,
    RuntimeStatus,
    TransitionRecord,
    TransitionType,
)
from ghostfield.storage import Store
from ghostfield.vision.motion import MotionDetector
from ghostfield.vision.sources import build_source
from ghostfield.vision.tracker import PersistentTracker, Track, TrackEvent

LOGGER = logging.getLogger("ghostfield.engine")


class GhostfieldEngine:
    def __init__(self, settings: Settings, store: Store | None = None):
        self.settings = settings
        self.settings.ensure_layout()
        self.store = store or Store(settings.database_path)
        self.zones = settings.load_zones()
        self.source = build_source(
            settings.source,
            settings.camera_index,
            settings.video_path,
            settings.width,
            settings.height,
        )
        self.detector = MotionDetector(min_area=settings.min_area)
        self.tracker = PersistentTracker(
            max_missed=settings.max_missed_frames,
            move_threshold=settings.move_threshold_px,
        )
        self.running = False
        self.frames_processed = 0
        self.last_frame_at: datetime | None = None
        self.started_at: datetime | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._frame_lock = threading.Lock()
        self._latest_jpeg: bytes | None = None
        self._latest_tracks: list[Track] = []
        self._subscribers: list[Callable[[dict[str, object]], None]] = []
        self._last_observation_write: dict[str, float] = {}

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="ghostfield-engine", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        self.running = False

    def subscribe(self, callback: Callable[[dict[str, object]], None]) -> None:
        self._subscribers.append(callback)

    def latest_jpeg(self) -> bytes | None:
        with self._frame_lock:
            return self._latest_jpeg

    def status(self) -> RuntimeStatus:
        return RuntimeStatus(
            running=self.running,
            source=self.source.name,
            frames_processed=self.frames_processed,
            active_entities=len(self.tracker.tracks),
            last_frame_at=self.last_frame_at,
            started_at=self.started_at,
            database_path=str(self.settings.database_path.resolve()),
            evidence_directory=str(self.settings.evidence_dir.resolve()),
        )

    def _run(self) -> None:
        interval = 1.0 / max(self.settings.process_fps, 0.5)
        try:
            self.source.open()
            self.running = True
            self.started_at = datetime.now(UTC)
            self._system_event("Ghostfield engine started", {"source": self.source.name})
            while not self._stop.is_set():
                cycle_started = time.monotonic()
                packet = self.source.read()
                if packet is None:
                    if self.settings.source == "video":
                        break
                    time.sleep(0.1)
                    continue
                frame = packet.frame
                detections = packet.detections if packet.detections is not None else self.detector.detect(frame)
                result = self.tracker.update(detections, self.zones, frame.shape[1], frame.shape[0])
                self.frames_processed += 1
                self.last_frame_at = datetime.now(UTC)
                self._latest_tracks = result.tracks

                event_evidence = self._snapshot(frame) if result.events and self.settings.snapshot_events else None
                for track in result.tracks:
                    self._persist_active_track(track)
                for event in result.events:
                    self._persist_event(event, event_evidence)

                annotated = self._annotate(frame.copy(), result.tracks)
                ok, encoded = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 82])
                if ok:
                    with self._frame_lock:
                        self._latest_jpeg = encoded.tobytes()

                elapsed = time.monotonic() - cycle_started
                if elapsed < interval:
                    self._stop.wait(interval - elapsed)
        except Exception as exc:
            LOGGER.exception("Ghostfield engine failed")
            self._system_event("Ghostfield engine error", {"error": str(exc)})
        finally:
            self.source.close()
            self.running = False
            self._system_event("Ghostfield engine stopped", {"frames_processed": self.frames_processed})

    def _persist_active_track(self, track: Track) -> None:
        entity = EntityRecord(
            id=track.id,
            label=track.label,
            status=EntityStatus.ACTIVE,
            confidence=track.confidence,
            first_seen=track.first_seen,
            last_seen=track.last_seen,
            zone=track.zone,
            bbox=track.bbox,
            metadata={"age_frames": track.age, "trail_points": len(track.trail)},
        )
        self.store.upsert_entity(entity)
        now = time.monotonic()
        if now - self._last_observation_write.get(track.id, 0.0) >= 1.0:
            self.store.add_observation(
                ObservationRecord(
                    entity_id=track.id,
                    bbox=track.bbox,
                    confidence=track.confidence,
                    zone=track.zone,
                )
            )
            self._last_observation_write[track.id] = now

    def _persist_event(self, event: TrackEvent, evidence_path: str | None) -> None:
        track = event.track
        event_map = {
            "appeared": TransitionType.APPEARED,
            "reappeared": TransitionType.REAPPEARED,
            "moved": TransitionType.MOVED,
            "disappeared": TransitionType.DISAPPEARED,
            "entered_zone": TransitionType.ENTERED_ZONE,
            "left_zone": TransitionType.LEFT_ZONE,
        }
        event_type = event_map[event.kind]
        summary = self._summary(event)
        confidence = max(0.05, min(0.99, track.confidence))
        transition = TransitionRecord(
            entity_id=track.id,
            event_type=event_type,
            from_zone=event.from_zone,
            to_zone=event.to_zone,
            confidence=confidence,
            summary=summary,
            evidence_path=evidence_path,
            metadata={"distance_px": round(event.distance, 2), "label": track.label},
        )
        transition.id = self.store.add_transition(transition)
        if event.kind == "disappeared":
            self.store.upsert_entity(
                EntityRecord(
                    id=track.id,
                    label=track.label,
                    status=EntityStatus.MISSING,
                    confidence=track.confidence,
                    first_seen=track.first_seen,
                    last_seen=track.last_seen,
                    zone=track.zone,
                    bbox=track.bbox,
                    metadata={"last_transition": "disappeared"},
                )
            )
        self._publish({"type": "transition", "data": transition.model_dump(mode="json")})

    def _system_event(self, summary: str, metadata: dict[str, object]) -> None:
        try:
            transition = TransitionRecord(
                event_type=TransitionType.SYSTEM,
                confidence=1.0,
                summary=summary,
                metadata=metadata,
            )
            transition.id = self.store.add_transition(transition)
            self._publish({"type": "transition", "data": transition.model_dump(mode="json")})
        except Exception:
            LOGGER.exception("Unable to persist system event")

    @staticmethod
    def _summary(event: TrackEvent) -> str:
        track = event.track
        if event.kind == "appeared":
            return f"{track.label} ({track.id}) appeared in {track.zone or 'the observed field'}"
        if event.kind == "reappeared":
            return f"{track.label} ({track.id}) reappeared in {track.zone or 'the observed field'}"
        if event.kind == "moved":
            return f"{track.label} ({track.id}) moved approximately {event.distance:.0f} px in {track.zone or 'the observed field'}"
        if event.kind == "disappeared":
            return f"{track.label} ({track.id}) disappeared from {track.zone or 'the observed field'}"
        if event.kind == "entered_zone":
            return f"{track.label} ({track.id}) entered {event.to_zone}"
        return f"{track.label} ({track.id}) left {event.from_zone}"

    def _snapshot(self, frame: np.ndarray) -> str | None:
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S_%fZ")
        path = self.settings.evidence_dir / f"event_{timestamp}.jpg"
        if cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, 90]):
            return str(path)
        return None

    def _annotate(self, frame: np.ndarray, tracks: list[Track]) -> np.ndarray:
        height, width = frame.shape[:2]
        for zone in self.zones:
            x1, y1 = int(zone.x1 * width), int(zone.y1 * height)
            x2, y2 = int(zone.x2 * width), int(zone.y2 * height)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (70, 91, 112), 1)
            cv2.putText(frame, zone.name.upper(), (x1 + 8, y1 + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (105, 130, 150), 1)
        for track in tracks:
            x, y, w, h = track.bbox.x, track.bbox.y, track.bbox.w, track.bbox.h
            cv2.rectangle(frame, (x, y), (x + w, y + h), (235, 197, 82), 2)
            label = f"{track.label} · {track.id} · {track.confidence:.2f}"
            cv2.putText(frame, label, (x, max(16, y - 7)), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (240, 244, 248), 1, cv2.LINE_AA)
            if len(track.trail) > 1:
                points = np.array(track.trail, dtype=np.int32).reshape((-1, 1, 2))
                cv2.polylines(frame, [points], False, (160, 112, 235), 2, cv2.LINE_AA)
                for idx, point in enumerate(track.trail[:-1:4]):
                    alpha_radius = max(2, min(7, idx // 2 + 2))
                    cv2.circle(frame, point, alpha_radius, (125, 91, 190), 1, cv2.LINE_AA)
        status = f"{self.source.name}  |  frames {self.frames_processed}  |  active {len(tracks)}"
        cv2.rectangle(frame, (0, height - 34), (width, height), (8, 12, 18), -1)
        cv2.putText(frame, status, (14, height - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (185, 207, 220), 1, cv2.LINE_AA)
        return frame

    def _publish(self, payload: dict[str, object]) -> None:
        for callback in list(self._subscribers):
            try:
                callback(payload)
            except Exception:
                LOGGER.exception("Subscriber callback failed")
