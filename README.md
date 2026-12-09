# 最终版运行与复现指南

本包包含最终源码、六组已训练模型、52条件×20种子×14方法的全部正式数据、统计表及43组PNG/PDF论文图表。不包含第一、二版历史实验数据；部分旧源码保留是最终模块的导入依赖，不应删除。模型无需重新训练。

## 环境安装

解压后进入 EnergyAwareRouting_Final。推荐 Python 3.12。macOS/Linux运行：

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-lock_final.txt
python -m pytest tests -v
```

应有16项测试通过，包括`tests/test_v2.py`的5项第二版回归测试。ZIP中无需`.git`目录；运行新实验时`runtime.json`中的`commit`为`null`，冻结配置、源码和模型哈希仍照常记录。

事务锁使用fcntl，原生Windows需通过WSL运行。依赖锁为原运行环境；Python/操作系统不同可能影响墙钟耗时或产生极小浮点差异。

## 查看交付结果

FINAL_ACCEPTANCE.md：逐项验收与实际结论。
results_final/formal/tables：all_runs、summary_ci95、paired_differences、primary_holm。
results_final/paper_figures：21组正式论文图、14方法完整补充图及数据清单；旧43组图片归档于archives/plotting_v1。
results_final/formal/<条件>/<种子>：环境、逐周期轨迹、指标、完成标志。
checkpoints：六组原模型、归一化及训练记录。

## 校验已交付数据

```sh
python audit_portable.py
```

该适配器仅在计算缓存身份时恢复原记录中的模型目录字符串，实际模型及源码哈希仍从当前解压目录核对。不改动原实验文件、模型或数值。它解决原缓存包含绝对路径导致的跨目录审计不兼容问题。

在独立解压目录复现已有图表与单例运行：

```sh
python formal.py --mode plot
python formal.py --mode reproduce
```

`plot`使用已审计的正式数据生成图表；`reproduce`仅重跑预先指定的`energy_grid/200`单例，不会重新开展1040组大规模实验。`scripts/final_delivery.py`可重新生成验收报告；最终包没有历史`SHA256SUMS.json`时，它会核对`frozen_plan.json`中的源码和模型哈希，不改写正式实验数据。

## 重新执行正式实验

请使用新输出目录，保留已交付结果。全量运行会耗时并产生约8GB数据。

```sh
python formal.py --mode run --out results_final/reproduced --workers 3
python formal.py --mode prediction --out results_final/reproduced
python formal.py --mode audit --out results_final/reproduced
python formal.py --mode reproduce --out results_final/reproduced
python formal.py --mode plot --out results_final/reproduced
```

算法与参数固定在configs/final.yaml，正式种子200—219；程序不会训练模型。完整物理假设、故障时轴、删失定义与检验家族见FINAL_RUN_GUIDE.md。该文件为历史运行说明，本页的跨目录审计方式及新输出目录命令优先。

交付结果表明GRU相对EWMA有收益，但能源感知新版12项主比较经Holm校正均未达到显著水平，不可宣称全面最优。全部数据为合成模型仿真，不是电网现场实测。


## 论文绘图系统

```sh
python scripts/plot_paper.py
# 等价入口：python formal.py --mode plot
# 指定本机合法字体：python scripts/plot_paper.py --font /绝对路径/字体文件.ttf
```

字体按用户确认采用Apple Songti SC（简体中文、Regular）；默认读取macOS系统字体，显式选择TTC中的简体常规字形。可通过PAPER_FONT指定路径；字体不随仓库分发。字体缺失、名称不符或缺少字形时会报错，禁止静默回退。Linux或Windows须指定本机合法的Songti SC或SimSun字体文件。

输出目录为results_final/paper_figures，包含Fig3-01至Fig3-05、Fig4-01至Fig4-16，PNG为600 DPI，PDF嵌入字体，每图配套CSV；完整14方法对照以Supp命名。原始来源、筛选、统计定义、绘图函数、文件哈希与论文位置记录在figure_manifest.csv。input_hashes.json及acceptance.json记录只读验证，绘图验收报告见PLOTTING_ACCEPTANCE.md。

所有实验图读取现有正式数据，均值和置信区间不重新写入原统计表。恢复图保留右删失，使用统一随访上限的限制平均恢复等待周期（RMST）及固定种子的500次自助法95%区间；这只是新的绘图派生数据，不替换正式统计。单种子图明确场景与种子，不能解释为20种子平均。完整对照包括不利结果；原12项主比较Holm结论保持不变。

旧图、旧绘图代码和清单归档在archives/plotting_v1；冻结源码中的旧绘图实现保留原字节以兼容历史审计，已退出主运行流程。统计计算拆分至scripts/statistics_final.py，新绘图不触发统计重算。该模块的5张输出表已在临时目录与原结果核对一致。
