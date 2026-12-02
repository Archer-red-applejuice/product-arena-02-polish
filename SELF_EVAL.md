# 提交前自评 — 学术语言润色（改得对 · 说得像 · 没改坏 · 讲得清）

## 硬规则勾选
- [ ] 只做最小编辑（不整段重写、不改论证结构）
- [ ] 守卫片段严禁改动（数字+单位/引用/公式/图表编号/缩写/限定词）
- [ ] 限定强度守恒（不删 not/only/may/suggest，不加 certainly）
- [ ] 否定标准化：cannot/can not/can't 等拼写差异不误报为增删
- [ ] 逐处可复核（原文/改文/类型/理由四字段）
- [ ] 术语统一（缩写首次全称+括号）
- [ ] 交付完整改后稿 + edit_log + 守卫校验（非写作建议）
- [ ] output_contract 字段全部出现，缺失显式 null
- [ ] status 诚实

## 四不变式自评
- 改得对：语法/句法/搭配/标点真正改掉，非换说法掩盖
- 说得像：符合目标语域，术语统一，同行文本
- 没改坏：守卫守恒 + 限定强度守恒（verify 无 FAIL）
- 讲得清：edit_log 四字段齐全、原文可定位

## 五维评分对照（≥73 过关）
- 实际效果 40：从真实底稿出发，逐句最小编辑，守卫守恒，逐处可复核。
- 使用增益 25：守卫片段自动锁定 + 守恒核验，减少人工比对。
- 创新增益 15：守卫片段机制 + 限定强度守恒校验。
- 可靠体验 10：易用/稳定/异常。
- 生态贡献 10：文档/复用/分享。

## 运行自检
```bash
python3 -B "$SKILL_DIR/scripts/polish.py" discover /input /app/work
python3 -B "$SKILL_DIR/scripts/polish.py" analyze /app/work/original.txt /app/work
python3 -B "$SKILL_DIR/scripts/polish.py" verify /app/work/original.txt /app/work/polished.txt /app/work/edit_log.json /app/work/verification.json
python3 -B "$SKILL_DIR/scripts/polish.py" export /app/work /app/output --case /input/case.json
python3 -B "$SKILL_DIR/scripts/polish.py" selftest
```
selftest 全部断言通过（good/bad/否定标准化）且 verify 无 FAIL 才提交。
