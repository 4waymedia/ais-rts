#!/usr/bin/env python3
"""AIS-RTS Load Test Benchmark — measures extraction and scope resolution performance.

Usage:
  python scripts/benchmark_load.py              # Run all benchmarks
  python scripts/benchmark_load.py --quick      # Quick 30s smoke test
  python scripts/benchmark_load.py --scopes 100 # Run 100 scope queries
"""

import argparse, json, subprocess, sys, time
from pathlib import Path
from typing import Dict, List

PROJECT_ROOT = Path(__file__).parent.parent
RESULTS_DIR = PROJECT_ROOT / "data" / "tracking" / "benchmarks"


def run_cmd(cmd: List[str], timeout: int = 300) -> Dict:
    """Run a command and return timing + success info."""
    start = time.time()
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        elapsed = round(time.time() - start, 2)
        return {"success": result.returncode == 0, "time_seconds": elapsed, "exit": result.returncode}
    except subprocess.TimeoutExpired:
        return {"success": False, "time_seconds": timeout, "exit": -1}
    except FileNotFoundError:
        return {"success": False, "time_seconds": 0, "exit": -2}


def benchmark_extraction(data_root: str) -> Dict:
    """Benchmark the full extraction pipeline."""
    print("\n📊 Benchmark: Full Extraction Pipeline")
    script = str(PROJECT_ROOT / "scripts" / "run_all_extractors.py")
    result = run_cmd([sys.executable, script, "--data-root", data_root])
    print(f"  Result: {'PASS' if result['success'] else 'FAIL'} in {result['time_seconds']}s")
    return result


def benchmark_incremental_extraction(data_root: str) -> Dict:
    """Benchmark incremental extraction (should be fast if no changes)."""
    print("\n📊 Benchmark: Incremental Extraction")
    script = str(PROJECT_ROOT / "scripts" / "run_all_extractors.py")
    result = run_cmd([sys.executable, script, "--data-root", data_root, "--incremental"])
    print(f"  Result: {'PASS' if result['success'] else 'FAIL'} in {result['time_seconds']}s")
    return result


def benchmark_graph_projection(data_root: str) -> Dict:
    """Benchmark Kùzu graph projection."""
    print("\n📊 Benchmark: Graph Projection")
    script = str(PROJECT_ROOT / "src" / "graph" / "kuzu_projection.py")
    result = run_cmd([sys.executable, script, "--data-root", data_root], timeout=120)
    print(f"  Result: {'PASS' if result['success'] else 'FAIL'} in {result['time_seconds']}s")
    return result


def benchmark_scope_resolution(count: int = 20) -> Dict:
    """Benchmark scope resolution queries against the graph."""
    print(f"\n📊 Benchmark: {count} Scope Resolutions")
    queries = [
        "refactor the auth layer",
        "add a new endpoint for user registration",
        "fix the config loading bug",
        "change the database connection pool",
        "update the API response format",
        "add logging to the pipeline",
        "optimize the symbol extraction",
        "fix the import resolution",
        "add a new classifier rule",
        "change the dashboard layout",
    ]
    cli = str(PROJECT_ROOT / "src" / "cli" / "main.py")
    db = str(PROJECT_ROOT / "data" / "graph" / "ais_rts.kuzudb")
    times = []
    passed = 0
    for i in range(count):
        query = queries[i % len(queries)]
        start = time.time()
        r = subprocess.run(
            [sys.executable, cli, "scope", query, "--db-path", db],
            capture_output=True, text=True, timeout=30,
        )
        elapsed = round(time.time() - start, 2)
        times.append(elapsed)
        if r.returncode == 0:
            passed += 1
        if i < 3 or i == count - 1:
            print(f"  Query {i+1}/{count}: '{query[:40]}...' → {elapsed}s {'✅' if r.returncode == 0 else '❌'}")
    avg = round(sum(times) / len(times), 2) if times else 0
    print(f"  Summary: {passed}/{count} passed, avg {avg}s, min {min(times)}s, max {max(times)}s")
    return {"success": passed == count, "count": count, "passed": passed, "avg_seconds": avg, "min_seconds": min(times), "max_seconds": max(times), "times": times}


def benchmark_health_check() -> Dict:
    """Benchmark health check endpoint."""
    print("\n📊 Benchmark: Health Check")
    start = time.time()
    try:
        from src.cli.deploy import get_health_data
        data = get_health_data()
        elapsed = round(time.time() - start, 2)
        print(f"  Status: {data['status']} in {elapsed}s")
        return {"success": True, "time_seconds": elapsed, "status": data["status"]}
    except Exception as e:
        elapsed = round(time.time() - start, 2)
        print(f"  Failed: {e} in {elapsed}s")
        return {"success": False, "time_seconds": elapsed}


def run_all(data_root: str = "data", quick: bool = False, scopes: int = 20) -> Dict:
    """Run all benchmarks and return a summary."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "data_root": data_root,
        "quick_mode": quick,
    }

    results["extraction"] = benchmark_extraction(data_root)
    if quick:
        results["incremental"] = {"skipped": True}
    else:
        results["incremental"] = benchmark_incremental_extraction(data_root)
    results["graph_projection"] = benchmark_graph_projection(data_root)
    results["scope_resolution"] = benchmark_scope_resolution(count=5 if quick else scopes)
    results["health_check"] = benchmark_health_check()

    # Summary
    passed = sum(1 for k, v in results.items() if isinstance(v, dict) and v.get("success"))
    total = sum(1 for k, v in results.items() if isinstance(v, dict) and "success" in v)
    results["summary"] = {"passed": passed, "total": total, "pass_rate": f"{passed}/{total}"}

    # Save
    out_path = RESULTS_DIR / f"benchmark_{time.strftime('%Y%m%d_%H%M%S')}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\n📁 Results saved to {out_path}")
    return results


def main():
    parser = argparse.ArgumentParser(description="AIS-RTS Load Test Benchmark")
    parser.add_argument("--data-root", default="data", help="Path to data directory")
    parser.add_argument("--quick", action="store_true", help="Quick 30s smoke test")
    parser.add_argument("--scopes", type=int, default=20, help="Number of scope queries (default: 20)")
    args = parser.parse_args()
    print("=" * 60)
    print("  AIS-RTS Load Test Benchmark")
    print(f"  Data root: {args.data_root}")
    print(f"  Mode: {'Quick' if args.quick else 'Full'}")
    print("=" * 60)
    results = run_all(args.data_root, args.quick, args.scopes)
    print(f"\n📊 Final: {results['summary']['pass_rate']} benchmarks passed")
    return 0 if results["summary"]["passed"] == results["summary"]["total"] else 1


if __name__ == "__main__":
    sys.exit(main())