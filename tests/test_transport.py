"""Offline unit coverage for the read-only SSH transport and demo mode."""

import contextlib
import io
import json
from pathlib import Path
import shlex
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import transport


class FakeKlipperSocket:
    def __init__(self, *, discover_error=False):
        self.discover_error = discover_error
        self.requests = []
        self.chunks = []
        self.closed = False

    def settimeout(self, seconds):
        self.timeout = seconds

    def connect(self, address):
        self.address = address

    def sendall(self, data):
        assert data.endswith(b"\x03")
        req = json.loads(data[:-1])
        self.requests.append(req)
        if req["method"] == "objects/list":
            if self.discover_error:
                response = {"id": req["id"], "error": {"message": "Unsupported method"}}
            else:
                response = {"id": req["id"], "result": {"objects": ["extruder", "heater_bed", "not_allowlisted"]}}
        elif req["method"] == "objects/query":
            response = {"id": req["id"], "result": {"status": {"extruder": {"temperature": 250.0}}}}
        else:
            raise AssertionError(f"Unexpected RPC {req['method']}")
        # Exercise fragmented responses and an unrelated event before a reply.
        encoded = b'{"id":999,"result":{}}\x03' + json.dumps(response).encode() + b"\x03"
        self.chunks.extend((encoded[:8], encoded[8:21], encoded[21:]))

    def recv(self, _):
        return self.chunks.pop(0) if self.chunks else b""

    def close(self):
        self.closed = True


class RemoteProgramTests(unittest.TestCase):
    def run_program(self, fake):
        module = types.SimpleNamespace(AF_UNIX=1, SOCK_STREAM=2, socket=lambda *args: fake)
        stdout = io.StringIO()
        with mock.patch.dict(sys.modules, {"socket": module}), contextlib.redirect_stdout(stdout):
            exec(compile(transport._REMOTE_PROGRAM, "fake_remote", "exec"), {})
        self.assertTrue(fake.closed)
        self.assertEqual(fake.address, "/tmp/klippy_uds")
        self.assertEqual([req["method"] for req in fake.requests], ["objects/list", "objects/query"])
        return json.loads(stdout.getvalue())

    def test_fragmented_frames_and_allowlist_intersection(self):
        fake = FakeKlipperSocket()
        self.assertEqual(self.run_program(fake), {"extruder": {"temperature": 250.0}})
        self.assertEqual(fake.requests[-1]["params"]["objects"], {"extruder": None, "heater_bed": None})

    def test_fallback_query_remains_read_only(self):
        fake = FakeKlipperSocket(discover_error=True)
        self.run_program(fake)
        queried = fake.requests[-1]["params"]["objects"]
        self.assertIn("toolhead", queried)
        self.assertIn("extruder", queried)
        self.assertLessEqual(set(queried), set(transport.OBJECTS))
        self.assertNotIn("not_allowlisted", queried)

    def test_shell_quoting(self):
        self.assertEqual(shlex.split(transport._REMOTE_COMMAND), ["python3", "-c", transport._REMOTE_PROGRAM])


class ClientTests(unittest.TestCase):
    def fake_paramiko(self):
        client = mock.Mock()
        ssh = mock.Mock()
        ssh.is_active.return_value = True
        ssh.is_authenticated.return_value = True
        client.get_transport.return_value = ssh
        channels = []
        for _ in range(2):
            channel = mock.Mock()
            channel.recv_ready.side_effect = [True, False]
            channel.recv.return_value = b'{"toolhead":{"homed_axes":"xyz"}}\n'
            channel.recv_stderr_ready.return_value = False
            channel.exit_status_ready.return_value = True
            channel.recv_exit_status.return_value = 0
            channels.append(channel)
        ssh.open_session.side_effect = channels
        class RejectPolicy:
            pass
        paramiko = types.SimpleNamespace(SSHClient=mock.Mock(return_value=client), RejectPolicy=RejectPolicy)
        return paramiko, client, ssh, channels

    def test_persistent_session_and_host_key_policy(self):
        paramiko, client, ssh, channels = self.fake_paramiko()
        with mock.patch.dict(sys.modules, {"paramiko": paramiko}):
            c = transport.PrinterClient("example.invalid", password="test_secret")
            try:
                self.assertEqual(c.snapshot(), {"toolhead": {"homed_axes": "xyz"}})
                self.assertEqual(c.snapshot(), {"toolhead": {"homed_axes": "xyz"}})
            finally:
                c.close()
        client.load_system_host_keys.assert_called_once()
        self.assertIsInstance(client.set_missing_host_key_policy.call_args.args[0], paramiko.RejectPolicy)
        client.connect.assert_called_once()
        self.assertEqual(client.connect.call_args.kwargs["password"], "test_secret")
        self.assertFalse(client.connect.call_args.kwargs["allow_agent"])
        self.assertEqual(ssh.open_session.call_count, 2)
        for ch in channels:
            ch.exec_command.assert_called_once_with(transport._REMOTE_COMMAND)
            self.assertNotIn("test_secret", ch.exec_command.call_args.args[0])
            ch.close.assert_called_once()
        client.close.assert_called_once()
        self.assertIsNone(c._password)

    def test_bad_json_disconnects(self):
        paramiko, client, _, channels = self.fake_paramiko()
        channels[0].recv.return_value = b"malformed"
        with mock.patch.dict(sys.modules, {"paramiko": paramiko}):
            c = transport.PrinterClient("example.invalid")
            with self.assertRaises(json.JSONDecodeError):
                c.snapshot()
        self.assertIsNone(c._ssh)
        client.close.assert_called_once()
        channels[0].close.assert_called_once()

    def test_demo_matches_core_status_shapes(self):
        d = transport.DemoClient()
        s = d.snapshot()
        self.assertEqual(s["toolhead"]["homed_axes"], "xyz")
        self.assertEqual(s["extruder"]["target"], 250.0)
        self.assertTrue(s["extruder"]["can_extrude"])
        self.assertGreaterEqual(s["virtual_sdcard"]["progress"], 0)
        self.assertLessEqual(s["virtual_sdcard"]["progress"], 1)
        self.assertEqual(len(s["gcode_move"]["homing_origin"]), 4)
        self.assertLess(abs(s["gcode_move"]["position"][0] - s["gcode_move"]["gcode_position"][0] - 6.4), 1e-8)
        d.close()


if __name__ == "__main__":
    unittest.main()
