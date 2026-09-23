# V9 开发结论：保守覆盖比较与分支机制通过

**固定六模块、各五重复，V9相对既有native CoverUp的line差保守范围为[+7.500267,+17.500267] pp，branch为[+4.977039,+14.977039] pp；source+anchors分支减少19.7932%。** 两项差值下界均严格为正，分支减少超过预定10%，请求分支证据1163/1163保留，结果为 `conservative_directional_pass`。独立审计通过。

这是 `development_known_native_baseline`：30个新V9 Adaptive运行配对复用全部30个已观察的native结果，没有新增native调用，不是fresh confirmation或统计总体优越性。区间是预定无效覆盖处理规则下的确定性边界，不是置信区间。V8原全有效性门仍为unresolved，其历史结果没有被追认通过。

V9全部30个最终suite有效且非空。Native仍为26个有效非空、一个有效空suite、三个flutils显式skip的算法性无效suite；按预先绑定契约，这三个未知native覆盖分别取[0,1]，不清理suite、不补零、不以两次成功重复代替五重复。所有模块与重复保留，六模块均有原始branch universe。

| 模块 | V9 line% | Native line% | V9 branch% | Native branch% | line差pp | branch差pp |
|---|---:|---:|---:|---:|---:|---:|
| pysnooper/utils.py | 92.3333 | 99.3333 | 90.8333 | 99.1667 | -7.0000 | -8.3333 |
| ansible/utils/jsonrpc.py | 92.6829 | 66.5854 | 97.5000 | 61.2500 | +26.0976 | +36.2500 |
| blib2to3/pgen2/parse.py | 56.0784 | 34.7059 | 30.3226 | 18.0645 | +21.3725 | +12.2581 |
| codetiming/_timers.py | 100.0000 | 90.9524 | 100.0000 | 100.0000 | +9.0476 | +0.0000 |
| flutils/packages.py | 100.0000 | NA | 100.0000 | NA | [+0.0000, +60.0000] | [+0.0000, +60.0000] |
| string_utils/validation.py | 84.9032 | 89.4194 | 82.1875 | 92.5000 | -4.5161 | -10.3125 |

模块均值覆盖全部五个预定重复；flutils native均值为NA，差值用预定保守范围。PySnooper和validation仍低于native，不能把总体有限样本方向解读为逐模块都赢。

| 全批用量（每臂30运行） | V9 Adaptive | 复用 Native |
|---|---:|---:|
| calls（含unknown） | 247 | 818 |
| 已知input | 462298 | 1136765 |
| input总量容许区间 | [462298, 473125] | [1136765, 1142624] |
| 已知output | 67922 | 99510 |
| output总量容许区间 | [67922, 72018] | [99510, 101558] |
| unknown请求 | 2 | 1 |
| 已知USD | 0.058562260 | 0.102056615 |
| unknown预留USD | 0.003401375 | 0.001756375 |
| USD总量容许区间 | [0.058562260, 0.061963635] | [0.102056615, 0.103812990] |

全批input节省保守范围为 58.3797%–59.5407%；calls减少 69.8044%。这些是全批总量而非模块等权效率，也不是统计区间。unknown不补零，无pending请求，native费用是已发生基线费用而非V9新付费。

冻结生成器为 `a2c8060293edc0a3b958b2bcaf27dec790633021`；新策略仅opt-in `compact_on_truncation`，模型Luna/none、输出2048与28calls/250ktokens/USD0.25/1800秒等预算保持。两臂普通请求温度0，但共享引擎格式修复可用0.7/top_p0.95，native始终0；不能声称所有解码完全相同。源码、canonical环境、原始universe、精确30对IDs及复用回执均由manifest绑定。

**修复归因须限定。** validation的V8 repeat0三次真实provider截断、最终有效空suite0覆盖；V9 repeat0达到100%/100%，但这一新运行没有发生provider截断，因而不能称作“compact修复直接救回同一回复”。其余四个V9重复各发生一次截断并进入新处理路径，最终都在round_limit停止，line/branch如下：

| repeat | V8 line/branch% | V9 line/branch% | V9实际provider截断 | V9 stop |
|---|---:|---:|---:|---|
| 0 | 0.0000/0.0000 | 100.0000/100.0000 | 0 | targets_complete |
| 1 | 100.0000/100.0000 | 84.5161/79.6875 | 1 | round_limit |
| 2 | 100.0000/100.0000 | 80.6452/76.5625 | 1 | round_limit |
| 3 | 100.0000/100.0000 | 80.0000/79.6875 | 1 | round_limit |
| 4 | 100.0000/100.0000 | 79.3548/75.0000 | 1 | round_limit |

validation均值由V8的80%/80%变为84.9032%/82.1875%，但不是四个原100%重复也全部改善。Black的V9覆盖亦低于V8。不同批次重新生成并非配对相同模型随机输出，不能把批次差全部归因于截断修复。原始候选执行结果仍有137 passed、59 assertion、41 runtime、10 syntax；最终suite有效不等于每次原候选有效，salvage/接纳与原始执行分开报告。

本次总体开发通过不证明代码消除独立导致覆盖或成本优势。已有V8轨迹显示Ansible/Black首轮完整模块提示及passing-test salvage贡献了大部分覆盖；source reconstruction、作用域缩小、reset和指导尚未通过这里的比较分离。专门的reconstruct vs完整原模块prompt_only两臂60运行计划仍guarded、未启动；实现已通过25项focused真实执行测试，不能写成已有消融结果。固定新验证与正式研究样本仍保留，不在本报告中宣布启动或更换方法。

独立审计核验30 checkpoint、1065个精确API audit关联、1685个freeze hash、1240个report provenance hash，并重新计算179个实际上下文的分支暴露。主门为固定六模块宏平均19.7932%；pooled postgain458/1428=32.0728%仅为次要统计，不能互换。

证据：
- [完整比较](/root/SANER-2027/coverage-adaptive-testgen/artifacts/reports/module-elimination-dev-v9/native-comparison/comparison.json)
- [分支门](/root/SANER-2027/coverage-adaptive-testgen/artifacts/reports/module-elimination-dev-v9/branch-gate.json)
- [独立核验](/root/SANER-2027/coverage-adaptive-testgen/artifacts/module-elimination-v9-independent-audit/verification.json)
- [截断与validation转移核验](/root/SANER-2027/coverage-adaptive-testgen/artifacts/module-elimination-v9-independent-audit/validation-transitions-verified.json)
- [身份及回执manifest](/root/SANER-2027/coverage-adaptive-testgen/artifacts/reports/module-elimination-dev-v9/comparison-manifest.json)
- [冻结开发协议](/root/SANER-2027/coverage-adaptive-testgen/docs/module-elimination-v9-protocol.md)
