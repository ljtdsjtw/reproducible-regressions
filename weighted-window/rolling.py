"""Right-aligned population variance with weights tied to window positions.

Finite floats and NaNs in, one float per item out. All NaNs still occupy a
position. The implementation needs no optional packages.
"""
from collections import deque
from dataclasses import dataclass
from math import fsum, isfinite, isnan, nan
from operator import index


def _positive_integer(value, name):
    if isinstance(value, bool) or index(value) <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return index(value)


def _minimum(length, min_periods):
    minimum = length if min_periods is None else _positive_integer(min_periods, "min_periods")
    if minimum > length:
        raise ValueError("min_periods exceeds the window length")
    return minimum


def _number(value):
    x = float(value)
    if not (isfinite(x) or isnan(x)):
        raise ValueError("infinite input")
    return x


def weighted_variance(values, weights, *, min_periods=None):
    """General O(NW) reference. Weights run from oldest to newest.

    The first incomplete windows use the corresponding suffix of the
    weight vector. Positive-weight, non-missing entries count for min_periods.
    """
    weights = tuple(map(float, weights))
    if not weights or not all(isfinite(w) and w >= 0 for w in weights) or not any(weights):
        raise ValueError("expected nonnegative finite weights with positive sum")
    width = len(weights)
    minimum = _minimum(width, min_periods)
    items = deque(maxlen=width)
    for item in values:
        items.append(_number(item))
        pairs = [(x, w) for x, w in zip(items, weights[width-len(items):])
                 if not isnan(x) and w > 0]
        if len(pairs) < minimum:
            yield nan
            continue
        anchor, peak = max(pairs, key=lambda pair: pair[1])
        centered = [(x-anchor, w/peak) for x, w in pairs]
        mass = fsum(w for _, w in centered)
        mean = fsum(w*d for d, w in centered)/mass
        yield fsum(w*(d-mean)**2 for d, w in centered)/mass


@dataclass(frozen=True, slots=True)
class _Summary:
    count: int
    peak: int        # position of the largest non-missing weight
    mass: float      # divided by that peak weight
    anchor: float
    offset: float    # weighted mean relative to anchor
    m2: float        # weighted centered sum of squares, also scaled


def geometric_variance(values, window, *, ratio, min_periods=None):
    """Streaming O(N) time and O(W) memory. Population variance (ddof=0).

    ratio is weight[i-1]/weight[i]. For example, ratio=0.5 assigns weights
    proportional to [1, 2, 4] in a full three-position window.
    """
    width = _positive_integer(window, "window")
    minimum = _minimum(width, min_periods)
    ratio = float(ratio)
    if not isfinite(ratio) or ratio <= 0:
        raise ValueError("expected a positive finite ratio")
    favor_recent = ratio <= 1
    decay = ratio if favor_recent else 1/ratio

    def join(left, right):
        if left is None:
            return right
        if right is None:
            return left
        peak, other = (right, left) if favor_recent else (left, right)
        scale = decay ** (right.peak-left.peak)
        a = peak.mass
        b = other.mass * scale
        total = a + b
        diff = fsum((other.anchor, -peak.anchor, other.offset, -peak.offset))
        offset = peak.offset + diff * (b/total)
        m2 = fsum((peak.m2, other.m2 * scale, (a/total)*b*diff*diff))
        return _Summary(peak.count+other.count, peak.peak, total, peak.anchor, offset, m2)

    # A suffix of the old batch and a prefix of the incoming batch. Every
    # element transfers once. Removing the oldest only pops a saved suffix.
    front = []
    back = []
    for i, item in enumerate(values):
        x = _number(item)
        if len(front)+len(back) == width:
            if not front:
                while back:
                    atom, _ = back.pop()
                    front.append(join(atom, front[-1] if front else None))
            front.pop()
        atom = None if isnan(x) else _Summary(1, i, 1., x, 0., 0.)
        back.append((atom, join(back[-1][1] if back else None, atom)))
        current = join(front[-1] if front else None, back[-1][1])
        yield nan if current is None or current.count < minimum else current.m2/current.mass
