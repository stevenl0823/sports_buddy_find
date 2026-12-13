#!/usr/bin/env python3
"""Performance & Stress Benchmark Runner.

Measures and reports for every core endpoint and high-concurrency stress wave:
- Minimum latency (ms)
- Average latency (ms)
- Median latency (ms)
- Maximum latency (ms)
- Number of failed requests
- Throughput (requests / sec)
"""

from __future__ import annotations

import json
import socket
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn

from src.api.routes import get_store
from src.main import create_app
from src.store import InMemoryStore


def run_endpoint_benchmark(
    base_url: str,
    name: str,
    method: str,
    path: str,
    body: dict[str, Any] | None,
    total_requests: int,
    concurrency: int,
) -> dict[str, Any]:
    raw_payload = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if raw_payload is not None else {}

    latencies: list[float] = []
    failed_requests = 0
    lock = threading.Lock()

    # Single warm-up request
    warm_req = urllib.request.Request(f"{base_url}{path}", data=raw_payload, headers=headers, method=method)
    with urllib.request.urlopen(warm_req, timeout=5.0) as r:
        r.read()

    def _hit(_: int) -> None:
        nonlocal failed_requests
        req = urllib.request.Request(f"{base_url}{path}", data=raw_payload, headers=headers, method=method)
        t0 = time.perf_counter()
        ok = False
        try:
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                resp.read()
                ok = 200 <= resp.status < 300
        except (OSError, HTTPException):
            ok = False
        dt_ms = (time.perf_counter() - t0) * 1000.0
        with lock:
            latencies.append(dt_ms)
            if not ok:
                failed_requests += 1

    wall_t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(_hit, range(total_requests)))
    wall_s = time.perf_counter() - wall_t0

    return {
        "workload": name,
        "requests": total_requests,
        "concurrency": concurrency,
        "min_ms": round(min(latencies), 2),
        "avg_ms": round(statistics.mean(latencies), 2),
        "median_ms": round(statistics.median(latencies), 2),
        "max_ms": round(max(latencies), 2),
        "failed": failed_requests,
        "rps": round(total_requests / wall_s, 1),
    }


def run_mixed_stress_wave(base_url: str, total_requests: int = 600, concurrency: int = 40) -> dict[str, Any]:
    """High-concurrency mixed read/write/chat stress wave simulating simultaneous active users."""
    latencies: list[float] = []
    failed_requests = 0
    lock = threading.Lock()

    def _user_op(i: int) -> None:
        nonlocal failed_requests
        t0 = time.perf_counter()
        ok = False
        try:
            bucket = i % 4
            if bucket == 0:
                req = urllib.request.Request(f"{base_url}/venues/pb_01/occupancy", method="GET")
                with urllib.request.urlopen(req, timeout=8.0) as r:
                    r.read()
                    ok = r.status == 200
            elif bucket == 1:
                data = json.dumps(
                    {
                        "sport": "basketball",
                        "skill": 3,
                        "format": "5v5",
                        "window": "18:00-20:00",
                        "venue": "court_01",
                    }
                ).encode("utf-8")
                req = urllib.request.Request(
                    f"{base_url}/matches/search",
                    data=data,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=8.0) as r:
                    r.read()
                    ok = r.status == 200
            elif bucket == 2:
                prompts = [
                    ("en", "How busy are the pickleball courts right now?"),
                    ("zh", "现在哪个健身房最空闲？"),
                    ("es", "¿Cómo encuentro un compañero de entrenamiento?"),
                ]
                lg, msg = prompts[i % 3]
                data = json.dumps({"message": msg, "language": lg}).encode("utf-8")
                req = urllib.request.Request(
                    f"{base_url}/chat",
                    data=data,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=8.0) as r:
                    r.read()
                    ok = r.status == 200
            else:
                data = json.dumps(
                    {
                        "venue_id": "gym_01",
                        "user_id": f"stress_athlete_{i % 60}",
                        "sport": "workout",
                        "consent_location_sharing": True,
                    }
                ).encode("utf-8")
                req = urllib.request.Request(
                    f"{base_url}/checkins",
                    data=data,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=8.0) as r:
                    r.read()
                    ok = r.status == 201
        except (OSError, HTTPException):
            ok = False

        dt_ms = (time.perf_counter() - t0) * 1000.0
        with lock:
            latencies.append(dt_ms)
            if not ok:
                failed_requests += 1

    wall_t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(_user_op, range(total_requests)))
    wall_s = time.perf_counter() - wall_t0

    return {
        "workload": f"Mixed Stress ({concurrency} concurrent users)",
        "requests": total_requests,
        "concurrency": concurrency,
        "min_ms": round(min(latencies), 2),
        "avg_ms": round(statistics.mean(latencies), 2),
        "median_ms": round(statistics.median(latencies), 2),
        "max_ms": round(max(latencies), 2),
        "failed": failed_requests,
        "rps": round(total_requests / wall_s, 1),
    }


def main() -> int:
    repo = InMemoryStore(seed=True)
    app = create_app()
    app.dependency_overrides[get_store] = lambda: repo

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(50):
        if server.started:
            break
        time.sleep(0.05)

    base_url = f"http://127.0.0.1:{port}"

    try:
        rows = [
            run_endpoint_benchmark(
                base_url,
                "GET /venues/court_01/occupancy",
                "GET",
                "/venues/court_01/occupancy",
                None,
                total_requests=300,
                concurrency=10,
            ),
            run_endpoint_benchmark(
                base_url,
                "POST /matches/search",
                "POST",
                "/matches/search",
                {
                    "requester_id": "u_me",
                    "sport": "basketball",
                    "skill": 3,
                    "format": "5v5",
                    "window": "18:00-20:00",
                    "venue": "court_01",
                },
                total_requests=250,
                concurrency=10,
            ),
            run_endpoint_benchmark(
                base_url,
                "POST /chat (Trilingual Assistant)",
                "POST",
                "/chat",
                {
                    "message": "How busy are the pickleball courts right now?",
                    "language": "en",
                },
                total_requests=250,
                concurrency=10,
            ),
            run_mixed_stress_wave(base_url, total_requests=600, concurrency=40),
        ]

        print("=" * 104)
        print("RALLY & REP — PERFORMANCE & CONCURRENCY STRESS BENCHMARK REPORT")
        print("=" * 104)
        print(
            f"{'Workload':<35} | {'Reqs':>5} | {'Min(ms)':>8} | {'Avg(ms)':>8} | "
            f"{'Med(ms)':>8} | {'Max(ms)':>8} | {'Failed':>6} | {'Throughput':>11}"
        )
        print("-" * 104)
        total_failed = 0
        for row in rows:
            total_failed += row["failed"]
            print(
                f"{row['workload']:<35} | {row['requests']:>5} | {row['min_ms']:>8.2f} | "
                f"{row['avg_ms']:>8.2f} | {row['median_ms']:>8.2f} | {row['max_ms']:>8.2f} | "
                f"{row['failed']:>6} | {str(row['rps']) + ' r/s':>11}"
            )
        print("=" * 104)
        if total_failed > 0:
            print(f"ERROR: {total_failed} requests failed during benchmark/stress run!")
            return 1
        return 0
    finally:
        server.should_exit = True
        thread.join(timeout=3.0)


if __name__ == "__main__":
    raise SystemExit(main())
