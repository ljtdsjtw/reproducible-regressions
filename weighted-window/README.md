# 窗口前多一个零，标准差为什么变了？

固定最后三项 `[0, 0, 1]`，从左到右给权重 `[4, 2, 1]`。第三项的权重占 1/7，所以加权均值是 1/7。每个数的平方还是它本身，总体方差为 1/7 − (1/7)² = 6/49。标准差应始终为 **√6/7 ≈ 0.349927**。

![固定最后三个数，原标准差出现三个周期性数值，位置复算保持在 0.349927](fixed-tail.svg)

| 窗口前有几个零 | 实测均值 | 实测标准差 | 两种位置复算的标准差 |
| ---: | ---: | ---: | ---: |
| 0 | 0.142857 | 0.349927 | 0.349927 |
| 1 | 0.142857 | 0.494872 | 0.349927 |
| 2 | 0.142857 | 0.451754 | 0.349927 |
| 3 | 0.142857 | 0.349927 | 0.349927 |

在两个独立的 Python 3.13 环境中分别运行 [pandas](https://github.com/pandas-dev/pandas)（⭐ 50,985，2026-12-28 核实）[2.3.3](comparison-2.3.3.csv) 和 [3.1.2](comparison-3.1.2.csv)，结果相同。两个环境都使用相同的数组和信号处理依赖，版本分别为 `numpy==2.3.5`、`scipy==1.16.3`。表中保留六位小数。图来自 3.1.2 的 CSV。

## 最小复现

```python
from math import log
import pandas as pd

for k in range(4):
    x = pd.Series([0.0] * k + [0.0, 0.0, 1.0])
    w = x.rolling(3, win_type="exponential")
    print(w.std(ddof=0, center=0, tau=1/log(2), sym=False).iloc[-1])
```

[指数窗](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.windows.exponential.html)在这三个位置生成 1、1/2、1/4。统一放大四倍不改变均值和总体方差。示例按[加权滚动标准差接口](https://pandas.pydata.org/docs/reference/api/pandas.api.typing.Window.std.html)显式指定 `ddof=0`，只比较完整窗口。

[最初的使用者报告](https://github.com/pandas-dev/pandas/issues/53273)提到读数在窗口长度的整数倍附近出现跳变。[源码中的滚动更新](https://github.com/pandas-dev/pandas/blob/e398c4f39b69f77267604d3497d8a5d25175c459/pandas/_libs/window/aggregations.pyx#L2173-L2245)给新进入的观测按全序列下标取模分配权重。仍在窗口里的观测向左移动时，保留了先前的权重。例子中的 1 因而依次占 1/7、4/7、2/7，恰好给出图中的三个值。

## 直接重算和流式计算

[rolling.py](rolling.py) 只依赖标准库。在此目录运行下面的代码。

```python
from rolling import geometric_variance, weighted_variance

data = [0, 0, 0, 1]
print(list(weighted_variance(data, [4, 2, 1]))[-1])      # 6/49
print(list(geometric_variance(data, 3, ratio=2))[-1])   # 6/49
```

- `weighted_variance` 对每一个窗口重新对齐非负权重，用相对一个样本点的偏移计算均值和离差。序列长 N、窗口宽 W 时，时间 O(NW)。
- `geometric_variance` 适用于相邻权重比固定的窗口。`ratio` 定义为较早位置的权重除以下一个位置的权重。近期样本权重更高时用小于 1 的比值，例如 25 步半衰期取 `2**(-1/25)`。
- 流式实现用两个栈保存仍在窗口内的旧数据后缀和新数据前缀。合并时，把两段的权重归一到同一基准。设两段权重和为 a、b，均值差为 d，合并后的离差平方和等于两段离差平方和加上 `ab d²/(a+b)`。每个样本入栈、转移、出栈各至多一次，全程时间 O(N)，两种算法都使用 O(W) 工作空间。
- 两个生成器都返回右对齐总体方差。缺失值用 `float("nan")` 表示并保留位置。默认要凑满窗口的有效样本，`min_periods` 可以降低要求。通用方法里零权重不计入有效数。数值使用双精度，适合差值和中间量能用浮点数表示的输入。

## 复查证据

[独立核对程序](verify.py)使用整数权重和精确分数，逐对计算加权差值平方和，再除以总权重的平方。每种实现通过 120,285 个窗口的对照，另测 372 组固定末尾、前缀长度与平移组合，以及连续 1,500 个缺失值。

[两个版本的实测](results.txt)还采用报告中的 1,200 个观测、宽度 220、半衰期 25 的参数。统一取总体标准差并去掉不完整的开头。把各窗口独立切片并按位置计算作为基准，981 个窗口中，原读数有 976 个绝对误差超过 10⁻¹⁰，最大约 0.319585。流式复算的最大绝对误差为 8.88 × 10⁻¹⁶，直接重算为 4.44 × 10⁻¹⁶。样本用独立的随机数生成器生成，种子为 42。

```sh
python3 -IB verify.py
python3 -IB compare.py --csv measured.csv
python3 -IB plot.py
```

第二条依赖上面的数据分析包。第三条按随附的 3.1.2 表格重新生成 SVG。这里的两种实现可以单独使用，上游问题仍待维护者处理。
