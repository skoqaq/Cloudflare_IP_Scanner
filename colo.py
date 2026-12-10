#!/usr/bin/env python3
"""Scan Cloudflare Anycast IPs, measure HTTP HEAD latency, and filter by CF-RAY colo."""

from __future__ import annotations

import argparse
import json
import queue
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TextIO

import requests


@dataclass(frozen=True)
class ScanResult:
    ip: str
    cf_ray: str
    colo: str
    latency_ms: float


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
        help="Optional output file path to write matched results",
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
    parser.add_argument(
        "-c",
        "--colo",
        default=None,
        help="Comma-separated Cloudflare colo codes to keep (e.g. HKG,NRT,SIN)",
    )
    parser.add_argument(
        "--sort",
        action="store_true",
        help="Sort results by latency ascending before printing/writing",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON",
    )
    return parser.parse_args()


def extract_colo(cf_ray: str) -> str:
    if "-" not in cf_ray:
        return ""
    return cf_ray.rsplit("-", 1)[-1].strip().upper()


def parse_colo_filter(raw: str | None) -> set[str]:
    if not raw:
        return set()
    return {item.strip().upper() for item in raw.split(",") if item.strip()}


def worker(
    ip_queue: queue.Queue[str],
    timeout: float,
    print_lock: threading.Lock,
    out_file: TextIO | None,
    allowed_colos: set[str] | None = None,
    results: list[ScanResult] | None = None,
    stream_output: bool = True,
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
                started = time.perf_counter()
                resp = session.head(f"http://{host}", timeout=timeout)
                latency_ms = round((time.perf_counter() - started) * 1000, 2)
                cf_ray = resp.headers.get("CF-RAY")
                if not cf_ray:
                    continue
                colo = extract_colo(cf_ray)
                if allowed_colos and colo not in allowed_colos:
                    continue
                item = ScanResult(
                    ip=ip,
                    cf_ray=cf_ray,
                    colo=colo,
                    latency_ms=latency_ms,
                )
                with print_lock:
                    if results is not None:
                        results.append(item)
                    if stream_output:
                        line = f"{ip} {cf_ray} {latency_ms:.2f}ms"
                        print(line)
                        if out_file is not None:
                            out_file.write(line + "\n")
            except requests.RequestException:
                pass
            finally:
                ip_queue.task_done()
    finally:
        session.close()


def format_results(results: list[ScanResult], as_json: bool) -> str:
    if as_json:
        return json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=2)
    return "\n".join(f"{r.ip} {r.cf_ray} {r.latency_ms:.2f}ms" for r in results)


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
        if args.json:
            print("[]")
        else:
            print("No IPs found in input file.")
        return 0

    allowed_colos = parse_colo_filter(args.colo)
    stream_output = not (args.sort or args.json)
    collected: list[ScanResult] = []
    print_lock = threading.Lock()
    out_file = (
        Path(args.output).open("w", encoding="utf-8")
        if (args.output and stream_output)
        else None
    )
    try:
        worker_count = max(1, min(args.workers, ip_queue.qsize()))
        threads = [
            threading.Thread(
                target=worker,
                args=(
                    ip_queue,
                    args.timeout,
                    print_lock,
                    out_file,
                    allowed_colos,
                    collected,
                    stream_output,
                ),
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

    if not stream_output:
        if args.sort:
            collected.sort(key=lambda r: r.latency_ms)
        rendered = format_results(collected, as_json=args.json)
        if rendered:
            print(rendered)
        if args.output:
            Path(args.output).write_text(
                rendered + ("\n" if rendered else ""), encoding="utf-8"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
