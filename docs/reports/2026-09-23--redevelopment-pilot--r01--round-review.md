---
type: results-report
date: 2026-09-23
experiment_line: redevelopment-pilot
round: 1
purpose: round-review
status: active
source_artifacts:
  - artifacts/reports/primary-v2/analysis-report.md
  - artifacts/reports/primary-v2/stats-appendix.md
  - artifacts/reports/primary-v2/figure-catalog.md
linked_experiments:
  - Experiments/Redevelopment Plan.md
linked_results:
  - Results/Redevelopment Pilot 2026-09-23.md
---
# Redevelopment Pilot / Round 1 / Round Review / 2026-09-23

## Executive Summary

重开发平台已完成真实项目闭环：72 个主要对照任务和16个扩展任务均有可追溯的最终原程序重测结果。主要任务53个达到目标全覆盖、9个停滞、10个被供应商以 `invalid_prompt` 拒绝；拒绝前已接纳套件保留并统一重测，未删除这些任务。平台已具备正式实验运行、恢复和复算能力；本轮不支持方法优越性结论。

## Experiment Identity and Decision Context

本轮回答“实现能否支撑公平、可审计的测试生成对照”，为正式CM/PY实验提供工程依据。生成代码冻结于 `c5a4dba`；主要结果的离线统一评价冻结于 `347ae9d`，扩展结果的评价冻结于 `a506148`。原始checkpoint、请求、响应和失败日志均保留。历史论文表格未用作新结果，旧实验、CoverUp参考仓库和Overleaf均未修改。

## Setup and Evaluation Protocol

3个项目：codetiming、python-string-utils、flutils；6个预选方法，其中2个按事先阈值属于复杂方法。4组full/CFG × retain/reset，静态预取摘要一致，每格3个独立重复，共72run。每run最多$0.15、12次调用、8个候选、连续3次无增益；预算使用单一$200授权账本。

候选只在只读原源码的Bubblewrap环境执行。必须通过完整套件稳定重放且有新增覆盖才接纳；skip/xfail/失败不计通过。最终指标再次重测，branch分母来自SlipCover。无branch的任务为NA。原始62个完成结果的初始/最终覆盖及valid标志与统一重测全部一致；10个拒绝任务从完整保留的套件得到部分或零覆盖，不虚构缺失指标。

## Main Findings

| 策略 | 独立run | Line macro | Branch macro | 已知API成本USD | 请求数 |
|---|---:|---:|---:|---:|---:|
| CFG/reset | 18 | 77.67% | 73.10% | 0.010852 | 38 |
| CFG/retain | 18 | 94.24% | 92.86% | 0.017435 | 43 |
| Full/reset | 18 | 83.13% | 79.52% | 0.011708 | 39 |
| Full/retain | 18 | 77.57% | 72.86% | 0.014953 | 36 |

145个候选中79个执行通过、49个断言失败、13个运行失败、4个格式/语法失败。候选有效率54.48%，是跨所有尝试的候选级比例，不是独立run成功率，也不是单测用例级比例。主要pilot已知成本$0.054947245；11个无usage的请求保留$0.016518375预留，不能把已知金额当作最终发票。

扩展16run覆盖dependency slicing、demand/hybrid、实际LLMLingua2压缩以及模块统一预算：10个目标完成、3个停滞、1个tool_limit、1个prompt_rejected、1个round_limit。所有任务保留结果，属于工程验证而非完整重复消融。

历史CoverUp适配保留原生分段、提示和接纳循环。一次24调用上限试跑生成8个文件，共享执行器重测通过，codetiming._timers行覆盖90.48%、分支覆盖100%；该run按预算停止，不是上游完整三pass复现。Pynguin三个10秒search种子均生成输出，但保留的skip/xfail使共享规则拒绝整套覆盖计入。这是失败诊断，不能据此宣称方法优于Pynguin。

同起点历史实验在bump_version上验证三组共享初始suite/coverage；history和relevant首轮API输入均11223token。clean最终100%/100%，其余两组98.15%/96.43%，但每组仅1run且relevant有显式padding，此结果只验证干预流程，不支持历史污染的因果结论。

## Statistical Validation

