# 正式配对研究范围迁移草案：480 → 648

状态：只读核对与范围规划，未生成648个新运行ID、未准备付费启动。原 `formal-candidate-v6` 四份文件保持不变，公共实现、原生环境和正式统计协议尚未冻结。本计划保留原研究问题、24模块/12项目、固定8模块辅助子集及repeat0–2；没有用开发结果筛掉困难项目。

独立读取 `expected.json` 得到480项：456 engine、24 native；24目标、12项目、每项目两模块。每项上限均为12calls/125000tokens/USD0.15。实际core四臂各72，history retain两臂各24，support24、dependency两臂各24、static_slice24、LLMLingua2 24、native24。旧 `reuse` 有48条history_2x2配对与24条其他辅助引用，不是额外72次运行。

| 研究部分 | 原480项 | 新范围 | 新增 | 要保持的比较条件 |
|---|---:|---:|---:|---|
| core Full/CFG/legacy/Adaptive | 288 | 288 | 0 | 全24模块×3重复×4臂，统一当前branch_focus/reset |
| native CoverUp | 24 | 72 | 48 | 从固定8辅助模块扩到全部24模块，全部3重复，作为主要覆盖基线 |
| 完整模块prompt_only | 0 | 72 | 72 | 全24模块×3，Adaptive指导与其他组件相同，仅源码呈现不同 |
| history Full/Adaptive × reset/retain | 48新增retain，reset复用core | 96 | 48 | 固定8×3×2策略×2history，全部all_remaining |
| support | 24 | 24 | 0 | 固定8×3，匹配同设置core Adaptive |
| demand/hybrid dependency | 48 | 48 | 0 | 固定8×3×2，匹配共同prefetch控制 |
| static slice / LLMLingua2 | 48 | 48 | 0 | 固定8×3×2，保持原传统切片/通用压缩问题 |
| **合计** | **480** | **648** | **168** | **576 engine + 72 native** |

算术：480+48+72+48=648；648×12=**7776calls**，×125000=**81,000,000tokens**，×USD0.15=**USD97.20**。这只是逐run上限之和，不是预期花费或已获全局预留。旧480的5760calls/60Mtokens/USD72同步变为上述值。原有全局USD200/calls/tokens/期限须在真正启动时读唯一账本核验；不能由USD足够推断calls或tokens足够，也不能借预算压力静默缩减范围。任何全局限额迁移须另行明确前瞻记录。

原24模块保持：cookiecutter(log,exceptions)、httpie(cli.dicts,plugins.builtin)、py-backwards(class_without_bases,formatted_values)、pytutils(rand,debug)、sty(rendertype,register)、youtube-dl(ufctv,tvland)、docstring_parser(numpydoc,common)、pyMonet(monad_try,utils)、thonny(jedi_utils,roughparse)、tornado(log,util)、tqdm(contrib.logging,_tqdm_pandas)、typesystem(tokenize.positional_validation,json_schema)。固定8辅助模块仍为typesystem/positional_validation、tornado/util、docstring_parser/numpydoc、thonny/jedi_utils、youtube-dl/ufctv、py-backwards/formatted_values、sty/register、pytutils/rand，4CM+4PY且项目各异。路径/源码哈希以原expected及auxiliary-selection为准，不重新抽样。

**必须解决的字段与控制关系：**

1. 原expected实际所有engine的 `criterion_policy` 都省略，语义为all_remaining；不能把它描述成已冻结branch_focus。新core四臂统一branch_focus/reset，其他控制设置、修复、模型、预算必须在新的公共运行时重新生成并核验身份。原V6运行时 `8f8f0a4` 不是可直接启动的新运行时。
2. retain当前与branch_focus互斥。纯history问题必须以Full/all_remaining/reset对Full/all_remaining/retain、Adaptive/all_remaining/reset对Adaptive/all_remaining/retain。新增48个reset专用运行，不能拿core branch_focus/reset替代。旧48条history reuse映射必须改指这些专用reset IDs；不能把重用引用当独立重复或把指导策略改变算成history效果。
3. support/dependency问题同样保持单变量：若复用新core Adaptive control，其实验臂必须继承相同branch_focus、repair、支持/依赖之外的设置。传统slice/LLMLingua2与其控制也要审阅指导/预算可比性；保留研究问题，不默认沿用旧config省略字段。
4. 新prompt_only始终逐字暴露原始完整模块；Full仍会随active callable缩小。新公共运行时的Full、prompt_only、Adaptive三层共同回答作用域缩小与作用域内重建的问题；历史Full不能冒充完整模块。source+anchors与再加support的来源并集分开报告，支持/依赖/历史重复不得伪称已从完整请求删除。
5. native从8扩到24需补16模块的原生依赖环境、source_dir、upstream身份、手写接纳与canonical稳定回放预检；其所有72次必须是同一前瞻正式批次的新生成，不能复用开发或新验证结果。Native与core Adaptive按project/module/repeat显式配对，保留原生算法、解码与工具链差异。精确ID依赖尚未确定的native解释器路径，现阶段不编造ID。
6. 新expected应有648唯一ID、统一新预算标签、source/environment/universe与runtime完整指纹，以及各问题精确control引用。schema不能硬编码8native、24native或480总数；分开定义24模块主样本、8模块辅助子集、重复数与每对角色。新增prompt_only默认序列化和all_remaining省略规则必须由最终共同RunConfig校验。

**估计量与正式推断边界：** 原 `formal-analysis-protocol-v6.md` 保存输入估计量“重复先平均→模块Adaptive/Full比→项目内模块平均→12项目等权”。24模块每项目两个时恰等模块宏平均，但branch结构性NA/机会子集不再自动等价，仍须明确项目权重。保留所有无效、有效空suite、unknown用量和零分母，不用成功子集均值。覆盖typed native-invalid的保守完成边界与分支真实暴露是两类度量；固定benchmark的正下界不是总体置信下界。

旧统计草案预定20,000次项目聚类bootstrap、seed20270901、PCG64，整项目携带两模块与全部三重复重抽，不能把请求、三重复或复用control当独立样本；应保留该可复现单位与不确定性记录。它不保证目的性选样具有总体代表性，也不保证power。旧草案主要主张仍为Adaptive/Full输入+−5pp覆盖容忍，且把native列为次要；与用户当前“主要覆盖胜过native CoverUp”的目标不一致，必须在新正式协议中前瞻修订主/次假设、estimand、项目级不确定性和多重比较规则。这里不把开发lower>0、10%机制或旧−5pp自动移植成新正式统计通过阈值，不在结果后选更有利主张。

**冻结前未完成项：** 锁定当前方法与公共runtime；完成完整24模块native环境与source-only预检；写新648矩阵/ID与control图并独立计数；核验每条single-variable对比；明确主要native覆盖与源码消除/输入/辅助问题各自统计角色；冻结typed无效分类、固定benchmark与项目级推断、预算/调度/时限和完整分析代码；核对全局ledger余量及后续验证/正式批次顺序。所有旧问题和样本保留，当前没有正式付费运行或通过结论。

证据：

- [旧480完整矩阵](../configs/formal-candidate-v6/expected.json)
- [固定8辅助样本](../configs/formal-candidate-v6/auxiliary-selection.json)
- [原正式统计草案](formal-analysis-protocol-v6.md)
- [前瞻覆盖有效性契约](coverage-validity-contract-proposal.md)
- [完整模块prompt-only消融协议](code-elimination-ablation-v1-protocol.md)

核对时旧expected SHA256：`23df44cb1f00c28347ab3421320dfca4c27c32a208f381e9b016cf53b352a7ae`。
