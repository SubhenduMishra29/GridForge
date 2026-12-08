"""Reproducible synthetic workload benchmark for the SLD object-snap broad phase.

Run from the repository root in the GridForge Python 3.12 environment:
    python tools/benchmarks/benchmark_sld_spatial_snap.py --sizes 1000 5000 10000 50000

This measures the canonical SnapSystem against a full-registry scan using the
same BusItem geometry, narrow-phase resolver, scene, and query positions. It is
a controlled synthetic baseline, not a substitute for a representative
industrial project fixture or full-canvas frame-time profiling.
"""
from __future__ import annotations

import argparse
import json
import platform
import random
import statistics
import sys
from time import perf_counter
from typing import Any

from ui.core.qt import QApplication, QGraphicsScene, QPointF
from ui.core.snap_system import SnapSystem
from ui.items.bus_item import BusItem


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = max(0, min(len(ordered) - 1, int((len(ordered) * fraction + 0.999999)) - 1))
    return ordered[index]


def _rss_bytes() -> int | None:
    """Return process RSS where a standard optional provider is installed."""
    try:
        import psutil  # type: ignore[import-not-found]
        return int(psutil.Process().memory_info().rss)
    except (ImportError, OSError):
        return None


def _build_workload(count: int, scene: QGraphicsScene, snap: SnapSystem) -> list[QPointF]:
    """Create deterministic, spatially separated Bus candidates and query points."""
    query_points: list[QPointF] = []
    columns = 250
    for index in range(count):
        x = float((index % columns) * 320)
        y = float((index // columns) * 220)
        item = BusItem(
            object_id=f"BENCH-BUS-{index:06d}",
            position=QPointF(x, y),
            attachment_count=2,
        )
        scene.addItem(item)
        snap.register_item(item)
        if index % max(1, count // 200) == 0 and len(query_points) < 200:
            anchor = item.attachment_position("attachment-0")
            query_points.append(QPointF(anchor.x() + 2.0, anchor.y() + 1.0))
    return query_points


def _run_queries(snap: SnapSystem, points: list[QPointF]) -> tuple[list[float], list[int], list[tuple[Any, ...]]]:
    durations: list[float] = []
    candidates: list[int] = []
    identities: list[tuple[Any, ...]] = []
    for point in points:
        started = perf_counter()
        result = snap.snap(point, allow_grid=False, allow_object=True)
        durations.append((perf_counter() - started) * 1000.0)
        metrics = snap.last_snap_metrics
        candidates.append(int(metrics.get("visible_candidate_count", 0)))
        identities.append((
            getattr(result, "object_id", None),
            getattr(result, "attachment_id", None),
            round(float(result.position.x()), 6),
            round(float(result.position.y()), 6),
        ))
    return durations, candidates, identities


def _benchmark_size(count: int, app: QApplication, query_count: int, seed: int) -> dict[str, Any]:
    del app  # Keep the QApplication alive for the full QGraphicsScene workload.
    scene = QGraphicsScene()
    snap = SnapSystem(scene=scene, tolerance=10.0)
    rss_before = _rss_bytes()
    build_started = perf_counter()
    points = _build_workload(count, scene, snap)
    build_seconds = perf_counter() - build_started
    if not points:
        raise RuntimeError("The workload did not produce any query points.")

    rng = random.Random(seed + count)
    if len(points) > query_count:
        points = rng.sample(points, query_count)
    elif len(points) < query_count:
        original_points = tuple(points)
        points.extend(
            original_points[index % len(original_points)]
            for index in range(query_count - len(points))
        )

    # Warm both paths before collecting timings to reduce one-time Qt/Python
    # initialization effects. Warm-up results are intentionally not reported.
    warmup_points = points[: min(5, len(points))]
    _run_queries(snap, warmup_points)

    # Indexed path: the production broad-phase and exact narrow-phase.
    indexed_ms, indexed_candidates, indexed_results = _run_queries(snap, points)

    # Full-scan reference: only candidate discovery is replaced. The same
    # registered objects and exact production narrow-phase remain in use.
    original = snap._candidate_items_for_snap

    def full_scan(
        _self: SnapSystem,
        _scene_pos: Any,
        *,
        allow_item_hit: bool = False,
        tolerance: float | None = None,
    ) -> tuple[Any, ...]:
        del allow_item_hit, tolerance
        registered = tuple(_self._registered_items.values())
        _self._last_candidate_query_metrics = {
            "query_mode": "benchmark_full_scan",
            "registered_item_count": len(registered),
            "indexed_item_count": len(_self._spatial_indexed_keys),
            "broad_phase_candidate_count": len(registered),
            "visible_candidate_count": len(registered),
            "unindexed_fallback_count": 0,
            "evaluated_terminal_count": 0,
        }
        return registered

    snap._candidate_items_for_snap = full_scan.__get__(snap, SnapSystem)  # type: ignore[method-assign]
    try:
        _run_queries(snap, warmup_points)
        full_ms, full_candidates, full_results = _run_queries(snap, points)
    finally:
        snap._candidate_items_for_snap = original  # type: ignore[method-assign]

    if indexed_results != full_results:
        mismatches = sum(left != right for left, right in zip(indexed_results, full_results))
        raise AssertionError(
            f"Indexed/full-scan result mismatch for {mismatches} of {len(points)} queries at {count} items."
        )

    rss_after = _rss_bytes()
    result = {
        "item_count": count,
        "query_count": len(points),
        "build_seconds": round(build_seconds, 6),
        "indexed": {
            "p50_ms": round(statistics.median(indexed_ms), 6),
            "p95_ms": round(_percentile(indexed_ms, 0.95), 6),
            "max_ms": round(max(indexed_ms, default=0.0), 6),
            "mean_candidates": round(statistics.mean(indexed_candidates), 3),
        },
        "full_scan": {
            "p50_ms": round(statistics.median(full_ms), 6),
            "p95_ms": round(_percentile(full_ms, 0.95), 6),
            "max_ms": round(max(full_ms, default=0.0), 6),
            "mean_candidates": round(statistics.mean(full_candidates), 3),
        },
        "candidate_reduction_percent": round(
            100.0 * (1.0 - statistics.mean(indexed_candidates) / max(1, statistics.mean(full_candidates))),
            3,
        ),
        "result_equivalence": True,
        "rss_before_bytes": rss_before,
        "rss_after_bytes": rss_after,
        "rss_delta_bytes": (
            rss_after - rss_before
            if rss_before is not None and rss_after is not None
            else None
        ),
    }
    snap.dispose()
    scene.clear()
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[1000, 5000, 10000, 50000])
    parser.add_argument("--queries", type=int, default=200)
    parser.add_argument("--seed", type=int, default=834)
    parser.add_argument("--output", default="", help="Optional JSON output path.")
    args = parser.parse_args()
    if args.queries < 1 or any(size < 1 for size in args.sizes):
        parser.error("sizes and queries must be positive integers")

    app = QApplication.instance() or QApplication(sys.argv[:1])
    try:
        import PySide6
        pyside_version = PySide6.__version__
    except (ImportError, AttributeError):
        pyside_version = "unknown"

    report = {
        "benchmark": "GridForge SLD SnapSystem indexed-vs-full-scan",
        "classification": "synthetic BusItem workload; not an industrial project fixture",
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "processor": platform.processor() or "unknown",
            "logical_cpu_count": __import__("os").cpu_count(),
            "pyside6_version": pyside_version,
            "qt_platform_plugin": __import__("os").environ.get("QT_QPA_PLATFORM", "default"),
            "scene_index_method": "QGraphicsScene default (unchanged)",
            "device_pixel_ratio": "not applicable to scene-only snap microbenchmark",
            "zoom": "not applicable to scene-only snap microbenchmark",
        },
        "configuration": {
            "sizes": args.sizes,
            "queries_per_size": args.queries,
            "seed": args.seed,
            "snap_tolerance_scene_units": 10.0,
        },
        "results": [],
    }
    for count in args.sizes:
        report["results"].append(_benchmark_size(count, app, args.queries, args.seed))

    rendered = json.dumps(report, indent=2)
    print(rendered)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as stream:
            stream.write(rendered + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
