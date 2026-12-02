# 提交前质量清单（对照四不变式 + 评分五维）

## 改得对
- [ ] 语法/句法/搭配/标点真正改掉（非换说法掩盖）
- [ ] 每处修改类型受控、理由可判

## 说得像
- [ ] 符合目标语域（期刊/学位/基金/审稿回复/摘要）
- [ ] 术语统一，缩写首次全称+括号

## 没改坏
- [ ] 守卫片段守恒（数字+单位/引用/公式/图表编号/缩写/限定词）
- [ ] 限定强度守恒（不删 not/only/may/suggest，不加 certainly）
- [ ] 否定标准化：cannot/can not/can't 等拼写差异不误报为增删
- [ ] verify 无 FAIL

## 讲得清
- [ ] edit_log 四字段齐全，原文片段在底稿可定位
- [ ] guard_table 逐项比对：无 missing（守卫片段）

## 合同
- [ ] output_contract 字段全部出现在 result.json，缺失显式 null
- [ ] case_id 正确、status 诚实

## 运行自检
```bash
python3 -B "$SKILL_DIR/scripts/polish.py" discover /input /app/work
python3 -B "$SKILL_DIR/scripts/polish.py" analyze /app/work/original.txt /app/work
python3 -B "$SKILL_DIR/scripts/polish.py" verify /app/work/original.txt /app/work/polished.txt /app/work/edit_log.json /app/work/verification.json
python3 -B "$SKILL_DIR/scripts/polish.py" export /app/work /app/output --case /input/case.json
python3 -B "$SKILL_DIR/scripts/polish.py" selftest
```
selftest 全部断言通过（good/bad/否定标准化）且 verify 无 FAIL 才提交。
