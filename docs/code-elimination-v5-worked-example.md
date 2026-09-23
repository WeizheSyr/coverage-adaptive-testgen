# V5实际发送的代码消除例子：bump_version

这个例子来自已完成的v5开发实验，展示**真实删除原始语句**，不是仅删空白或把模块缩成函数。它是机制示例，不是总体收益估计，也不使用held-out结果。

选择规则：将v5发送审计按`(run_id, context_index)`排序，选第一个`sent_exact`、策略adaptive、目标`bump_version`且原始语句头确实减少的上下文。规则得到run **0843bfadda7702e477f79dad**、context **1**、请求 **b85f3f590db44a04abe959b12536ac6f**。这里“第一个”指明确的字典排序，不是时间最早或压缩率最高。

实际adaptive文本与完整用户消息均在该请求审计中逐字匹配。通过checkpoint checksum、原始模块SHA、生成器源码指纹及干净冻结版本 **91845ac** 验证；同版本重新构造adaptive得到相同文本和原始保留语句集合。Full和controlled legacy使用**同一覆盖快照、同一剩余目标、同一support/dependency和请求信封**离线重建，没有额外API调用或修改SUT。

## 数字：同一函数范围，不混入模块→函数缩小

三种视图都以原始 `flutils/packages.py` 中 `bump_version@169`（L169–292）为范围。39个原始AST语句头包含函数声明与docstring语句，不能与仅计可执行语句的数字混用。

| 同状态视图 | 原始语句头保留 | source tokens | 完整用户消息tokens | 完整请求JSON tokens |
|---|---:|---:|---:|---:|
| Full反事实 | 39/39 | 1099 | 3328 | 3802 |
| **实际发送adaptive** | **31/39** | **978** | **3207** | **3657** |
| Controlled legacy反事实 | 19/39 | 780 | 3009 | 3424 |

Adaptive删除8/39=20.51%的原始语句头；source局部减少11.01%，完整请求局部减少3.81%。共同support为246 tokens、dependency为1903 tokens，均保留不变。组件分别token化，不能简单相加得到精确payload。完整请求包括原始system、history和其它已有字段，仅替换当前active源码；这些是本地o200k_base估算，不是provider账单。

Legacy在本状态删得更多，但它包含历史guard/语句重写，19个保留头按`statement_origins`追溯，包含仍保留的函数声明169；不能只看其`retained_statement_lines`就误报18。它不是另一条实际生成轨迹，没有在此状态重新生成/执行测试，因此不能据此推出legacy覆盖相同或更省实际运行费用。

## 实际删除了什么

Adaptive删除的原始statement heads：

| 原始行 | 类型 | 原始代码起点 |
|---|---|---|
|229|Assign|`hold = [ver_info.major.num + 1, 0]`|
|258|If|`if ver_info.patch.pre_txt:`|
|259|Assign|`hold = [`（多行赋值）|
|265|Assign|`hold = [`（多行赋值）|
|272|If|`if ver_info.patch.pre_txt == 'a':`|
|273|Assign|`part = '%sa%s' % (`（多行赋值）|
|278|Assign|`part = '{}a0'.format(ver_info.patch.num + 1)`|
|281|Assign|`part = '{}b0'.format(ver_info.patch.num)`|

这份列表比较的是原始AST身份而非`ast.unparse`排版。比如原始L258–269的patch非预发布赋值分支不再出现在实际发送片段中；L291–292的最终join和return仍保留作为有用的输出证据。

实际发送源码是**prompt-only原坐标片段**，包含如`# L270-271`的范围标记。省掉某些分支body后，它可能不是可独立解析/运行的Python文件；这不是SUT重写或可执行语义等价切片。被测试的始终是完整原程序，不能把此片段拿去替换原文件。

完整代码、逐渲染行→原行映射及legacy语句origin见 [comparison.md](../artifacts/code-elimination-v5-worked-example/comparison.md)。`—`表示合成marker或无法精确逐行映射的重写续行，不猜测原坐标；legacy的语句起点origin与逐行map分别提供。

## 同一剩余目标与状态

该active函数剩余line目标：**233,239,240,241,247,249,250,251,289**。

剩余branch目标：**232→233,238→239,246→247,248→249,283→289**。

这些是选定函数的剩余criteria，不是整个模块所有缺失目标。完整模块已覆盖/未覆盖状态保存在`original-coverage-state.json`；函数criteria保存在`remaining-criteria.json`。三种视图均基于这组criteria；legacy guard重写的predicate origin必须结合其metadata解读，不能把被改写header误当目标已无条件丢失。

## 可核验证据与重建

目录：[artifacts/code-elimination-v5-worked-example](../artifacts/code-elimination-v5-worked-example/)。主要文件：

- `actual_sent_v5.txt`及`actual_sent_v5-view.json`：实际发送source及原始metadata。
- `full_counterfactual.txt`、`legacy_counterfactual.txt`：冻结版本同状态视图。
- 三份`*-line-map.json`：原始line map及完整statement origins/rewrites。
- 三份`*-payload.json`：相同真实请求信封中的source-only替换；actual版本保持原请求。
- `actual-request-audit.json`、`actual-user-content.txt`、`evidence.json`：请求、checkpoint、source、运行指纹与精确选择规则。
- `removed-statements.json`、`original-module.py`、`original-coverage-state.json`、`remaining-criteria.json`：语句与覆盖依据。
- `build_example.py`、`render.py`、`checksums.json`：可重建程序与哈希。

构造必须使用冻结运行环境：

```bash
PYTHONPATH=artifacts/worktrees/elimination-dev-v5/src /root/miniconda3/envs/adaptive-testgen/bin/python artifacts/code-elimination-v5-worked-example/build_example.py
```

脚本拒绝覆盖已有`evidence.json`，应在相同层级的新目录复制脚本重建，保留当前工件。早期v3示例与历史归档不变；不同例子的覆盖状态不相同，不能把39→31、旧v3的39→21或历史39→13当作匹配状态的算法排名。
