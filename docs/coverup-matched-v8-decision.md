# V8 Adaptive 与匹配 native CoverUp：开发比较结论

固定六模块、保留全部30对：即使把三个未知 native 覆盖均假设为100%（最有利于 native），Adaptive−native 的覆盖差下界仍为 **line +8.09 pp、branch +5.33 pp**；实际分支暴露减少 **17.5180%**。前者是事后缺失值敏感性边界，不是点估计或置信区间。

30 对运行与 canonical 回放已完成。**原定完整有效性门仍为 unresolved，不能宣布协议通过。** Adaptive 30/30 最终端点有效（含一个有效空 suite）；native 27/30 有效（26个非空、一个有效空 suite），三个 flutils 最终 suite 的结果为 `skipped`，保留为 NA，不填零或只取成功重复。分支机制独立达到 **17.5180%**，通过预定至少10%的目标；这不替代覆盖质量判定。

所有六个既有开发模块、每模块五重复均保留。这是已观察 V8 数据上的基线扩展，不是新验证或正式统计优越性证据。旧 Full 比较未解决的历史结论保持；controlled Legacy 继续用于代码删除/效率参照，不要求其覆盖被击败。

| 模块 | Adaptive line% | Native line% | Adaptive branch% | Native branch% | 有效端点 A/N |
|---|---:|---:|---:|---:|---:|
| pysnooper/utils.py | 91.3333 | 99.3333 | 86.6667 | 99.1667 | 5/5 |
| ansible/utils/jsonrpc.py | 94.1463 | 66.5854 | 96.2500 | 61.2500 | 5/5 |
| blib2to3/pgen2/parse.py | 64.3137 | 34.7059 | 40.6452 | 18.0645 | 5/5 |
| codetiming/_timers.py | 100.0000 | 90.9524 | 100.0000 | 100.0000 | 5/5 |
| flutils/packages.py | 99.7561 | NA | 99.3939 | NA | 5/2 |
| string_utils/validation.py | 80.0000 | 89.4194 | 80.0000 | 92.5000 | 5/5 |

表中是各自五个预定重复的均值；flutils native 不以仅两个有效重复代替五重复均值。PySnooper 与 validation 的不利差异保留。Adaptive validation 的一个有效空 suite 计0，其余四个重复均100%；不能把空 suite 当作缺失，也不据此推断代码消除的因果效果。

**事后缺失覆盖敏感性（不是原门槛或置信区间）：** 对每个无效 native 端点分别允许其未知覆盖在[0,1]内，仍按固定六模块、每模块五重复加总。Adaptive−native 的 line 差范围为 **[+8.092197,+18.092197] pp**，branch 为 **[+5.329097,+15.329097] pp**。即使三个无效 native 端点都按100%覆盖作最有利于 native 的假设，下界仍为正。它支持本开发样本的方向性判断，但不补造有效回放、不把原 `unresolved` 改成通过，也不证明跨项目统计优越性。

| 全30运行账本总量 | Adaptive | Native CoverUp |
|---|---:|---:|
| 请求数（含 unknown） | 212 | 818 |
| 已知 input tokens | 430,858 | 1,136,765 |
| 已知 output tokens | 68,818 | 99,510 |
| Unknown 请求数 | 1 | 1 |
| input 可容许总量区间 | [430858, 436279] | [1136765, 1142624] |
| output 可容许总量区间 | [68818, 70866] | [99510, 101558] |
| 已知费用 USD | 0.057768305 | 0.102056615 |
| Unknown 预留费用 USD | 0.001701625 | 0.001756375 |
| 费用可容许总量区间 USD | [0.057768305,0.059469930] | [0.102056615,0.103812990] |

成本包括无效端点所在运行；unknown 不是零费用。区间由已知用量加上未结算预留上界构成，不是统计置信区间；两臂目前均无 pending 请求。全30运行 input 总量节省的保守范围为61.6210%–62.2922%，请求数减少74.0831%。以上是全批总量，不将它伪称六模块等权效率估计，也不作 wall-time 效率主张。

