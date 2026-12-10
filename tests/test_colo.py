"""Unit tests for colo.py."""

from __future__ import annotations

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

    def test_main_missing_input_file_returns_1(self) -> None:
        with mock.patch.object(
            sys, "argv", ["colo.py", "--input", "nonexistent_ip_list.txt"]
        ):
            self.assertEqual(colo.main(), 1)

    def test_main_filters_comments_and_blank_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ip_file = Path(tmp) / "ips.txt"
            ip_file.write_text("# comment\n\n1.1.1.1\n  # indented\n1.0.0.1\n", encoding="utf-8")
            seen_ips: list[str] = []

            def fake_worker(
                ip_queue: queue.Queue[str],
                timeout: float,
                print_lock: threading.Lock,
                out_file: object,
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

    def test_worker_writes_cf_ray_header(self) -> None:
        q: queue.Queue[str] = queue.Queue()
        q.put("1.1.1.1")
        out = StringIO()
        lock = threading.Lock()
        fake_resp = mock.Mock(headers={"CF-RAY": "8abc123-HKG"})
        fake_session = mock.Mock()
        fake_session.head.return_value = fake_resp

        with mock.patch.object(colo.requests, "Session", return_value=fake_session):
            colo.worker(q, 1.5, lock, out)

        fake_session.head.assert_called_once_with("http://1.1.1.1", timeout=1.5)
        fake_session.close.assert_called_once()
        self.assertEqual(out.getvalue().strip(), "1.1.1.1 8abc123-HKG")

    def test_worker_brackets_ipv6_addresses(self) -> None:
        q: queue.Queue[str] = queue.Queue()
        q.put("2606:4700::1")
        out = StringIO()
        lock = threading.Lock()
        fake_resp = mock.Mock(headers={"CF-RAY": "8abc123-SJC"})
        fake_session = mock.Mock()
        fake_session.head.return_value = fake_resp

        with mock.patch.object(colo.requests, "Session", return_value=fake_session):
            colo.worker(q, 2.0, lock, out)

        fake_session.head.assert_called_once_with("http://[2606:4700::1]", timeout=2.0)
        self.assertEqual(out.getvalue().strip(), "2606:4700::1 8abc123-SJC")


if __name__ == "__main__":
    unittest.main()
