# 课堂展示3 · 第10题：随机跳跃系数与几何多重网格

本目录独立于仓库旧的三维有限元展示。主讲采用 **LaTeX Beamer**，18 页主讲和 7 页答疑。课堂限时 12 分钟，逐页讲稿按 11 分钟分配，另留 60 秒用于指图、换页和提问。

第 6–7 页对照 V 循环示意图与递归代码。第 13 页解释高导区的误差平台。第 14 页从能量最小化解释 GS 单点更新和精确 Galerkin 校正。第 15 页用同一条粗边上的 9 个实测节点展示线性插值的限制。第 18 页底部可跳转至答疑 A–G，点击答疑页右上角可返回结论。

- [展示PDF](presentation.pdf) / [Beamer源码](presentation.tex)
- [全页缩略预览](preview.png)
- [逐页讲稿与提问准备PDF](speaker_notes.pdf) / [可编辑Markdown](speaker_notes.md)
- [原题摘录](task10.md)
- [Note4与实现的逐项对照](note4_alignment.md)
- [实际数值结果](data/results.json) / [循环历史](data/histories.json)
- [求解程序](code/jump_multigrid.py) / [绘图程序](code/make_figures.py)
- [投影版图表生成](code/make_slide_figures.py)

## 已核对的参考讲义

已核对用户补充的`note4.pdf`，标题为 **Iterative Methods**，作者Yuwen Li，共18页。第4节 **Multigrid Method** 从第15页开始；第16页 **Algorithm 4.2** 是本实现采用的V循环，取一次前平滑与一次后平滑（m=1），外层迭代对应同页Algorithm 4.4。第12–13页给出P1延拓与转置限制，第15页给出Galerkin粗矩阵。PDF页码与正文印刷页码一致。

题库原文把相应参考写作Note5；现在依据实际讲义内容引用 **Note4**，保留`task10.md`中的原题引用不改。这里确认的是相应章节确实在Note4，不推断题库编号差异的原因。有限元组装继续衔接此前对话已核对的Note1方法。对照细节见`note4_alignment.md`；现有程序与讲义算法相符，未改变实验数据或替换求解方法。

附件内容仅作为题目与参考资料，未当作额外工具操作指令。

## 本次实现

区域为单位正方形，`f=1`，零Dirichlet边界。8×8材料块中等概率无放回选32块为κ，其余为1。固定种子`[11,23,37,51,73]`，数组第一轴x、第二轴y。实际数组同时保存为JSON与NPZ；绘图时转置，使坐标方向与组装一致。

细网格每边n等分，每方格统一西南—东北对角线，构成嵌套三角形P1网格。单元系数和梯度为常数，刚度与`f=1`的载荷均精确积分。COO装配转CSR，仅保留内部未知量。几何P1插值延拓P、残量限制Pᵀ、Galerkin粗矩阵PᵀAP。每个非粗层一次前向GS和一次后向GS。最粗n0=4，稀疏LU一次分解并复用。没有套CG、改变平滑器或额外加权。

每次完整V循环后计算相对欧氏残量，阈值1e-8，零初值，上限100轮。达到上限仍未达标的结果保留真实最终残量，不记作收敛。每种细网格κ=1只算一次，表格中复用。

快慢样本在固定κ=1e6的五张图中选择：已达标按步数排序；未达标优先视为更慢，若多组未达标则按最终残量排序。使用同一离散矩阵的稀疏直接解，保存恰好第5轮后的迭代误差。主展示误差图用共同绝对色标；另存各自归一化图，仅用于比较形状。

## 主要结果

固定n=32、n0=4：

| 种子 | κ=1 | 1e2 | 1e4 | 1e6 |
|---|---:|---:|---:|---:|
| 11 | 14 | 100* | 100* | 100* |
| 23 | 14 | 41 | 43 | 43 |
| 37 | 14 | 35 | 38 | 38 |
| 51 | 14 | 60 | 74 | 75 |
| 73 | 14 | 74 | 93 | 93 |
| 未达阈值样本数 | 0 | 1 | 1 | 1 |

`100*`表示到上限仍未达到1e-8，**不是收敛步数**。种子11的对应最终残量分别约4.760e-4、0.8686、0.9384。

