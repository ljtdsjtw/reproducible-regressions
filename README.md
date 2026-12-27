# 九个可复现的回归案例

Reproducible regressions in statistics, data processing, plotting and configuration lookup.

最后三项都是 `[0, 0, 1]`，为什么窗口外多一个零，加权标准差就变了？每个值都加 100 万，三阶统计量怎么从 37.5 变成了负数？同一组数据调两次阈值，分数为什么没有变？只修改工作区里的一个变量，图例为什么会换位？九个实验都列出了输入、版本、对照实现和逐项结果，可以单独复跑。

![同一组数据在不同 title 变量下的图例顺序，原版与修正后各两张图](legend-order/comparison.png)

## 实现与结果

| 案例 | 固定输入的观察 | 代码与证据 |
| --- | --- | --- |
| 加权滚动方差 | 固定最后三项和权重，原读数每三步重复一次。按窗口位置重算，标准差始终为 0.349927。 | [反例与图表](weighted-window/README.md) · [流式算法](weighted-window/rolling.py) · [精确复核](weighted-window/verify.py) |
| 高阶统计量 | 原样本平移 100 万后，120 种排列的三阶统计量都从 37.5 变成了约 −273.07。整数幂和与独立分数计算逐项相符。 | [实验与结果](exact-kstats/README.md) · [精确计算](exact-kstats/exact_kstats.py) · [独立复核](exact-kstats/verify.py) |
| 分组置换 | 启用元数据路由后，39 次置换与跨组随机打乱逐项相同。修正后，直接传参、路由和别名均复现组内置换。 | [实验](grouped-permutation/grouped.py) · [内存修正](grouped-permutation/grouped_fix.py) · [原结果](grouped-permutation/before-1.10.0.txt) · [修正后](grouped-permutation/after-1.10.0.txt) |
| 稀疏预测 | 复用分数时，第二个阈值的 F1 从误算的 0.50 变为 1.00。复制后还需合并同一坐标的值。每个版本另做 2,304 次稠密参照。 | [补丁](sparse-labels/sparse-threshold.patch) · [逐项对照](sparse-labels/results.txt) · [已有测试](sparse-labels/suite.txt) |
| 负二项分布 | 均值为 0.61、离散参数极小且为正时，零次事件的预测概率由 1 恢复到约 0.543351。 | [补丁](negative-binomial/12531.patch) · [高精度对照](negative-binomial/verify.py) · [集成结果](negative-binomial/integration.txt) |
| 分区中位数 | 相同的 9 个整数分成 1、2、3 区时，近似结果为 5、3、5。合并整数频数后均为 5，另有 127 项对照与类型检查。 | [精确实现](integer-median/integer_median.py) · [结果](integer-median/results.txt) |
| 列表求和 | 浮点和无符号 64 位整数遇到空列表时，原计算中的替换值类型不匹配。修正后两例及额外六例通过。 | [补丁](list-sum/4379.patch) · [集成测试](list-sum/integration.txt) |
| 无标题图例 | 数据和绘图命令相同，改变环境变量 `title`。原版出现两种顺序，保留空标题键后，12 次绘图均为同一顺序。 | [补丁](legend-order/title.patch) · [逐图记录](legend-order/results.csv) |
| 根目录配置查找 | POSIX、Windows 盘符和共享路径的 21 组场景中，原查询通过 9 组，修正后通过 21 组。 | [补丁](root-lookup/146-root.patch) · [对照](root-lookup/results.txt) · [完整测试](root-lookup/test-evidence.txt) |

## 快速复跑

下面的命令从仓库根目录运行。加权窗口与高阶统计量的独立复算都可直接使用 Python 标准库。

```sh
python3 -IB weighted-window/verify.py
echo '[0,1,2,4,8]' | python3 -IB exact-kstats/exact_kstats.py
python3 -IB exact-kstats/verify.py
```

