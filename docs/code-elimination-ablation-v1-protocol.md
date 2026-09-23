# 代码重建对仅目标指导：前瞻开发消融 v1

状态：**前瞻协议；公共运行时 `302a1deb406397a7f681ee23898e858d06d813bb` 已冻结，实际启动状态以独立 launch receipt 为准。** 固定六个已暴露开发模块×五重复×两臂，共60个全新运行。配置、设计分别为 `configs/code-elimination-ablation-v1.json`、`configs/code-elimination-ablation-v1-design.json`。本消融回答：在其余生成系统保持一致时，重建源码提示相对于始终显示完整原始模块，是否改变覆盖与请求成本；不预设结果正向，也不把历史数据作本批对照。

两臂均为Adaptive策略，共用active callable选择、原始剩余目标指导、branch_focus、anchors、reset、prefetch依赖、shared_full支持、passing-test salvage与稳定suite接纳。唯一配置差异为：

| 臂 | source_presentation | 每阶段源码正文 |
|---|---|---|
| reconstruct | 默认值，序列化省略 | 既有重建策略：按当前作用域/criteria重建，必要时保守回退 |
| prompt_only | 显式opt-in | 始终逐字显示原始完整模块，包括postgain和rotation阶段 |

prompt_only仍接受相同的active function与未覆盖分支指导；只禁止源码正文随覆盖缩小。两臂最初应显示同一个完整模块。后续同状态比较必须核验源码以外的目标、anchors、支持与依赖一致；实际独立运行轨迹会自然分化，不要求后续所有目标相同。原始SUT绝不修改或执行重建源码。

reconstruct同时包含module→callable作用域缩小与作用域内语句/guard重建，因此本两臂比较估计完整源码重建策略的增量效果，不能独立声称只测到分支裁剪。既有Full会随active callable缩小，**不是这里的完整模块prompt_only**，历史Full仅作诊断。正式实验应在同一公共运行时重新执行Full、prompt_only与reconstruct三个层次，以拆分作用域缩小和作用域内消除；不拿不同历史运行时结果填入新消融。已固定的新验证三项目与正式样本/研究问题保持，不因本开发结果缩减范围。

shared_full支持可能重复完整模块中的部分代码。报告必须分别呈现source正文、source+anchors、source+anchors+support的原始来源去重暴露，依赖与历史成本另列。某语句从source视图删去但仍在支持正文出现，不能宣称已从完整请求中真正消除；重复文本造成的成本差异也不能假称真实代码删除。追踪原始statement heads和canonical branch alternatives，不把格式压缩当语句删除。保留无postgain机会和结构性NA，不按有利机会过滤模块。

全部运行使用同一冻结公共实现，`budget_label=code-elimination-ablation-v1`，`format_repair_policy=compact_on_truncation`。Luna reasoning none、输出上限2048；每运行28 calls/250000 tokens/USD0.25/1800秒，20 rounds、5 stagnation、2 format repairs；普通温度0、修复温度0.7/top_p0.95。单FIFO launcher并发4、60RPM/200kTPM，使用绝对campaign及唯一原有USD200账本。理论新增上限USD15/1680calls/15Mtokens；需核查实际剩余额度，不单独建账或突破全局期限。

模块、repeat0–4、源文件/项目清单、canonical环境及原始V8 universe hash均保存在design。每个pair仅四键：module_id/repeat/reconstruct_run_id/prompt_only_run_id。60个新ID由冻结a2默认RunConfig规范化字典加新opt-in字段预计算：reconstruct默认省略，prompt_only包含。最终公共运行时必须重新计算并逐项一致，不能默默改ID。不存在V9运行复用。源码与六环境静态身份已核验；不是执行预检通过声明。

顺序在新结果出现前固定：pair按 `SHA256("code-elimination-ablation-v1:"+module_id+":"+repeat)` 排序，pair内按 `SHA256("code-elimination-ablation-v1:arm:"+run_id)` 排序。配置保存精确ordered_run_ids。独立重复编号不代表配对随机种子，更不代表30个独立项目。

主要描述包括固定六模块、各五重复的line/branch差值及各臂均值，全部运行有效性，provider input/output、calls、USD及unknown保守边界；模块等权与全批总量明确分开。原始源码/分支暴露before-after与完整请求成本共同报告。无效结果保持NA；有效空suite是0；缺失不能通过只统计成功端点掩盖。这里不移植native特定无效区间契约来宽免任何一臂，不发明二元胜负阈值，不以通过10%机制门代替效应比较。六个已知开发模块只能支持有限样本的开发观察，非正式统计优越性结论。

启动前必须冻结公共runtime与分析脚本，核验两臂完整配置/新ID、六模块原始universe和环境、初始及共同postgain状态的完整模块保留/非源码组件一致性、prompt容量及全局预算。root的唯一launcher须绑定实际manifest哈希、runtime、60个ordered IDs与账本。配置仅在完整测试和离线预检通过后解除 `dry_run_only`；预检哈希与实际启动回执分开记录。本协议正文不启动API、不修改其他实验配置或历史结果。
