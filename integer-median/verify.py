"""Run in a temporary, process-local configuration with the installed data stack."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def verify() -> None:
    from fractions import Fraction
    from importlib.metadata import version
    from random import Random
    from statistics import median
    from unittest.mock import patch

    import dask
    import dask.dataframe as dd
    import narwhals as nw
    import pandas as pd

    sys.path.insert(0, str(HERE))
    from integer_median import integer_median

    print("包版本", {k: version(k) for k in ("narwhals", "dask", "pandas", "pyarrow")})
    sample = [1, 2, 3, 4, 5, 6, 7, 8, 100]
    native = []
    wrappers = []
    for p in (1, 2, 3):
        frame = dd.from_pandas(pd.DataFrame({"count": sample}), npartitions=p)
        native.append(float(frame["count"].median_approximate().compute(scheduler="synchronous")))
        # This installation returns "unknown" where the adapter expects a release number.
        runtime = dask.__version__
        label = version("dask") if runtime == "unknown" else runtime
        with patch.object(dask, "__version__", label), dask.config.set(scheduler="synchronous"):
            result = nw.from_native(frame).select(nw.col("count").median()).collect()
            wrappers.append(float(result["count"].to_list()[0]))
        if integer_median(frame["count"]) != 5:
            raise AssertionError("示例中位数")
    print("运行时版本字段", runtime, "适配层测试使用", label)
    print("底层近似", native, "现有接口", wrappers, "精确结果", [5, 5, 5])
    if wrappers != native or native != [5, 3, 5]:
        raise AssertionError("基线已变化，请复核近似算法和接口实现")

    discrete = pd.Series([1] * 49999 + [2] * 2 + [99] * 49999, dtype="int16")
    series = dd.from_pandas(discrete, npartitions=3)
    estimate = series.median_approximate().compute(scheduler="synchronous")
    single = series.repartition(npartitions=1).median().compute(scheduler="synchronous")
    exact = integer_median(series)
    if (estimate, single, exact) != (1, 2, 2):
        raise AssertionError((estimate, single, exact))
    print("10 万行、3 个取值，近似、单分区、合并频数", estimate, single, exact)

    def check(data: list[int | None], dtype: str, parts: int) -> None:
        series = pd.Series(data, dtype=dtype, name="count")
        valid = [Fraction(x) for x in data if x is not None]
        expected = median(valid) if valid else None
        value = integer_median(dd.from_pandas(series, npartitions=parts))
        if value != expected:
            raise AssertionError((data, dtype, parts, value, expected))

    cases = [
        ([], "Int64"), ([None] * 5, "Int64"), ([None, 3, None, 8], "Int64"),
        ([-9, -9, 0, 4, 9, 12], "int8"), ([-3, -1, -1, 3, 9, 9], "int64"),
        ([2**64 - 2, 2**64 - 1], "UInt64"),
        ([-2**63, 2**63 - 1], "int64"), ([40] * 300, "uint8"),
        ([0] * 91 + [1, 5, 90, 200] * 20, "int64"), (sample, "int64"),
    ]
    rng = Random(20261226)
    tests = 0
    for data, dtype in cases:
        for _ in range(2):
            for parts in (1, 2, 3, 8, 17):
                check(data, dtype, parts)
                tests += 1
            rng.shuffle(data)
    for _ in range(24):
        check([rng.choice([None, -10, 0, 0, 3, 7, 90]) for _ in range(rng.randint(1, 500))],
              "Int64", rng.randint(1, 15))
        tests += 1
    for bad in ([1.5, 2.5], [True, False], ["2", "3"]):
        try:
            integer_median(dd.from_pandas(pd.Series(bad), npartitions=2))
        except TypeError:
            tests += 1
        else:
            raise AssertionError("非整数列被接受")
    print("精确对照与类型检查通过", tests)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        verify()
    else:
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            env = {"PATH": os.defpath, "HOME": tmp, "TMPDIR": tmp, "DASK_CONFIG": tmp,
                   "XDG_CONFIG_HOME": tmp, "XDG_CACHE_HOME": tmp, "MPLCONFIGDIR": tmp}
            subprocess.run([sys.executable, "-I", "-B", __file__, "--worker"],
                           cwd=tmp, env=env, check=True)
