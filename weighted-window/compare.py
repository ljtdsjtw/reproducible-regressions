"""Compare rolling population standard deviations. No global RNG or monkey patching."""
import argparse
import csv
import math
from pathlib import Path
from runpy import run_path

import numpy as np
import pandas as pd
import scipy
from scipy.signal.windows import exponential

here = Path(__file__).resolve().parent
compute = run_path(str(here / "rolling.py"))


def variants(data, width, ratio):
    # Relative weight of x[t-1] to x[t] is ratio. Normalization cancels.
    tau = 1 / math.log(ratio)
    kw = dict(center=0, tau=tau, sym=False)
    w = exponential(width, **kw)
    assert np.allclose(w[:-1]/w[1:], ratio, rtol=1e-12, atol=0.)
    rolling = pd.Series(data).rolling(width, min_periods=width, win_type="exponential")
    raw = rolling.std(ddof=0, **kw).to_numpy()[width-1:]
    fast = np.sqrt(list(compute["geometric_variance"](data,width,ratio=ratio))[width-1:])
    general = np.sqrt(list(compute["weighted_variance"](data,w))[width-1:])
    frames = np.lib.stride_tricks.sliding_window_view(data,width)
    center = np.average(frames, axis=1, weights=w)
    ref = np.sqrt(np.average((frames-center[:,None])**2,axis=1,weights=w))
    assert np.allclose(rolling.mean(**kw).to_numpy()[width-1:],center,rtol=2e-12,atol=2e-12)
    assert np.allclose(fast,ref,rtol=2e-12,atol=2e-12)
    assert np.allclose(general,ref,rtol=2e-12,atol=2e-12)
    return center, raw, fast, general, ref


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    print("pandas",pd.__version__,"numpy",np.__version__,"scipy",scipy.__version__)
    rows = []
    for ratio in [2.,0.5]:
        for k in range(7):
            data = np.array([0.]*(k+2)+[1.])
            measures = variants(data,3,ratio)
            mean, raw, fast, general, ref = (float(x[-1]) for x in measures)
            expected = math.sqrt(6 if ratio == 2 else 12)/7
            assert math.isclose(ref,expected,abs_tol=1e-14)
            rows.append((pd.__version__,ratio,k,mean,raw,ref,fast,general))
        group = rows[-7:]
        print("ratio",ratio,"prefix lengths 0..6, std:",*(f"{r[4]:.8f}" for r in group))
        print("Fixed tail / direct / two stacks:",f"{expected:.8f}",
              "different outputs:",sum(abs(r[4]-r[5])>1e-12 for r in group),"/ 7")
    if args.csv:
        with args.csv.open("w", encoding="utf-8",newline="") as f:
            out = csv.writer(f,lineterminator="\n")
            out.writerow(("version","ratio","prefix","mean","observed_std","expected_std","stream_std","direct_std"))
            out.writerows(rows)
    data = np.random.RandomState(42).normal(size=1200)
    _, raw, fast, general, ref = variants(data,220,2**(-1/25))
    assert math.isclose(raw[0],ref[0],rel_tol=2e-12)
    error = np.abs(raw-ref)
    print("220 points, 25-point half-life,",len(raw),"complete windows")
    print("Absolute error > 1e-10:",int(np.sum(error>1e-10)), "max:",f"{np.max(error):.8g}")
    print("Max absolute error, stream:",f"{np.max(np.abs(fast-ref)):.3g}",
          "direct:",f"{np.max(np.abs(general-ref)):.3g}")
    assert np.all(np.isfinite(raw))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    main()
