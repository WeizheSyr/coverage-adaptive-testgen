# Fresh paired validation v1：Adaptive 与 native CoverUp

状态：**60项开发消融及独立审计完成，方法已锁定；公共runtime `ef76822c535d2afb9361602a2d670f13cc5260a1` 与离线预检完成。启动保护解除，实际API状态以独立launch receipt为准。** 固定 `module-elimination-validation-selection-v6.json` 的三个新模块：pypara/exchange.py、isort/format.py、dataclasses_json/core.py；每模块repeat0–4，两臂全部重新生成，共30项新运行。禁止引用旧生成结果填入任一端点；旧源码预检只能作为身份与universe证据，启动前仍须新运行时与环境核验。

目标是检验先前已选系统在未用于六模块开发选择的固定样本上，是否满足预定有限样本保守覆盖方向与分支机制条件。三个项目不是30个独立项目；重复编号是行政配对，非相同随机种子。本协议不声称统计总体优越性或覆盖率保证，不缩减既定正式研究样本/研究问题。

Adaptive保持reconstruct源码呈现、compact_on_truncation、branch_focus/reset/prefetch/shared_full与共同salvage/稳定suite接纳；不引入prompt_only消融臂。Native保持历史CoverUp upstream130238的三pass、原生接纳/工具与分段循环，通过已披露broker/sandbox运行，生成时使用独立native工具链；最终测量使用相同原始SUT与配对canonical解释器。两臂由同一冻结公共runtime调度，不能直接复用已知native基线。

每项Luna reasoning none、输出2048；28calls/250000tokens/USD0.25/1800秒，Adaptive20rounds/5stagnation/2format repairs；普通温度0、Adaptive格式修复温度0.7/top_p0.95，native始终0。温度差是预先披露完整系统策略差异。一个mixed FIFO launcher并发4、60RPM/200kTPM，统一原有campaign与USD200账本；总最大新增USD7.50/840calls/7.5Mtokens，启动前检查实际剩余calls/tokens/USD/全局时限。禁止多个launcher或新建付费账本。

design固定module_id、repeat、adaptive_run_id/native_run_id和精确blocked paired ordered_tasks；每个module/repeat的两臂相邻，pair/arm次序由预定SHA256规则决定，不根据运行结果调整。Native cases内绑定canonical adaptive_config及adaptive_run_id，没有adaptive_result引用。引用顺序为design→native protocol→adaptive protocol，避免环形哈希；最终mixed launch回执绑定全部三份、source/env/preflight/runtime、ordered_tasks和账本。

覆盖契约采用前瞻哈希绑定 `coverage-validity-contract-proposal.md` 和冻结typed classifier。所有Adaptive最终端点必须有效。Native有效suite使用精确canonical覆盖；仅满足预定算法性无效证据的类别允许未知覆盖[0,1]。缺失artifact、错误source/universe/env、基础设施失败或未分类原因均阻塞，不能借区间掩盖。对全部五重复先模块内平均，再固定三个模块等权；line与branch差值下界都必须严格大于0。保留有效空suite0、无效NA、全部重复与不利模块；不清理skip、不选passing子集、不重复到有利。边界是确定性不确定端点完成范围，不是置信区间。该规则不追认任何旧V8门槛通过。

独立分支机制条件仍为至少10%：实际发送postgain+rotation上下文内source+anchors原始branch alternatives计数，模块内before/after加总，再固定三个模块等权。无机会观察率NA、决策贡献0；结构性零分支另标NA，不当作覆盖失败。原始目标集合不变，实际Adaptive请求分支证据100%保留，归因完整性必须通过。Coverage的结构性branch NA按预检原始universe确定适用总体；若无适用branch模块，联合方向条件不能建立。请求完整成本与source/support/依赖/历史暴露另列，重复support不算真实删除。

全部原始套件、失败、unknown请求、运行停止原因、接纳轨迹和回放证据保存。统一最终测量采用canonical-source-v2、30秒超时及两次稳定完整suite执行；有效空suite按已冻结证明规则单列。原生候选级执行有效性若不可观测则NA，不填0。报告模块表、保守边界、分支before/after、完整input/output/calls/USD与unknown预留边界；不把全批总量冒充模块宏平均，也不作跨工具链wall-time效率主张。

启动前审阅已完成：60项消融支持总token降低18.418%，但line+0.782pp、branch−0.785pp且调用增加，不宣称全面覆盖改善；固定当前方法进入未见模块验证，不继续按开发结果调参。审阅绑定592项证据，位于 `artifacts/fresh-paired-validation-launch/development-review.json`。公共runtime的737tests通过（4个可选历史artifact跳过），Ruff/mypy49通过；三个模块在该runtime下的native手写接纳与canonical回放通过，30个IDs、原始universe、source/environment及六个初始payload容量已核验。生成器49个源码文件与当前消融runtime302a1de逐字相同；调度与分析工具的新commit不是新的方法效果证据。当前全局预算只读快照不占用配额，实际启动仍须再检查pending与余量。证据位于 `artifacts/verification/fresh-paired-validation-v1/receipt.json` 及 `artifacts/fresh-paired-validation-preflight/assembled-v1/result.json`。
