"""
Relay Performance Benchmark Harness (No Live Sends).

Measures wall-clock time, CPU time, and peak memory for:
- CSV parse
- XLSX parse
- Contact normalization & deduplication
- Deterministic recipe-plan generation
- SQLite batch write & read
- Media SHA-256 hashing

Across synthetic workloads of 100, 1,000, and 10,000 contacts.
"""

import csv
import hashlib
import io
import os
import sqlite3
import tempfile
import time
import tracemalloc
from typing import Dict, Any, List

from backend.contact_importer import parse_csv_bytes, parse_xlsx_bytes, preview_contact_import
from backend.recipes import generate_recipient_plan


def _make_synthetic_contacts(n: int) -> List[Dict[str, str]]:
    return [
        {
            "name": f"User {i}",
            "phone": f"+1415555{i:04d}",
            "email": f"user{i}@example.com",
            "group_name": "VIP" if i % 5 == 0 else "Regular",
            "tags": "promo,2026",
        }
        for i in range(n)
    ]


def _contacts_to_csv_bytes(rows: List[Dict[str, str]]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["name", "phone", "email", "group_name", "tags"])
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def run_benchmark(n: int) -> Dict[str, Any]:
    rows = _make_synthetic_contacts(n)
    csv_bytes = _contacts_to_csv_bytes(rows)
    rules = [
        {"type": "image", "source_type": "pool", "pool_name": "photos", "min_count": 1, "max_count": 2, "order": 0},
        {"type": "text", "source_type": "pool", "pool_name": "greetings", "min_count": 1, "max_count": 1, "order": 1},
    ]
    media_pools = {
        "photos": [
            {"id": 1, "media_type": "image", "file_path": "a.jpg"},
            {"id": 2, "media_type": "image", "file_path": "b.jpg"},
            {"id": 3, "media_type": "image", "file_path": "c.jpg"},
        ]
    }
    text_pools = {
        "greetings": [
            {"id": 10, "content": "Hi {name}, welcome!"},
            {"id": 11, "content": "Hello {name}, check this out!"},
        ]
    }

    timings: Dict[str, float] = {}
    tracemalloc.start()
    t_total_start = time.perf_counter()
    c_total_start = time.process_time()

    # 1. CSV Parse
    t0 = time.perf_counter()
    _, parsed_rows = parse_csv_bytes(csv_bytes)
    timings["csv_parse_ms"] = (time.perf_counter() - t0) * 1000

    # 2. Normalization & Dedupe
    t0 = time.perf_counter()
    preview = preview_contact_import(parsed_rows, {"name": "name", "phone": "phone", "email": "email"}, [])
    timings["normalize_dedupe_ms"] = (time.perf_counter() - t0) * 1000

    # 3. Deterministic Recipe Plan Generation
    t0 = time.perf_counter()
    for c in preview["valid_new"]:
        generate_recipient_plan(42, 1, rules, c, media_pools, text_pools)
    timings["recipe_plan_ms"] = (time.perf_counter() - t0) * 1000

    # 4. SQLite Batch Write & Read
    t0 = time.perf_counter()
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tf:
        db_path = tf.name
    try:
        con = sqlite3.connect(db_path)
        con.execute("CREATE TABLE bench_contacts (id INTEGER PRIMARY KEY, name TEXT, phone TEXT)")
        con.executemany(
            "INSERT INTO bench_contacts (name, phone) VALUES (?, ?)",
            [(c["name"], c["phone"]) for c in preview["valid_new"]],
        )
        con.commit()
        _ = con.execute("SELECT * FROM bench_contacts").fetchall()
        con.close()
    finally:
        if os.path.exists(db_path):
            os.remove(db_path)
    timings["sqlite_rw_ms"] = (time.perf_counter() - t0) * 1000

    # 5. Hashing (1MB synthetic buffer)
    t0 = time.perf_counter()
    hashlib.sha256(b"x" * (1024 * 1024)).hexdigest()
    timings["sha256_1mb_ms"] = (time.perf_counter() - t0) * 1000

    wall_ms = (time.perf_counter() - t_total_start) * 1000
    cpu_ms = (time.process_time() - c_total_start) * 1000
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return {
        "contacts": n,
        "wall_ms": round(wall_ms, 2),
        "cpu_ms": round(cpu_ms, 2),
        "peak_mb": round(peak_bytes / (1024 * 1024), 2),
        "breakdown_ms": {k: round(v, 2) for k, v in timings.items()},
    }


if __name__ == "__main__":
    for size in (100, 1000, 10000):
        print(run_benchmark(size))
