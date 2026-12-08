from __future__ import annotations

"""Reproducible 2D SLD snap-index benchmark.

Run from the repository root with the GridForge Python environment:
    python scripts/benchmark_sld_snap_spatial_index.py

The benchmark compares the production uniform-grid snap path with an
independent full registry scan using the same BusItem terminal candidates.
It records exact target agreement, latency distributions, candidate counts,
construction time, process RSS and the viewport/DPR/zoom used for the run.
"""

import argparse
import ctypes
import json
import math
import os
import platform
import statistics
import sys
import time
import tracemalloc
from ctypes import wintypes

from ui.core.qt import QApplication, QGraphicsScene, QGraphicsView, QPointF, QRectF, QTransform, qVersion
from ui.core.snap_system import SnapSystem
from ui.items.bus_item import BusItem


def _process_memory_bytes() -> tuple[int | None, int | None]:
    """Return current and peak process working-set/RSS bytes without dependencies."""
    if os.name == "nt":
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        process = ctypes.windll.kernel32.GetCurrentProcess()
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            process, ctypes.byref(counters), counters.cb
        )
        if not ok:
            return None, None
        return int(counters.WorkingSetSize), int(counters.PeakWorkingSetSize)
    try:
        import resource

        peak = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        peak_bytes = peak if sys.platform == "darwin" else peak * 1024
        return None, peak_bytes
    except (ImportError, AttributeError, OSError):
        return None, None


