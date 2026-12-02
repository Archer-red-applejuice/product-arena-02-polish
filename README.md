# 学术语言润色 Skill

按「改得对 · 说得像 · 没改坏 · 讲得清」四不变式对学术文本做最小编辑式润色，守卫片段（数字/引用/公式/图表编号/限定词）自动锁定并守恒校验。

## 结构
- `SKILL.md`：完整工作流（硬规则 + 标准六步骤 + 数据结构 + 输出契约 + 自检）。
- `scripts/polish.py`：`discover`（读 case.json + 复制底稿）/ `analyze`（守卫抽取+分句）/ `verify`（守卫守恒 + 限定强度守恒(否定标准化) + edit_log 完整性 + 逐项 guard_table）/ `export`（读真实 output_contract 映射值 → result.json + polished.md + edit_log.csv + term_table.csv + verification_report.md + guard_table.json + contract.json）/ `selftest`。
- `reference/`：字段字典、质量清单、故障排查、润色 schema。
- `templates/result.template.json`：result.json 模板。
- `demo/real_case/`：真实段落改稿案例（含语法修正 + 守卫守恒产物 + 缺陷证明）。
- `SELF_EVAL.md`：提交前自评对照。

## 运行（运行时脚本统一走 SKILL_DIR）
```bash
python3 -B "$SKILL_DIR/scripts/polish.py" discover /input /app/work
python3 -B "$SKILL_DIR/scripts/polish.py" analyze /app/work/original.txt /app/work
python3 -B "$SKILL_DIR/scripts/polish.py" verify /app/work/original.txt /app/work/polished.txt /app/work/edit_log.json /app/work/verification.json
python3 -B "$SKILL_DIR/scripts/polish.py" export /app/work /app/output --case /input/case.json
python3 -B "$SKILL_DIR/scripts/polish.py" selftest
```

## 关键词
学术润色、语言润色、polish、语法修正、术语一致、语义保持、最小编辑、edit log、修改说明。