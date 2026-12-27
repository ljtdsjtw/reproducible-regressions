"""Independent rational oracle, warm-up, NaNs, fixed tails and shift tests."""
from fractions import Fraction
from itertools import combinations, product
from math import isclose, isnan, nan
from pathlib import Path
from runpy import run_path

functions = run_path(str(Path(__file__).with_name("rolling.py")))
fast = functions["geometric_variance"]
general = functions["weighted_variance"]


def exact(values, weights, minimum):
    pairs = [(int(x), w) for x, w in zip(values, weights[-len(values):]) if not isnan(x) and w]
    if len(pairs) < minimum:
        return nan
    # Var = sum_{i<j} w_i w_j (x_i-x_j)^2 / (sum w)^2.
    total = sum(w for _, w in pairs)
    return float(Fraction(sum(u*v*(x-y)**2 for (x,u),(y,v) in combinations(pairs,2)), total*total))


def same(actual, expected):
    if isnan(expected):
        assert isnan(actual)
    else:
        assert isclose(actual, expected, abs_tol=0., rel_tol=5e-13), (actual,expected)


def run():
    points = 0
    for n in (1,2,3,4,5):
        for a,b in [(1,2),(2,1),(1,1),(4,5),(5,4)]:
            weights = [a**(n-i-1)*b**i for i in range(n)]
            for minimum in sorted({1,n}):
                for series in product((-2,3,nan), repeat=5):
                    x = series + (7,-4,nan,0,7,-4)
                    xs = list(fast(iter(x),n,ratio=a/b,min_periods=minimum))
                    ys = list(general(iter(x),iter(weights),min_periods=minimum))
                    assert len(xs) == len(ys) == len(x)
                    for i,(u,v) in enumerate(zip(xs,ys)):
                        expected = exact(x[max(0,i+1-n):i+1],weights,minimum)
                        same(u,expected)
                        same(v,expected)
                        points += 1
    print("PASS",points,"windows per algorithm vs exact integer pairwise oracle, widths 1..5, 5 ratios")
    edges = 0
    for r in (0.5,2,1):
        weights = {0.5:[1,2,4],2:[4,2,1],1:[1,1,1]}[r]
        for origin in [0,10**12,-10**12,2**51]:
            for k in range(31):
                seq = [origin+200]*k + [origin,origin,origin+1]
                expected = exact(seq[-3:],weights,3)
                same(list(fast(seq,3,ratio=r))[-1],expected)
                same(list(general(seq,weights))[-1],expected)
                edges += 1
    print("PASS",edges,"fixed suffix comparisons, 31 offsets and 4 translations")
    for w in ([1,7,0,9],[0,0,1],[3,1,2,6,1]):
        seq = [nan,1,2,4,7,8,3,nan,-9]
        for i,x in enumerate(general(seq,w,min_periods=1)):
            same(x,exact(seq[max(0,i-len(w)+1):i+1],w,1))
    # Hundreds of missing values must not erase the two remaining weights.
    for r,seq in [(0.5,[0,1]+[nan]*1500),(2,[nan]*1500+[0,1])]:
        result = list(fast(seq,1502,ratio=r,min_periods=2))
        same(result[-1],2/9)
    assert list(fast([],3,ratio=2)) == []
    for gen in (fast([1],0,ratio=1), fast([1],2,ratio=nan), fast([1],1,ratio=0),
                fast([1],3,ratio=1,min_periods=4),fast([float("inf")],1,ratio=1),
                general([1],[]),general([1],[0,0]),general([1],[nan]),general([1],[-1])):
        try:
            list(gen)
        except ValueError:
            continue
        raise AssertionError("invalid input accepted")
    print("PASS arbitrary weights, missing spans of 1500, empty stream and 9 invalid inputs")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    run()
