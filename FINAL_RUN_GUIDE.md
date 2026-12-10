# 运行与复现指南

先按README安装锁定依赖并激活虚拟环境。全部路径可使用绝对路径；在项目根目录执行以下命令。无Git的ZIP解压环境受支持，不分发系统字体。

## 快速方式

```sh
python scripts/reproduce_project.py --mode quick --out reproduced/quick
```

该命令提取并核对21份CSV，生成17张正文实验图和12张补充图，复制4张静态示意图，生成新清单并核验33组PNG/PDF。原论文图片不会被覆盖。可使用`--font`指定Apple Songti SC、SimSun或本机文鼎简报宋；字体变化可以影响排版，不允许改变实验数值。正式附件图使用文鼎简报宋。

输出：`reproduced/quick/paper_figures/data/`、`figures/`、`data_extraction.json`、`figure_manifest.csv`、`data_sources.csv`、`verification.json`及`reproduced/quick/reproduction_checks.json`。

## 完整方式

```sh
python scripts/reproduce_project.py --mode full --out reproduced/full --workers 3
```

完整方式读取现有模型和冻结配置，执行52条件×20种子×14方法；之后运行预测评估、审计、统计、数据提取和绘图。大规模实验应预留足够时间和存储；本次提交整理只实际重跑代表性七日单例，未重新训练或执行全量实验。

等价分步命令：

```sh
python formal.py --mode run --out reproduced/full/formal --workers 3
python formal.py --mode prediction --out reproduced/full/formal
python formal.py --mode audit --out reproduced/full/formal
python formal.py --mode stats --out reproduced/full/formal
python formal.py --mode prepare --out reproduced/full/formal --paper-out reproduced/full/paper_figures
python formal.py --mode plot --out reproduced/full/formal --paper-out reproduced/full/paper_figures
python formal.py --mode check --paper-out reproduced/full/paper_figures
```

`plot`会再提取一次该输出目录的数据，确保绘图输入来自同一批结果。只绘图而不改变数据时：

```sh
python scripts/plot_paper.py --data reproduced/quick/paper_figures/data --out reproduced/manual/figures
```

此底层命令仅输出29张实验图；完整清单、静态资产复制和自动核验请使用快速方式。

## 统计与审计

```sh
python audit_portable.py --source results_final/formal --report reproduced/checks/audit.json
python scripts/statistics_final.py --source results_final/formal --out reproduced/statistics
python scripts/prepare_plot_data.py --source results_final/formal --out reproduced/compare/paper_figures/data --verify-reference
python scripts/reproduce_final.py --source results_final/formal --out reproduced/representative
python scripts/check_paper.py --paper results_final/paper_figures --report reproduced/checks/paper.json
```

统计入口读取逐运行指标，要求该来源目录有通过审计的`audit_final.json`，生成all_runs、summary_ci95、paired_differences、primary_holm和recovery_censoring五张表。正式目录审计报告写入独立位置；复现实验目录的审计报告允许写入该新目录，供后续统计使用。审计会核对冻结源码、模型、缓存文件和物理/通信执行轨迹。

## 数据与统计定义

正式种子200—219；独立预测轨迹40200—40219。均值、标准差及双侧95% t区间以20个种子为单位；配对差异按种子配对，12项预设ENS主比较统一Holm校正。恢复CSV保留删失，图形使用统一随访上限τ的KM限制平均等待周期与500次种子级自助法区间；随机种子由场景和方法哈希固定。节点图和环境图直接提取ontime；相关pdr与ontime在正式表中逐项相等，不改写任何统计表。

Fig3-03为故障比例0.2、种子200的原始链路；Fig4-04为派生轨迹40200、链路0；Fig4-08为光伏压力、种子200。它们均非20个种子的平均轨迹。Ideal的2016个周期由原始记录直接提取，随包复算记录已逐点核对。

所有算法/模型/参数、CSV/JSON/NPZ及原始轨迹哈希见`delivery_checks/scientific_hashes_before.json`和`scientific_hashes_after.json`。绘图清单记录来源、统计定义与输出哈希；附件及原说明的来源证据在`delivery_checks/attachment_provenance.json`。
