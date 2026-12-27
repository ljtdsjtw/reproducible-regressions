"""Exact k-statistics for a stream of finite integers and binary floats.

All operations after input conversion use integers or fractions. The five
accumulators and their common scale can be combined in any partition order.
"""
from fractions import Fraction
import json
from numbers import Integral, Real
import sys


def _ratio(value):
    if isinstance(value, bool):
        raise TypeError("a Boolean is not a measurement")
    if isinstance(value, Integral):
        return int(value), 0
    if not isinstance(value, Real) or not hasattr(value, "as_integer_ratio"):
        raise TypeError("expected an integer or a finite binary float")
    try:
        numerator, denominator = map(int, value.as_integer_ratio())
    except (ValueError, OverflowError) as error:
        raise ValueError("expected a finite measurement") from error
    if denominator < 1 or denominator & (denominator - 1):
        raise ValueError("the denominator must be a power of two")
    return numerator, denominator.bit_length() - 1


def _order(value, stop):
    if isinstance(value, bool) or not isinstance(value, Integral) or not 1 <= value <= stop:
        raise ValueError(f"order must be an integer from 1 through {stop}")
    return int(value)


class KStats:
    """One-dimensional summary. add and extend mutate it, merged returns a new one."""

    __slots__ = ("_count", "_scale", "_powers")

    def __init__(self, values=()):
        self._count = self._scale = 0
        self._powers = (0, 0, 0, 0)
        self.extend(values)

    @property
    def count(self):
        return self._count

    def _scaled(self, scale):
        # At scale s, entry r represents sum((2**s * x)**r).
        delta = scale - self._scale
        if not delta:
            return self._powers
        return tuple(total << (r * delta) for r, total in enumerate(self._powers, 1))

    def add(self, value):
        numerator, shift = _ratio(value)
        scale = max(self._scale, shift)
        x = numerator << (scale - shift)
        x2 = x*x
        a, b, c, d = self._scaled(scale)
        self._powers = a+x, b+x2, c+x2*x, d+x2*x2
        self._scale = scale
        self._count += 1
        return self

    def extend(self, values):
        for value in values:
            self.add(value)
        return self

    def merged(self, other):
        if not isinstance(other, KStats):
            raise TypeError("can only merge another KStats summary")
        out = KStats()
        scale = max(self._scale, other._scale)
        out._scale = scale
        out._count = self._count + other._count
        out._powers = tuple(a+b for a, b in zip(self._scaled(scale), other._scaled(scale)))
        return out

    def kstat(self, order=2):
        """Unbiased estimator of the cumulant of order 1, 2, 3 or 4."""
        order = _order(order, 4)
        n = self._count
        if n < order:
            raise ValueError(f"order {order} needs at least {order} observations")
        a, b, c, d = self._powers
        unit = n << self._scale
        if order == 1:
            return Fraction(a, unit)
        # t_r = sum((n * (2**scale * x) - a)**r). Divide by unit**r
        # to recover the central sum of order r. No rounded mean is used.
        t2 = n * (n*b - a*a)
        if order == 2:
            return Fraction(t2, (n-1) * unit**2)
        if order == 3:
            t3 = n**3*c - 3*n*n*a*b + 2*n*a**3
            return Fraction(n*t3, (n-1)*(n-2) * unit**3)
        t4 = n**4*d - 4*n**3*a*c + 6*n*n*a*a*b - 3*n*a**4
        return Fraction(n*(n+1)*t4 - 3*(n-1)*t2*t2, (n-1)*(n-2)*(n-3) * unit**4)

    def kstatvar(self, order=2):
        """Unbiased estimator of Var(k1) or Var(k2), requiring 2 or 4 observations."""
        order = _order(order, 2)
        n = self._count
        if n < 2*order:
            raise ValueError(f"variance of k{order} needs at least {2*order} observations")
        k2 = self.kstat(2)
        if order == 1:
            return k2 / n
        return (2*n*k2*k2 + (n-1)*self.kstat(4)) / (n*(n+1))

    def report(self):
        """Represent fractions as strings, with null for insufficient observations."""
        n = self._count
        return {
            "count": n,
            "kstat": [str(self.kstat(k)) if n >= k else None for k in range(1, 5)],
            "kstatvar": [str(self.kstatvar(k)) if n >= 2*k else None for k in (1, 2)],
        }


if __name__ == "__main__":
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, list):
            raise TypeError("expected one JSON array of numbers")
        print(json.dumps(KStats(data).report(), allow_nan=False))
    except (TypeError, ValueError, OverflowError) as error:
        sys.exit(f"Invalid input: {error}")
