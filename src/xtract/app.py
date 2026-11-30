"""Starts the local server and shows the app in its own window. Run with: uv run xtract"""
import argparse
import os
import socket
import sys
import threading
import time

import uvicorn


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    # the packaged app has no console, and logging needs somewhere to write
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0, help="port for the local server (default: any free one)")
    parser.add_argument("--no-open", action="store_true", help="run the server without opening the window")
    args, _ = parser.parse_known_args()
    port = args.port or _free_port()

    from .server import app

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    if args.no_open:
        print(f"xtract is running at http://127.0.0.1:{port}", flush=True)
        server.run()
        return

    serving = threading.Thread(target=server.run, daemon=True)
    serving.start()
    while not server.started and serving.is_alive():
        time.sleep(0.05)

    import webview

    webview.create_window("xtract", f"http://127.0.0.1:{port}", width=1100, height=820, min_size=(820, 600))
    webview.start()  # returns when the window is closed, which ends the app