推荐使用独立的 CPython 3.13 环境。依赖清单记录了本次轻量复测使用的主要版本。

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -I -B run.py weighted-window exact-kstats grouped-permutation sparse-labels negative-binomial integer-median list-sum
```

其余两例分别依赖 Node.js 24 和带有 ggplot2、rlang 的 R。轻量图例复测使用 R 4.5.1、ggplot2 4.0.0 和 rlang 1.3.0。R 脚本从基础库目录加载依赖。Node.js 直接读取 TypeScript 节选，运行时可能提示该功能处于实验阶段。

```sh
python3 -I -B run.py root-lookup
python3 -I -B run.py legend-order
python3 -I -B run.py
```

不带参数时按顺序运行九例。检查由本地进程执行，不会安装软件。依赖版本不同可能改变基线。稀疏预测脚本还核对模块与测试文件的摘要，遇到未核对的源码版本会停止。

## 怎样解释这些结果

- **置换次数**　混合标签样本中，观测准确率保持在 0.8333。组内置换的 p 值为 0.575，跨组置换的 p 值为 0.025。该实验只用 39 次置换，最低可得 1/40。它用于检验打乱范围，无法说明某个真实模型的统计显著性。
- **精确中位数**　算法忽略缺失值，按不同取值累计计数，偶数样本可返回分数。它适用于全局频数表能放入内存的低基数整数列。分布式近似中位数本来就可能随分区方式改变。
- **近零离散参数**　示例处理所有观测的方差均值比都舍入到 1 的情形。混合尺度和更大离散参数仍需单独研究。轻量复测在子类中加载固定方法。完整回归对应另行构建的源码，修正后有 3,069 项通过、10 项跳过，保留了原有 4 条警告。
- **轻量与完整复测**　默认命令使用本地包或固定的函数节选。各目录另附发布版或固定源码上的既有集成记录。图例对照图基于 4.0.5。若要重新生成，请在独立副本中运行 `python3 -I -B legend-order/reproduce.py /path/to/source.zip`。脚本会核对[固定源文件](https://github.com/tidyverse/ggplot2/archive/5cacc00add6487a9c479db9d1d5e21327fd3fe93.zip)中使用的文件摘要，分别安装到临时库，并更新目录下的 PNG 和 CSV。需要 R 构建工具及对应版本的依赖。

## 来源与许可

案例取材于公开的问题报告，包含额外构造的样本和独立对照。上游代码片段和补丁上下文的版权与许可保存在各目录下的 `LICENSE*.upstream*` 文件中。

| 上游线索 | 对应版本 |
| --- | --- |
| [平移与高阶统计量 #27022](https://github.com/scipy/scipy/issues/27022) | [1.16.3](exact-kstats/scipy-1.16.3.csv) 和 [1.18.1](exact-kstats/scipy-1.18.1.csv) |
| [分组参数 #35854](https://github.com/scikit-learn/scikit-learn/issues/35854) · [稀疏输入 #35849](https://github.com/scikit-learn/scikit-learn/issues/35849) | 1.7.2 和 1.10.0 |
| [分布计算 #12531](https://github.com/statsmodels/statsmodels/issues/12531) | [f5527fb](https://github.com/statsmodels/statsmodels/commit/f5527fbb622deb503a7a790a2177ce250622f8a2) |
| [中位数 #4378](https://github.com/narwhals-dev/narwhals/issues/4378) · [求和 #4379](https://github.com/narwhals-dev/narwhals/issues/4379) | [fdde316](https://github.com/narwhals-dev/narwhals/commit/fdde316c6cf61c30b4d6bdb69ef089f157e531c9) · [中位数发布版环境](integer-median/macos-arm64-py314.txt) |
| [图例 #6954](https://github.com/tidyverse/ggplot2/issues/6954) | [4.0.5](https://github.com/tidyverse/ggplot2/commit/5cacc00add6487a9c479db9d1d5e21327fd3fe93) |
| [配置查找 #146](https://github.com/nazarli-shabnam/devkit/issues/146) | [1.3.0 与固定快照](root-lookup/sources.json) |

复现和候选修正使用了 AI 辅助。以上结果来自公开版本、本地执行和合成样本。
