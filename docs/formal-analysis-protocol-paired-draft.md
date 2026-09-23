# 正式配对分析协议：648项前瞻草案

状态：**统计选择已前瞻确定，整体协议尚未sealed，未运行正式实验。** root已在不查看进行中消融比较结果、无formal API的前提下确定下述选择；648矩阵、环境和分析实现仍待完成。 本文只迁移分析规范，不使用进行中的消融中间结果，不改写已冻结开发协议。来源为[原v6统计草案](formal-analysis-protocol-v6.md)、[648范围核对](formal-paired-scope-plan.md)与[覆盖有效性契约](coverage-validity-contract-proposal.md)。用户当前主目标为Adaptive覆盖胜过native CoverUp；源码重建的独立增量通过prompt_only对照回答，不把旧Full混作完整模块提示。

## 固定总体、单位和完整矩阵

保留24模块/12项目、每项目2模块、每模块3重复；辅助研究仍使用原固定8模块（4CM+4PY、8个不同项目）。648项构成为：四核心臂Full/CFG/legacy/Adaptive288，native72，完整模块prompt_only72，history专用2策略×reset/retain96，support24，dependency48，传统切片/通用压缩48。共享control只引用一次原运行，不增加独立重复数。主native比较包含全部24模块，不再限于8辅助模块。

项目是聚类单位；模块嵌套项目，重复刻画同模块生成变动，不是新项目或同步随机种子。请求、候选、上下文实例与coverage目标不作为独立样本。固定单元格包含有效空suite、拒绝、预算/时限停止、缺失与无效结果；不换模块、不挑最好重复、不仅报告有收益或成功子集。按原源码及canonical universe计量；native保持原生生成算法，跨harness比较通过共同最终测量和配置/环境证据建立，不伪称全部运行细节相同。

## 主要问题：固定基准的Adaptive对native覆盖差

对每个项目p、模块m、重复r、指标k（line或branch），有效Adaptive端点为A，native有效端点为C。有效空suite在有原始目标时为0。目前仅冻结typed explicit-skip分类允许的native算法性无效端点记未知C∈[0,1]；于是差值区间为[A−1,A]。有效native则为退化区间[A−C,A−C]。基础设施失败、缺件、错误环境/源码/universe及未分类原因不能被通用[0,1]掩盖。任何Adaptive端点无效或必要测量证据缺失，主要比较未解决；不将Adaptive的失败宽免为区间以争取通过。

先在每个模块内对全部3个预定重复的下界与上界分别求平均，再按预定权重聚合。完整24模块时，24模块等权等于项目内两个模块等权后12项目等权。主输出是固定基准差值[L,U]及逐模块/项目表，精确保留分数直至显示。它是确定性缺失端点完成范围，不是置信区间、native实际可执行覆盖或修复效果预测。

**已选主要判定：**采用有限基准保守方向条件，line和branch的L同时严格>0、所有Adaptive有效、证据完整时，可称“此固定基准在预定最不利native完成下覆盖差仍为正”。它不是统计显著性检验，不自动声称总体优越性。下界=0不满足严格正向；区间含0表示该规则不足以确定方向，不表示方法相同。这一定义已由root前瞻确认，不从开发或消融结果调整；旧Adaptive/Full输入联合目标明确降为探索性次要问题。

完整执行有效性另列：两臂有效非空、有效空、算法性无效类别、基础设施/未分类/缺失、原始候选和最终套件口径。不能只给区间而隐藏native无效比例。原生候选有效率未完整观测时为NA，不填0；共享引擎salvage接纳与原始候选执行分别统计。

## 分支暴露机制与源码增量问题

用户已选原始分支暴露减少至少10%、请求分支证据100%保留。计量实际发送postgain与rotation上下文：原始predicate暴露则其所有canonical出口保留，source+anchors并集去重；同模块先加总before/after，再按冻结权重聚合。无postgain机会观察率NA，固定总体机制判定贡献0；结构性零分支同样明确显示NA及固定总体贡献。原始目标全集不变；合并guard追踪全部原始谓词，合成节点不增原始数目。

10%是既定机制目标，不是coverage总体推断阈值，也不证明代码消除造成覆盖或成本提升。正式机制条件独立并列报告：至少10%与请求分支证据100%保留；不并入bootstrap或声称统计总体结论。报告source+anchors、再加shared support的原始来源并集，以及dependency/history另行暴露；重复文本或格式压缩不能计为真正语句删除。

源码重建增量为次要但独立的重要问题：同一公共运行时的Adaptive reconstruct对完整模块prompt_only，其他指导、anchors、支持/依赖、salvage和预算保持。报告覆盖差、provider输入/输出/调用/费用与问题规模，不预设正向结果。Full仍会随active callable缩小；三个层次prompt_only→Full→Adaptive分别帮助理解作用域缩小与作用域内重建，不能把不同轨迹差异全部归因于某个局部变换。跨臂轨迹可自然分化，独立same-state重建仅为机制诊断，不冒充实际生成效能。

## 次要效率与辅助问题

保留Adaptive/Full与Adaptive/legacy的覆盖和效率、CFG、传统slice/LLMLingua2、support、dependency、history等原问题，不合成最佳基线。Provider input包括初始、修复、重试、tool之后请求及实际付费摘要；cached input已包含，不能重复加。Output/USD/calls单列。模型温度与格式修复差异按实际请求报告，原生与共享engine计时边界披露，不仅按预算标签声称wall-time公平。

