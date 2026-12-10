# 唯一正式论文图片

本目录图片直接来自用户指定的最终ZIP，按原始字节保存。figures中21张正文、12张补充图均含PNG/PDF；600 DPI，正式字体为文鼎简报宋（AR PL SungtiL GB）。未提供Word文件，已验证正文PNG与指定ZIP完全一致，没有额外声称比对Word内嵌资源。

4张静态图：Fig3-01系统架构（configs/final.yaml与仿真逻辑）；Fig3-02实际20节点、种子200的拓扑边表与候选路径；Fig3-04原GRU结构；Fig3-05冻结能源价值、滞后SOC和动态权重机制。它们不通过实验绘图脚本重画。

其余17张正文实验图与12张补充图由scripts/plot_paper.py重绘。所有数据由scripts/prepare_plot_data.py从正式数据自动提取。data/ideal_replay.csv沿用附件文件名，但集成后的提取器直接读取正式Ideal轨迹，全部2016个周期已与附件逐点核对，不再执行另一套储能公式。

复现：在项目根目录运行`python scripts/reproduce_project.py --mode quick --out reproduced/quick`。重绘支持本机Apple Songti SC或SimSun，允许字体排版差异，实验数据必须通过一致性核对。正式目录不作为重绘输出。

figure_manifest.csv为33图清单；data_sources.csv记录21份CSV来源与哈希。附件原代码、要求及验收说明的原始内容/哈希记录于delivery_checks/attachment_provenance.json，当前项目实际验收见FINAL_ACCEPTANCE.md及delivery_checks。
