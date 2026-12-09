# 最终实验运行指南

本次在 energy-aware-final 分支完成。第一版、第二版程序和输出保持不变；冻结配置来自第二版验证选择，正式实验未调参、未重训。新的物理与故障实现分别在 src/environment_final.py、src/routing_final.py、src/simulation_final.py；事务与删失计算在 src/final_support.py，统计绘图在 src/reporting_final.py。

## 已冻结的研究设计

52个条件、200—219共20个独立种子，每条件14种方法，每次7天。核心故障0/10/20/30/40%，能源normal/pv/load/grid/pv_reference/pv_stress，恢复1/2/4/8周期；节点10/20/50/100，K5/10/20，窗口5/10/20/30，隐藏16/32/64，容量50/100/200，时限50/100/200/500，固定权重、动态范围、λ、SOC滞后和失联策略单因素敏感性，并保留IID场景。消融直接使用energy_grid的14组数据，明确为别名，不重复计入样本。

主配置为对数代价、固定α=0.2、动态α范围[0.1,0.6]、λ=0。敏感性取值在正式运行前全部列入frozen_plan.json，不能据胜负选点。所有既有模型只读复用；预测器另用40200—40219独立轨迹种子测试，训练轨迹仍为10000起。

## 执行命令

在项目根目录使用已有.venv，或Python 3.12安装requirements-lock_final.txt：

```sh
python -m pytest tests -v
python formal.py --mode run --workers 3
python formal.py --mode prediction
python formal.py --mode audit
python formal.py --mode reproduce
python formal.py --mode plot
```

formal.py支持--config、--out。正式目录默认results_final/formal。重复run会验证缓存并跳过完整批次；修改配置、源模块或模型会拒绝复用冻结目录，必须选择新输出目录。checkpoint目录在本项目内按窗口/隐藏维度解析，跨机器移动完整项目时不需要修改旧冻结文件中的机器路径。

## 模型和数据位置

- checkpoints：六组已有权重、归一化、历史和测试记录；从未重训。
- results、results_v2：第一版、第二版原数据，原清单仍保留。
- results_final/formal/frozen_plan.json：正式条件、种子、方法、主检验、源码与模型哈希。
- 每个条件/种子目录：environment.npz、manifest.json、timeseries.csv.gz、metrics.csv、complete.json。
- tables：完整运行指标、均值/标准差/t置信区间、配对差、Holm校正、恢复删失统计。
- figures：自动生成PNG及PDF；figure_manifest.csv记录图的输入和绘图函数。
- prediction：五种预测器的逐样本输出及测试指标；不以验证集指标代替。
- results_final/logs：测试、运行、审计、预测和复现实际日志。

事务输出先进入.staging独立目录，所有文件和校验标志齐全后才原子重命名到正式路径；进程锁阻止相同任务同时提交。中断残留保留失败信息，重试使用新事务，不承认半成品。缓存不是对恶意攻击者的加密签名，但会检测常规损坏与配置/代码/模型错配。

## 解释边界

故障事件保留原始通信索引；正式索引=事件索引−warmup，注入起点为正式时轴三分之一。未在观察结束前重新送达的恢复运行保留为右删失，recovery_periods此时表示随访长度，不是实际恢复时延；必须同时报告recovery_censored和recovery_observed。所有方法使用同一环境、候选与随机数。

单母线合成能源模型不模拟真实潮流、频率或电压暂态。SOC来自滞后独立遥测，hold策略假设理想ACK。在线预测耗时是单链路样本，选路耗时单独记录，不声称完整网络决策实时性能。预测概率可能因RF并行浮点累加出现约1e-16的差异；复现对预测数组采用1e-12容差，对外部环境要求逐元素一致，对非计时表格采用1e-10容差。

主检验预设为六个能源场景中G_v2分别对E_tuned和R_GRU的ENS配对差，共12项，Holm控制该家族；其他比较为探索性、未统一校正。独立统计单位是20个种子，不是周期数。零差异使用p=1。结果不要求能源感知获胜；λ=0代表本次验证未选择充电价值项，不能据此主张其有效。
