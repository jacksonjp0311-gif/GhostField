# Architecture

## Design objective

Ghostfield should preserve a compact, queryable account of physical state transitions without making the video stream itself the only memory substrate.

The initial operating envelope is one fixed camera, one process, one SQLite database, and one operator. Components are separated so stronger perception can replace the bootstrap detector without replacing event memory, the API, or the dashboard.

## Runtime boundaries

### Frame source

`FrameSource` owns camera or file acquisition. It returns a `FramePacket` containing an image and optional embedded detections. The synthetic source uses embedded ground truth; camera and video sources delegate to a detector.

A source failure must stop the engine cleanly and emit a system transition when possible.

### Detector

The detector converts a frame into `Detection` values. It must not own identity. That separation prevents a model-specific track ID from becoming the system’s durable identity without reconciliation.

The built-in detector uses MOG2, morphology, contours, an area filter, and HSV histograms. It labels all detections `motion-object`.

### Tracker

The tracker associates detections with active tracks using:

- centroid distance
- bounding-box intersection over union
- appearance-vector cosine similarity
- label compatibility

Unmatched tracks become dormant after a configurable number of missed frames. Dormant tracks can be revived when later detections have sufficient label and appearance consistency. The dormant memory expires after five minutes in the bootstrap implementation.

The tracker exposes events; it does not write storage.

### Zone mapper

Zones are normalized rectangles. This makes configuration independent of capture resolution. The first matching zone is used.

### Transition engine

The engine converts tracker events into durable transition records. It also updates entity state, samples observations, writes evidence snapshots, annotates the live frame, and publishes live notifications.

### Store

SQLite contains entities, observations, transitions, and runtime key-value state. Connections enable foreign keys and WAL. Each operation uses a short transaction.

### Query engine

The query engine maps a bounded set of natural-language patterns to structured reads. Answers include supporting transition records. It is deterministic so the baseline does not require a language model or network connection.

### API and dashboard

FastAPI exposes REST, MJPEG, and WebSocket surfaces and serves the static operator UI. The development server is intended for loopback access unless deployed behind an authenticated TLS reverse proxy.

## State machine

```text
unseen
  │ detection
  ▼
active ── missed threshold ──► missing/dormant
  ▲                              │
  └──── identity reconciliation ─┘
```

A durable entity row remains after disappearance. Reappearance updates the same entity when dormant reconciliation succeeds.

## Failure and honesty rules

1. A detector label is not considered ground truth unless the detector metadata supports that claim.
2. Low-confidence identity matches must not be presented as certainty.
3. A missing frame is not itself evidence that an object disappeared; the missed-frame threshold must be crossed.
4. Evidence paths are supporting artifacts, not immutable forensic proof.
5. The base system never initiates physical actuation.
