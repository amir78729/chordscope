"""Private desktop entrypoint: ephemeral loopback API owned by its stdin pipe."""

from __future__ import annotations

import asyncio
import json
import os
import socket
import sys
import threading
import time
from collections.abc import Sequence

import psutil
import uvicorn

_ERROR_BROKEN_PIPE = 109


def wait_for_owner_exit() -> None:
    """Return when the desktop shell closes the stdin pipe."""
    if sys.platform == "win32":
        import _winapi
        import msvcrt

        # A blocking stdin read holds a C runtime lock on Windows. DLL initialization
        # (OpenBLAS, on the first NumPy import) waits for it and deadlocks analysis.
        handle = msvcrt.get_osfhandle(sys.stdin.fileno())
        while True:
            try:
                _winapi.PeekNamedPipe(handle, 0)
            except OSError as error:
                if getattr(error, "winerror", None) == _ERROR_BROKEN_PIPE:
                    return
                break  # Not a pipe, such as a console during manual runs.
            time.sleep(0.25)
    sys.stdin.buffer.read()


def stop_children(children: Sequence[psutil.Process]) -> None:
    for child in children:
        try:
            child.terminate()
        except psutil.Error:
            pass
    _, alive = psutil.wait_procs(children, timeout=2)
    for child in alive:
        try:
            child.kill()
        except psutil.Error:
            pass


class DesktopServer(uvicorn.Server):
    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        await super().startup(sockets)
        if self.started and sockets:
            port = sockets[0].getsockname()[1]
            print(json.dumps({"port": port}), flush=True)


def main() -> None:
    # Finder launches with a minimal PATH; preserve user settings and find common
    # local FFmpeg installs without bundling or downloading codecs.
    if sys.platform == "darwin":
        os.environ["PATH"] = os.pathsep.join(
            [os.environ.get("PATH", ""), "/opt/homebrew/bin", "/usr/local/bin"]
        )
    from app.storage import data_root

    worker = (
        data_root()
        / "model-runtime"
        / "htdemucs-py311"
        / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    )
    if worker.is_file():
        os.environ.setdefault("CHORDSCOPE_MODEL_PYTHON", str(worker))
    # Bind once and pass the reserved socket to Uvicorn, avoiding port races.
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    server = DesktopServer(
        uvicorn.Config(
            "app.main:app",
            host="127.0.0.1",
            log_config=None,
            timeout_graceful_shutdown=3,
        )
    )
    finished = threading.Event()
    children: list[psutil.Process] = []

    async def serve() -> None:
        loop = asyncio.get_running_loop()

        def watch_owner() -> None:
            # EOF covers both normal window close and a crashed/killed wrapper.
            wait_for_owner_exit()
            children.extend(psutil.Process().children(recursive=True))
            loop.call_soon_threadsafe(setattr, server, "should_exit", True)
            # A synchronous upload can block the API event loop. Bound shutdown.
            if not finished.wait(6):
                stop_children(children)
                os._exit(0)

        threading.Thread(target=watch_owner, daemon=True).start()
        await server.serve(sockets=[listener])

    try:
        asyncio.run(serve())
    finally:
        finished.set()
        stop_children(children)
        listener.close()


if __name__ == "__main__":
    main()
