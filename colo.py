#!/usr/bin/env python3
"""Scan Cloudflare Anycast IPs and print their CF-RAY colo header."""

from __future__ import annotations

import argparse
import queue
import threading
from pathlib import Path
from typing import TextIO

import requests


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scan Cloudflare IPs and inspect their CF-RAY datacenter header."
    )
    parser.add_argument(
        "-i",
        "--input",
        default="colo-data.txt",
        help="Path to input IP list file (default: colo-data.txt)",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Optional output file path to write matched IP/CF-RAY lines",
    )
    parser.add_argument(
        "-w",
        "--workers",
        type=int,
        default=10,
        help="Number of worker threads (default: 10)",
    )
    parser.add_argument(
        "-t",
        "--timeout",
        type=float,
        default=2.0,
        help="HTTP HEAD timeout in seconds (default: 2.0)",
    )
    return parser.parse_args()


def worker(
    ip_queue: queue.Queue[str],
    timeout: float,
    print_lock: threading.Lock,
    out_file: TextIO | None,
) -> None:
    session = requests.Session()
    try:
        while True:
            try:
                ip = ip_queue.get_nowait()
            except queue.Empty:
                return
            try:
                host = f"[{ip}]" if ":" in ip and not ip.startswith("[") else ip
                resp = session.head(f"http://{host}", timeout=timeout)
                cf_ray = resp.headers.get("CF-RAY")
                if cf_ray:
                    line = f"{ip} {cf_ray}"
                    with print_lock:
                        print(line)
                        if out_file is not None:
                            out_file.write(line + "\n")
            except requests.RequestException:
                pass
            finally:
                ip_queue.task_done()
    finally:
        session.close()


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"Input file not found: {input_path}")
        return 1

    ip_queue: queue.Queue[str] = queue.Queue()
    with input_path.open("r", encoding="utf-8") as f:
        for raw_line in f:
            ip = raw_line.strip()
            if ip and not ip.startswith("#"):
                ip_queue.put(ip)

    if ip_queue.empty():
        print("No IPs found in input file.")
        return 0

    print_lock = threading.Lock()
    out_file = (
        Path(args.output).open("w", encoding="utf-8") if args.output else None
    )
    try:
        worker_count = max(1, min(args.workers, ip_queue.qsize()))
        threads = [
            threading.Thread(
                target=worker,
                args=(ip_queue, args.timeout, print_lock, out_file),
                daemon=True,
            )
            for _ in range(worker_count)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        if out_file is not None:
            out_file.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
