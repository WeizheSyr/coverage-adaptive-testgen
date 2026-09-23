# 新正式配对协议封存契约：准备要求

状态：**准备契约，尚未封存或启动正式648项。** 本文件对照旧 `scripts/seal-formal-protocol.py` 与 `runtime/formal.py` 的具体假设，定义新封存器应核验的证据，不修改旧实现、冻结配置或历史判定。新验证30项运行中状态不等于验证通过；必须等完整raw证据与已冻结分析完成后审查。

## 不可直接沿用的旧字段

| 旧约束/位置 | 不适用原因 | 新封存要求 |
|---|---|---|
| `METHOD_COMMIT=91845ac...` | 早期方法，不是当前共同系统 | 从真实方法冻结与验证launch完整provenance绑定；不得仅改标签 |
| `heldout_expected=heldout_completed=60`、design.runs全engine | 旧60项开发/heldout模式 | 固定新验证3模块×5重复×2臂=30任务；15Adaptive+15native，标准pairs及ordered_tasks |
| decision只检查60完成与hash，不检查结果阈值 | 原代码明确不读取outcome threshold | 新契约验证原raw、保守coverage双下界、分支机制与retention；不能只凭root布尔声明 |
| expected480，engine456/native24/core288 | native仅8模块，缺prompt_only与专用history reset | 新648=engine576/native72/core288；完整新增臂及controlgraph |
| 固定serial/concurrency1模型与dispatcher | 当前统一共享FIFO4协议 | 唯一mixed launcher，单共享模型/TPM/RPM队列，concurrency4 |
| 固定calls10000/tokens100M/30days | 旧技术上限不能冒充新增正式headroom | 验证同一ledger的前瞻迁移链及实时剩余额度；没有有效迁移时旧cap仍然执行 |
| heldout `module_repeat_descriptives`/旧gate.runs schema | 新paired比较与branch gate分开 | 新schema显式校验15对与30端点；保守bounds、typed分类和机制各自完整证据 |
| 旧主要Adaptive/Full input+−5pp | 当前目标已前瞻调整 | 采用已选正式配对analysis；旧Full-input为次要，不追认旧gate |

不以搜索替换480→648完成迁移。生成、原生接纳、canonical回放、账本、source-size与最终分析各有独立身份；不能把某层成功代替另一层。

## 一、新验证30项的证据门

1. 固定selection恰为pypara/exchange.py、isort/format.py、dataclasses_json/core.py，repeat0–4；核验两个冻结protocol、design、共同runtime和一次真实mixed launch receipt的哈希。30个唯一ordered_tasks与15标准pairs完全对应。两臂全部是新生成，无开发result/native旧基线复用；原源码/环境/universe与source-only预检相同。
2. 原raw Adaptive result/checkpoint、native adaptation/transport/accepted suite及canonical回放全部hash-bound。Adaptive ID按真实canonical RunConfig重算；native ID按真实CoverUpConfig、完整source inventory、upstream重算。验证模型/解码、预算、停止和native工具链身份，不能只信汇总JSON。方法到正式runtime有明确源文件对应/差异审阅；若有行为变化，不能仍声称同一已验证方法。
3. 统一canonical原始SUT测量：有效非空suite满足已冻结稳定回放规则、同universe、真实完整suite；有效空suite有预定checkpoint/inventory或native no_tests证明。禁止删skip、选passing子集、择优重放、拿首轮rawcoverage替代无效最终端点。原生候选级NA不填0。
4. 新验证采用其**既有冻结**契约：全部15Adaptive有效、必要证据完整；native目前仅typed explicit-skip类别可取未知覆盖[0,1]，其它invalid/unclassified/infra缺件均unresolved。对全部五重复先模块内平均，固定三个单模块项目平均，line与branch保守下界均严格>0。直接由原始精确坐标/分数重新计算并与报告比对；无需更改现有3项目权重。
5. 独立source+anchors机制固定三个模块等权、实际发送postgain+rotation的模块内count-ratio，至少10%；无机会判定贡献0、结构性NA明确。实际请求分支证据100%保留，原始目标集合不变，实际请求归因完整。检查exact sent/cached-only unsent、原始谓词/合并guard来源，不能只核对结论字符串。
6. 全部provider请求ID与唯一账本、rawresponse用量精确关联；unknown保守区间、无效运行费用及pending处理完整。完成状态、analysis完成receipt、独立审计与proof hashes一致。任何缺失、hash drift或门未建立均不能产出可启动正式seal；保存失败尝试，不覆盖原结果。

新验证通过只支持已声明有限固定样本条件，不产生总体统计优越性；本文件不预判正在运行的结果。若失败，原样保留并返回方法决策，不调整样本/阈值来封存。

## 二、648矩阵与控制图