def _percentiles(samples_ms: list[float]) -> dict[str, float]:
    values = sorted(samples_ms)
    if not values:
        return {"p50_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}

    def at(fraction: float) -> float:
        index = max(0, min(len(values) - 1, math.ceil(fraction * len(values)) - 1))
        return values[index]

    return {"p50_ms": at(0.50), "p95_ms": at(0.95), "max_ms": values[-1]}


def _full_scan_reference(snap: SnapSystem, point: QPointF) -> tuple[str | None, float | None]:
    """Resolve the nearest Bus attachment using the registered full-scan reference."""
    best: tuple[float, int, str] | None = None
    order = 0
    for item in snap.registered_items:
        if not snap._is_effectively_visible(item):
            continue
        for candidate in snap._get_item_snap_points(item):
            position, object_id, *_ = snap._normalize_candidate(candidate, item)
            distance = snap._distance(point, position)
            if distance <= snap.tolerance:
                candidate_result = (distance, order, str(object_id))
                if best is None or candidate_result[:2] < best[:2]:
                    best = candidate_result
            order += 1
    return (best[2], best[0]) if best is not None else (None, None)


def _run_workload(count: int, query_count: int, zoom: float) -> dict[str, object]:
    scene = QGraphicsScene()
    view = QGraphicsView(scene)
    view.setFixedSize(1280, 800)
    view.setSceneRect(QRectF(-1000.0, -1000.0, 100000.0, 100000.0))
    view.setTransform(QTransform.fromScale(zoom, zoom))

    snap = SnapSystem(scene=scene, tolerance=10.0)
    columns = math.ceil(math.sqrt(count))
    buses: list[BusItem] = []
    tracemalloc.start()
    rss_before, _peak_before = _process_memory_bytes()
    build_started = time.perf_counter()
    for index in range(count):
        column = index % columns
        row = index // columns
        x, y = float(column * 180), float(row * 180)
        bus = BusItem(
            object_id=f"BUS-{index + 1:06d}",
            position=QPointF(x, y),
            start=QPointF(-20.0, 0.0),
            end=QPointF(20.0, 0.0),
            attachment_count=2,
        )
        scene.addItem(bus)
        snap.register_item(bus)
        buses.append(bus)
    build_ms = (time.perf_counter() - build_started) * 1000.0
    _current_heap, peak_heap = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # Warm the Qt and Python call paths before collecting latency samples.
    for warmup_index in range(min(5, query_count)):
        warmup_target = buses[(warmup_index * 997) % count]
        snap.snap(
            warmup_target.attachment_position("attachment-0"),
            allow_grid=False,
            allow_object=True,
            intent="PLACE",
        )

    indexed_ms: list[float] = []
    full_scan_ms: list[float] = []
    candidate_counts: list[int] = []
    mismatches = 0
    for query_index in range(query_count):
        target_index = (query_index * 997) % count
        target = buses[target_index]
        point = target.attachment_position("attachment-0")

        started = time.perf_counter()
        indexed_result = snap.snap(
            point,
            allow_grid=False,
            allow_object=True,
            intent="PLACE",
        )
        indexed_ms.append((time.perf_counter() - started) * 1000.0)
        metrics = snap.last_snap_metrics
        candidate_counts.append(int(metrics.get("visible_candidate_count", 0)))

        started = time.perf_counter()
        reference_id, reference_distance = _full_scan_reference(snap, point)
        full_scan_ms.append((time.perf_counter() - started) * 1000.0)
        if (
            indexed_result is None
            or str(indexed_result.object_id) != reference_id
            or reference_distance is None
            or abs(float(indexed_result.distance) - reference_distance) > 1e-9
        ):
            mismatches += 1

    rss_after, rss_peak = _process_memory_bytes()
    result = {
        "item_count": count,
        "query_count": query_count,
        "build_and_register_ms": round(build_ms, 3),
        "indexed_snap": _percentiles(indexed_ms),
        "full_scan_reference": _percentiles(full_scan_ms),
        "mean_visible_candidates": round(statistics.fmean(candidate_counts), 3),
        "mean_candidate_reduction_pct": round(
            100.0 * (1.0 - statistics.fmean(candidate_counts) / count), 3
        ),
        "result_mismatches": mismatches,
        "python_heap_peak_mib": round(peak_heap / (1024.0 * 1024.0), 3),
        "process_rss_before_mib": (
            round(rss_before / (1024.0 * 1024.0), 3) if rss_before is not None else None
        ),
        "process_rss_after_mib": (
            round(rss_after / (1024.0 * 1024.0), 3) if rss_after is not None else None
        ),
        "process_rss_peak_mib": (
            round(rss_peak / (1024.0 * 1024.0), 3) if rss_peak is not None else None
        ),
        "viewport_px": [1280, 800],
        "device_pixel_ratio": round(float(view.viewport().devicePixelRatioF()), 3),
        "zoom": zoom,
        "scene_index_method": str(scene.itemIndexMethod()),
    }

    snap.dispose()
    scene.clear()
    view.close()
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark GridForge 2D SLD snap indexing.")
    parser.add_argument("--counts", default="1000,5000,10000,50000")
    parser.add_argument("--queries", type=int, default=50)
    parser.add_argument("--zoom", type=float, default=1.0)
    args = parser.parse_args()
    counts = tuple(int(value.strip()) for value in args.counts.split(",") if value.strip())
    if not counts or any(value < 1 for value in counts):
        parser.error("--counts must contain positive comma-separated item counts.")
    if args.queries < 1 or not math.isfinite(args.zoom) or args.zoom <= 0.0:
        parser.error("--queries and --zoom must be positive.")

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    _ = app
    report = {
        "environment": {
            "platform": platform.platform(),
            "processor": platform.processor() or "not reported",
            "python": sys.version.split()[0],
            "qt_runtime": qVersion(),
            "qt_platform_plugin": os.environ.get("QT_QPA_PLATFORM", "default"),
        },
        "method": (
            "Indexed production SnapSystem.snap compared with a deterministic "
            "full registry scan of the same BusItem attachment candidates. "
            "This is a snap microbenchmark, not a full SLD render benchmark."
        ),
        "memory_note": (
            "Python heap peak is per workload. Process RSS peak is a process-lifetime "
            "high-water mark and is cumulative across workloads in this invocation; "
            "run one item count per process for an isolated peak-RSS measurement."
        ),
        "workloads": [
            _run_workload(count, args.queries, args.zoom) for count in counts
        ],
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if all(
        workload["result_mismatches"] == 0 for workload in report["workloads"]
    ) else 2


if __name__ == "__main__":
    raise SystemExit(main())
