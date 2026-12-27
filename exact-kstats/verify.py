"""Independent checks for exact_kstats.py. Only the Python standard library is used."""
from fractions import Fraction
from itertools import combinations, combinations_with_replacement, permutations
import json
from math import perm, prod
from pathlib import Path
from random import Random
import runpy
import subprocess
import sys
import unittest

MODULE = Path(__file__).resolve().with_name("exact_kstats.py")
KStats = runpy.run_path(str(MODULE))["KStats"]
BASE = (0, 1, 2, 4, 8)
TINY = (-1., 1., 0., 2.**-60)
SYMMETRIC = tuple(2.**20 + i for i in (2**18, 1, -2**18, -1))


def independent(sample):
    """Products on different indices, with no power sums or computed center."""
    x = tuple(map(Fraction, sample))
    n = len(x)

    def u(*powers):
        r = len(powers)
        # permutations considers positions distinct even when values repeat.
        return sum(prod(a**p for a, p in zip(group, powers))
                   for group in permutations(x, r)) / perm(n, r)

    k1 = u(1)
    k2 = u(2) - u(1, 1)
    k3 = u(3) - 3*u(2, 1) + 2*u(1, 1, 1)
    k4 = u(4) - 4*u(3, 1) - 3*u(2, 2) + 12*u(2, 1, 1) - 6*u(1, 1, 1, 1)
    # Var(T) = E[T**2] - E[T]**2. Estimate the second term from
    # disjoint observations, so it does not include a self-product.
    v1 = (sum(x) / n)**2 - u(1, 1)
    s2 = sum((a-b)**2 for a, b in combinations(x, 2)) / (n*(n-1))
    disjoint = sum((a-b)**2 * (c-d)**2 for a, b, c, d in permutations(x, 4))
    v2 = s2**2 - disjoint / (4 * perm(n, 4))
    return k1, k2, k3, k4, v1, v2


def six(state):
    return (state.kstat(1), state.kstat(2), state.kstat(3), state.kstat(4),
            state.kstatvar(1), state.kstatvar(2))


class ExactTests(unittest.TestCase):
    def test_reference(self):
        for n in (4, 5, 6):
            for sample in combinations_with_replacement(range(-2, 3), n):
                self.assertEqual(six(KStats(sample)), independent(sample), sample)
        rng = Random(27022)
        for _ in range(100):
            sample = [rng.randrange(-4096, 4096) * 2.**rng.randrange(-70, 70)
                      for _ in range(rng.randrange(4, 7))]
            self.assertEqual(six(KStats(sample)), independent(sample), sample)

    def test_limits(self):
        for sample in (TINY, SYMMETRIC, (0., -0., 2.**-1074, 1.),
                       (1e308, -1e308, 0., 2.**-1074), (1e308,)*4,
                       (0, 2**200, -(2**200), Fraction(1, 8), 0.1)):
            self.assertEqual(six(KStats(sample)), independent(sample), sample)
        self.assertEqual(float(KStats(TINY).kstat(3)), -2.**-60)
        self.assertEqual(KStats(SYMMETRIC).kstat(3), 0)

    def test_translation_and_rounding(self):
        ref = (3, 10, Fraction(75, 2), 105, 2, Fraction(142, 3))
        for shift in (0, 10**6, -(2**30), 2**53, 10**18, 2**100):
            sample = [i + shift for i in BASE]
            self.assertEqual(six(KStats(sample)), (3 + shift, *ref[1:]))
            self.assertEqual(six(KStats(sample)), independent(sample))
        rounded = tuple(float(i + 2**53) for i in BASE)
        self.assertEqual(tuple(i - 2**53 for i in rounded), (0, 0, 2, 4, 8))
        self.assertNotEqual(KStats(rounded).kstat(3), ref[2])
        self.assertEqual(six(KStats(rounded)), independent(rounded))

    def test_order_and_merge(self):
        for sample in (BASE, tuple(i + 10**6 for i in BASE), TINY, SYMMETRIC):
            ref = independent(sample)
            for row in permutations(sample):
                self.assertEqual(six(KStats(iter(row))), ref)
                for split in range(len(row)+1):
                    a, b = KStats(row[:split]), KStats(row[split:])
                    originals = a.report(), b.report()
                    self.assertEqual(six(a.merged(b)), ref)
                    self.assertEqual(six(b.merged(a)), ref)
                    self.assertEqual((a.report(), b.report()), originals)
        for a, b, c in permutations([KStats([1]), KStats([-1., 0]), KStats([2.**-60])]):
            self.assertEqual(six(a.merged(b).merged(c)), independent(TINY))
            self.assertEqual(six(a.merged(b.merged(c))), independent(TINY))

    def test_stream(self):
        n, origin = 100001, 10**18
        state = KStats(origin + i for i in range(n))
        self.assertEqual(state.count, n)
        self.assertEqual(state.kstat(1), origin + (n-1)//2)
        self.assertEqual(state.kstat(), Fraction(n*(n+1), 12))
        self.assertEqual(state.kstat(3), 0)
        blocks = [KStats(range(origin+i, origin+min(n, i+257))) for i in range(0, n, 257)]
        while len(blocks) > 1:
            blocks = [blocks[i].merged(blocks[i+1]) if i+1 < len(blocks) else blocks[i]
                      for i in range(0, len(blocks), 2)]
        self.assertEqual(six(blocks[0]), six(state))
        self.assertEqual(blocks[0].count, state.count)
        self.assertEqual(state.merged(state).count, 2*n)

    def test_invalid(self):
        state = KStats(BASE)
        before = state.report()
        for value in (True, None, "1", [1], 1j, float("nan"), float("inf"),
                      float("-inf"), Fraction(1, 3)):
            with self.assertRaises((TypeError, ValueError)):
                state.add(value)
            self.assertEqual(state.report(), before)
        with self.assertRaises(TypeError):
            state.merged([1])
        for func, stop in ((state.kstat, 4), (state.kstatvar, 2)):
            for order in (0, -1, stop + 1, True, 2., "1"):
                with self.assertRaises(ValueError):
                    func(order)

    def test_short(self):
        for n in range(5):
            state = KStats([8]*n)
            report = state.report()
            for label, f, sizes in (("kstat", state.kstat, [1, 2, 3, 4]),
                                    ("kstatvar", state.kstatvar, [2, 4])):
                for order, required in enumerate(sizes, 1):
                    if n < required:
                        self.assertIsNone(report[label][order-1])
                        with self.assertRaises(ValueError):
                            f(order)
                    else:
                        expected = 8 if required == 1 else 0
                        self.assertEqual(f(order), expected)
                        self.assertEqual(report[label][order-1], str(expected))

    def test_cli(self):
        valid = ("[0,1,2,4,8]", "[]", "[0.1,0.2,0.3,0.4]")
        for data in (*valid, "{}", "[true]", "[1e999]", "[1,]"):
            result = subprocess.run([sys.executable, "-I", "-B", str(MODULE)],
                                    input=data, capture_output=True, text=True)
            if data in valid:
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), KStats(json.loads(data)).report())
            else:
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(result.stdout)
                self.assertIn("Invalid input", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
