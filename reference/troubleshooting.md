# 故障排查与降级处置

| 症状 | 根因 | 处置 |
|-|-|-|
| 数字/单位被改 | 翻译式改写 | number_unit_conservation 检出 FAIL，回改原数字 |
| 引用 [n] 被删 | 重写时丢标记 | citation_conservation 检出 FAIL，补回 |
| 限定词被增删（加强/削弱结论） | 润色时顺手改 | qualifier_conservation 检出 FAIL，恢复原限定强度 |
| cannot/can not/can't 拼写差异误报 | 未做否定标准化 | verify 已内置否定标准化，等价拼写不再误报 |
| edit_log 字段缺失 | 未按四字段记录 | edit_log_completeness 检出 FAIL，补全 |
| edit_log 原文片段找不到 | 改写幅度过大 | edit_locatable 检出 WARN，缩小编辑范围 |
| 术语不统一 | 未建 term_table | 建 term_table.json，缩写首次全称 |
| 整段重写 | 超出最小编辑 | 回退为逐句最小编辑 |
| 写作建议/点评式输出 | 没交付改后稿 | 交付完整 polished.md + edit_log |
| 材料不可读 | 文件损坏 | status=insufficient_evidence 说明原因 |
| 契约字段缺失 | 无 case.json / 字段名匹配不上 | status=input_error；用 contract_overrides.json 覆盖 |
| GBK 控制台报错 | 非 UTF-8 终端 | 脚本已用 _emit 降级 ensure_ascii，不影响产物 |