延续原输入比估计量：每模块先对3重复求总input均值，再取Adaptive/control比；项目内模块比均值，再项目等权。它不等于逐重复比均值或总input池化比。所有零收益/回退模块保留；全批总量是另列描述。未知provider用量以已知值和已审计预留上界构成区间，对分子/分母作最不利组合；分母可为0时比值未定义，不丢弃后宣布改善，差值可以单独描述。美元必须区分结算与预留，未知不补零。

纯history在固定8模块上比较Full与Adaptive各自all_remaining/reset和all_remaining/retain；不能用branch_focus/reset核心运行代替，避免把指导变化算作history。support/dependency也保持对应control的其余当前设置。8辅助模块与共享control哈希固定；全部3重复保留。每个问题提供效应和有效性，不从多组结果选择新主要对比。

## 结构性NA、覆盖缺失与权重

Line/branch覆盖分母来自预检冻结原始universe；原始branch=0的模块没有branch覆盖率，不能设成0或100，也不能按未知native处理。它仍进入line、input和其他适用指标。若没有适用branch模块，line+branch联合方向不能建立。后来的无收益、无postgain或无效suite都不能改变适用总体。

**已选coverage权重：**主要完整line总体使用先模块后项目等权；branch适用总体在每项目内对适用模块等权，再对至少有一个适用模块的项目等权，并明确项目/模块数。这保留项目单位，与对所有适用模块等权可能不同。项目等权为主值，module-equal另作固定敏感性，不择优；branch适用project集合在正式原始universe预检时冻结。机制固定24模块的零贡献规则与coverage适用总体规则不同，禁止混用。缺失正分母端点不能作为结构性NA移除。

## 项目聚类bootstrap与解释

保留原复现设置：20,000次、seed=20270901、NumPy `Generator(PCG64(seed))`，冻结版本及代码哈希。每次对12项目有放回抽12个完整项目块，携带项目内两个模块、所有策略和3重复；所有对比共用同一套抽样索引。保存索引或可验证重建信息。辅助问题只对其预定8项目总体使用对应完整项目块，不能把核心12项目空缺补成辅助数据。

对主要覆盖可分别重算最不利完成L和最有利完成U，报告L的bootstrap分布/百分位区间与U分布，或明确标注的两端采样包络。原始[L,U]仍是确定性端点缺失边界；bootstrap描述项目组成变动下的不确定性，不能将两者合成后称为已观测coverage的普通CI。L的正点值也不等于其统计下置信界为正。本草案不把bootstrap区间额外设置成新的通过门，不发明p值阈值。

12项目是目的性选择的固定样本，不因bootstrap自动变成总体随机样本。已选bootstrap仅作项目异质性敏感性，不声称总体统计优越性；不新增p值或CI胜负门。对于结构性NA，每次依同一预定项目适用规则重算；若某次没有适用项目，保留为未定义并报告次数，不丢掉后伪称完整20,000次CI。无适用分母时不发布该指标常规区间成功结论。

三重复的mean/sample SD及范围另报，不将30/72个运行当作独立项目扩大n。完整项目表、极端/不利模块、unknown用量包络和真实无效类别均保留。不声称样本量有保证power。

## 已选规则与整体封存剩余工作

以下选择已由root前瞻明确，不是消融结果后的调整：

1. **主要问题：**固定benchmark Adaptive/native，重复先平均、项目内适用模块等权、项目等权；line和branch保守下界都严格>0，全部Adaptive有效、必要证据完整。旧Adaptive/Full输入主目标改为探索性次要。分支机制>=10%与请求分支证据100%保留独立并列。
2. **推断与多重比较：**line+branch为联合主问题。20,000次、seed20270901、PCG64整项目bootstrap仅作异质性敏感性；不增加p/CI成功门、不声称总体统计优越性。prompt_only、Full/legacy、全部辅助问题只报告效应与不确定性，不挑显著项，不设置次要确认性检验族。
3. **NA与权重：**branch适用项目由正式原始universe冻结，项目内仅适用模块参与branch coverage，项目之间等权；module-equal结果单列敏感性。重复先平均。结构性NA、零机会机制贡献、无效端点和有效空suite的区别保持；不能按结果改变适用总体。
4. **native分类：**目前只有冻结typed explicit-skip允许未知[0,1]；其它invalid、unclassified、基础设施失败或缺件均unresolved。未来扩展类别必须先冻结分类规则与正反测试，不能在本次正式结果后追补。Adaptive有效空suite继续要求既定checkpoint/inventory零覆盖证明，不能把缺失当空suite。
5. **仍未完成：**648个新单元格与control映射、全部native/canonical环境与source-only预检、公共runtime及分析代码、项目权重/分类实现测试、预算/调度及唯一账本、bootstrap版本与索引重建凭证。理论7776calls/81Mtokens/USD97.20不是当前可用额度或运行证明。上述完成前整体协议仍未sealed，不触发正式API。

本文件只更新正式研究的前瞻选择；不修改正在执行的消融或fresh-validation已冻结契约。三单模块项目fresh-validation的权重原样保持，旧历史结论不变。原24模块、8辅助、3重复和所有不利结果的报告义务不变。
