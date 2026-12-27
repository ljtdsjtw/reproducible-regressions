"""Offline check of the reviewed list_agg excerpt and the two new regression tests."""
from __future__ import annotations

import hashlib
import inspect
import sys
from decimal import Decimal
from pathlib import Path
from typing import cast
from unittest.mock import patch

import narwhals as nw
import pyarrow as pa
import pyarrow.compute as pc
import pytest
from narwhals._arrow.series_list import ArrowSeriesListNamespace
from narwhals.series_list import SeriesListNamespace

# Upstream excerpts. See LICENSE.upstream and the pinned sources in README.md.
lit = pa.scalar


def list_agg(
    array: ChunkedArrayAny,
    func: Literal["min", "max", "mean", "approximate_median", "sum"],
) -> ChunkedArrayAny:
    lit_: Incomplete = lit
    aggregation = (
        ("values", func, pc.ScalarAggregateOptions(min_count=0))
        if func == "sum"
        else ("values", func)
    )
    agg = (
        pa.Table.from_arrays(
            [pc.list_flatten(array), pc.list_parent_indices(array)],
            names=["values", "offsets"],
        )
        .group_by("offsets")
        .aggregate([aggregation])
        .sort_by("offsets")
        .column(f"values_{func}")
        .combine_chunks()
    )
    non_empty_mask = pc.not_equal(pc.list_value_length(array.combine_chunks()), lit(0))
    if func == "sum":
        # Make sure sum of empty list is 0.
        base_array = pc.if_else(non_empty_mask.is_null(), None, 0)
    else:
        base_array = pa.repeat(lit_(None, type=agg.type), len(array))
    return pa.chunked_array(
        [
            pc.replace_with_mask(
                cast("ArrayAny", base_array),
                cast("pa.BooleanArray", non_empty_mask.fill_null(False)),
                agg,
            )
        ]
    )


def public_sum(self):
    return self._narwhals_series._with_compliant(
        self._narwhals_series._compliant_series.list.sum()
    )


def arrow_sum(self):
    return self.with_native(list_agg(self.native, "sum"))


def read_changes():
    data = Path(__file__).with_name("4379.patch").read_bytes()
    expected = "9a65e3036b3e1b5bcfbbfa311cf5072dcd20e161af2bdc5dab50c20ac206bcca"
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Review the modified patch before re-running tests")
    lines = data.decode().splitlines(keepends=True)
    removed, = [s[1:] for s in lines if s.startswith("- ")]
    added = [s[1:] for s in lines if s.startswith("+") and not s.startswith("+++")]
    original = inspect.getsource(list_agg)
    assert original.count(removed) == 1
    scope = dict(globals())
    exec(compile(original.replace(removed, added[0]), "<patched helper>", "exec"), scope)
    exec(compile("".join(added[1:]), "<new tests>", "exec"), scope)
    tests = [scope["test_sum_pyarrow_float"], scope["test_sum_pyarrow_uint64"]]
    return scope["list_agg"], tests


def check_extra_cases():
    cases = [
        (pa.float64(), [[1.5, 2.5], [3.0]], pa.float64(), [4.0, 3.0]),
        (pa.float64(), [None, []], pa.float64(), [None, 0.0]),
        (pa.float32(), [], pa.float64(), []),
        (pa.int32(), [[3, None, 2, 2, 4, None], [-1], None, [None], []],
         pa.int64(), [11, -1, None, 0, 0]),
        (pa.bool_(), [[True, False], [], None], pa.uint64(), [1, 0, None]),
        (pa.decimal128(10, 2), [[Decimal("1.20"), Decimal("2.30")], [], None],
         pa.decimal128(38, 2), [Decimal("3.50"), Decimal("0.00"), None]),
    ]
    for dtype, rows, result_type, values in cases:
        source = pa.chunked_array([rows], type=pa.list_(dtype))
        result = nw.from_native(source, series_only=True).list.sum().to_native()
        assert result.type == result_type and result.to_pylist() == values, dtype
    print(f"extra cases: {len(cases)} passed")


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to enable assertions")
    print(sys.version.split()[0], nw.__version__, pa.__version__, pytest.__version__)
    fixed, tests = read_changes()
    # Older installed classes lack sum. Bind only the two reviewed method bodies
    # in this process. Neither installed files nor other processes are touched.
    with patch.object(SeriesListNamespace, "sum", public_sum, create=True), \
         patch.object(ArrowSeriesListNamespace, "sum", arrow_sum, create=True):
        for test in tests:
            try:
                test()
            except pa.ArrowNotImplementedError as exc:
                assert "replace_with_mask" in str(exc)
                print("before", test.__name__, str(exc))
            else:
                raise AssertionError("baseline unexpectedly passed")
        with patch.dict(globals(), {"list_agg": fixed}):
            for test in tests:
                test()
                print("after", test.__name__, "passed")
            check_extra_cases()


if __name__ == "__main__":
    main()
