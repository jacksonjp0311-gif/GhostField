from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from ghostfield.config import Settings
from ghostfield.engine import GhostfieldEngine
from ghostfield.models import EntityStatus, QueryRequest, TransitionType
from ghostfield.query import QueryEngine
from ghostfield.storage import Store


class Runtime:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.store = Store(settings.database_path)
        self.engine = GhostfieldEngine(settings, self.store)
        self.query = QueryEngine(self.store)
        self.websocket_queues: set[asyncio.Queue[dict[str, object]]] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    def broadcast_from_thread(self, payload: dict[str, object]) -> None:
        if not self.loop:
            return
        for queue in list(self.websocket_queues):
            self.loop.call_soon_threadsafe(self._queue_payload, queue, payload)

    @staticmethod
    def _queue_payload(queue: asyncio.Queue[dict[str, object]], payload: dict[str, object]) -> None:
        if queue.full():
            with suppress(asyncio.QueueEmpty):
                queue.get_nowait()
        queue.put_nowait(payload)


def create_app(settings: Settings | None = None, autostart: bool = True) -> FastAPI:
    settings = settings or Settings.from_disk()
    settings.ensure_layout()
    runtime = Runtime(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        runtime.loop = asyncio.get_running_loop()
        runtime.engine.subscribe(runtime.broadcast_from_thread)
        if autostart:
            runtime.engine.start()
        yield
        runtime.engine.stop()

    app = FastAPI(
        title="Ghostfield API",
        version="0.1.0",
        description="Local-first spatial memory for fixed-camera environments.",
        lifespan=lifespan,
    )
    app.state.runtime = runtime
    web_dir = Path(__file__).parent / "web"
    app.mount("/assets", StaticFiles(directory=web_dir), name="assets")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(web_dir / "index.html")

    @app.get("/api/health")
    async def health() -> dict[str, object]:
        return {"ok": True, "version": "0.1.0", "source": runtime.engine.source.name}

    @app.get("/api/status")
    async def status():
        payload = runtime.engine.status().model_dump(mode="json")
        payload["counts"] = runtime.store.counts()
        payload["detector"] = runtime.engine.detector.name
        return payload

    @app.post("/api/engine/start")
    async def start_engine():
        runtime.engine.start()
        return runtime.engine.status()

    @app.post("/api/engine/stop")
    async def stop_engine():
        runtime.engine.stop()
        return runtime.engine.status()

    @app.get("/api/entities")
    async def entities(status: EntityStatus | None = None, limit: int = Query(100, ge=1, le=1000)):
        return [item.model_dump(mode="json") for item in runtime.store.list_entities(status, limit)]

    @app.get("/api/entities/{entity_id}")
    async def entity(entity_id: str):
        record = runtime.store.get_entity(entity_id)
        if not record:
            raise HTTPException(status_code=404, detail="Entity not found")
        return {
            "entity": record.model_dump(mode="json"),
            "history": [item.model_dump(mode="json") for item in runtime.store.entity_history(entity_id)],
        }

    @app.get("/api/events")
    async def events(
        limit: int = Query(100, ge=1, le=1000),
        entity_id: str | None = None,
        event_type: TransitionType | None = None,
    ):
        return [
            item.model_dump(mode="json")
            for item in runtime.store.list_transitions(limit=limit, entity_id=entity_id, event_type=event_type)
        ]

    @app.post("/api/query")
    async def query(request: QueryRequest):
        return runtime.query.ask(request.question).model_dump(mode="json")

    @app.get("/api/zones")
    async def zones():
        return [zone.model_dump() for zone in runtime.engine.zones]

    @app.get("/api/evidence/{filename}")
    async def evidence(filename: str):
        safe = Path(filename).name
        path = runtime.settings.evidence_dir / safe
        if not path.exists() or not path.is_file():
            raise HTTPException(status_code=404, detail="Evidence not found")
        return FileResponse(path)

    @app.get("/api/stream.mjpg")
    async def stream():
        async def frames():
            while True:
                jpeg = runtime.engine.latest_jpeg()
                if jpeg:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
                await asyncio.sleep(0.10)

        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")

    @app.websocket("/api/ws")
    async def websocket_endpoint(websocket: WebSocket):
        await websocket.accept()
        queue: asyncio.Queue[dict[str, object]] = asyncio.Queue(maxsize=50)
        runtime.websocket_queues.add(queue)
        try:
            await websocket.send_json({"type": "status", "data": runtime.engine.status().model_dump(mode="json")})
            while True:
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=10.0)
                    await websocket.send_json(payload)
                except TimeoutError:
                    await websocket.send_json({"type": "heartbeat", "time": time.time()})
        except WebSocketDisconnect:
            pass
        finally:
            runtime.websocket_queues.discard(queue)

    @app.exception_handler(Exception)
    async def unhandled_exception(_, exc: Exception):
        return JSONResponse(status_code=500, content={"detail": str(exc), "type": type(exc).__name__})

    return app


app = create_app()