封存新expected全部648唯一ID：四core臂288；native72覆盖全部24模块；prompt_only72；固定8模块history专用Full/Adaptive×all_remaining reset/retain96；support24；demand/hybrid48；slice/LLMLingua2 48。保留12项目各2模块与3重复、原8辅助hash，不替换难例或遗漏无结果单元。

每ID重算、output路径唯一，与最终公共runtime/config/source/env绑定。原480 reuse表不可直接复制：history retain与branch_focus互斥，专用48reset新增并使用all_remaining，不能与core branch_focus/reset混作纯history。核心Full/CFG/legacy/Adaptive共同branch_focus，support/dependency对照其余设置一致。Full随callable缩小、prompt_only完整模块、Adaptive重建三层必须在同公共runtime执行；历史Full不能充当新对照。共享control有显式引用且不计新重复。

Native72需要全部24模块的环境锁、包/功能依赖与upstream source身份、正确source_dir与target scope、手写native接纳和canonical稳定测量预检。源预检按唯一模块/环境完成；不能要求把72个正式付费任务提前执行来“预检”，也不能将旧8模块环境证明扩大成24模块已就绪。记录不同native/共同canonical工具链及必要兼容层，禁止替换原SUT安装来源。

## 三、完整分析冻结

绑定 `formal-analysis-protocol-paired-draft.md` 已选内容与真实实现：主要固定benchmark Adaptive/native line+branch保守下界>0、全Adaptive有效/证据完整；机制>=10%和retention100%独立并列。Coverage重复先平均、项目内适用模块等权、适用项目等权，branch适用项目在原universe预检时冻结；module-equal另列敏感性。零分母/无机会/结构性NA/无效端点分开。

Typed explicit-skip规则、负向拒绝测试、empty proof、raw/ledger核对、项目权重、unknown费用/输出边界、原始statement/branch暴露和support并集、三层source解释、全部aux控制图均需冻结代码与测试。当前6模块/30对脚本硬编码必须被泛化并验证，不靠改标题套用。

保留20,000次项目cluster bootstrap、seed20270901、PCG64及NumPy版本/可重建索引，仅作项目异质性敏感性；确定性bounds与bootstrap分布分开，无新p/CI胜负门，不声称12目的性项目提供总体随机抽样。其余Full/legacy/input、prompt_only增量和辅助研究全部效应/不确定性探索性，不选择显著项。禁止用正在完成的消融结果修改正式统计规则。

## 四、同一账本与预算迁移链

648项逐run上限12calls/125000tokens/USD0.15，总上限7776calls/81Mtokens/USD97.20；不是预期花费，也不是独立预算。封存与实际启动分别读取唯一canonical campaign→ledger绝对路径，验证已有开发/验证费用、unknown预留、calls/tokens、pending与全局期限。金额低于USD200不能证明calls/tokens/时间足够。

若旧10000calls或100Mtokens等技术上限已不足，要求单独可审计迁移：旧campaign/ledger limits与哈希、前瞻授权或配置决策依据、明确新limits、迁移时间与工具/runtime身份、迁移前后所有请求/运行注册/settled及unknown余额保持。原ledger路径、campaign身份、开始时间和已发生费用不能重置；不另建ledger、不清除unknown、不回填费用。USD200用户总额保持，未明确变更的期限等限制保持。新freeze引用旧→新链及当前campaign hash，而不是静默把10000检查删掉。不存在有效迁移证明时仍按当前旧cap拒绝不足的启动。

## 五、单共享FIFO4与不可变seal产物

一个mixed launcher统一全部engine/native任务与全局模型限流，FIFO权重队列、concurrency4、60RPM/200kTPM；native内部max_concurrency1等原生配置另行绑定。单独给两臂各建4并发不合格。固定blocked顺序、所有IDs/output注册与排他调度锁，禁止重复付费重启；暂停/恢复须保持原ID及来源，记录具体transition，不静默更换调度。

外部新seal目录独占创建，至少保存attempt、完整freeze-receipt、原始验证decision与证据map、648expected/control图、preflight/env/source receipts、分析/launcher/runtime hashes、账本只读快照及迁移链、最终validation记录。所有哈希在验证开始/结束及实际启动前复核，fresh result引用不得延迟替换。engine/native/core子清单标analysis-only，付费只经唯一launchmanifest。只有全部规则通过才最后写launch.json并解除其guard；失败保留日志且无可启动manifest。

Seal本身零API、零付费ledger写入；seal成功与真实launcher启动、正式648完成、科学结论分别记录。当前本文件只准备这些要求，不宣称其中任何未完成项已通过。

参考：[新正式范围](formal-paired-scope-plan.md)、[已选统计草案](formal-analysis-protocol-paired-draft.md)、[新验证冻结协议](fresh-paired-validation-v1-protocol.md)、[旧seal实现](../scripts/seal-formal-protocol.py)。
