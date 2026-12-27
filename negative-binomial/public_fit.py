"""Reproduce a public intercept-only count example without private input."""
import sys
from decimal import Decimal, localcontext
import numpy as np
import scipy
import statsmodels.api as sm
from statsmodels.discrete.discrete_model import NegativeBinomial
from statsmodels import __version__, __file__
from pathlib import Path

assert Path(__file__).resolve().is_relative_to(Path.cwd())
print("python", sys.version.split()[0], "numpy", np.__version__, "scipy", scipy.__version__, "build", __version__)
np.set_printoptions(precision=11)
y = np.repeat(np.arange(5), [109, 65, 22, 3, 1])
x = np.ones((200, 1))
print("nonzero", np.count_nonzero(y), "of", len(y), "mean", y.mean())
for solver in ("powell", "bfgs"):
    result = sm.NegativeBinomial(y, x).fit(method=solver, disp=False)
    probs = result.predict(which="prob")[0]
    print(solver, "fit", result.params, "P(0..4)", probs)
with localcontext() as context:
    context.prec = 100
    mu = Decimal("0.61")
    alpha = Decimal("5.23264540e-45")
    n = 1 / alpha
    truth = (-(1 + mu / n).ln() * n).exp()
    print("100-digit decimal P(zero) for nb2 rounded to 16 places:", round(truth, 16))
for method in ["nb1", "nb2"]:
    model = NegativeBinomial(y, x, loglike_method=method)
    for dispersion in (0.0, float(alpha), 0.25):
        params = np.array([np.log(float(mu)), dispersion])
        frozen = model.get_distribution(params)
        probs = model.predict(params, which="prob")[0]
        print(method, dispersion, "mean", frozen.mean()[0], "var", frozen.var()[0], "P(0..4)", probs)
        if sys.argv[-1] == "fixed":
            if dispersion == float(alpha):
                np.testing.assert_allclose(probs[0], float(truth), rtol=1e-13)
            np.testing.assert_allclose(frozen.mean(), float(mu), atol=1e-13)
            np.testing.assert_allclose(frozen.var(), float(mu) + dispersion * float(mu)**(1 if method=="nb1" else 2), rtol=1e-13)
