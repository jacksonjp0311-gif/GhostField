from datetime import UTC, datetime

from ghostfield.models import BBox, EntityRecord, EntityStatus, TransitionRecord, TransitionType
from ghostfield.storage import Store


def test_store_round_trip(tmp_path):
    store = Store(tmp_path / "ghostfield.db")
    now = datetime.now(UTC)
    entity = EntityRecord(
        id="gf-000001",
        label="blue-drive",
        status=EntityStatus.ACTIVE,
        confidence=0.91,
        first_seen=now,
        last_seen=now,
        zone="center",
        bbox=BBox(x=1, y=2, w=3, h=4),
    )
    store.upsert_entity(entity)
    event = TransitionRecord(
        entity_id=entity.id,
        event_type=TransitionType.APPEARED,
        confidence=0.91,
        summary="blue-drive appeared",
        to_zone="center",
    )
    event_id = store.add_transition(event)

    loaded = store.get_entity(entity.id)
    assert loaded is not None
    assert loaded.label == "blue-drive"
    assert loaded.bbox == entity.bbox
    events = store.list_transitions(entity_id=entity.id)
    assert events[0].id == event_id
    assert store.counts() == {"active_entities": 1, "entities": 1, "events": 1}
