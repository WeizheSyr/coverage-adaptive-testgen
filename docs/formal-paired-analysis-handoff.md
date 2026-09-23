# 正式648项：分析与封存交接

状态（2026-09-23）：新验证30项已完成并通过固定有限样本条件；正式648项仍未封存、未启动。本文记录当前代码接口与剩余连接工作，不替代原始证据、不更改冻结方法或统计选择。早期[封存契约](formal-paired-freeze-contract.md)中的“验证运行中”为历史准备状态。

## 已有证据与可复用组件

- 新验证：`artifacts/fresh-paired-validation-decision-v1/decision.json`，完整30端点、495条请求；line差值+12.05446 pp、branch+13.09309 pp、branch规模缩减19.49894%、retention817/817。全部端点有效。`verify-fresh-paired-decision.py` 从冻结raw coverage/usage及branch CLI重新核对，不能只信passed字段。其证据图须整图进入seal。详见[结果](fresh-paired-validation-v1-results.md)。
- 固定648身份/456控制边：`artifacts/formal-paired-preparation/complete-matrix-v1/expected.json`；576engine、72native，24模块/12项目，固定8辅助模块。`build-formal-paired-matrix.py` 可从旧矩阵、固定辅助选择与native mapping重新生成。正式启动器已有逐字段重建检查。
- native24模块预检：`artifacts/formal-paired-preparation/native-acceptance-combined.json`、`native-builder-mapping.json` 及其receipt；192 engine初始payload预检：`engine-capacity-v1/`、`engine-capacity-verification.json`。这些是来源与能力证明，不是正式run结果。整合preflight还须与最终runtime、648顺序、源码库存和canonical/native环境指纹完全绑定；不同freeze的证明仅可按实际哈希相同的层复用。
- 原有648上限：7776calls、81Mtokens、USD97.20。此为最坏预留，不是预计实际费用，也不是新的独立账本。

## raw → 主统计接口

`analyze-formal-paired-coverage.py --manifest … --audit-dir … --output NEWDIR` 负责主要Adaptive72/native72的raw加载、身份/source/env/launch/ledger/typed-invalid证明、canonical证据和branch重算。它调用 `paired_bounds.evaluate_bounds` 后，再通过 `statistics_input(expected, core)` 生成两个population：

- `main`：12项目、每项目2模块、重复0–2；
- `auxiliary`：由support控制边恢复的固定8模块/8项目，仅提供同一native覆盖问题的辅助样本敏感性，**不是全部辅助研究的统计报告**。

population含 `projects[{project_id,modules[{module_id,universes:{line,branch}}]}]`、`repeat_ids`、逐cell `metrics.line/branch.lower/upper` 精确有理数。原universe分母0的metric为null；正分母无有效证据不制造0。`formal-paired-statistics.py` 做重复→模块→项目等权，返回确定性覆盖界与项目cluster异质性敏感性。原module-equal paired decision只是诊断；主判定必须读取project-equal结果。Native只允许已冻结typed explicit-skip进入[0,1]，其它未分类/基础设施缺件仍unresolved，全部Adaptive必须有效。

当前主脚本明确输出 `scope=formal_primary_component_not_complete_analysis_bundle`。这一状态正确：它不能冒充完整648分析完成。

## raw → 次要控制接口

`formal-control-statistics.py --expected EXPECTED --rows NORMALIZED_ROWS --output NEWFILE` 是纯算术核，不验证raw文件。输入恰为576engine行：

```json
{"run_id":"…","valid":true,
 "coverage":{"line":{"covered":0,"total":10},"branch":{"covered":0,"total":4}},
 "usage":{"calls":0,"input_tokens":[0,0],"output_tokens":[0,0],"cost_usd":[0,0]}}
```

无效coverage必须 `covered:null`，分母仍为原universe；有效空suite为有证明的0。用量包含所有请求、失败和unknown预留；total_tokens由input+output端点相加。新增 `normalize-formal-engine-results.py` 承担**raw归一化适配器**：逐行核验576结果/checkpoint/accepted suite/两次canonical稳定性或empty proof、真实configID/runtime/source/env/universe，并用完整API审计与唯一账本生成区间；输出hash-bound row来源表。未完成运行、缺件不能用占位有效0填充；若要输出基础设施失败诊断，必须显式保留无效性与费用证据。

