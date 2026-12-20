"""Native Windows Desktop Application wrapper for Lithium Paper Radar.

Runs the embedded FastAPI backend in a background thread and displays the UI
inside a native Windows desktop window (Edge WebView2 via pywebview), with
zero console window when launched via pythonw.exe.
"""

from __future__ import annotations

import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
import webview

BASE_DIR = Path(__file__).parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import app as backend_app  # noqa: E402

HOST = "127.0.0.1"
DEFAULT_PORT = 8765


def is_server_healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/api/health", timeout=0.8) as resp:
            return resp.status == 200
    except Exception:
        return False


def find_available_port(preferred: int = DEFAULT_PORT) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex((HOST, preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, 0))
        return int(s.getsockname()[1])


class EmbeddedServer:
    def __init__(self, port: int) -> None:
        self.port = port
        self._config = uvicorn.Config(
            backend_app.app,
            host=HOST,
            port=port,
            log_level="warning",
        )
        self._server = uvicorn.Server(self._config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def start(self) -> None:
        self._thread.start()
        deadline = time.time() + 15.0
        while time.time() < deadline:
            if is_server_healthy(self.port):
                return
            time.sleep(0.15)

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=3.0)


def main() -> None:
    server: EmbeddedServer | None = None
    if is_server_healthy(DEFAULT_PORT):
        port = DEFAULT_PORT
    else:
        port = find_available_port(DEFAULT_PORT)
        server = EmbeddedServer(port)
        server.start()

    url = f"http://{HOST}:{port}"
    icon_path = BASE_DIR / "assets" / "app_icon.ico"

    window = webview.create_window(
        title="LiDigest · 锂电顶刊日读",
        url=url,
        width=1320,
        height=860,
        min_size=(960, 640),
        text_select=True,
    )

    def on_closed() -> None:
        if server is not None:
            server.stop()

    window.events.closed += on_closed

    start_kwargs: dict[str, object] = {
        "gui": "edgechromium",
        "debug": False,
    }
    if icon_path.exists():
        start_kwargs["icon"] = str(icon_path)

    try:
        webview.start(**start_kwargs)
    except Exception:
        # Fallback to auto-selected GUI backend if edgechromium kwarg fails
        webview.start(debug=False)
    finally:
        if server is not None:
            server.stop()


if __name__ == "__main__":
    main()
