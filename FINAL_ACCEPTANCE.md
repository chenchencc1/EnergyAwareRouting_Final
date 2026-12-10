# 最终课程论文提交验收报告

基于远端main的7b5eed9d3cbc7543afde105a035632eeb04239ff整理。用户提供的最终论文图表ZIP是唯一正式绘图版本，附件SHA256及完整文件哈希见delivery_checks/attachment_provenance.json。

本次仅做工程整合、绘图替换、旧文件清理和复现入口完善。未重新训练模型，未重跑全量正式实验；代表性七日重跑和全部29张实验图重绘均已实际执行。

## 实际验收

|检查|实际结果与证据|
|---|---|
|16项测试|工作目录16/16通过；无.git的实际ZIP解压副本16/16通过，日志tests.log、zip_tests.log|
|正式数据完整性|52条件×20种子=1040/1040记录通过审计；14方法共14560次正式运行；缺失0、无效0，formal_audit.json与audit.log|
|附件原图|21正文＋12补充，PNG/PDF各33个；全部与附件字节一致，600 DPI、字体嵌入；official_paper.json|
|静态资产|Fig3-01、02、04、05共4张静态示意图按原字节保存，绘制依据见figure_manifest.csv|
|CSV逐项核对|21份绘图输入全部从正式CSV/NPZ/JSON/逐周期记录重新提取并核对通过；data_extraction.json|
|Ideal逐点检查|Fig4-08的Ideal直接与光伏压力场景种子200原始记录2016周期比对；最大绝对差约5.4e-13，容差1e-10；ideal_period_comparison.json|
|统计核对|独立重算全部5表并与正式表比较通过；另构建没有tables目录、仅有1040份指标和审计元数据的来源目录，同样能独立生成5表并核对；statistics_comparison.json、statistics_independent.json|
|七日复现|energy_grid/200、14方法、7日单例重跑通过；确定性环境相同，预测浮点容差1e-12，排除routing_us墙钟列；representative.json|
|全部实验图重绘|17正文实验图＋12补充图=29张，另复制4张静态图；图像600 DPI、PDF嵌入字体、清单与CSV检查通过；quick_result.json、repainted_paper.json、quick.log|
|无Git独立运行|实际构建并解压不含.git的完整ZIP，16项测试和29图重绘通过；冻结入口生成commit:null，52条件、20种子和14方法；zip_validation.json|
|科研保护|6413个算法源码、模型、冻结配置、正式数据/统计/日志文件的前后SHA256完全相同；scientific_hashes_before.json、scientific_hashes_after.json及hash_comparison.json|
|旧图清理|旧绘图归档、旧PNG/PDF、重复绘图脚本和旧清单从main清理；冻结范围内src/reporting.py和reporting_final.py原字节保留，所有旧绘图调用解除；Git历史不重写|
|依赖与字体|使用现有锁定Python3.12环境实际运行。正式附件为文鼎简报宋；重绘实际使用本机Apple Songti SC简体常规字形。支持本机SimSun，不分发系统字体|

所有证据文件均位于delivery_checks。未提供Word论文文件，因此验证的是正文PNG与用户指定正式ZIP逐字节相同，未额外声称独立比对Word内嵌图片。原始附件说明与验收陈述保存在来源JSON中，当前项目通过情况以本报告和实际日志为准。

## 科研结果保持不变

以下12项主比较直接从正式primary_holm.csv读取，均未通过0.05阈值。不能宣称能源感知算法全面最优；λ=0也不支持单独归因充电价值项。GRU预测驱动、通信与能源耦合以及多目标权衡仍为研究重点。全部实验为单储能、单母线合成离散仿真。

|场景|比较|配对ENS差（kWh）|95% CI|Holm p|
|---|---|---:|---|---:|
|energy_grid|G_v2 minus E_tuned|0.2644|[-1.2811, 1.8100]|1|
|energy_grid|G_v2 minus R_GRU|-0.5657|[-1.2517, 0.1204]|0.8048|
|energy_load|G_v2 minus E_tuned|0.2682|[-1.3421, 1.8784]|1|
|energy_load|G_v2 minus R_GRU|-0.5844|[-1.2937, 0.1249]|0.8048|
|energy_normal|G_v2 minus E_tuned|-0.2126|[-1.1270, 0.7018]|1|
|energy_normal|G_v2 minus R_GRU|-1.6744|[-3.2970, -0.0518]|0.5252|
|energy_pv|G_v2 minus E_tuned|-0.2126|[-1.1270, 0.7018]|1|
|energy_pv|G_v2 minus R_GRU|-1.6744|[-3.2970, -0.0518]|0.5252|
|energy_pv_reference|G_v2 minus E_tuned|-0.2126|[-1.1270, 0.7018]|1|
|energy_pv_reference|G_v2 minus R_GRU|-1.6744|[-3.2970, -0.0518]|0.5252|
|energy_pv_stress|G_v2 minus E_tuned|0.1201|[-0.9308, 1.1710]|1|
|energy_pv_stress|G_v2 minus R_GRU|-1.4382|[-3.0867, 0.2103]|0.7525|

## 可执行复现命令

```sh
python -m pytest tests -q
python scripts/reproduce_project.py --mode quick --out reproduced/quick
python scripts/check_paper.py --paper reproduced/quick/paper_figures --report reproduced/quick/paper_check.json
python audit_portable.py --source results_final/formal --report reproduced/checks/audit.json
python scripts/statistics_final.py --source results_final/formal --out reproduced/statistics
python scripts/reproduce_final.py --source results_final/formal --out reproduced/representative
```

完整全量复现的运行接口已经提供，本次未实际执行全量重跑：

```sh
python scripts/reproduce_project.py --mode full --out reproduced/full --workers 3
```

所有新输出默认位于reproduced，正式交付数据与论文原图均受保护。渲染差异允许来自字体、操作系统和依赖实现；数值核对不允许因此跳过。计时指标重跑时依机器变化，不据此修改正式结果。
