"""Run the whole project in order.

python run_pipeline.py               ETL, metrics, advanced analytics, SQL results, web dashboard
python run_pipeline.py --live        also fetch live NAVs from mfapi.in first
python run_pipeline.py --notebooks   also re-execute the five notebooks
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def step(name: str, *cmd: str, required: bool = True) -> None:
    """Run one step; stop the pipeline if a required step fails."""
    start = time.time()
    print(f"\n>>> {name}", flush=True)
    code = subprocess.run([sys.executable, *cmd], cwd=ROOT).returncode
    if code and required:
        sys.exit(f"Pipeline stopped: '{name}' failed (exit code {code})")
    print(f"<<< {name}: {'done' if not code else 'skipped, it failed'} in {time.time() - start:.1f}s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--notebooks", action="store_true")
    args = ap.parse_args()
    if args.live:
        step("Live NAV fetch", "scripts/live_nav_fetch.py", required=False)
    step("ETL", "scripts/etl_pipeline.py")
    step("Performance metrics", "scripts/compute_metrics.py")
    step("Advanced analytics", "scripts/advanced_analytics.py")
    if args.live:
        step("Real NAV check", "scripts/real_nav_check.py", required=False)
    step("SQL queries", "scripts/run_queries.py")
    step("Web dashboard", "dashboard/build_web_dashboard.py")
    if args.notebooks:
        for nb in sorted((ROOT / "notebooks").glob("0*.ipynb")):
            step(nb.name, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace", str(nb))
    print("\nPipeline complete.")


if __name__ == "__main__":
    main()
