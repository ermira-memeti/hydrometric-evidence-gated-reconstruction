#!/usr/bin/env python3
"""Run preserved acquisition code in a new directory; default is plan-only.

Current API values may differ from archived revisions. New downloads are never
used by reproduce.py, which verifies and evaluates the published archived bytes.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys


def main():
    repo = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("19", "20"))
    parser.add_argument("--output", type=Path, required=True, help="New/empty acquisition directory")
    parser.add_argument("--execute", action="store_true", help="Actually fetch data; otherwise print the request plan")
    args = parser.parse_args()
    out = args.output.resolve()
    if out == repo or repo.is_relative_to(out):
        raise SystemExit("Choose a new directory, not the repository or its parent.")
    if out.exists() and any(out.iterdir()):
        raise SystemExit("Output directory is not empty.")
    out.mkdir(parents=True, exist_ok=True)
    name = f"download_phase{args.phase}.py"
    shutil.copy2(repo / "historical" / "acquisition" / name, out / name)
    cmd = [sys.executable, str(out / name)]
    if args.phase == "20":
        data = repo / "analysis" / "phase20_output"
        for item in ("FROZEN_CONFIG.json", "PROTOCOL_FROZEN.md"):
            shutil.copy2(data / item, out / item)
        shutil.copytree(data / "frozen_inputs", out / "frozen_inputs",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    else:
        # Same request dates as the original Phase19 request plan.
        cmd += ["--today", "2026-11-06"]
    if not args.execute:
        cmd.append("--plan")
    raise SystemExit(subprocess.call(cmd, cwd=out))


if __name__ == "__main__":
    main()
