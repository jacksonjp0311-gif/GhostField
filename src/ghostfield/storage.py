from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ghostfield.models import (
    BBox,
    EntityRecord,
    EntityStatus,
    ObservationRecord,
    TransitionRecord,
    TransitionType,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS entities (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    status TEXT NOT NULL,
    confidence REAL NOT NULL,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    zone TEXT,
    bbox_json TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_entities_status ON entities(status);
CREATE INDEX IF NOT EXISTS idx_entities_last_seen ON entities(last_seen DESC);

CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    bbox_json TEXT NOT NULL,
    confidence REAL NOT NULL,
    zone TEXT,
    evidence_path TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY(entity_id) REFERENCES entities(id)
);
CREATE INDEX IF NOT EXISTS idx_observations_entity_time ON observations(entity_id, timestamp DESC);

CREATE TABLE IF NOT EXISTS transitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    entity_id TEXT,
    event_type TEXT NOT NULL,
    from_zone TEXT,
    to_zone TEXT,
    confidence REAL NOT NULL,
    summary TEXT NOT NULL,
    evidence_path TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_transitions_time ON transitions(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_transitions_entity_time ON transitions(entity_id, timestamp DESC);

CREATE TABLE IF NOT EXISTS runtime_state (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.connection() as conn:
            conn.executescript(_SCHEMA)

    def upsert_entity(self, entity: EntityRecord) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO entities(id,label,status,confidence,first_seen,last_seen,zone,bbox_json,metadata_json)
                VALUES(?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                  label=excluded.label,
                  status=excluded.status,
                  confidence=excluded.confidence,
                  last_seen=excluded.last_seen,
                  zone=excluded.zone,
                  bbox_json=excluded.bbox_json,
                  metadata_json=excluded.metadata_json
                """,
                (
                    entity.id,
                    entity.label,
                    entity.status.value,
                    entity.confidence,
                    entity.first_seen.isoformat(),
                    entity.last_seen.isoformat(),
                    entity.zone,
                    entity.bbox.model_dump_json() if entity.bbox else None,
                    json.dumps(entity.metadata),
                ),
            )

    def add_observation(self, observation: ObservationRecord) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO observations(timestamp,entity_id,bbox_json,confidence,zone,evidence_path,metadata_json)
                VALUES(?,?,?,?,?,?,?)
                """,
                (
                    observation.timestamp.isoformat(),
                    observation.entity_id,
                    observation.bbox.model_dump_json(),
                    observation.confidence,
                    observation.zone,
                    observation.evidence_path,
                    json.dumps(observation.metadata),
                ),
            )

    def add_transition(self, transition: TransitionRecord) -> int:
        with self.connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO transitions(timestamp,entity_id,event_type,from_zone,to_zone,confidence,summary,evidence_path,metadata_json)
                VALUES(?,?,?,?,?,?,?,?,?)
                """,
                (
                    transition.timestamp.isoformat(),
                    transition.entity_id,
                    transition.event_type.value,
                    transition.from_zone,
                    transition.to_zone,
                    transition.confidence,
                    transition.summary,
                    transition.evidence_path,
                    json.dumps(transition.metadata),
                ),
            )
            return int(cursor.lastrowid)

    def list_entities(self, status: EntityStatus | None = None, limit: int = 100) -> list[EntityRecord]:
        sql = "SELECT * FROM entities"
        params: list[object] = []
        if status:
            sql += " WHERE status=?"
            params.append(status.value)
        sql += " ORDER BY last_seen DESC LIMIT ?"
        params.append(limit)
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._entity_from_row(row) for row in rows]

    def get_entity(self, entity_id: str) -> EntityRecord | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM entities WHERE id=?", (entity_id,)).fetchone()
        return self._entity_from_row(row) if row else None

    def search_entities(self, text: str, limit: int = 20) -> list[EntityRecord]:
        pattern = f"%{text.lower()}%"
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM entities
                WHERE lower(id) LIKE ?
                   OR lower(label) LIKE ?
                   OR lower(replace(label, '-', ' ')) LIKE ?
                ORDER BY last_seen DESC LIMIT ?
                """,
                (pattern, pattern, pattern, limit),
            ).fetchall()
        return [self._entity_from_row(row) for row in rows]

    def list_transitions(
        self,
        limit: int = 100,
        entity_id: str | None = None,
        event_type: TransitionType | None = None,
        since: datetime | None = None,
    ) -> list[TransitionRecord]:
        clauses: list[str] = []
        params: list[object] = []
        if entity_id:
            clauses.append("entity_id=?")
            params.append(entity_id)
        if event_type:
            clauses.append("event_type=?")
            params.append(event_type.value)
        if since:
            clauses.append("timestamp>=?")
            params.append(since.isoformat())
        sql = "SELECT * FROM transitions"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._transition_from_row(row) for row in rows]

    def entity_history(self, entity_id: str, limit: int = 100) -> list[TransitionRecord]:
        return self.list_transitions(limit=limit, entity_id=entity_id)

    def counts(self) -> dict[str, int]:
        with self.connection() as conn:
            active = conn.execute("SELECT count(*) FROM entities WHERE status='active'").fetchone()[0]
            entities = conn.execute("SELECT count(*) FROM entities").fetchone()[0]
            events = conn.execute("SELECT count(*) FROM transitions").fetchone()[0]
        return {"active_entities": int(active), "entities": int(entities), "events": int(events)}

    def prune(self, retention_days: int) -> dict[str, int]:
        cutoff = datetime.now(UTC) - timedelta(days=retention_days)
        with self.connection() as conn:
            obs = conn.execute("DELETE FROM observations WHERE timestamp < ?", (cutoff.isoformat(),)).rowcount
            events = conn.execute("DELETE FROM transitions WHERE timestamp < ?", (cutoff.isoformat(),)).rowcount
        return {"observations_deleted": obs, "events_deleted": events}

    def export_transitions(self) -> list[dict[str, object]]:
        return [item.model_dump(mode="json") for item in self.list_transitions(limit=1_000_000)]

    @staticmethod
    def _entity_from_row(row: sqlite3.Row) -> EntityRecord:
        return EntityRecord(
            id=row["id"],
            label=row["label"],
            status=EntityStatus(row["status"]),
            confidence=row["confidence"],
            first_seen=datetime.fromisoformat(row["first_seen"]),
            last_seen=datetime.fromisoformat(row["last_seen"]),
            zone=row["zone"],
            bbox=BBox.model_validate_json(row["bbox_json"]) if row["bbox_json"] else None,
            metadata=json.loads(row["metadata_json"] or "{}"),
        )

    @staticmethod
    def _transition_from_row(row: sqlite3.Row) -> TransitionRecord:
        return TransitionRecord(
            id=row["id"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            entity_id=row["entity_id"],
            event_type=TransitionType(row["event_type"]),
            from_zone=row["from_zone"],
            to_zone=row["to_zone"],
            confidence=row["confidence"],
            summary=row["summary"],
            evidence_path=row["evidence_path"],
            metadata=json.loads(row["metadata_json"] or "{}"),
        )