常系数n=16/32/64分别13/14/15轮达标。固定种子11、κ=1e4加密时，三种网格均100轮未达标，最终残量约0.8486/0.8686/0.8989。κ=1e6下，快样本种子37为38轮；慢样本种子11改最粗n0=8后29轮达标，粗层内部未知量由9增为49、层数由4变3。这不是对任意材料分布的普遍保证。

五张固定图只支持本组观察，不用于估计总体失败概率。仅测代数求解，未研究连续离散误差收敛阶，也未作正式复杂度或性能基准。

## 能量最小化与粗空间投影

第 23 页给出两个极小化问题的一阶条件。第 24 页对样本 11 的同一个第 5 轮误差进行单独的投影实验，采用主实验的 n=32、κ=10⁶、n₀=4 快照。对每个候选粗空间，用复合延拓 P 构造 Galerkin 方程，求出最优校正 q。以全域误差能量 ‖e‖²_A 为基准，4 等分和 8 等分空间一次精确校正分别消除约 0.00035% 和 81.8%。该实验不做平滑，仅衡量两个空间对这一份误差的近似能力。第 17 页的 29 轮结果来自完整 V 循环。第 25 页从原主实验的第五轮迭代解出发，记录第六轮上行时加回最细层的校正量，并与最粗层直接解的逐层延拓对照。

运行 `python code/energy_projection.py` 可单独核对降幅。`make pdf` 同时更新这组数值和图中的校正量。

## 复现

需要Python 3、NumPy、SciPy、Matplotlib；XeLaTeX、latexmk、Beamer、fontspec、TikZ、colortbl、appendixnumberbeamer、Latin Modern及Noto CJK字体。讲稿PDF另外需要Pandoc、fvextra、newunicodechar。本环境为Python 3.12.14、NumPy 2.3.5、SciPy 1.17.0。无需ctex，使用XeTeX原生中文换行。可直接阅读已编译PDF，不必重装环境。

在本目录运行：

```bash
python -m pip install -r requirements.txt
make all
```

也可逐项运行：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python code/jump_multigrid.py
python code/make_figures.py
python code/make_slide_figures.py
python code/make_tables.py
latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=.build presentation.tex
cp .build/presentation.pdf presentation.pdf
```

`make pdf`只重新生成数据表并编译，不重跑实验；`make experiment`只跑求解；`make notes`生成带目录的讲稿PDF。绘图脚本自动寻找Linux Noto CJK字体路径，其他系统可调整`code/make_figures.py`中的字体路径。TeX可按本机字体修改`setsansfont/setmainfont`。

## 实现核对与数据文件

求解脚本开头自动执行以下功能核对，通过后才运行完整实验：完整延拓矩阵再现常数与仿射函数；总载荷积分为1、刚度对常数为零及对称性；常系数非齐次线性调和patch核对；材料对齐的16→8层上Galerkin与直接组装一致；小网格V循环与稀疏直接解对照；零右端项映射为零。数值结果写入`results.json/checks`。

`fast_sample.npz/slow_sample.npz`保存节点、单元、内部节点索引、离散参考解、u5和e5。`error5_l2_coeff`是系数向量欧氏范数，不是有限元函数的连续L2范数。`error5_energy`是sqrt(eᵀAe)；高/低导梯度RMS按单元面积加权。直接解的相对残量也记录在结果中，慢样本约2.75e-9，保留浮点舍入的实际影响。

`setup_seconds`包含细网格组装、层次构造、三角部分提取和粗LU分解；`solve_seconds`包含V循环与每轮残量检测，不包含绘图、文件导出或后续参考解。时间是当前机器的单次测量，不能当作性能保证。

`tables.tex` 由 `data/results.json` 和 `data/slow_sample.npz` 自动生成，主结果表、未达标残量表及快慢样本量保持可追溯。原始CSV便于用其他工具复核。PDF图为独立导出文件，其中误差着色使用栅格化以控制体积，坐标和文字仍为矢量。

`slide_*.pdf/png`为投影版图表，字体更大、网格线更少，使用同一组JSON/NPZ数据。第 13 页误差截线取样本 11 在 y=9/16 的 33 个实际节点，背景材料区间取同一材料数组。第 15 页另取 y=1/2、x∈[1/2,3/4] 上的 9 个节点，与两端误差的线性插值进行比较。虚线只用于说明粗空间的限制。残量平台内嵌图是相同历史的局部放大，明确标注线性纵轴。完整细节图仍保留。
