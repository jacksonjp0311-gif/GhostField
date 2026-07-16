import time

from ghostfield.config import Settings
from ghostfield.engine import GhostfieldEngine
from ghostfield.storage import Store


def test_synthetic_engine_produces_state(tmp_path):
    settings = Settings(
        home=tmp_path,
        source="synthetic",
        width=480,
        height=270,
        process_fps=15,
        snapshot_events=False,
        max_missed_frames=3,
    )
    store = Store(settings.database_path)
    engine = GhostfieldEngine(settings, store)
    engine.start()
    deadline = time.time() + 4
    while engine.frames_processed < 8 and time.time() < deadline:
        time.sleep(0.05)
    engine.stop()
    assert engine.frames_processed >= 5
    assert store.counts()["entities"] >= 3
    assert engine.latest_jpeg() is not None