生成模型均为 gpt-6-luna、reasoning none、max_output_tokens2048；每项上限28 calls/250k tokens/USD0.25/1800秒。Native 全部温度0；冻结 Adaptive 为207个温度0请求及5个温度0.7/top_p0.95格式修复请求，属于完整系统策略差异。Native 保持历史 CoverUp 的三pass、原生工具/接纳循环；Full 不等于 CoverUp，native candidate 执行有效率未完整观测，标 NA 而非0。

冻结身份：Adaptive及统一 canonical evaluator为 `b7728475a363a9af4e115b7dc05d097f72065b9c`；native adapter/comparator为 `38f74ec922ffff54fa257c1b65998df7705c2f44`；历史 upstream为 `130238ebedff38c7671a4a7d47fbea942f13b527`，协议提交 `9eecfd7`。统一回放使用原始源码、配对 SUT 环境与30秒超时；有效非空端点须有两次完整稳定执行。历史 Adaptive 的一个有效空suite以已核验 initial 零覆盖为依据，没有最终suite回放；native 的有效空suite则有两次 `no_tests`。精确30对 run IDs、source/env hashes见 comparison manifest；不把同一项目五重复当成五个独立项目。

三个 native flutils 无效ID：`coverup-a0e9b9f4001df27f50dfeaf1`（repeat0）、`coverup-41c75c0702476fe0bbf6bba8`（repeat1）、`coverup-a0d93d909300a0343fac063a`（repeat3）。三个生成的 `tests/test_coverup_2.py` 均对 `pre_release == ''` 显式调用 `pytest.skip`：repeat0/1/3分别在第45/58/56行，理由为该空值合法。Canonical 两次回放均记为 `skipped`；保留的首次stdout分别为57/60/56 passed + 1 skipped，没有观察到断言或环境错误。原生日志记录含skip的测试仍被保存，upstream按pytest退出码0接纳，而本次严格canonical政策拒绝含skip的整个suite。因此，这是接纳/有效性契约差异，不能写成三个suite全都执行失败。原始结果仍为NA；剩余passing子集的稳定覆盖未获两次独立证明，不能用首次raw覆盖替代最终端点。

离线 bounded truncation 修复候选 `a2c8060293edc0a3b958b2bcaf27dec790633021` 另行验证559 tests通过、3个可选历史artifact跳过，Ruff/mypy48通过；没有该候选的新API实验效果，不混入本批结果。本报告不据现有缺失端点选择下一方法或启动新验证/正式实验。

证据：
- [完整不可变比较](/root/SANER-2027/coverage-adaptive-testgen/artifacts/reports/coverup-matched-v8/comparison.json)
- [30对身份及输入引用](/root/SANER-2027/coverage-adaptive-testgen/artifacts/coverup-matched-v8-canonical/comparison-manifest.json)
- [canonical回放回执](/root/SANER-2027/coverage-adaptive-testgen/artifacts/coverup-matched-v8-canonical/canonical-replay-receipt.json)
- [独立核验及敏感性](/root/SANER-2027/coverage-adaptive-testgen/artifacts/coverup-matched-v8-independent-audit/final-v1/README.md)
- [原生skip及其他逐案例诊断](/root/SANER-2027/coverage-adaptive-testgen/artifacts/coverup-matched-v8-followup/native-invalid-diagnosis.md)
- [精确敏感性数据](/root/SANER-2027/coverage-adaptive-testgen/artifacts/coverup-matched-v8-independent-audit/final-v1/supplement.json)
- [预定协议](/root/SANER-2027/coverage-adaptive-testgen/docs/coverup-matched-v8-protocol.md)
- [离线候选验证](/root/SANER-2027/coverage-adaptive-testgen/artifacts/truncation-repair-verification/receipt.json)

比较原件 SHA256：`d45e0e29bb311954fcf8db90f735758fc0efd0cd618b4d7bc65f6f7e4fecca56`。
