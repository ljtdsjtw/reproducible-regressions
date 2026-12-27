"""Local numerical experiment. The installed package is never changed. Run with -I -B."""
import argparse
import contextlib
from hashlib import sha256
import inspect
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

parser = argparse.ArgumentParser()
parser.add_argument("--tree", type=Path, help="directory containing the extracted wheel's sklearn/")
parser.add_argument("--suite", choices=["original", "fixed"])
args = parser.parse_args()
if args.tree:
    sys.path.insert(0, str(args.tree.resolve(strict=True)))
if not __debug__:
    raise SystemExit("Requires assertions")

import numpy as np
import scipy
from scipy import sparse as sp
import sklearn
from sklearn.preprocessing import _label, LabelBinarizer
from sklearn.metrics import f1_score

EXPECTED = {
    "1.7.2": ("f74cd79892e4f5c1504a46b92bdf9067a58ce22036fddc6d72d0645cc2f5803f",
              "eda0884c0d84a6b60db34c82d11cd77dc165bbbc2f937544659e8c22abe9c975"),
    "1.10.0": ("3546da12ad0ce9cf5a4b28e70f771c332cc2752bc4bb11a560d9add570ad26f3",
               "39816291de692fb72e1a548ed453fd88a2a89fa2a1551a7ecbec600fa69b0ff1"),
}
source = Path(_label.__file__)
tests = source.with_name("tests") / "test_label.py"
if args.tree:
    assert source.is_relative_to(args.tree.resolve())
fingerprints = tuple(sha256(x.read_bytes()).hexdigest() for x in (source, tests))
assert EXPECTED.get(sklearn.__version__) == fingerprints, (sklearn.__version__, fingerprints)
print(f"Python {sys.version.split()[0]}, sklearn {sklearn.__version__}, scipy {scipy.__version__}, numpy {np.__version__}")

NAME = "_inverse_binarize_thresholding"
ORIGINAL = getattr(_label, NAME)
OLD = '''            if y.format not in ("csr", "csc"):
                y = y.tocsr()'''
COPY = "            y = y.tocsr(copy=True)"
FIX = COPY + "\n            y.sum_duplicates()"

def variant(which):
    if which == "original":
        return contextlib.nullcontext()
    text = inspect.getsource(ORIGINAL)
    assert text.count(OLD) == 1
    namespace = dict(vars(_label))
    exec(compile(text.replace(OLD, FIX if which == "fixed" else COPY), "<in-memory fixture>", "exec"), namespace)
    return patch.object(_label, NAME, namespace[NAME])

def dense(y):
    return y.toarray() if sp.issparse(y) else np.asarray(y)

def state(y):
    attrs = ("data", "indices", "indptr") if y.format != "coo" else ("data", "row", "col")
    return [(v.dtype.str, v.shape, v.tobytes()) for v in (getattr(y,k) for k in attrs)]

def duplicate(cls, fmt):
    # Two entries at (0,0) encode a single 0.61. Their sum exceeds 0.5.
    data = np.array([0.29, 0.32, 0.94, 0.25])
    rows = np.array([0,0,1,2], dtype=np.int32)
    cols = np.zeros(len(data), dtype=np.int32)
    coords = ((data, cols, np.array([0,2,3,4])) if fmt == "csr" else
              (data, rows, np.array([0,4])) if fmt == "csc" else (data,(rows,cols)))
    return cls(coords, shape=(3,1))

