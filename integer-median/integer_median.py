"""Exact median for low-cardinality integer Dask Series, computed locally."""
from fractions import Fraction
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dask.dataframe import Series


def integer_median(series: "Series") -> Fraction | None:
    """Ignore missing values. The global frequency table must fit in memory."""
    if series.dtype.kind not in ("i", "u"):
        raise TypeError("请传入有符号或无符号整数列")
    counts = series.value_counts(dropna=True, sort=False, split_out=1, split_every=8)
    table = counts.compute(scheduler="synchronous")
    size = sum(int(n) for n in table)
    if not size:
        return None

    lower, upper = (size - 1) // 2, size // 2
    left = None
    seen = 0
    for value, count in table.sort_index().items():
        seen += int(count)
        if seen > lower and left is None:
            left = int(value)
        if seen > upper and left is not None:
            return Fraction(left + int(value), 2)
    raise ValueError("频数与行数不一致")
