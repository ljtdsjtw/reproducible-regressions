"""Does passing groups via metadata routing keep permutations within each block?
All labels are synthetic. The constant-group case is an invariant check only.
"""
import os
import tempfile
import sys
from pathlib import Path
import warnings
if len(sys.argv) == 2:
    sys.path.insert(0, str(Path(sys.argv[1]).resolve(strict=True)))
import numpy as np
import sklearn
from sklearn import config_context
from sklearn.model_selection import GroupKFold, permutation_test_score
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import accuracy_score
from sklearn.base import clone

SEED = 421
N = 39
# Balanced groups with three folds. Features stay fixed as labels are shuffled.
groups = np.repeat(np.arange(12),6)
offsets = np.tile(np.arange(6),12)
x = np.column_stack([groups%2 + 0.01*offsets, offsets])
model = DecisionTreeClassifier(max_depth=1,random_state=2)
folds = list(GroupKFold(n_splits=3).split(x,groups%2,groups=groups))
for tr,te in folds:
    assert not set(groups[tr]).intersection(groups[te])

def oracle(y, blocked):
    def score(v):
        return np.mean([accuracy_score(v[test],clone(model).fit(x[train],v[train]).predict(x[test]))
                        for train,test in folds])
    baseline = score(y)
    rng = np.random.RandomState(SEED)
    distribution = []
    for _ in range(N):
        if blocked:
            v = np.empty_like(y)
            for team in range(12):
                idx = np.flatnonzero(groups==team)
                v[idx] = rng.permutation(y[idx])
                assert np.array_equal(np.sort(v[idx]),np.sort(y[idx]))
        else:
            v = rng.permutation(y)
        distribution.append(score(v))
    values = np.array(distribution)
    return baseline, values, (1+np.count_nonzero(values >= baseline))/(N+1)

def actual(y, route):
    args = {"params":{"groups":groups}} if route else {"groups":groups}
    with config_context(enable_metadata_routing=route), warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = permutation_test_score(model,x,y,cv=GroupKFold(n_splits=3),scoring="accuracy",
                                        random_state=SEED,n_permutations=N,n_jobs=1,**args)
    return result, len(caught)

def run():
    print("sklearn",sklearn.__version__,"seed",SEED,"n",N)
    for label,y in [("constant",groups%2),("mixed",(groups%2) ^ (offsets==2))]:
        blocked = oracle(y,True)
        pooled = oracle(y,False)
        if label=="constant":
            assert np.all(blocked[1]==blocked[0]) and blocked[2]==1
        for route in (False,True):
            value,n=actual(y,route)
            a,b,c = value
            ok = np.array_equal(b,blocked[1])
            global_match = np.array_equal(b,pooled[1])
            assert a==blocked[0] and ok!=global_match
            assert c==(blocked if ok else pooled)[2]
            if not route:
                assert ok
            print(f"{label} routing={route} observed={a:.6f} null_mean={np.mean(b):.6f} p={c:.4f}"
                  f" blocked={ok} pooled={global_match} warnings={n}")

if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    with tempfile.TemporaryDirectory() as temp:
        os.environ["JOBLIB_TEMP_FOLDER"]=temp
        run()
