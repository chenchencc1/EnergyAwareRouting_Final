# 已退役绘图系统归档

此目录保存原43组PNG/PDF、原figure_manifest.csv及原绘图代码副本，供历史追溯，不作论文正式图片。

冻结计划包含全部src/*.py的字节哈希，因此src/reporting.py、src/reporting_final.py仍以原字节保留在原位置，归类为冻结兼容副本；formal.py已不调用它们。scripts/diagram_layout_final.py也已退出主流程。正式绘图入口是scripts/plot_paper.py。

原results_final/formal/figure_manifest.csv按用户要求保留CSV原件；正式清单在results_final/paper_figures/figure_manifest.csv。原验收报告不改写。

统计计算单独保存在scripts/statistics_final.py中，保留审计门槛、均值、标准差、t区间、配对比较、Holm校正及恢复汇总；临时目录重算已与原5张统计表核对一致。新绘图入口只读原统计结果，不调用重算。
