"""Serve a temporary, empty demo database for the browser checks."""

from pathlib import Path
import subprocess
import tempfile
import threading
from backend import server

with tempfile.TemporaryDirectory() as tmp, server.ThreadingHTTPServer(
    ("127.0.0.1", 0), server.Handler
) as http:
    server.host = f"127.0.0.1:{http.server_port}"
    server.db = Path(tmp) / "ui.db"
    server.aws = None
    server.writes = False
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        subprocess.run(
            ["node", "scripts/check_ui.cjs", "http://" + server.host], check=True
        )
    finally:
        http.shutdown()
        thread.join()
