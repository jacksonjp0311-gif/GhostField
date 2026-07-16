from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import sys
import webbrowser
from pathlib import Path

import cv2
import typer
import uvicorn
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ghostfield import __version__
from ghostfield.api import create_app
from ghostfield.config import Settings
from ghostfield.query import QueryEngine
from ghostfield.storage import Store

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Ghostfield spatial-memory runtime")
console = Console()


def _settings(home: Path | None = None) -> Settings:
    return Settings.from_disk(home)


@app.command()
def init(home: Path = typer.Option(Path(".ghostfield"), help="Runtime state directory")) -> None:
    """Create the local database, configuration, zones, and evidence directories."""
    settings = _settings(home)
    settings.ensure_layout()
    Store(settings.database_path)
    console.print(
        Panel.fit(
            f"[bold]Ghostfield {__version__} initialized[/bold]\n"
            f"Home: {settings.home.resolve()}\n"
            f"Database: {settings.database_path.resolve()}\n"
            f"Source: {settings.source}",
            title="GHOSTFIELD",
        )
    )


@app.command()
def serve(
    home: Path = typer.Option(Path(".ghostfield"), help="Runtime state directory"),
    source: str | None = typer.Option(None, help="synthetic, camera, or video"),
    camera: int | None = typer.Option(None, help="Camera index"),
    video: Path | None = typer.Option(None, exists=True, dir_okay=False, help="Video file"),
    host: str | None = typer.Option(None, help="Bind host"),
    port: int | None = typer.Option(None, help="Bind port"),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="Open dashboard"),
) -> None:
    """Start the local Ghostfield API and dashboard."""
    settings = _settings(home)
    settings.home = home
    if source:
        settings.source = source
    if camera is not None:
        settings.camera_index = camera
        settings.source = "camera"
    if video:
        settings.video_path = str(video.resolve())
        settings.source = "video"
    if host:
        settings.host = host
    if port:
        settings.port = port
    settings.ensure_layout()
    url = f"http://{settings.host}:{settings.port}"
    console.print(
        Panel.fit(
            f"[bold cyan]Ghostfield is entering the field[/bold cyan]\n"
            f"Dashboard: {url}\nSource: {settings.source}\n"
            "Privacy default: local bind, local database, no cloud upload.",
            title="GHOSTFIELD",
        )
    )
    if open_browser:
        import threading
        import time

        def launch() -> None:
            time.sleep(1.2)
            webbrowser.open(url)

        threading.Thread(target=launch, daemon=True).start()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="info")


@app.command()
def demo(
    home: Path = typer.Option(Path(".ghostfield-demo"), help="Demo state directory"),
    port: int = typer.Option(8765, help="Dashboard port"),
) -> None:
    """Launch the named-object synthetic lab; no camera is required."""
    serve(home=home, source="synthetic", camera=None, video=None, host="127.0.0.1", port=port, open_browser=True)


@app.command()
def ask(
    question: str = typer.Argument(..., help="Question about the recorded field"),
    home: Path = typer.Option(Path(".ghostfield"), help="Runtime state directory"),
) -> None:
    """Query the local world-state database from the terminal."""
    settings = _settings(home)
    response = QueryEngine(Store(settings.database_path)).ask(question)
    console.print(response.answer)
    if response.evidence:
        console.print(f"[dim]Evidence events: {len(response.evidence)} · confidence {response.confidence:.2f}[/dim]")


@app.command()
def status(home: Path = typer.Option(Path(".ghostfield"), help="Runtime state directory")) -> None:
    """Show database and retained world-state counts."""
    settings = _settings(home)
    store = Store(settings.database_path)
    counts = store.counts()
    table = Table(title="Ghostfield state")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("Known entities", str(counts["entities"]))
    table.add_row("Active entities", str(counts["active_entities"]))
    table.add_row("Transitions", str(counts["events"]))
    table.add_row("Database", str(settings.database_path.resolve()))
    console.print(table)


@app.command()
def export(
    output: Path = typer.Option(Path("ghostfield-events.json"), help="JSON export path"),
    home: Path = typer.Option(Path(".ghostfield"), help="Runtime state directory"),
) -> None:
    """Export the transition ledger as portable JSON."""
    settings = _settings(home)
    payload = Store(settings.database_path).export_transitions()
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    console.print(f"Exported {len(payload)} transitions to {output.resolve()}")


@app.command()
def doctor(home: Path = typer.Option(Path(".ghostfield"), help="Runtime state directory")) -> None:
    """Check Python, OpenCV, filesystem, camera visibility, and port availability."""
    settings = _settings(home)
    settings.ensure_layout()
    checks: list[tuple[str, bool, str]] = []
    checks.append(("Python >= 3.11", sys.version_info >= (3, 11), platform.python_version()))
    checks.append(("OpenCV import", True, cv2.__version__))
    checks.append(("Writable runtime home", os.access(settings.home, os.W_OK), str(settings.home.resolve())))
    checks.append(("ffmpeg optional", shutil.which("ffmpeg") is not None, shutil.which("ffmpeg") or "not installed"))
    sock = socket.socket()
    try:
        sock.bind((settings.host, settings.port))
        port_ok = True
    except OSError as exc:
        port_ok = False
        port_detail = str(exc)
    else:
        port_detail = f"{settings.host}:{settings.port} available"
    finally:
        sock.close()
    checks.append(("Dashboard port", port_ok, port_detail))

    camera = cv2.VideoCapture(settings.camera_index)
    camera_ok = camera.isOpened()
    camera.release()
    checks.append(("Camera optional", camera_ok, f"index {settings.camera_index}" if camera_ok else "not available; synthetic demo still works"))

    table = Table(title="Ghostfield doctor")
    table.add_column("Check")
    table.add_column("Result")
    table.add_column("Detail")
    failed = False
    for name, ok, detail in checks:
        failed = failed or (not ok and name not in {"Camera optional", "ffmpeg optional"})
        table.add_row(name, "[green]PASS[/green]" if ok else "[yellow]WARN[/yellow]", detail)
    console.print(table)
    if failed:
        raise typer.Exit(code=1)
