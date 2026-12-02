# 学术语言润色 — 守卫片段、修改类型与核验口径

## 数据流

```
/input/case.json + 事实底稿(纯文本/Markdown/LaTeX)
        │  (S0) polish.py discover          # 抽 case_id/output_contract/约束 + 复制底稿
        ▼
/app/work/{original.txt, input_meta.json}
        │  (S1) polish.py analyze           # 守卫片段 + 分句
        ▼
/app/work/{guards.json, sentences.json}
        │  (S2/S3) Agent 逐句最小编辑 + 术语表
        ▼
/app/work/{polished.txt, edit_log.json, term_table.json}
        │  (S4) polish.py verify            # 守恒(否定标准化) + 逐项 guard_table
        ▼
/app/work/verification.json
        │  (S5) polish.py export            # 读真实 output_contract 字段名映射值
        ▼
/app/output/{result.json, polished.md, edit_log.csv, term_table.csv, verification_report.md, guard_table.json, contract.json}
```

## 守卫片段（润色时严禁改动，verify 逐类守恒）

| 类型 | 模式 | 说明 |
|-|-|-|
| number_unit | 数字+单位（%、nm、eV、mL、°C 等） | 数据不得被顺手改掉 |
| citation | [12]、[1-3]、(Smith, 2020) | 引用编号不得错位 |
| figref | Figure 2、Table 3、Eq. (4)、图 2、表 3 | 图表指向对得上 |
| formula | $…$、\[…\]、\(…\)、equation 环境 | 公式原样保留 |
| acronym | 大写缩写（GNN、MLP） | 缩写一致性 |
| qualifier | 限定/强度/情态词（见下表） | 结论强度不得增删 |

## 限定与否定词（qualifier 守恒的关键）

英文：all/every/each/any/no/none/not/never/only/just/at most/at least/mostly/mainly/primarily/significantly/slightly/approximately/about/nearly/exactly/up to/over/under/between/more than/less than/compared to/possibly/likely/unlikely/may/might/could/should/can/cannot/must/always/often/rarely/typically/generally…

中文：所有/每/任何/不/无/仅/只/至多/至少/主要/显著/轻微/约/大约/左右/近乎/几乎/正好/超过/低于/之间/多于/少于/相比/可能/很可能/不太可能/可以/不能/必须/总是/经常/很少/通常/一般/潜在…

否定词（数量守恒）：not/no/none/never/neither/nor/without/cannot/unlikely/不/无/没有/未/非/从不/无法/并非/不太可能。

**否定标准化**：限定词与否定守恒在标准化后的等价文本上比较——`cannot`==`can not`==`can't`、`does not`==`doesn't`、`won't`==`will not`。合法的拼写拆分/缩写合并不计为增删，但真正的模态替换（如 `cannot`→`may not`）仍会因 `can`/`may` 不同而报 FAIL。

## 修改类型受控词表（type）

grammar / punctuation / word_choice / terminology / style / structure / collocation / spelling / format / 其他

## 核验检查项（polish.py verify）

| 检查 | 级别 | 说明 |
|-|-|-|
| number_unit_conservation | FAIL | 数字+单位被增删改 |
| citation_conservation | FAIL | 引用编号被增删改 |
| figref_conservation | FAIL | 图表编号被增删改 |
| formula_conservation | FAIL | 公式被增删改 |
| qualifier_conservation | FAIL | 限定词集合/否定词数量变化（可能加强/削弱结论） |
| edit_log_completeness | FAIL | 修改缺 原文/改文/类型/理由 |
| edit_locatable | WARN | 修改的原文片段在底稿中找不到 |

## 四不变式 ↔ 机制对照

| 不变式 | 机制 |
|-|-|
| 改得对 | S1 逐句语法/句法/搭配/拼写修正 + type 受控词表 |
| 说得像 | S2 术语表统一 + 语域适配（去口语/宣传/绝对化） |
| 没改坏 | S0 守卫片段 + S3 限定强度/数据/引用/公式/图表守恒校验 |
| 讲得清 | edit_log 每条含 原文/改文/类型/理由 + edit_locatable 校验 |

## 评分对照（100 + GitHub 5）

实际效果40 / 使用增益25 / 创新增益15 / 可靠体验10 / 生态贡献10 / GitHub5。

## 失败模式

- 整段重写、限定词消失 → 没改坏失分。
- 只给建议不改文本、只重写不逐句说明 → 改得对/讲得清失分。
- 术语跨章节漂移、缩写不一致 → 说得像失分。
- 数据/单位被顺手改掉 → 没改坏失分。
- 修改说明无理由或原文不可定位 → 讲得清失分。
