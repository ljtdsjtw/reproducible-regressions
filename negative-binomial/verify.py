"""Exercise the reviewed public prediction path on generated counts. No fitting or IO outside this folder."""

import hashlib
import re
import sys
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np
import pytest
import scipy
import statsmodels
from numpy.testing import assert_allclose
from scipy import stats
from scipy.stats import nbinom
from statsmodels.discrete.discrete_model import NegativeBinomial as Host


def reviewed(name, sha):
    data = Path(__file__).with_name(name).read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"Review changed source before execution: {name}")
    return data.decode()


def sources():
    base = reviewed(
        "methods.py.txt",
        "ad189179c70928d673276948558fa25122b6e97e56ddf37a2377728ec0ede008",
    )
    patch = reviewed(
        "12531.patch",
        "babb1aa0bd56ef795e946e9cfcb706d180f650f5d5d6ef1cebc456614cb91530",
    )
    code, tests = patch.split("\ndiff --git ", 1)
    fixed = base
    for hunk in re.split(r"^@@.*\n", code, flags=re.M)[1:]:
        lines = hunk.splitlines(keepends=True)
        if "@Appender" in hunk:
            lines = lines[
                next(i for i, s in enumerate(lines) if "def get_distribution" in s) :
            ]
        old = "".join(line[1:] for line in lines if line[0] in " -").rstrip()
        new = "".join(line[1:] for line in lines if line[0] in " +").rstrip()
        assert fixed.count(old) == 1
        fixed = fixed.replace(old, new)
    test = "".join(
        s[1:]
        for s in tests.splitlines(True)
        if s.startswith("+") and not s.startswith("+++")
    )
    # These two substitutions exactly recover the checked v0.15.0 method bodies.
    release = base.replace(
        "else:  # nb1", 'elif self.loglike_method == "nb1":'
    ).replace(
        "            if params[-1] == 0:\n                # the Poisson limit\n"
        "                return stats.poisson(mu)\n",
        "",
    )
    return {"v0.15.0": release, "main": base, "patched": fixed}, test


def reference(method, mu, alpha, count):
    """Independent high-precision P(0) and adjacent-probability recurrence."""
    with localcontext() as ctx:
        ctx.prec = 100
        mean, a = Decimal(str(mu)), Decimal(str(alpha))
        size = (mean if method == "nb1" else Decimal(1)) / a
        p = size / (size + mean)
        values = [ctx.exp(size * ctx.ln(p))]
        for k in range(count - 1):
            values.append(values[-1] * (size + k) / (k + 1) * (1 - p))
        return np.array(values, dtype=float)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    print(
        sys.version.split()[0],
        statsmodels.__version__,
        np.__version__,
        scipy.__version__,
    )
    # Fixed parameter at the precision of the public example avoids dependence
    # on optimizer, CPU and library-version differences.
    alpha = 5.23264540e-45
    params = np.array([np.log(0.61), alpha])
    counts = np.repeat(np.arange(5), [109, 65, 22, 3, 1])
    x = np.ones((counts.size, 1))
    versions, test = sources()
    for label, source in versions.items():
        scope = {
            "Host": Host,
            "np": np,
            "stats": stats,
            "nbinom": nbinom,
            "pytest": pytest,
            "assert_allclose": assert_allclose,
        }
        exec(compile(source + "\n" + test, label, "exec"), scope)
        model_type = scope["NegativeBinomial"]
        for method in ("nb1", "nb2"):
            mod = model_type(counts, x, loglike_method=method)
            actual = mod.predict(params, which="prob")
            expected = reference(method, 0.61, alpha, 5)
            print(label, method, actual[0])
            try:
                scope["test_negative_binomial_prob_tiny_dispersion"](method)
            except AssertionError:
                assert label != "patched"
                assert_allclose(actual[0], [1, 0, 0, 0, 0], rtol=1e-14, atol=0)
            else:
                assert label == "patched"
                assert_allclose(actual, np.tile(expected, (200, 1)), rtol=1e-13)
                for dispersion in (alpha, 0.25):
                    exposure = np.array([1.0, 2.0, 5.0])
                    pred = mod.predict(
                        [params[0], dispersion],
                        which="prob",
                        exog=np.ones((3, 1)),
                        exposure=exposure,
                        y_values=[0, 2, 1, 4],
                    )
                    oracle = np.array(
                        [reference(method, 0.61 * e, dispersion, 5) for e in exposure]
                    )
                    assert_allclose(pred, oracle[:, [0, 2, 1, 4]], rtol=1e-13)
                at_zero = mod.predict([params[0], 0.0], which="prob")
                assert_allclose(at_zero[0], expected, rtol=1e-13)
                print("max abs error", np.max(np.abs(actual[0] - expected)))
        if label == "patched":
            geo = model_type(counts, x, loglike_method="geometric")
            assert_allclose(geo.predict(params[:1], which="prob")[0, 0], 1 / 1.61)
            # A single tiny mean must not turn a visibly overdispersed second row into Poisson.
            mixed = model_type([0, 1], np.ones((2, 1)))
            frozen = mixed.get_distribution([0.0, 0.5], exposure=np.array([1e-20, 2.0]))
            assert_allclose(frozen.var()[1], 4.0)
            assert_allclose(frozen.pmf(0)[1], 0.25)
    print("Regression and controls passed")


if __name__ == "__main__":
    main()
