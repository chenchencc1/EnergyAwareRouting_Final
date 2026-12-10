# EnergyAwareRouting_Final：课程论文实验项目

本项目研究GRU预测驱动路由、通信故障与微电网能源运行的耦合，以及能源感知机制在可靠性、时延与缺供电量之间的权衡。通信链路状态由马尔可夫或IID环境生成，预测器利用历史探测信息估计成功概率；路由与单储能设备调度共同影响缺供电量ENS和SOC。

正式研究框架、算法和参数已冻结。工程交付包含16项测试、52个条件、20个正式随机种子200—219、14种对照方法，共1,040组条件—种子环境、14,560次正式方法运行。预测评估使用独立派生轨迹40200—40219，模型已训练并随项目交付。

## 主要结论

GRU预测相对EWMA具有预测精度收益；路由结果需要结合通信与能源状态解释。能源感知V2与调优固定权重及可靠性优先基线的12项预设ENS主比较，经Holm校正均未达到0.05显著水平，不能宣称全面最优。冻结充电价值系数λ为0，因此正式结果不能单独证明充电价值项的贡献。结果来自单储能、单母线的合成离散仿真，不能视为现场电网或潮流暂态验证。

## 项目结构与正式结果

|位置|内容|
|---|---|
|`src/`|冻结算法、环境、预测和仿真源码；包括为历史源码哈希校验保留的两个reporting文件，主流程不调用旧绘图|
|`configs/final.yaml`|冻结参数及种子定义|
|`checkpoints/`|六组已有模型、归一化参数和训练历史|
|`results_final/formal/`|52×20组原始环境、逐周期轨迹、指标及完成标记|
|`results_final/formal/tables/`|全部运行、均值/标准差/95%区间、配对比较、Holm和恢复统计|
|`results_final/formal/prediction/`|独立预测评估、既有推理耗时和代表性轨迹|
|`results_final/paper_figures/figures/`|唯一正式论文图片：附件原字节的21张正文图、12张补充图，PNG/PDF各33个|
|`results_final/paper_figures/data/`|正式绘图CSV；已逐项与原始数据核对|
|`scripts/`|统计、绘图数据提取、附件绘图程序适配、产物检查及复现编排|
|`delivery_checks/`|实际执行日志、附件来源、哈希、核对结果与验收证据|

论文图片以用户指定ZIP为唯一正式版本，21张正文PNG与该ZIP逐字节一致。未提供Word文件，故没有声称另行比对Word内嵌图片。4张架构、拓扑及模型机制示意图为静态资产，来源依据见图表清单；其余17张正文实验图与12张补充图均由Python重绘。

## 安装与测试

推荐Python 3.12及macOS或Linux；Windows请使用WSL（事务锁依赖fcntl）。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock_final.txt
python -m pytest tests -q
```

预期16项测试通过。ZIP解压环境不需要`.git`；新运行的`runtime.json`在没有Git时记录`commit: null`，仍记录源码和模型哈希。

正式PNG/PDF使用文鼎简报宋（AR PL SungtiL GB，PDF内部名BousungEG-Light-GB）。重绘支持用户本机合法安装的Apple Songti SC或SimSun；字体文件不随项目分发。macOS默认使用Apple简体常规宋体；也可传`--font /绝对路径/字体文件`。不同字体和系统允许合理的渲染差异，绘图数据须通过一致性核对。

## A. 快速复现：已交付数据 → 29张实验图

```sh
python scripts/reproduce_project.py --mode quick --out reproduced/quick
python scripts/check_paper.py --paper reproduced/quick/paper_figures --report reproduced/quick/paper_check.json
```

快速模式从正式CSV、NPZ、JSON及逐周期记录提取21份绘图CSV，逐项核对附件数据，再重绘29张实验图，并将4张静态图按原字节复制到独立输出目录。Fig4-08的Ideal直接提取正式Ideal逐周期记录；未以手工数值或仅汇总相等替代逐点检查。默认不训练模型或运行正式仿真。字体示例：

```sh
python scripts/reproduce_project.py --mode quick --out reproduced/songti --font /System/Library/Fonts/Supplemental/Songti.ttc
```

## B. 完整复现：已有模型 → 全部正式实验 → 论文图片

以下命令将重新执行全部14,560次方法运行，耗时较长且另需约8GB以上空间；本次整理没有执行这项全量重跑。

```sh
python scripts/reproduce_project.py --mode full --out reproduced/full --workers 3
```

完整模式依次执行正式仿真、独立预测评估、数据审计、统计计算、绘图数据提取、29图重绘、静态图复制和产物核验，所有新结果位于独立目录。算法参数和模型仍使用冻结版本，推理耗时及路由墙钟时间可能因机器而变。

## 独立检查命令

```sh
# 正式数据完整性审计，报告写到独立目录
python audit_portable.py --source results_final/formal --report reproduced/checks/audit.json
# 从逐运行指标重算5张统计表，不覆盖正式表
python scripts/statistics_final.py --source results_final/formal --out reproduced/statistics
# 提取并逐项核对附件CSV
python scripts/prepare_plot_data.py --source results_final/formal --out reproduced/data_check/paper_figures/data --verify-reference
# 代表性七日、14方法复现；排除墙钟耗时列后核对
python scripts/reproduce_final.py --source results_final/formal --out reproduced/representative
# 核验唯一正式图片的附件字节、600 DPI、字体嵌入及数据清单
python scripts/check_paper.py --report reproduced/checks/paper.json
```

详细运行接口见[FINAL_RUN_GUIDE.md](FINAL_RUN_GUIDE.md)，实际验收记录见[FINAL_ACCEPTANCE.md](FINAL_ACCEPTANCE.md)。所有新实验和重绘默认使用`reproduced/`，不得指向正式交付目录。
