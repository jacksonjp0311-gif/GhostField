from datetime import UTC, datetime

from ghostfield.models import BBox, EntityRecord, EntityStatus, TransitionRecord, TransitionType
from ghostfield.query import QueryEngine
from ghostfield.storage import Store


def test_query_where_and_timeline(tmp_path):
    store = Store(tmp_path / "ghostfield.db")
    now = datetime.now(UTC)
    store.upsert_entity(
        EntityRecord(
            id="gf-000007",
            label="red-screwdriver",
            status=EntityStatus.ACTIVE,
            confidence=0.88,
            first_seen=now,
            last_seen=now,
            zone="left",
            bbox=BBox(x=10, y=10, w=30, h=10),
        )
    )
    store.add_transition(
        TransitionRecord(
            entity_id="gf-000007",
            event_type=TransitionType.MOVED,
            confidence=0.88,
            summary="red-screwdriver moved",
        )
    )
    engine = QueryEngine(store)
    where = engine.ask("Where is the red screwdriver?")
    assert "left" in where.answer
    history = engine.ask("What happened?")
    assert "red-screwdriver moved" in history.answer
    assert history.evidence
