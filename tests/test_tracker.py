from ghostfield.config import DEFAULT_ZONES
from ghostfield.models import BBox, Detection
from ghostfield.vision.tracker import PersistentTracker


def detection(x: int, label: str = "blue-drive") -> Detection:
    return Detection(
        bbox=BBox(x=x, y=100, w=50, h=50),
        label=label,
        confidence=0.95,
        appearance=[0.1, 0.2, 0.3],
    )


def test_appearance_move_disappearance_and_reappearance():
    tracker = PersistentTracker(max_missed=1, move_threshold=10, max_distance=200)
    first = tracker.update([detection(100)], DEFAULT_ZONES, 900, 500)
    identity = first.tracks[0].id
    assert any(event.kind == "appeared" for event in first.events)

    moved = tracker.update([detection(125)], DEFAULT_ZONES, 900, 500)
    assert moved.tracks[0].id == identity
    assert any(event.kind == "moved" for event in moved.events)

    tracker.update([], DEFAULT_ZONES, 900, 500)
    gone = tracker.update([], DEFAULT_ZONES, 900, 500)
    assert any(event.kind == "disappeared" for event in gone.events)
    assert not gone.tracks

    back = tracker.update([detection(300)], DEFAULT_ZONES, 900, 500)
    assert back.tracks[0].id == identity
    assert any(event.kind == "reappeared" for event in back.events)
