import csv
import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app import History, Monitor, make_server, now_iso, thermal_sample


class Stub:
    def snapshot(self):
        return {"extruder": {"temperature": 250.1, "target": 250}, "heater_bed": {"temperature": 70, "target": 70}}
    def close(self):
        pass


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.history = History(Path(self.temp.name) / "test.sqlite3")
        self.monitor = Monitor(Stub(), "demo", self.history)
        self.stamp = now_iso()
        self.history.add(Stub().snapshot(), self.stamp)
        self.monitor.data = Stub().snapshot()
        self.monitor.sampled_at = self.stamp
        self.server = make_server(self.monitor, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def test_dashboard_and_json(self):
        with urlopen(self.url + "/") as r:
            self.assertIn(b"PrinterLab", r.read())
        with urlopen(self.url + "/api/status") as r:
            self.assertEqual(json.load(r)["mode"], "demo")
        with urlopen(self.url + "/api/history") as r:
            self.assertEqual(json.load(r)["samples"][0]["nozzle"], 250.1)

    def test_csv(self):
        with urlopen(self.url + "/api/history.csv") as r:
            self.assertEqual(next(csv.DictReader(io.StringIO(r.read().decode())))["bed"], "70.0")

    def test_read_only(self):
        with self.assertRaises(HTTPError) as err:
            urlopen(Request(self.url + "/api/status", data=b"{}", method="POST"))
        self.assertEqual(err.exception.code, 405)

    def test_host_restriction(self):
        with self.assertRaises(HTTPError) as err:
            urlopen(Request(self.url + "/api/status", headers={"Host": "invalid.example"}))
        self.assertEqual(err.exception.code, 403)

    def test_monitor_sampler(self):
        monitor = Monitor(Stub(), "demo", self.history)
        monitor.start()
        self.addCleanup(monitor.stop)
        deadline = time.monotonic() + 2
        while monitor.snapshot()["stale"] and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(monitor.snapshot()["connected"])
        self.assertEqual(monitor.snapshot()["status"]["extruder"]["temperature"], 250.1)

    def test_missing_sensor(self):
        self.assertIsNone(thermal_sample({}, self.stamp)["nozzle"])


if __name__ == "__main__":
    unittest.main()
