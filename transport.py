"""Read-only telemetry from a Creality/Klipper host over authenticated SSH.

The remote snippet only invokes Klipper's objects/list and objects/query RPCs.
Nothing is installed or written on the printer, and no movement, G-code, or
configuration-changing operations are exposed by this module.
"""

from __future__ import annotations

import json
import math
import shlex
import time
from typing import Any

# Prefer discovery before querying, since Creality firmware releases expose
# different optional objects. It is an allowlist, not a user-supplied query.
OBJECTS = (
    "webhooks", "toolhead", "gcode_move", "virtual_sdcard", "print_stats",
    "pause_resume", "extruder", "heater_bed", "fan", "heater_fan hotend_fan",
    "temperature_sensor chamber_temp", "temperature_sensor chamber",
    "temperature_sensor mcu", "temperature_sensor host",
    "filament_switch_sensor filament_sensor", "filament_switch_sensor filament_sensor_2",
    "bed_mesh", "display_status", "system_stats", "idle_timeout",
)

# Python's repr is used for the fixed tuple above; all socket RPCs are hardcoded.
# shlex.quote handles the remote POSIX shell, regardless of the local OS.
_REMOTE_PROGRAM = r'''
import json, socket
allowed = __OBJECTS__
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(4.0)
buffer = b""
def request(i, method, params=None):
    global buffer
    body = {"id": i, "method": method}
    if params is not None:
        body["params"] = params
    s.sendall(json.dumps(body, separators=(",", ":")).encode("utf-8") + b"\x03")
    while True:
        while b"\x03" not in buffer:
            part = s.recv(65536)
            if not part:
                raise RuntimeError("Klipper closed the socket")
            buffer += part
            if len(buffer) > 4000000:
                raise RuntimeError("Klipper response exceeds the size limit")
        frame, buffer = buffer.split(b"\x03", 1)
        result = json.loads(frame.decode("utf-8"))
        if result.get("id") != i:
            continue
        if "error" in result:
            raise RuntimeError(str(result["error"]))
        return result["result"]
try:
    s.connect("/tmp/klippy_uds")
    try:
        available = set(request(1, "objects/list")["objects"])
    except RuntimeError:
        available = set(("toolhead", "gcode_move", "virtual_sdcard", "print_stats", "pause_resume", "extruder", "heater_bed"))
    result = request(2, "objects/query", {"objects": {name: None for name in allowed if name in available}})
    print(json.dumps(result["status"], separators=(",", ":"), allow_nan=False))
finally:
    s.close()
'''.replace("__OBJECTS__", repr(OBJECTS))
_REMOTE_COMMAND = "python3 -c " + shlex.quote(_REMOTE_PROGRAM)


class PrinterClient:
    """Authenticated SSH telemetry client. Reuses SSH connection across polls.

    Host keys must already be in the local OpenSSH known_hosts file. Unknown
    and changed keys are rejected, rather than silently trusted. Use password
    or your SSH key/agent; credentials never become part of a remote command.
    """

    def __init__(self, host: str, username: str = "root", password: str | None = None, port: int = 22):
        if not host or not isinstance(host, str):
            raise ValueError("An SSH hostname or IP address is required")
        self.host = host
        self.username = username
        self._password = password
        self.port = int(port)
        if not 1 <= self.port <= 65535:
            raise ValueError("SSH port must be in the range 1–65535")
        self._ssh: Any = None

    def _disconnect(self) -> None:
        if self._ssh is not None:
            self._ssh.close()
            self._ssh = None

    def close(self) -> None:
        """Close SSH and discard the in-memory password."""
        try:
            self._disconnect()
        finally:
            self._password = None

    def _connect(self) -> Any:
        import paramiko  # demo mode is independent of Paramiko

        if self._ssh is not None:
            transport = self._ssh.get_transport()
            if transport is not None and transport.is_active() and transport.is_authenticated():
                return transport
            self._disconnect()

        client = paramiko.SSHClient()
        client.load_system_host_keys()
        client.set_missing_host_key_policy(paramiko.RejectPolicy())
        try:
            client.connect(
                self.host, port=self.port, username=self.username,
                password=self._password, allow_agent=self._password is None,
                look_for_keys=self._password is None, timeout=5.0,
                banner_timeout=5.0, auth_timeout=10.0, channel_timeout=5.0,
            )
            transport = client.get_transport()
            if transport is None or not transport.is_authenticated():
                raise RuntimeError("SSH authentication did not complete")
            transport.set_keepalive(15)
        except Exception:
            client.close()
            raise
        self._ssh = client
        return transport

    def snapshot(self) -> dict[str, Any]:
        """Return raw Klipper object status; no writes or control commands."""
        channel = None
        try:
            transport = self._connect()
            channel = transport.open_session(timeout=5.0)
            channel.settimeout(5.0)
            channel.exec_command(_REMOTE_COMMAND)
            stdout = bytearray()
            stderr = bytearray()
            deadline = time.monotonic() + 14.0
            while True:
                if channel.recv_ready():
                    stdout.extend(channel.recv(65536))
                if channel.recv_stderr_ready():
                    stderr.extend(channel.recv_stderr(65536))
                if len(stdout) + len(stderr) > 4_000_000:
                    raise RuntimeError("Telemetry exceeded the response size limit")
                if channel.exit_status_ready() and not channel.recv_ready() and not channel.recv_stderr_ready():
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError("Telemetry query timed out")
                time.sleep(0.02)
            rc = channel.recv_exit_status()
            if rc != 0:
                detail = stderr.decode("utf-8", errors="replace").strip()[-500:]
                raise RuntimeError(f"Read-only telemetry query failed (exit {rc})" + (f": {detail}" if detail else ""))
            result = json.loads(stdout.decode("utf-8"))
            if not isinstance(result, dict):
                raise RuntimeError("Klipper telemetry was not a status object")
            return result
        except Exception:
            # Reconnect on the next poll; never trust a different host key.
            self._disconnect()
            raise
        finally:
            if channel is not None:
                channel.close()


