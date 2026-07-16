from __future__ import annotations

import tempfile
import time
from pathlib import Path

from ghostfield.config import Settings
from ghostfield.engine import GhostfieldEngine
from ghostfield.storage import Store


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ghostfield-smoke-") as temp:
        settings = Settings(
            home=Path(temp),
            source="synthetic",
            width=640,
            height=360,
            process_fps=12,
            snapshot_events=False,
            max_missed_frames=4,
        )
        store = Store(settings.database_path)
        engine = GhostfieldEngine(settings, store)
        engine.start()
        deadline = time.time() + 5
        while engine.frames_processed < 12 and time.time() < deadline:
            time.sleep(0.1)
        engine.stop()
        counts = store.counts()
        assert engine.frames_processed >= 5, engine.status()
        assert counts["entities"] >= 3, counts
        assert counts["events"] >= 3, counts
        assert engine.latest_jpeg(), "No JPEG frame produced"
        print("Ghostfield smoke test passed", {"frames": engine.frames_processed, **counts})


if __name__ == "__main__":
    main()
