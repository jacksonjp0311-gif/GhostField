<div align="center">

# GHOSTFIELD

### **Give physical space a memory.**

**A local-first spatial-memory runtime that turns fixed cameras into persistent, evidence-bearing world state.**

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-111827?style=for-the-badge&logo=python&logoColor=38bdf8)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Live_API-111827?style=for-the-badge&logo=fastapi&logoColor=2dd4bf)](https://fastapi.tiangolo.com/)
[![OpenCV](https://img.shields.io/badge/OpenCV-Perception-111827?style=for-the-badge&logo=opencv&logoColor=f43f5e)](https://opencv.org/)
[![License MIT](https://img.shields.io/badge/License-MIT-111827?style=for-the-badge)](LICENSE)

> **Pixels are temporary. Entities persist. Transitions matter. Uncertainty remains visible.**

[Quick start](#ignite-the-field) · [Capabilities](#what-the-field-remembers) · [Architecture](#system-architecture) · [API](#api-surface) · [Safety](#this-system-is-powerful-use-it-carefully) · [Roadmap](docs/roadmap.md)

</div>

---

## The premise

Traditional cameras preserve footage. They do not preserve understanding.

GhostField converts a live camera, video file, or deterministic synthetic scene into a local timeline of:

```text
ENTITIES  +  OBSERVATIONS  +  LOCATIONS  +  MOVEMENT
         +  DISAPPEARANCE  +  REAPPEARANCE
         +  CONFIDENCE  +  EVIDENCE
```

The result is not merely a recording. It is a **queryable memory of change**.

Ask the field:

```text
What happened here?
What moved?
What disappeared?
Where was this entity last observed?
Which transitions have evidence?
How many entities remain active?
```

GhostField answers from retained state and linked evidence rather than inventing a narrative.

---

## This system is powerful. Use it carefully.

GhostField can make physical environments more legible over time. That can be useful in workshops, laboratories, machine rooms, robotics research, accessibility systems, and controlled experiments.

It can also become invasive when deployed without consent.

**Do not use GhostField to secretly monitor people, identify individuals, infer protected traits, or track anyone where they reasonably expect privacy.** The default server binds to `127.0.0.1`, processing is local, and the base detector does not perform face recognition or person identification. Those boundaries are deliberate.

Before deploying outside your own controlled environment, read:

- [`SECURITY.md`](SECURITY.md)
- [`docs/privacy-security.md`](docs/privacy-security.md)
- [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)

> The dangerous part is not that a camera can see. It is that memory can compound.

---

## What the field remembers

- Live annotated video with persistent entity IDs
- Appearance, movement, disappearance, and reappearance transitions
- Zone entry and exit events using normalized scene coordinates
- Short-term identity continuity and dormant-track reconciliation
- Confidence values for retained observations
- Evidence snapshots linked to transitions
- Queryable SQLite world state in WAL mode
- Chronological transition history per entity
- REST, WebSocket, MJPEG, OpenAPI, CLI, and browser interfaces

### What it does **not** claim

GhostField does not pretend that every motion region is a semantically recognized object.

The default physical-camera detector emits honest `motion-object` entities. The deterministic synthetic lab includes named-object ground truth so the complete continuity pipeline can be demonstrated without a model download. A detector plugin boundary is provided for properly licensed ONNX, segmentation, or custom perception systems.

This distinction matters:

```text
Detected movement != semantic understanding
Tracked identity != human identity
Evidence != certainty
Prediction != fact
```

---

## Ignite the field

GhostField requires **Python 3.11 or newer**.

### Windows PowerShell

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
.\Install-Ghostfield.ps1
.\Launch-Ghostfield.ps1 -Mode demo
```

The control surface opens at:

```text
http://127.0.0.1:8765
```

Then move to the first webcam:

```powershell
.\Launch-Ghostfield.ps1 -Mode camera -CameraIndex 0
```

### macOS or Linux

```bash
chmod +x Install-Ghostfield.sh Launch-Ghostfield.sh
./Install-Ghostfield.sh
./Launch-Ghostfield.sh demo
```

Webcam mode:

```bash
./Launch-Ghostfield.sh camera 0
```

### Manual installation

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
ghostfield init
ghostfield demo
```

---

## Start with the synthetic lab

Run the deterministic no-camera environment first:

```bash
ghostfield demo
```

The lab generates three named objects and controlled state changes. One object disappears long enough to leave the active tracker, then returns and is reconciled against dormant identity memory.

Try:

```bash
ghostfield ask "what happened?" --home .ghostfield-demo
ghostfield ask "where is the blue-drive?" --home .ghostfield-demo
ghostfield ask "what is missing?" --home .ghostfield-demo
ghostfield ask "how many entities?" --home .ghostfield-demo
```

This verifies the entire chain:

```text
SOURCE → DETECTION → IDENTITY → ZONE → TRANSITION
       → STORAGE → EVIDENCE → QUERY → REPLAY
```

---

## Camera mode

Use a stable fixed camera. Background-subtraction models degrade when the camera itself moves.

```bash
ghostfield serve --camera 0
```

Useful controls:

```bash
GHOSTFIELD_SOURCE=camera
GHOSTFIELD_CAMERA_INDEX=0
GHOSTFIELD_WIDTH=960
GHOSTFIELD_HEIGHT=540
GHOSTFIELD_PROCESS_FPS=8
GHOSTFIELD_MIN_AREA=900
GHOSTFIELD_MOVE_THRESHOLD=28
GHOSTFIELD_MAX_MISSED=18
GHOSTFIELD_SNAPSHOTS=1
GHOSTFIELD_RETENTION_DAYS=30
```

PowerShell example:

```powershell
$env:GHOSTFIELD_MIN_AREA = "1400"
$env:GHOSTFIELD_PROCESS_FPS = "6"
ghostfield serve --camera 0
```

### Video-file mode

```bash
ghostfield serve --video ./samples/desk.mp4
```

The source is read-only. GhostField stops when playback reaches the end.

---

## Operator surface

The browser interface contains:

1. **Live Field** — annotated stream, entity IDs, zones, confidence, and ghost trails.
2. **Field State** — active entities, known entities, transitions, and processed frames.
3. **Ask the Field** — deterministic queries over retained world state.
4. **Transition Ledger** — chronological, evidence-bearing changes.
5. **Entity Memory** — present state and historical transitions for each entity.

Nothing is uploaded by the application. The server binds locally by default.

---

## CLI

```text
ghostfield init                 Create state directories and database
ghostfield demo                 Launch the no-camera named-object lab
ghostfield serve                Start camera, video, or synthetic runtime
ghostfield ask "..."            Query local memory
ghostfield status               Show retained counts
ghostfield export               Export transition history to JSON
ghostfield doctor               Inspect runtime and camera prerequisites
```

Use `ghostfield COMMAND --help` for command-specific options.

---

## API surface

Interactive documentation:

```text
http://127.0.0.1:8765/docs
```

| Route | Purpose |
|---|---|
| `GET /api/health` | Runtime health |
| `GET /api/status` | Engine and retained-state status |
| `GET /api/entities` | Current and known entities |
| `GET /api/entities/{id}` | Entity state and transition history |
| `GET /api/events` | Filterable transition ledger |
| `POST /api/query` | Evidence-first local query |
| `GET /api/zones` | Active normalized zones |
| `GET /api/stream.mjpg` | Annotated MJPEG stream |
| `WS /api/ws` | Live transition notifications |

```bash
curl -s http://127.0.0.1:8765/api/status
curl -s -X POST http://127.0.0.1:8765/api/query \
  -H 'content-type: application/json' \
  -d '{"question":"what happened?"}'
```

---

## System architecture

```text
 Camera / Video / Synthetic Truth
                │
                ▼
         FrameSource contract
                │
       ┌────────┴─────────┐
       │                  │
embedded detections   detector plugin
       │                  │
       └────────┬─────────┘
                ▼
     persistent identity tracker
     distance + IoU + appearance
                │
                ▼
         normalized zones
                │
                ▼
   transition engine + confidence
                │
       ┌────────┼────────────┐
       ▼        ▼            ▼
    SQLite   evidence     live frame
     WAL     snapshots      buffer
       │        │            │
       └────────┴──────┬─────┘
                       ▼
             FastAPI + dashboard
                       │
             REST / WS / MJPEG / CLI
```

The storage model separates:

- **Entity** — durable identity and latest known state
- **Observation** — time-indexed geometry and confidence
- **Transition** — meaningful change with optional evidence
- **Zone** — normalized spatial partition independent of resolution

See [`docs/architecture.md`](docs/architecture.md) for contracts, invariants, and failure boundaries.

---

## Data layout

```text
.ghostfield/
├── config.json
├── zones.json
├── ghostfield.db
└── evidence/
    └── event_20260715T....jpg
```

The SQLite database is the source of truth. Evidence images support transition records; they do not replace them.

---

## Configure zones

Edit `.ghostfield/zones.json` while the engine is stopped. Coordinates are normalized from `0.0` to `1.0`:

```json
[
  {"id":"workbench","name":"Workbench","x1":0.0,"y1":0.0,"x2":0.7,"y2":1.0},
  {"id":"toolbox","name":"Toolbox","x1":0.7,"y1":0.0,"x2":1.0,"y2":1.0}
]
```

The first matching zone wins when zones overlap.

---

## Detector plugins

The perception boundary is intentionally replaceable. Implement the detector contract documented in [`docs/detector-plugins.md`](docs/detector-plugins.md) to connect:

- ONNX Runtime detectors
- segmentation models
- domain-specific object detectors
- depth or stereo pipelines
- hardware accelerators

Identity, evidence, storage, query, and interface layers remain independent of the detector implementation.

---

## Verify the package

```bash
python -m compileall src tests
pytest -q
ruff check .
python scripts/smoke_test.py
```

Expected initial test status:

```text
5 passed
synthetic smoke test passed
```

See [`VERIFICATION.md`](VERIFICATION.md) for the release verification record.

---

## Repository map

```text
GhostField/
├── src/ghostfield/          runtime, API, query, storage, vision
├── src/ghostfield/web/      operator dashboard
├── tests/                   API, engine, query, storage, tracker tests
├── scripts/                 synthetic smoke validation
├── config/                  example spatial zones
├── docs/                    architecture, plugins, privacy, research, roadmap
├── .github/                 CI and issue templates
├── Install-Ghostfield.ps1   Windows bootstrap
├── Install-Ghostfield.sh    macOS/Linux bootstrap
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

---

## Roadmap

The next credible steps are:

- licensed semantic detector adapters
- stronger appearance embeddings and identity reconciliation
- multi-camera topology and cross-view handoff
- event compression and episode grouping
- spatial relationship graphs
- calibrated anomaly detection
- optional depth and 3D scene memory
- signed evidence bundles and tamper-evident ledgers
- retention controls and privacy-preserving redaction

No roadmap item is presented as a current capability. See [`docs/roadmap.md`](docs/roadmap.md).

---

## Contributing

Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening a pull request. Security issues should follow [`SECURITY.md`](SECURITY.md), not public issue disclosure.

---

## License

GhostField is released under the [MIT License](LICENSE).

<div align="center">

### **The camera sees a frame. GhostField remembers the transition.**

</div>