def run(which):
    print(which)
    binary = LabelBinarizer().fit([0, 1])
    p = np.array([[0.15], [0.63], [0.93], [0.8], [0.]])
    truth = [0, 0, 1, 0, 0]
    x = sp.csr_matrix(p)
    for cutoff in (0.5, 0.8):
        guess = binary.inverse_transform(x, threshold=cutoff)
        print(f"  t={cutoff:.1f} predicted={guess.tolist()} F1={f1_score(truth, guess):.3f}")
    multilabel = np.hstack([p, p[::-1], [[0], [0.2], [0.7], [0.8], [1.0]]])
    fitted = (multilabel > 0.5).astype(int)
    plans = [(binary,p), (LabelBinarizer().fit(fitted),multilabel),
             (LabelBinarizer().fit(sp.csr_matrix(fitted)),multilabel)]
    counts = {}
    def record(key, success):
        pair = counts.setdefault(key, [0,0])
        pair[0] += int(success)
        pair[1] += 1
    for fmt in ("csr", "csc", "coo"):
        for kind in ("matrix", "array"):
            cls = getattr(sp, fmt + "_" + kind)
            for lb, scores in plans:
                for order in ((0.5,0.8),(0.8,0.5),(0.15,0.8,0.63),(0,-0.1)):
                    x = cls(scores)
                    before = state(x)
                    all_correct = True
                    unchanged = True
                    for cutoff in order:
                        got = dense(lb.inverse_transform(x, threshold=cutoff))
                        expected = (scores > cutoff).astype(int).reshape(got.shape)
                        all_correct &= np.array_equal(got, expected)
                        unchanged &= before == state(x)
                    section = "controls" if min(order) <= 0 else "positive"
                    record(section + ":correct_order", all_correct)
                    record(section + ":preserved_storage", unchanged)
            x = duplicate(cls, fmt)
            before = state(x)
            target = (x.toarray().ravel() > 0.5).astype(int)
            assert list(target) == [1,1,0]
            got = binary.inverse_transform(x, threshold=0.5)
            record("repeated_index:correct", np.array_equal(got, target))
            record("repeated_index:preserved_storage", before == state(x))
            if fmt == "csr" and kind == "matrix":
                print(f"  duplicate stored 0.29+0.32: predicted={got.tolist()} expected={target.tolist()}")
    print("  " + "  ".join(f"{k}={v}/{n}" for k,(v,n) in counts.items()))
    if which == "fixed":
        assert all(got == n for got,n in counts.values())
    elif which == "original":
        assert counts["positive:correct_order"][0] < counts["positive:correct_order"][1]
        assert counts["positive:preserved_storage"][0] < counts["positive:preserved_storage"][1]
    else:
        assert counts["positive:correct_order"] == [54,54]
        assert counts["repeated_index:correct"][0] < 6

def stress():
    # Binary fractions deliberately keep sums exact across storage formats.
    rng = np.random.default_rng(20261226)
    calls = 0
    nnz = 0
    for trial in range(32):
        for cols in (1, 6):
            n = 37
            row = rng.integers(0,n,size=129)
            col = rng.integers(0,cols,size=129)
            values = rng.integers(-3,9,size=129).astype(np.float64) / 16
            baseline = np.zeros((n,cols))
            np.add.at(baseline, (row,col), values)
            y = [0,1] if cols == 1 else np.eye(cols, dtype=int)
            labeler = LabelBinarizer().fit(y)
            for fmt in ("csr", "csc", "coo"):
                if fmt != "coo":
                    major, minor, size = (row,col,n) if fmt == "csr" else (col,row,cols)
                    order = np.argsort(major, kind="stable")
                    ptr = np.r_[0, np.cumsum(np.bincount(major, minlength=size))]
                    args = values[order], minor[order], ptr
                else:
                    args = values, (row,col)
                for kind in ("matrix","array"):
                    x = getattr(sp, fmt + "_" + kind)(args,shape=(n,cols))
                    original = state(x)
                    assert np.array_equal(baseline, x.toarray())
                    nnz += x.nnz
                    for threshold in rng.permutation([-0.25, 0, 0.0625, 0.25, 0.5, 0.75]):
                        result = dense(labeler.inverse_transform(x, threshold=float(threshold)))
                        expected = baseline > threshold
                        if cols == 1:
                            expected = expected.ravel()
                        assert result.shape == expected.shape
                        assert np.array_equal(result, expected), (trial, cols, fmt, kind, threshold)
                        assert state(x) == original
                        calls += 1
    print(f"fixed stress: {calls} calls matched dense reference, {nnz} stored entries across fixtures, no input changes")

if args.suite:
    import pytest
    with tempfile.TemporaryDirectory() as temp, variant(args.suite):
        print("test_label.py", args.suite)
        copy = Path(temp) / "test_label.py"
        shutil.copyfile(tests, copy)
        result = pytest.main(["-q", "-rs", "-p", "no:cacheprovider", "--confcutdir", temp, "--disable-warnings", str(copy)])
        raise SystemExit(int(result))
else:
    for which in ("original","copy","fixed"):
        with variant(which):
            run(which)
            if which == 'fixed':
                stress()
        assert getattr(_label, NAME) is ORIGINAL
    assert tuple(sha256(x.read_bytes()).hexdigest() for x in (source, tests)) == fingerprints
