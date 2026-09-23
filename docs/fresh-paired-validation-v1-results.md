# 新模块配对验证 v1：完整30项结果

固定三个新模块×五重复×Adaptive/native CoverUp两臂的30项运行全部完成。两臂均全新生成，共用FIFO4；没有复用开发基线。冻结分析、原始证据复核器和独立审计均通过；495条请求、30个端点和108个上下文已逐项核对。

预定有限样本条件通过：所有Adaptive端点有效，覆盖证据完整，line与branch差值下界均严格为正，source+anchors分支暴露缩减达到10%，请求分支证据全部保留。全部native端点亦有效，覆盖边界因此退化为观测差值，不需要native未知端点区间。该结论不是总体统计优越性声明。

| 模块，每臂五重复 | Adaptive line | CoverUp line | Adaptive branch | CoverUp branch |
|---|---:|---:|---:|---:|
| dataclasses_json/core.py |90.62%|49.03%|85.23%|39.28%|
| isort/format.py |99.18%|97.94%|100.00%|100.00%|
| pypara/exchange.py |90.00%|96.67%|80.00%|86.67%|
| 三模块等权均值 |**93.26%**|81.21%|**88.41%**|75.32%|

Line差值为+12.0544557 pp（精确59458/493245），branch为+13.0930931 pp（218/1665）。dataclasses-json是主要收益来源；pypara两项均落后6.67 pp。保留全部项目与重复，不将15对运行当15个独立项目。

实际发送108个Adaptive上下文、146次请求；构造未发送上下文另列。原始branch alternatives在postgain/rotation范围按模块内before/after加总、固定三模块等权，缩减19.4989381%（13955/71568），请求分支证据817/817保留。此口径为当前作用域source+anchors，不是整个请求所有依赖文本都消除19.50%。原始SUT覆盖目标集合保持不变。

| 实际用量，15运行/臂总量 | Adaptive | CoverUp |
|---|---:|---:|
| 请求次数 |146|349|
| 已知input tokens |313181|542099|
| 已知output tokens |47715|59286|
| 未知input保守上界 |11240|0|
| 未知output保守上界 |4096|0|
| 总token区间 |[360896,376232]|601385|
| 已知USD |0.03899243|0.054202835|
| 未知费用预留USD |0.003453|0|

Adaptive两次未知请求未忽略、未释放预留。总token节省37.4391%–39.9892%，input节省40.1547%–42.2281%，请求减少58.1662%。这是完整系统对原生CoverUp的比较，不能把全部收益归于code elimination；其独立增量由另一个60项prompt-only消融回答。这里也未新运行legacy臂，不拼接历史结果形成虚假三方同批比较。

运行时ef76822c535d2afb9361602a2d670f13cc5260a1，生成会话74279及自动分析98949均退出0。独立决策重算64492退出0，验证1753项不可变证据，实际重新计算branch机制、原始coverage和provider用量。代码生成源码与消融302a1de一致。

主要证据：

- `artifacts/reports/fresh-paired-validation-v1/comparison/comparison.json`
- `artifacts/reports/fresh-paired-validation-v1/branch-gate.json`
- `artifacts/reports/fresh-paired-validation-v1/analysis-completed.json`
- `artifacts/fresh-paired-validation-decision-v1/decision.json`
- `artifacts/fresh-paired-validation-launch/receipt.json`

下一步固定本方法，完成正式648项分析链与封存。矩阵/环境预检就绪不代表正式协议已封存；正式付费实验尚未启动。

## 与旧方法的同状态源码缩减诊断

在这15个Adaptive运行实际发送的108个上下文状态上，离线构造legacy_backward、Adaptive和Full视图，共324个视图。Adaptive重构的108项R/E源码哈希及branch_size逐项与实际发送分析相同。仅比较postgain+rotation，固定三个模块等权：

| 模块 | Adaptive分支减少 | legacy_backward分支减少 | Adaptive源码token减少 | legacy_backward源码token减少 |
|---|---:|---:|---:|---:|
| dataclasses_json/core.py |18.91%|37.16%|36.38%|47.99%|
| pypara/exchange.py |39.58%|0.00%|33.99%|2.05%|
| isort/format.py |0.00%|0.00%|0.00%|0.00%|
| 固定模块宏平均 |**19.50%**|12.39%|**23.46%**|16.68%|

旧方法在dataclasses-json更激进，当前方法在pypara提供了旧方法没有的分支缩减。这里legacy_backward是已披露的受控v3 backward-pruning适配，沿用当前系统选中的状态/作用域与目标，不冒充旧系统的独立运行轨迹。本地源码token为R→E估计，包含源码渲染变化；分支计数为source+anchors原坐标并集，不含所有支持/依赖文本。438条请求记录是146个真实请求×3个离线视图，不是新增438次API请求。

该诊断支持“当前方法确实缩小了问题规模，且在这三个固定模块的相同状态上平均缩减超过受控旧方法”。它不能证明旧方法的最终覆盖率或完整API成本更差；正式legacy新运行仍保留。证据：`artifacts/reports/fresh-paired-validation-v1-legacy-counterfactual/decomposition.json`。