class DemoClient:
    """Deterministic simulated telemetry; does not open any network connection."""

    def __init__(self):
        self._started = time.monotonic()

    def close(self) -> None:
        pass

    def snapshot(self) -> dict[str, Any]:
        elapsed = time.monotonic() - self._started
        progress = min(0.95, 0.52 + elapsed / 12000.0)
        layer = int(progress * 1007)
        x = round(100 + 50 * math.sin(elapsed / 11), 3)
        y = round(105 + 32 * math.cos(elapsed / 9), 3)
        z = round(layer * 0.2, 2)
        nozzle = round(250 + 0.38 * math.sin(elapsed * 1.9), 2)
        bed = round(70 + 0.22 * math.cos(elapsed / 3), 2)
        offset = [6.4, 1.6, 0.0, 0.0]
        e = round(42021.0 + elapsed * 1.4, 3)
        logical = [x, y, z, e]
        physical = [x + offset[0], y + offset[1], z, e]
        filename = "demo_book_holder_PETG.gcode"
        return {
            "webhooks": {"state": "ready", "state_message": "Simulated connection"},
            "toolhead": {"homed_axes": "xyz", "position": physical, "max_velocity": 600.0,
                         "max_accel": 3000.0, "stalls": 0, "extruder": "extruder",
                         "axis_minimum": [-5.0, -0.5, -5.0, 0.0],
                         "axis_maximum": [229.0, 227.5, 255.0, 0.0]},
            "gcode_move": {"position": physical, "gcode_position": logical, "homing_origin": offset,
                           "speed_factor": 0.35, "extrude_factor": 1.0, "speed": 6000.0,
                           "absolute_coordinates": True, "absolute_extrude": False},
            "virtual_sdcard": {"file_path": filename, "progress": progress, "is_active": True,
                               "file_position": int(16504879 * progress), "file_size": 16504879,
                               "layer": layer, "layer_count": 1007},
            "print_stats": {"filename": filename, "state": "printing", "message": "",
                            "print_duration": round(15120 + elapsed, 1), "total_duration": 15145 + elapsed,
                            "filament_used": 42021 + elapsed * 1.4,
                            "info": {"current_layer": layer, "total_layer": 1007}},
            "pause_resume": {"is_paused": False},
            "extruder": {"temperature": nozzle, "target": 250.0, "can_extrude": True, "power": 0.31,
                         "pressure_advance": 0.044},
            "heater_bed": {"temperature": bed, "target": 70.0, "power": 0.48},
            "fan": {"speed": 0.4, "rpm": None},
            "temperature_sensor chamber_temp": {"temperature": round(35.4 + math.sin(elapsed / 20) * 0.2, 2)},
            "system_stats": {"sysload": 0.23, "cputime": 1402.7, "memavail": 168000},
            "idle_timeout": {"state": "Printing", "printing_time": 15120 + elapsed},
        }
