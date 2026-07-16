from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ghostfield.models import Zone

DEFAULT_ZONES = [
    Zone(id="left", name="Left", x1=0.0, y1=0.0, x2=0.33, y2=1.0),
    Zone(id="center", name="Center", x1=0.33, y1=0.0, x2=0.67, y2=1.0),
    Zone(id="right", name="Right", x1=0.67, y1=0.0, x2=1.0, y2=1.0),
]


@dataclass(slots=True)
class Settings:
    home: Path = field(default_factory=lambda: Path(os.getenv("GHOSTFIELD_HOME", ".ghostfield")))
    host: str = field(default_factory=lambda: os.getenv("GHOSTFIELD_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("GHOSTFIELD_PORT", "8765")))
    source: str = field(default_factory=lambda: os.getenv("GHOSTFIELD_SOURCE", "synthetic"))
    camera_index: int = field(default_factory=lambda: int(os.getenv("GHOSTFIELD_CAMERA_INDEX", "0")))
    video_path: str | None = field(default_factory=lambda: os.getenv("GHOSTFIELD_VIDEO_PATH"))
    width: int = field(default_factory=lambda: int(os.getenv("GHOSTFIELD_WIDTH", "960")))
    height: int = field(default_factory=lambda: int(os.getenv("GHOSTFIELD_HEIGHT", "540")))
    process_fps: float = field(default_factory=lambda: float(os.getenv("GHOSTFIELD_PROCESS_FPS", "8")))
    min_area: int = field(default_factory=lambda: int(os.getenv("GHOSTFIELD_MIN_AREA", "900")))
    max_missed_frames: int = field(default_factory=lambda: int(os.getenv("GHOSTFIELD_MAX_MISSED", "18")))
    move_threshold_px: float = field(default_factory=lambda: float(os.getenv("GHOSTFIELD_MOVE_THRESHOLD", "28")))
    snapshot_events: bool = field(default_factory=lambda: os.getenv("GHOSTFIELD_SNAPSHOTS", "1") != "0")
    retention_days: int = field(default_factory=lambda: int(os.getenv("GHOSTFIELD_RETENTION_DAYS", "30")))

    @property
    def database_path(self) -> Path:
        return self.home / "ghostfield.db"

    @property
    def evidence_dir(self) -> Path:
        return self.home / "evidence"

    @property
    def config_path(self) -> Path:
        return self.home / "config.json"

    @property
    def zones_path(self) -> Path:
        return self.home / "zones.json"

    def ensure_layout(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        if not self.config_path.exists():
            serializable = asdict(self)
            serializable["home"] = str(self.home)
            self.config_path.write_text(json.dumps(serializable, indent=2), encoding="utf-8")
        if not self.zones_path.exists():
            self.zones_path.write_text(
                json.dumps([zone.model_dump() for zone in DEFAULT_ZONES], indent=2), encoding="utf-8"
            )

    def load_zones(self) -> list[Zone]:
        self.ensure_layout()
        try:
            payload = json.loads(self.zones_path.read_text(encoding="utf-8"))
            return [Zone.model_validate(item) for item in payload]
        except (OSError, ValueError):
            return list(DEFAULT_ZONES)

    @classmethod
    def from_disk(cls, home: Path | None = None) -> Settings:
        settings = cls(home=home or Path(os.getenv("GHOSTFIELD_HOME", ".ghostfield")))
        if not settings.config_path.exists():
            return settings
        try:
            payload = json.loads(settings.config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return settings
        allowed = {field.name for field in cls.__dataclass_fields__.values()}
        values = {k: v for k, v in payload.items() if k in allowed}
        values["home"] = Path(values.get("home", settings.home))
        return cls(**values)