算术核从 `expected.controls` 的456条边按analysis/control/treatment分11组：core三对比、prompt-only、history两对比、support、dependency两对比、static_slice、LLMLingua2。每组固定24或8模块、3重复。差值统一 **treatment−control**；prompt方向为prompt_only−Adaptive。各模块重复合计用量T/C后再项目等权，不以ratio-of-grand-totals替代；零分母明确undefined，无epsilon。重复均值/SD、模块宏、项目宏、组总量与独立576行总量分开，避免把共享control计作新样本。

## 重采样必须对齐

主统计和次要统计均固定20,000次、seed20270901、PCG64。按 `expected.target_metadata` 插入顺序、项目首次出现顺序建立项目索引；aux先筛固定support子集后使用同一顺序。主12项目 `SeedSequence(...,spawn_key=())`，辅8项目 `spawn_key=(1,)`，同population所有对比共用相同index blocks，整项目携带所有模块与重复。输出project_order、NumPy版本、spawn_key和little-endian int64索引SHA。

无效端点/未定义draw不能悄悄筛掉。确定性unknown界与bootstrap端点分布分别报告；只有项目构成异质性解释，不以CI跨零/p值生成新胜负门，也不推断12个目的性项目代表总体。

## 封存前仍需实际完成

1. 将新增576raw适配器及负向测试纳入最终freeze；将主72对、所有456控制边、实际sent-context/source+anchor/support并集、format/structure分解、依赖/历史/工具请求与unknown完整联结。核验新增适配器与主分析/控制核的实际接口和证据链接，而不是只检查各组件测试通过。
2. 核对并冻结新增 `analyze-formal-paired.py` 的全批完成后唯一分析入口/manifest模板：648终态校验、native72 canonical replay及unavailable证明、只读ledger快照、主分析、控制分析、branch与source诊断、所有不利/无效结果和最终provenance。复用已有watcher/replay实现，不另造调度框架；不得仅冻结一个primary脚本而省略依赖脚本或辅助研究。
3. 实现/执行新的seal构造步骤。现有 `run-formal-paired.py` 是严格启动校验器，旧 `seal-formal-protocol.py` 的480/serial/heldout60假设不能生成新seal。所需seal字段至少 `status,runtime,files,manifest,validation_decision,preflight`；manifest需expected、matrix_inputs、runtime/path/commit、campaign_ref与authorized_original_campaign、canonical_ledger、三独立output roots、模型和统一FIFO4策略。分析清单与全部递归文件hash亦必须被seal绑定。
4. 最终clean runtime必须与验证方法全部49个src文件逐字节一致；脚本新增可独立freeze。运行源码/环境复核、完整tests/Ruff/mypy，生成最终preflight汇总（runtime、expected hash、648 ordered IDs、24 universe hashes、project inventories、canonical/native env指纹、递归evidence hashes）。不能将旧proof的passed字段改成新runtime。
5. 核当前同账本的calls/tokens/USD/unknown/pending/期限及最坏headroom。若需技术上限迁移，先保存授权依据与前后快照，再经 `verify-campaign-limit-revision.py` 校验；不得清空旧请求、重置开始时间、释放unknown或新建付费ledger。是否迁移以实际证据为准。
6. 在新独占目录写attempt；复验全部证据及fresh decision后，最后才产可启动manifest/seal。执行冻结 `run-formal-paired.py --seal … --receipt … --check-only`：此步不发API。只有check-only通过与源/环境无漂移，才由root启动唯一shared FIFO4 launcher并记录新receipt。seal成功、正式启动、648完成和研究结论分别记录。

新增 `verify-formal-analysis-bundle.py` 绑定全部tracked Python实现与测试、精确6测试文件并检验JUnit无失败/skip；其receipt仅为 `implementation_verified`，不是postrun结果或完整end-to-end证明。封存仍需整合runtime、证据和启动manifest。

本文是可执行接线清单；未声称新的sealer或整套正式证据已经完成。具体实现可能继续推进，封存时应以新freeze中的真实代码和测试为准。
