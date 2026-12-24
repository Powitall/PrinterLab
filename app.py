"""PrinterLab: local, read-only printer telemetry. No command execution endpoint."""
from __future__ import annotations

import argparse
import csv
import getpass
import io
import json
import sqlite3
import threading
import time
import webbrowser
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
API_FIELDS = ("timestamp", "nozzle", "nozzle_target", "bed", "bed_target")


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def thermal_sample(status, stamp):
    def number(obj, key):
        value = obj.get(key)
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None
    nozzle = status.get("extruder") or {}
    bed = status.get("heater_bed") or {}
    return {"timestamp": stamp, "nozzle": number(nozzle, "temperature"),
            "nozzle_target": number(nozzle, "target"), "bed": number(bed, "temperature"),
            "bed_target": number(bed, "target")}


class History:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path, timeout=5) as db:
            db.execute("CREATE TABLE IF NOT EXISTS samples (timestamp TEXT PRIMARY KEY, nozzle REAL, nozzle_target REAL, bed REAL, bed_target REAL)")

    def add(self, status, stamp):
        sample = thermal_sample(status, stamp)
        with sqlite3.connect(self.path, timeout=5) as db:
            db.execute("INSERT OR REPLACE INTO samples VALUES (?, ?, ?, ?, ?)", tuple(sample[k] for k in API_FIELDS))
            cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
            db.execute("DELETE FROM samples WHERE timestamp < ?", (cutoff,))

    def samples(self, limit=900):
        with sqlite3.connect(self.path, timeout=5) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT * FROM samples ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in reversed(rows)]


class Monitor:
    def __init__(self, client, mode, history, interval=5):
        self.client, self.mode, self.history = client, mode, history
        self.interval = max(3, interval)
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.data = {}
        self.sampled_at = None
        self.last_ok = None
        self.error = None
        self.history_error = None
        self.thread = threading.Thread(target=self._loop, daemon=True, name="printer-sampler")

    def start(self):
        self.thread.start()

    def _loop(self):
        while not self.stop_event.is_set():
            try:
                status = self.client.snapshot()
                if not isinstance(status, dict) or not status:
                    raise ValueError("Empty printer status")
                stamp = now_iso()
                with self.lock:
                    self.data, self.sampled_at, self.last_ok, self.error = status, stamp, time.monotonic(), None
                try:
                    self.history.add(status, stamp)
                    with self.lock:
                        self.history_error = None
                except (sqlite3.Error, OSError):
                    with self.lock:
                        self.history_error = "Telemetry available; local history could not be saved."
            except Exception as exc:
                # The transport may expose details; never expose or log credentials.
                with self.lock:
                    self.error = f"Printer query failed ({type(exc).__name__}). Check SSH connection, accepted host key, printer IP and credentials."
            self.stop_event.wait(self.interval if self.error is None else max(10, self.interval))

    def snapshot(self):
        with self.lock:
            stale = self.last_ok is None or self.error is not None or time.monotonic() - self.last_ok > self.interval * 3
            return {"mode": self.mode, "connected": not stale, "stale": stale,
                    "error": self.error or self.history_error, "sampled_at": self.sampled_at, "status": self.data}

    def stop(self):
        self.stop_event.set()
        self.thread.join(timeout=3)
        try:
            self.client.close()
        except Exception:
            pass


class Handler(BaseHTTPRequestHandler):
    server_version = "PrinterLab/0.1"
    static = {
        "/": ("index.html", "text/html; charset=utf-8"),
        "/index.html": ("index.html", "text/html; charset=utf-8"),
        "/style.css": ("style.css", "text/css; charset=utf-8"),
        "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    }

    def log_message(self, fmt, *args):
        return  # Polling is routine, not useful console output.

    def send_body(self, body, mime, code=200, attachment=None):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
        self.end_headers()
        self.wfile.write(body)

    def json_body(self, value, code=200):
        self.send_body(json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"), "application/json; charset=utf-8", code)

    def do_GET(self):
        # Restrict Host so a web page cannot use DNS rebinding to reach the local API.
        if self.headers.get("Host", "").lower() not in self.server.allowed_hosts:
            self.json_body({"error": "Local host only"}, 403)
            return
        path = urlsplit(self.path).path
        if path in self.static:
            name, mime = self.static[path]
            file = ROOT / "static" / name
            if file.is_file():
                self.send_body(file.read_bytes(), mime)
            else:
                self.json_body({"error": "Missing dashboard asset"}, 404)
        elif path == "/api/status":
            self.json_body(self.server.monitor.snapshot())
        elif path == "/api/history":
            try:
                self.json_body({"samples": self.server.monitor.history.samples()})
            except sqlite3.Error:
                self.json_body({"samples": [], "error": "History unavailable"}, 503)
        elif path == "/api/history.csv":
            try:
                output = io.StringIO(newline="")
                writer = csv.DictWriter(output, fieldnames=API_FIELDS)
                writer.writeheader()
                writer.writerows(self.server.monitor.history.samples(limit=200_000))
                self.send_body(output.getvalue().encode("utf-8"), "text/csv; charset=utf-8", attachment="printerlab_history.csv")
            except sqlite3.Error:
                self.json_body({"error": "History unavailable"}, 503)
        else:
            self.json_body({"error": "Not found"}, 404)

    def do_POST(self):
        self.json_body({"error": "Read-only application. No control endpoints."}, 405)

    do_PUT = do_PATCH = do_DELETE = do_POST


def make_server(monitor, port=8765):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    actual_port = server.server_address[1]
    server.monitor = monitor
    server.allowed_hosts = {f"127.0.0.1:{actual_port}", f"localhost:{actual_port}"}
    return server


def main():
    parser = argparse.ArgumentParser(description="Local read-only Klipper dashboard")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Synthetic telemetry, no printer connection (default)")
    mode.add_argument("--live", action="store_true", help="Read telemetry over SSH from your own printer")
    parser.add_argument("--host", help="Printer IP or hostname (required in live mode)")
    parser.add_argument("--username", default="root")
    parser.add_argument("--ssh-port", type=int, default=22)
    parser.add_argument("--key-auth", action="store_true", help="Use SSH key/agent rather than prompting for a password")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--interval", type=float, default=5, help="Printer polling interval, minimum 3 seconds")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    from transport import DemoClient, PrinterClient
    if args.live:
        if not args.host or not args.host.strip():
            parser.error("--live requires --host with your printer address")
        try:
            import paramiko  # noqa: F401
        except ImportError:
            parser.exit(1, "Live mode needs Paramiko. Install it: python -m pip install -r requirements.txt\n")
        password = None if args.key_auth else getpass.getpass(f"SSH password for {args.username}@{args.host} (not saved): ")
        client = PrinterClient(args.host, username=args.username, password=password, port=args.ssh_port)
        del password
        mode_name = "live"
    else:
        client, mode_name = DemoClient(), "demo"
    monitor = Monitor(client, mode_name, History(args.data_dir / f"{mode_name}.sqlite3"), args.interval)
    try:
        server = make_server(monitor, args.port)
    except OSError as exc:
        client.close()
        parser.exit(1, f"Could not start local web server: {exc}\nTry --port 8766.\n")
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"PrinterLab ({mode_name.upper()} / READ-ONLY) is running at {url}")
    print("Press Ctrl+C to stop the dashboard. This does not stop the printer.")
    monitor.start()
    try:
        if not args.no_browser:
            threading.Timer(0.5, lambda: webbrowser.open(url)).start()
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        monitor.stop()


if __name__ == "__main__":
    main()
