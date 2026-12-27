"""Narrow in-memory experiment for grouped permutation tests on the two recorded versions."""
import inspect
from pathlib import Path
import sys
import warnings
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grouped as study
import numpy as np
from sklearn.model_selection import _validation as implementation
from sklearn import config_context

def trial_function():
    # The test imports the exact installed function once. The module and site-packages stay unchanged.
    original = inspect.getsource(implementation.permutation_test_score)
    text = original
    warning = ""
    marker = "    if groups is not None and _y_constant_within_groups(y, groups):"
    if marker in text:
        i = text.index(marker)
        j = text.index("    if _routing_enabled():", i)
        warning = text[i:j]
        text = text[:i]+text[j:]
    old = "    # We clone the estimator to make sure that all the folds are"
    assert text.count(old)==1
    new = '''    if _routing_enabled():
        groups = routed_params.splitter.split.get("groups")

''' + warning
    text = text.replace(old,new+old)
    namespace = dict(vars(implementation))
    exec(compile(text,"<isolated permutation test>","exec"),namespace)
    return namespace["permutation_test_score"]

def test():
    assert study.sklearn.__version__ in {"1.7.2", "1.10.0"}
    candidate=trial_function()
    print(study.sklearn.__version__)
    for name,y in (("constant",study.groups % 2),("mixed",(study.groups % 2) ^ (study.offsets==2))):
        target = study.oracle(y,True)
        original = study.groups.copy()
        for mode in ("direct","groups","cluster"):
            with config_context(enable_metadata_routing=mode!="direct"),warnings.catch_warnings(record=True) as records:
                warnings.simplefilter("always")
                cv = study.GroupKFold(n_splits=3)
                if mode=="cluster":
                    cv.set_split_request(groups="cluster")
                opts = {"groups":study.groups} if mode=="direct" else {"params":{mode:study.groups}}
                score,distribution,p = candidate(study.model,study.x,y,cv=cv,n_jobs=1,scoring="accuracy",
                                                 n_permutations=study.N,random_state=study.SEED,**opts)
            assert score==target[0] and np.array_equal(distribution,target[1]) and p==target[2]
            assert np.array_equal(study.groups,original)
            expected = study.sklearn.__version__=="1.10.0" and name=="constant"
            assert bool(records)==expected
            print(f"{name} {mode} score={score:.6f} p={p:.4f} blocked={len(distribution)}/{study.N} warnings={len(records)}")
    assert implementation.permutation_test_score is study.permutation_test_score

if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    test()
