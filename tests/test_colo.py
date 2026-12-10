"""Unit tests for colo.py."""

from __future__ import annotations

import json
import os
import queue
import sys
import tempfile
import threading
import unittest
from io import StringIO
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import colo


class ColoScannerTests(unittest.TestCase):
    def test_parse_args_defaults(self) -> None:
        with mock.patch.object(sys, "argv", ["colo.py"]):
            args = colo.parse_args()
        self.assertEqual(args.input, "colo-data.txt")
        self.assertIsNone(args.output)
        self.assertEqual(args.workers, 10)
        self.assertEqual(args.timeout, 2.0)
        self.assertIsNone(args.colo)
        self.assertFalse(args.sort)
        self.assertFalse(args.json)

    def test_main_missing_input_file_returns_1(self) -> None:
        with mock.patch.object(
            sys, "argv", ["colo.py", "--input", "nonexistent_ip_list.txt"]
        ):
            self.assertEqual(colo.main(), 1)

    def test_main_filters_comments_and_blank_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ip_file = Path(tmp) / "ips.txt"
            ip_file.write_text(
                "# comment\n\n1.1.1.1\n  # indented\n1.0.0.1\n", encoding="utf-8"
            )
            seen_ips: list[str] = []

            def fake_worker(
                ip_queue: queue.Queue[str],
                timeout: float,
                print_lock: threading.Lock,
                out_file: object,
                allowed_colos: object = None,
                results: object = None,
                stream_output: bool = True,
            ) -> None:
                while not ip_queue.empty():
                    seen_ips.append(ip_queue.get_nowait())
                    ip_queue.task_done()

            with mock.patch.object(
                sys, "argv", ["colo.py", "--input", str(ip_file), "--workers", "1"]
            ), mock.patch.object(colo, "worker", side_effect=fake_worker):
                rc = colo.main()

            self.assertEqual(rc, 0)
            self.assertEqual(seen_ips, ["1.1.1.1", "1.0.0.1"])

    def test_worker_writes_cf_ray_and_latency(self) -> None:
        q: queue.Queue[str] = queue.Queue()
        q.put("1.1.1.1")
        out = StringIO()
        lock = threading.Lock()
        fake_resp = mock.Mock(headers={"CF-RAY": "8abc123-HKG"})
        fake_session = mock.Mock()
        fake_session.head.return_value = fake_resp

        with mock.patch.object(
            colo.requests, "Session", return_value=fake_session
        ), mock.patch.object(colo.time, "perf_counter", side_effect=[1.0, 1.025]):
            colo.worker(q, 1.5, lock, out)

        fake_session.head.assert_called_once_with("http://1.1.1.1", timeout=1.5)
        fake_session.close.assert_called_once()
        self.assertEqual(out.getvalue().strip(), "1.1.1.1 8abc123-HKG 25.00ms")

    def test_worker_brackets_ipv6_addresses(self) -> None:
        q: queue.Queue[str] = queue.Queue()
        q.put("2606:4700::1")
        out = StringIO()
        lock = threading.Lock()
        fake_resp = mock.Mock(headers={"CF-RAY": "8abc123-SJC"})
        fake_session = mock.Mock()
        fake_session.head.return_value = fake_resp

        with mock.patch.object(
            colo.requests, "Session", return_value=fake_session
        ), mock.patch.object(colo.time, "perf_counter", side_effect=[2.0, 2.01]):
            colo.worker(q, 2.0, lock, out)

        fake_session.head.assert_called_once_with("http://[2606:4700::1]", timeout=2.0)
        self.assertEqual(out.getvalue().strip(), "2606:4700::1 8abc123-SJC 10.00ms")

    def test_worker_filters_by_colo(self) -> None:
        q: queue.Queue[str] = queue.Queue()
        q.put("1.1.1.1")
        q.put("1.0.0.1")
        lock = threading.Lock()
        results: list[colo.ScanResult] = []
        fake_session = mock.Mock()
        fake_session.head.side_effect = [
            mock.Mock(headers={"CF-RAY": "aaa-SJC"}),
            mock.Mock(headers={"CF-RAY": "bbb-HKG"}),
        ]

        with mock.patch.object(
            colo.requests, "Session", return_value=fake_session
        ), mock.patch.object(
            colo.time, "perf_counter", side_effect=[0.0, 0.01, 0.0, 0.02]
        ):
            colo.worker(
                q,
                2.0,
                lock,
                None,
                allowed_colos=colo.parse_colo_filter("hkg,nrt"),
                results=results,
                stream_output=False,
            )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].ip, "1.0.0.1")
        self.assertEqual(results[0].colo, "HKG")

    def test_format_results_sorted_json(self) -> None:
        items = [
            colo.ScanResult(ip="1.0.0.1", cf_ray="r1-HKG", colo="HKG", latency_ms=42.5),
            colo.ScanResult(ip="1.1.1.1", cf_ray="r2-NRT", colo="NRT", latency_ms=12.3),
        ]
        items.sort(key=lambda r: r.latency_ms)
        parsed = json.loads(colo.format_results(items, as_json=True))
        self.assertEqual([x["ip"] for x in parsed], ["1.1.1.1", "1.0.0.1"])
        self.assertEqual(parsed[0]["latency_ms"], 12.3)


if __name__ == "__main__":
    unittest.main()
