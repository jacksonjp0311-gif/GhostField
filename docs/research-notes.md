# Research Notes

Research date: 2026-07-15.

This document records the primary technical references used to choose the bootstrap stack. It is not a claim that these components solve long-horizon spatial intelligence.

## OpenCV background subtraction

OpenCV describes background subtraction as a common technique for generating a foreground mask from static cameras and provides Gaussian-mixture implementations including MOG2.

Primary documentation:

- https://docs.opencv.org/4.x/d1/dc5/tutorial_background_subtraction.html
- https://docs.opencv.org/4.x/d7/d7b/classcv_1_1BackgroundSubtractorMOG2.html

Design implication: MOG2 is a reasonable zero-model bootstrap for motion regions in a fixed scene, but it is not semantic recognition and is vulnerable to lighting changes, shadows, camera motion, and dynamic backgrounds.

## FastAPI static files and WebSockets

FastAPI documents static file mounting and WebSocket endpoints directly.

Primary documentation:

- https://fastapi.tiangolo.com/tutorial/static-files/
- https://fastapi.tiangolo.com/advanced/websockets/

Design implication: one local ASGI process can provide the API, dashboard assets, live event notifications, and stream endpoint without adding a separate frontend build system to the first package.

## SQLite and WAL

Python exposes SQLite through its standard library. SQLite documents write-ahead logging as an alternative journal mode where readers and a writer can proceed concurrently, subject to WAL’s operational constraints.

Primary documentation:

- https://docs.python.org/3/library/sqlite3.html
- https://sqlite.org/wal.html

Design implication: SQLite is appropriate for a single-host bootstrap with one event writer and concurrent dashboard readers. Transactions should remain small, and production deployments need backup and checkpoint procedures.

## ONNX Runtime

ONNX Runtime provides cross-platform inference and execution providers for different hardware backends.

Primary documentation:

- https://onnxruntime.ai/docs/
- https://onnxruntime.ai/docs/install/
- https://onnxruntime.ai/docs/execution-providers/

Design implication: ONNX is a practical optional plugin boundary. Ghostfield should not bundle unreviewed model weights or couple durable world memory to one training framework.

## Package selection

The base package uses `opencv-python-headless` because Ghostfield renders through the browser and does not call `cv2.imshow`. This avoids unnecessary GUI dependencies while retaining video capture, image processing, and JPEG encoding.
