# 代码重建与仅目标指导：完整开发消融结果

**同一冻结系统、六模块×五重复×两臂的60项新运行已完成。** Reconstruct相对prompt_only的固定六模块line均值差为 **+0.7822 pp**，branch为 **−0.7847 pp**；全批input减少 **22.0016%**、input+output总token减少 **18.4181%**，但calls从204增至248（**+21.5686%**）。因此本批支持源码重建降低总token的开发观察，不能宣称覆盖双优或调用减少。

状态：冻结自动分析已完成，**独立审计通过**：核对60个原始结果、452条provider用量，并从checkpoint重算317个实际上下文的四种分支暴露口径。审计绑定584个证据文件，见 `artifacts/code-elimination-ablation-v1-independent-audit/audit.json`。分析issues为空，全部60个最终suite有效且非空，provider用量全部已知、无unknown。没有成功子集过滤或历史V9结果复用。

公共运行时 `302a1deb406397a7f681ee23898e858d06d813bb`。两臂均Adaptive，唯一区别为source_presentation：reconstruct按当前作用域/criteria重建，prompt_only始终逐字显示完整原模块。active function/targets/anchors、shared_full支持、prefetch依赖、branch_focus/reset、salvage、compact repair与预算相同；两臂独立轨迹自然分化。历史Full仍可缩到callable，不是本次prompt_only。

| 模块（各五重复） | R line% | P line% | R−P pp | R branch% | P branch% | R−P pp |
|---|---:|---:|---:|---:|---:|---:|
| pysnooper/utils.py | 96.3333 | 98.3333 | -2.0000 | 95.8333 | 98.3333 | -2.5000 |
| ansible/utils/jsonrpc.py | 95.1220 | 93.1707 | +1.9512 | 95.0000 | 97.5000 | -2.5000 |
| blib2to3/pgen2/parse.py | 66.6667 | 54.7059 | +11.9608 | 35.4839 | 26.4516 | +9.0323 |
| codetiming/_timers.py | 100.0000 | 100.0000 | +0.0000 | 100.0000 | 100.0000 | +0.0000 |
| flutils/packages.py | 99.8780 | 100.0000 | -0.1220 | 99.6970 | 100.0000 | -0.3030 |
| string_utils/validation.py | 92.9032 | 100.0000 | -7.0968 | 91.5625 | 100.0000 | -8.4375 |

R=reconstruct，P=prompt_only。固定六模块等权，每模块先对全部五重复求均值。重复不是独立项目，不进行统计显著性或预设二元胜负判定。

| 全30运行/臂总量 | R | P | R相对P |
|---|---:|---:|---:|
| calls | 248 | 204 | +21.5686% |
| input tokens | 489761 | 627912 | -22.0016% |
| output tokens | 74059 | 63197 | +17.1875% |
| USD | 0.059480785 | 0.063100180 | -5.7360% |
| input+output tokens | 563820 | 691109 | -18.4181% |
| unknown请求/预留USD | 0 / 0 | 0 / 0 | 全部已结算 |

平均input/request为R **1974.84**（489761/248）、P **3078.00**（627912/204），降低 **35.8400%**。本消融总input节省22.0016%伴随calls增加21.5686%，支持“输入更短抵消更多调用”的实际账本分解；不能继承先前native比较“调用较少”的解释。

这些是全批总量，不是模块比的宏平均；账本区间此处退化为精确已知值。输出从63197增加到74059，与输入减少方向不同；费用降低幅度也不等于token降低幅度。R停止原因为16 targets_complete、11 stagnation、3 round_limit；P为19 targets_complete、11 stagnation。不能把更多调用自动解释为更高效率或更充分覆盖。

实际发送的初始上下文各30个；postgain含rotation为R142个、P115个，其中rotation各21个。以下按各臂自身实际发送postgain上下文实例加总原始branch alternatives。不同轨迹的before计数不同，不能直接相减当same-state效果。

| 模块 | 臂/上下文数 | 完整模块 source+anchors B→A | 当前callable B→A | 完整模块再加support B→A | callable再加support B→A |
|---|---|---:|---:|---:|---:|
| pysnooper/utils.py | R/23 | 552→46 | 46→46 | 552→46 | 46→46 |
| pysnooper/utils.py | P/32 | 768→768 | 66→66 | 768→768 | 66→66 |
| ansible/utils/jsonrpc.py | R/21 | 336→152 | 184→152 | 336→152 | 184→152 |
| ansible/utils/jsonrpc.py | P/19 | 304→304 | 190→190 | 304→304 | 190→190 |
| blib2to3/pgen2/parse.py | R/17 | 527→289 | 289→289 | 527→289 | 289→289 |
| blib2to3/pgen2/parse.py | P/15 | 465→465 | 255→255 | 465→465 | 255→255 |
| codetiming/_timers.py | R/3 | 12→6 | 6→6 | 12→6 | 6→6 |
| codetiming/_timers.py | P/4 | 16→16 | 8→8 | 16→16 | 8→8 |
| flutils/packages.py | R/31 | 2046→366 | 868→366 | 2046→366 | 868→366 |
| flutils/packages.py | P/20 | 1320→1320 | 560→560 | 1320→1320 | 560→560 |
| string_utils/validation.py | R/47 | 3008→224 | 302→224 | 3008→232 | 302→224 |
| string_utils/validation.py | P/25 | 1600→1600 | 152→152 | 1600→1600 | 152→152 |

R固定六模块postgain等权的完整模块分支减少约69.38%，focus内约16.84%；前者含作用域选择，二者不是同一个分母。所有实际发送context（含initial）的请求分支证据保留汇总：R **1143/1143**、P **1112/1112**。这是上下文实例累计证据，不是独立target全集大小。

Prompt_only所有module与focus原分支均完整暴露，计数不因重复support增加。Reconstruct的完整模块减少包含module→callable选择，**不能全部称作当前函数内分支消除**：PySnooper、Black、codetiming的focus分支均未减少；Ansible、flutils与validation才有focus内减少。validation的shared support额外恢复8个完整模块alternatives（224→232），必须按并集恢复，不能把重复支持排除后宣称完整请求删除。表仍不包括dependency/history可能暴露的进一步源码，不等于完整payload问题规模。

源码正文减少、格式改变、支持重复和后续生成轨迹一起影响实际token；本实验识别的是完整源码呈现策略的系统增量，不单独识别某条剪枝规则。相同预算/指导控制有助于解释比较，但六个已知开发模块、每臂五次独立生成不能给出总体因果或统计优越性声明。局部分支确实减少与branch覆盖略降可以同时成立；不以成本收益掩盖覆盖逆转。

阶段用量字段 `through_first_gain_context_proxy` 与 `final_no_gain_tail_context_proxy` 是上下文创建轮次代理，不能当精确候选完成时间切分；这里不据它推断停止机制的独立效果。正式研究仍需同公共runtime的Full/prompt_only/Adaptive三层与全部原定样本，不因本批结果缩减范围。

证据：
- [冻结消融协议](/root/SANER-2027/coverage-adaptive-testgen/docs/code-elimination-ablation-v1-protocol.md)
- [固定60配置](/root/SANER-2027/coverage-adaptive-testgen/configs/code-elimination-ablation-v1.json)
- [完整分析](/root/SANER-2027/coverage-adaptive-testgen/artifacts/reports/code-elimination-ablation-v1/ablation.json)
- [原始运行目录](/root/SANER-2027/coverage-adaptive-testgen/artifacts/code-elimination-ablation-v1)

ablation.json SHA256：`ce59bffab1d660a615d585ef71b307b9879fcd3a2ba8745e2219fb4f0130763f`。
