# V9 开发协议：有界截断修复与已知 native CoverUp 基线

状态：**guarded，尚未启动 API**。本协议只预定新的30项 Adaptive 开发运行，不改写V8结果或历史门槛。配置为 `configs/module-elimination-dev-v9.json`，样本与精确配对为 `configs/module-elimination-dev-v9-design.json`；两者采用 `development_known_native_baseline`，明确既有 native 结果已被观察。这不是新验证或正式研究结论，也不缩减既定正式研究范围。

固定原六模块（PySnooper、Ansible、Black、codetiming、flutils、python-string-utils），每模块 repeat0–4。复用全部30项 native CoverUp 原始生成结果及原 canonical 回执，不删去三个flutils无效端点，不重新生成有利对照。V8 Adaptive 的旧结果仅用于身份/源码/环境及历史参照，不充当本批新运行。

唯一 RunConfig 改动是 `format_repair_policy=compact_on_truncation`，冻结候选 `a2c8060293edc0a3b958b2bcaf27dec790633021`，路径 `artifacts/worktrees/truncation-repair-candidate`。其余值与V8对应 Adaptive配置逐项相同，连既有 `budget_label` 都保留；新策略字段产生新run ID，新输出目录为 `artifacts/module-elimination-dev-v9`。截断响应仍受原两次format repair上限约束；针对provider明确max_output_tokens的截断请求完整、较紧凑的可执行测试，不提高输出上限、不剪原始源码或追认不完整回复为成功。其他provider incomplete原因按冻结实现停止，不能误作可修复截断。

每项保持 gpt-6-luna、reasoning none、max_output_tokens2048，28 calls、250000 tokens、USD0.25、1800秒、20 rounds、5 stagnation、2 format repairs；上下文/支持/依赖/branch_focus/历史策略均不变。普通请求温度0、format repair温度0.7/top_p0.95；native已知基线全温度0，保留完整系统差异。单launcher统一FIFO并发4、60RPM/200kTPM，沿用绝对路径 `configs/campaign.json` 所指唯一USD200账本。新批理论上限USD7.50/840calls/7.5Mtokens，实际启动须核验剩余全局额度，不能另建付费账本。

执行顺序固定为 `SHA256("v9:" + module_id + ":" + repeat)` 升序；module_id为绝对project_root加`::`和target_file。配置保存精确ordered_run_ids，design保存30对新Adaptive/既有native IDs，以及原始V8 canonical universe hash。构造时已核验六项目源码清单、六canonical环境指纹、五重复原始universe一致及新ID唯一；这些只证明静态身份，不替代启动前预检。

覆盖目标采用配置中哈希绑定的 `docs/coverage-validity-contract-proposal.md`：所有新Adaptive端点必须有效；native有效端点使用原始精确覆盖，只有满足预定证据分类的算法性无效端点可取未知区间[0,1]。基础设施错误、缺件、源码/环境/universe不一致或未分类原因仍阻塞。模块内先对全部五重复求均值，再对固定六模块等权；line与branch的差值下界须同时严格大于0。它是确定性保守边界，不是置信区间或统计总体优越性。不能删skip、抽passing子集、重复到有利或事后改无效分类。原V8全有效性门仍未解决；其事后边界不被重新标为前瞻通过。

分支机制门保持至少10%：以原始源码+anchors联合暴露计算，实际发送的postgain及after_rotation上下文实例先模块内加总before/after，再固定六模块等权。无机会模块观察率NA、判定贡献0；结构性零分支单独披露，不伪称覆盖失败。实际Adaptive请求分支证据须100%保留，原始目标集合不变。报告before/after计数、六模块逐项值、归因完整性，不能以token减少替代真实分支暴露减少。Coverage的结构性branch NA按预检固定适用总体；本六模块均有原始分支。

完整报告保留全部30对的有效性/无效类别、有效空suite零覆盖、未知用量边界、source/tokens/calls/USD及不利模块；native候选级有效率未观测则NA。调度/计时只作描述，不宣称端到端wall-time公平。精确原始source、canonical环境、native launch/replay与策略引用均在配置/设计中绑定；正式推断仍需另行冻结项目级统计方案。

启动阻塞项仍为：新候选初始prompt/source/env预检、前瞻分类/比较工具及branch分析冻结、唯一launcher的实际manifest/runtime/orderedIDs/ledger回执。`dry_run_only=true`，`preflight.status=pending`；不得用generic CLI直接绕过这些检查。root提供最终启动包装器与冻结分析，不在此协议内发起调用或宣布新方法通过。

前瞻空集口径：design明确采用`checkpoint_empty_inventory_zero_v1`。冻结生成器
对于没有接纳任何测试的有效空集不会执行最终非空suite回放；分析须验证实际
checkpoint校验和、完整result/config/fingerprints一致、suite为空、没有接纳候选、
没有初始测试、最终覆盖与原始零覆盖完全一致，才计真实零。不捏造回放或套用
历史run ID豁免；缺少该证明仍为证据不完整。分支10%门槛使用精确分数。
