"""Compare two floating point calculations against the exact stored input."""
import argparse
import csv
from itertools import permutations
from pathlib import Path
import runpy
import sys

import numpy as np
import scipy
from scipy import stats

here = Path(__file__).resolve().parent
checks = runpy.run_path(str(here / "verify.py"))
KStats, independent = checks["KStats"], checks["independent"]
BASE = (0, 1, 2, 4, 8)
CASES = {
    **{f"shift-{s}": tuple(float(i+s) for i in BASE) for s in (0, 1000, 10**6, 2**30, 2**53)},
    "tiny": (-1., 1., 0., 2.**-60),
    "symmetric": tuple(2.**20 + i for i in (2**18, 1, -2**18, -1)),
}


def results():
    for name, sample in CASES.items():
        x = np.array(sample, dtype=np.float64)
        centered = x - x.mean()
        exact = KStats(x)
        k1, k2, k3, k4, v1, v2 = independent(sample)
        if (exact.kstat(1), exact.kstat(2), exact.kstat(3), exact.kstat(4),
                exact.kstatvar(1), exact.kstatvar(2)) != (k1, k2, k3, k4, v1, v2):
            raise AssertionError(name)
        # Each labeled order is included. At 2**53 some stored values coincide.
        raw, adjusted = [], []
        for order in permutations(sample):
            row = np.array(order, dtype=np.float64)
            raw.append(float(stats.kstat(row, n=3)))
            adjusted.append(float(stats.kstat(row - row.mean(), n=3)))
            if KStats(row).kstat(3) != k3:
                raise AssertionError((name, order))
        for metric, func, n, target in (("k2", stats.kstat, 2, k2),
                                        ("k3", stats.kstat, 3, k3),
                                        ("k4", stats.kstat, 4, k4),
                                        ("var-k1", stats.kstatvar, 1, v1),
                                        ("var-k2", stats.kstatvar, 2, v2)):
            rounded = float(target)
            record = dict(scipy=scipy.__version__, numpy=np.__version__, sample=name,
                          metric=metric, exact=str(target), nearest=rounded,
                          direct=float(func(x, n=n)), centered=float(func(centered, n=n)))
            if metric == "k3":
                record.update(orders=len(raw), direct_matches=raw.count(rounded),
                              centered_matches=adjusted.count(rounded),
                              direct_distinct=len(set(raw)), centered_distinct=len(set(adjusted)))
            yield record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", action="store_true", help="write all measures as CSV")
    args = parser.parse_args()
    rows = list(results())
    if args.csv:
        fields = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(sys.stdout, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        return
    print(f"SciPy {scipy.__version__}, NumPy {np.__version__}, binary64")
    print("sample    k3 direct    k3 centered    k3 reference    matching orders (direct, centered, total)")
    for row in rows:
        if row["metric"] == "k3":
            print("{sample}    {direct}    {centered}    {nearest}    "
                  "{direct_matches}, {centered_matches}, {orders}".format(**row))
    print("Floating point differences are observations. Exact checks must pass.")


if __name__ == "__main__":
    main()
