#!/usr/bin/env python3
"""Performance benchmark runner reporting p50, p95, p99 latency and throughput."""

from __future__ import annotations

import json
import socket
import statistics
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn

from src.api.routes import get_store
from src.main import create_app
from src.models.schemas import MatchCandidate, MatchRequest, Venue, VenueCheckIn
from src.services.matcher import search_matches
from src.services.occupancy import compute_venue_occupancy
from src.store import InMemoryStore


def percentile(sorted_vals: list[float], pct: float) -> float:
    idx = max(0, min(len(sorted_vals) - 1, int(round(pct * len(sorted_vals))) - 1))
    return sorted_vals[idx]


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

    def bench_http(name: str, method: str, path: str, body: dict | None, total: int, workers: int) -> dict:
        data = json.dumps(body).encode("utf-8") if body else None
        headers = {"Content-Type": "application/json"} if data else {}
        lats: list[float] = []
        lock = threading.Lock()

        def _one(_: int) -> None:
            req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
            t0 = time.perf_counter()
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                resp.read()
            dt = (time.perf_counter() - t0) * 1000.0
            with lock:
                lats.append(dt)

        wall_t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(_one, range(total)))
        wall_s = time.perf_counter() - wall_t0
        s = sorted(lats)
        return {
            "workload": name,
            "requests": total,
            "p50_ms": round(statistics.median(s), 2),
            "p95_ms": round(percentile(s, 0.95), 2),
            "p99_ms": round(percentile(s, 0.99), 2),
            "rps": round(total / wall_s, 1),
        }

    try:
        r_occ = bench_http("GET /venues/court_01/occupancy", "GET", "/venues/court_01/occupancy", None, 300, 8)
        r_match = bench_http(
            "POST /matches/search (seeded)",
            "POST",
            "/matches/search",
            {"requester_id": "u_me", "sport": "basketball", "skill": 3, "format": "5v5", "window": "18:00-20:00", "venue": "court_01"},
            200,
            8,
        )

        # Pure algorithm 1,000-candidate benchmark
        req_1k = MatchRequest(sport="basketball", skill=3, format="5v5", window="18:00-20:00", venue="court_01")
        cands_1k = [
            MatchCandidate(
                candidate_id=f"c_{i}",
                sport="basketball",
                skill=(i % 5) + 1,
                format="5v5" if i % 2 == 0 else "3v3",
                window="18:15-20:15",
                venue="court_01" if i % 2 == 0 else "court_02",
            )
            for i in range(1000)
        ]
        alg_lats = []
        for _ in range(20):
            t0 = time.perf_counter()
            search_matches(req_1k, cands_1k, venues_by_id=repo.venues)
            alg_lats.append((time.perf_counter() - t0) * 1000.0)
        alg_lats.sort()

        # Pure occupancy 2,000-checkin decay benchmark
        now = datetime(2026, 12, 5, 18, 0, 0, tzinfo=timezone.utc)
        venue_2k = Venue(id="v_2k", name="Arena", capacity=500)
        chks_2k = [
            VenueCheckIn(id=f"k_{i}", venue_id="v_2k", user_id=f"u_{i}", checked_in_at=now - timedelta(minutes=i % 180))
            for i in range(2000)
        ]
        occ_lats = []
        for _ in range(20):
            t0 = time.perf_counter()
            compute_venue_occupancy(venue_2k, chks_2k, now=now)
            occ_lats.append((time.perf_counter() - t0) * 1000.0)
        occ_lats.sort()

        print("=" * 78)
        print("RALLY & REP — PERFORMANCE BENCHMARK REPORT")
        print("=" * 78)
        print(f"{'Workload':<36} | {'p50 (ms)':>9} | {'p95 (ms)':>9} | {'p99 (ms)':>9} | {'Throughput':>14}")
        print("-" * 78)
        for row in (r_occ, r_match):
            print(
                f"{row['workload']:<36} | {row['p50_ms']:>9.2f} | {row['p95_ms']:>9.2f} | "
                f"{row['p99_ms']:>9.2f} | {str(row['rps']) + ' req/s':>14}"
            )
        cands_per_sec = int(round(1000.0 / (statistics.median(alg_lats) / 1000.0)))
        chks_per_sec = int(round(2000.0 / (statistics.median(occ_lats) / 1000.0)))
        print(
            f"{'Matcher Engine (1,000 candidates)':<36} | {statistics.median(alg_lats):>9.2f} | "
            f"{percentile(alg_lats, 0.95):>9.2f} | {percentile(alg_lats, 0.99):>9.2f} | {f'{cands_per_sec:,} cand/s':>14}"
        )
        print(
            f"{'Occupancy Decay (2,000 check-ins)':<36} | {statistics.median(occ_lats):>9.2f} | "
            f"{percentile(occ_lats, 0.95):>9.2f} | {percentile(occ_lats, 0.99):>9.2f} | {f'{chks_per_sec:,} rec/s':>14}"
        )
        print("=" * 78)
    finally:
        server.should_exit = True
        thread.join(timeout=3.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
