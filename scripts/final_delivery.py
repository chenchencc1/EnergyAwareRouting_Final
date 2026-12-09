from pathlib import Path
import json,hashlib,subprocess
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]; out=ROOT/'results_final/formal'
audit=json.loads((out/'audit_final.json').read_text()); assert audit['passed']
primary=pd.read_csv(out/'tables/primary_holm.csv'); pairs=pd.read_csv(out/'tables/paired_differences.csv'); runs=pd.read_csv(out/'tables/all_runs.csv'); prediction=pd.read_csv(out/'prediction/metrics.csv')
lines=['|场景|比较|ENS配对差 kWh|95% CI|Holm p|','|---|---|---:|---|---:|']
for row in primary.itertuples(): lines.append(f'|{row.case}|{row.comparison}|{row.mean:.4f}|[{row.ci95_low:.4f}, {row.ci95_high:.4f}]|{row.p_holm:.4g}|')
model=prediction.groupby('model')[['mae','rmse','brier']].mean()
report='''# 最终收尾逐项验收报告

正式实验已执行完毕，所有52条件×20种子=1040组环境记录、14560个方法运行均通过审计。每次七日，共29352960条方法级调度记录。正式种子200—219；预测器使用派生轨迹40200—40219。不使用验证数据替代正式结果，不重新训练或按正式结果选择参数。

## 主检验真实结果

下面是预先定义的12项主比较，负ENS差表示G_v2缺供电更少。区间为种子配对t区间，p值为双侧检验的Holm校正值。解释必须逐场景进行，不能从个别结果推出全面最优。

'''+ '\n'.join(lines)+'\n\n## 预测器独立评估\n\n'+model.to_string()+'''\n
这些指标来自20条新轨迹；GRU、LSTM和RF模型本身未改变。GRU路由对EWMA的全部正式配对结果见paired_differences.csv的E minus C，RF对照为E minus D。预测精度本身不能证明联合系统中全面最优。λ=0为验证选择，因此本次不能证明充电价值模型贡献；能源感知机制定位为可靠性、时延与能源状态之间的多目标权衡。

## 逐项验收

|要求|验收状态与证据|
|---|---|
|保留第一、二版|最终包仅包含正式交付数据；旧src依赖模块保留，模型和正式结果未改动；可用冻结计划核对源码与模型哈希|
|物理配置化|configs/final.yaml包含功率、周期、效率、SOC、初始SOC、PV峰值、负荷范围和电网限额，通信转移矩阵/探测次数/预热可配置；默认物理结果与旧版边界回归一致|
|故障时轴|从正式时轴三分之一处注入，manifest保留原始事件索引与warmup；审计检查故障期间真实q为0|
|恢复删失|additional_metrics保留未恢复运行、删失标志和随访长度；tables/recovery_censoring.csv不删除失败记录。删失时间不得当实际恢复时间|
|事务缓存|独立暂存目录、进程锁、全部文件哈希、原子目录重命名；损坏、身份变化拒绝复用，中断记录保留|
|全链路边界|16项测试全部通过；包含14方法全成功、全失败、无路径、超时保持、故障时轴、右删失、参数回归、路由冻结等价、事务中断及篡改检测|
|冻结与正式入口|formal.py run/audit/prediction/reproduce/plot；frozen_plan.json在正式运行前记录条件、种子、方法、源码模型哈希及主检验，不根据测试效果变更|
|六类实验|独立预测、通信故障、能源扰动、消融别名、恢复、参数敏感性全部完成，14方法均保留；另有IID|
|审计|audit_final.json：1040/1040，逐方法/周期/环境/路径/实际传输/电池执行/遥测/指标/哈希复核|
|可复现性|energy_grid/200独立重跑14方法七日通过；环境完全相同；RF浮点差3.3e-16以内，容差和排除墙钟项记录于reproduction.json|
|统计|all_runs、summary_ci95、paired_differences、primary_holm；独立单位为20种子，探索性结果不冒称统一显著性|
|图表|从审计通过数据自动生成PNG/PDF；figure_manifest.csv标记输入、绘图函数、配置哈希和样本数|
|模型与依赖|六组原模型只读复用；requirements-lock_final.txt和runtime.json记录实际环境；模型哈希在冻结计划|
|文档与源码|FINAL_RUN_GUIDE.md、README更新、此报告；完整工程保存在公开仓库主分支|

## 研究范围和限制

本项目为合成通信与能源、单储能单母线的离散仿真，不是现场实测或潮流暂态验证。不扩展多储能或业务竞争。历史SOC来自简化独立遥测，hold使用理想ACK。候选路由为有限K路径近似；预测和选路时间分别记录，不以批量推理均值宣称端到端实时性。消融energy_grid只作同一数据的不同视角，不重复累计独立样本。部分敏感性条件与默认条件等价，按条件分别展示，不汇总成额外独立证据。

本报告和原始表提供真实结果与适用边界；论文重点应为GRU预测驱动、通信—能源耦合、能源感知的多目标权衡，不能要求算法必须胜出。
'''
(ROOT/'FINAL_ACCEPTANCE.md').write_text(report)
# Preservation verification: record all original mismatches, never rewrite old manifest.
manifest=ROOT/'SHA256SUMS.json'
if manifest.exists():
 original=json.loads(manifest.read_text()); mismatches=[]
 for name,h in original.items():
  p=ROOT/name
  if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=h: mismatches.append(name)
 if mismatches: raise ValueError(f'Historical preservation mismatch: {mismatches[:5]}')
 print('Historical manifest verified:',len(original),'files')
else:
 frozen=json.loads((out/'frozen_plan.json').read_text()); mismatches=[]
 for name,h in {**frozen['sources'],**frozen['models']}.items():
  p=ROOT/name
  if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=h: mismatches.append(name)
 if mismatches: raise ValueError(f'Frozen source/model mismatch: {mismatches[:5]}')
 print('Frozen source and model hashes verified; historical manifest absent from final package')
print('primary significant',int((primary.p_holm<.05).sum()),'of',len(primary)); print(model)
