# 同一覆盖状态下的旧方法与 V6 删减示例

这个例子直接比较 code elimination。固定 V5 保存的同一个 Ansible 覆盖状态，
用冻结 V6 重建三种源码视图；没有调用模型，也不是 V6 实际发送结果。
选择规则是满足 V6 真实删减条件的历史 adaptive Ansible 状态中，按 run ID、
context index 排序取第一个。原始文件和状态哈希保存在证据中。

| 源码视图 | 原始语句头 | 删除的原始语句头 | 本地源码 tokens |
|---|---:|---:|---:|
| Full | 36 | 0 | 346 |
| Controlled legacy backward | 36 | 7 | 289 |
| Adaptive V6 | 36 | 3 | 318 |

旧方法在这个状态删得更多、源码更短；V6 保留了更多条件和输出证据。
新方法是否值得这种保留成本，需要完整运行的覆盖率与实际输入来判断。
不能用这个离线例子声称 V6 优于旧方法。AST 重排与格式变化也会影响 token，
因此语句删除量和 token 节约量分别报告。

三个可直接对照的源码文件、原始坐标映射、guard rewrites、固定 missing targets、
原始文件哈希和构建脚本位于 `artifacts/code-elimination-v6-offline-example/`：
`full.py.txt`、`legacy_backward.py.txt`、`adaptive.py.txt`、`evidence.json`、`build.py`。
用 `artifacts/worktrees/elimination-dev-v6/src` 作为 PYTHONPATH 运行脚本；
重建时先将脚本复制到新的输出目录，保留原始证据。

历史 V5 实际发送示例继续保留在 `code-elimination-v5-worked-example.md`。
本例明确属于离线反事实，后续实际 V6 发送视图由完整 pilot 独立审计。

进一步固定AST渲染器后，完整目标为345tokens（全部36个语句头仍在）。
因此原始完整源码→完整AST规范化只节约1token；旧方法相对完整AST少56tokens，
V6少27tokens。后两项包含真实语句删除及guard重写，在这个示例中不是
单靠格式变化获得的节约；它们仍然是离线源码计数，不是实际API总用量。