统计单位为独立run，项目为聚类单位。报告每任务、策略和预算的repeat均值/样本SD，以及同任务同repeat配对差和项目bootstrap95%区间。主要分析只有3个有意选择的项目；12个探索性line/branch对比使用项目级精确符号置换并作Holm校正，所有校正p均为1。主表SD包含任务异质性，不能当作估计误差。无显著优胜策略，也不把CFG/retain的较高点估计用于改变主实验假设。

## Figure-by-Figure Interpretation

- `artifacts/reports/primary-v2/coverage_endpoints.png/.pdf`：每点一个独立run，显示目标饱和、低覆盖和成本离散；不可把点数当作独立项目数。未知费用或不可比较wall时间按明示规则不进入对应坐标轴。
- `artifacts/reports/primary-v2/figures/coverage_cost_prefixes.png/.pdf`：每条线是一run的accepted-suite前缀。失败候选消耗费用但不增加覆盖，少数任务较长时间停滞。前缀不是独立预算实验，不能替代从相同初始suite重新开始的多预算run。

两图支持选择更有区别的正式预算和样本，不能单独证明裁剪有效。CSV保留所有数值和排除标志。

## Failure Cases / Negative Results / Limitations

- API拒绝是实际供应商返回，已保留原文与请求哈希；未规避过滤、改提示重发或静默删行。新实现将终止原因持久化并重测部分suite；同一终止请求不会在恢复时再次发送。
- CFG69个构造的上下文中64个有保守回退原因，其中包括目标已经完成后的未发送视图；5个无回退。Try、Lambda、ListComp和未映射目标限制本轮对“裁剪机制”的证据。不能将最终覆盖差直接归因于裁剪。
- c5a4dba原wall时间遗漏初始化；拒绝任务的wall为显式mtime代理并排除时间比较。后续代码已把初始化、首轮压缩与最终重放纳入时间，记录实际超额；本轮API费用不受此计时问题影响。
- 原始扩展批次有一个tool_limit结果保留pending工具回复；旧离线评价器误拒绝。该失败和v1汇总已保留，修复后所有16run在v2中统一重测。
- 原版CoverUp的历史模型/系统环境复现与Luna适配轨道不同；Pynguin代际环境也不同。正式比较须固定相同评价单位及资源协议。

## What Changed Our Belief

运行底座、可信指标和恢复能力已有真实证据；“裁剪＋reset一定更好”仍未得到支持。主要不确定性已转为供应商拒绝率、保守回退比例与全模块任务复杂度，后续应据此设计正式实验而非扩大容易样本的重复。

## Next Actions

1. 保留4种机制组，正式最少3次独立重复；计算资源充足时预先固定5次，不能看到结果后挑best-of。
2. 509模块×4策略×3repeat×$0.01/$0.03两档的草案共有12216run，上限合计$244.32，超过当前$200授权；因此只生成dry-run矩阵，不启动、不增加账本上限。若后续仍限定$200，应事先采用较小范围或较低预算并重新冻结协议。
3. 方法级pilot平均费用不能直接外推全模块成本。正式启动前检查模块输入预留上限、供应商拒绝和复杂子组回退率；使用已实现的失败记录保留全部任务。
4. 论文更新等正式证据冻结后进行；当前允许写“平台和pilot已完成”，不允许写“主实验已完成”或方法普遍优越。

## Artifact and Reproducibility Index

- 规格与状态：`docs/REDEVELOPMENT_PLAN.md`、`docs/IMPLEMENTATION_STATUS.md`。
- 分析三件套和数值：`artifacts/reports/primary-v2/`；复算脚本 `scripts/analyze-pilot.py`。
- 原始生成：`artifacts/pilot-v1/`、`artifacts/pilot-extensions-v1/`；统一评价：`artifacts/primary-finalized-v1/`、`artifacts/extensions-finalized-v2/`。
- API账本及凭据过滤日志：`artifacts/api-budget.json`、`artifacts/api-calls/`。
- 基线与历史干预：`artifacts/coverup-project-pilot-v2/`、`artifacts/pynguin-project-pilot-v1/`、`artifacts/history-pilot-v1/`。
- 正式准备：`benchmarks/manifests/environment-verified-inventory.json`；24个环境独立重建，509次导入/覆盖分母一致，0个模块被静默排除。
- 代码、环境和工件清单以 `docs/release-evidence.json` 为交付索引；报告不会修改原始结果。
