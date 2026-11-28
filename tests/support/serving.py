"""Local servers for the deployment smoke tests: a real uvicorn app and a scripted stub."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import uvicorn

from app.adapters.voice.selfhosted.media_pipeline import default_media_deps
from app.core.config import Settings
from app.main import create_app
from tests.support import readiness
from tests.support.deploy import ROOT

START_TIMEOUT_FOR_IDLE_TEST = 300.0


@contextmanager
def real_app(
    tmp_path: Path, start_timeout: float = 10.0, *, ready_deadline: float | None = None
) -> Iterator[str]:
    """The real FastAPI app under uvicorn on an owned socket; yields its base URL."""
    tenants = tmp_path / "tenants"
    tenants.mkdir()
    (tenants / "default.yml").write_text(
        (ROOT / "config/tenants/default.yml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    settings = Settings(
        tenants_dir=str(tenants),
        database_url=f"sqlite:///{tmp_path / 'app.db'}",
        webhook_secret="s",
    )
    media = replace(default_media_deps(), start_timeout_seconds=start_timeout)
    app = create_app(settings, media=media)
    with readiness.listening_socket() as sock:
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        base = readiness.url_for(sock)
        try:
            readiness.wait_http_ready(f"{base}/health", ready_deadline, alive=thread.is_alive)
            yield base
        finally:
            server.should_exit = True
            thread.join(timeout=10)


Route = Callable[[str, str, dict[str, str]], int]


@contextmanager
def stub_server(route: Route) -> Iterator[str]:
    """A scripted HTTP server: ``route(method, path, headers) -> status``; yields its base URL."""

    class Handler(BaseHTTPRequestHandler):
        def _answer(self, method: str) -> None:
            status = route(method, self.path, {k.lower(): v for k, v in self.headers.items()})
            self.send_response(status)
            if status in (301, 308):
                self.send_header("Location", "https://app.example.test" + self.path)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802 - http.server API
            self._answer("GET")

        def do_POST(self) -> None:  # noqa: N802 - http.server API
            self._answer("POST")

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
