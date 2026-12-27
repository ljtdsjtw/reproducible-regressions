"""Run all local regression cases, or a named subset. Never installs dependencies."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
PY = [sys.executable, "-I", "-B"]
CASES = {
    "weighted-window": [PY+["verify.py"], PY+["compare.py"]],
    "exact-kstats": [PY+["verify.py"], PY+["compare.py"]],
    "grouped-permutation": [PY+["grouped.py"], PY+["grouped_fix.py"]],
    "sparse-labels": [PY+["verify.py"]],
    "negative-binomial": [PY+["verify.py"]],
    "integer-median": [PY+["verify.py"]],
    "list-sum": [PY+["verify.py"]],
    "legend-order": [["Rscript", "--vanilla", "verify.R"]],
    "root-lookup": [["node", "verify.cjs"]],
}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="*", help=", ".join(CASES))
    args=parser.parse_args()
    selected = args.cases or list(CASES)
    for name in selected:
        if name not in CASES:
            parser.error(f"Unknown case {name}")
    with tempfile.TemporaryDirectory() as temp:
        env=dict(os.environ, HOME=temp, TMPDIR=temp, JOBLIB_TEMP_FOLDER=temp, MPLCONFIGDIR=temp,
                 OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                 VECLIB_MAXIMUM_THREADS="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        for name in selected:
            print(f"\n== {name} ==", flush=True)
            for cmd in CASES[name]:
                subprocess.run(cmd,env=env,cwd=ROOT/name,check=True)
            print(f"PASS {name}", flush=True)
        print(f"\nPassed {len(selected)} cases.")

if __name__=="__main__":
    main()
