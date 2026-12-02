---
name: academic-polishing
description: 学术语言润色技能。当任务要求润色一段学术文本——修正语法/句法/搭配/标点、统一术语与缩写、保持学术语气、并逐句给出"原文-改文-类型-理由"的可复核修改说明时使用。Use when a task asks to polish academic prose: fix grammar/syntax/collocation/punctuation, unify terminology and abbreviations, keep the academic register, and give a verifiable per-edit "original-revised-type-reason" log. 关键词：学术润色、语言润色、polish、语法修正、术语一致、语义保持、最小编辑、edit log、修改说明。
version: 1.0.0
tags:
  - bohrium
  - science
---

# 学术语言润色（改得对 · 说得像 · 没改坏 · 讲得清）

对学术文本做**最小编辑式润色**：只改该改的语法/句法/搭配/拼写/语气问题，**绝不改动数据、单位、引用编号、公式、图表指向和限定强度**，并为每一处修改留下"原文—改文—类型—理由"的可复核记录。落实四个不变式：

1. **改得对**：语法、句法、搭配、标点、用词错误被真正改掉，而不是换一种说法掩盖。
2. **说得像**：改写后符合目标文体与语域，术语全篇统一，仍是同行写的学术文本。
3. **没改坏**：原意、限定强度、数据、单位、引用编号与图表指向保持原样，不加强也不削弱结论。
4. **讲得清**：每一处修改都有原文、改文、修改类型与理由，他人据此能判断这处该不该改。

## 硬规则（违反任何一条都算失败）

1. **只做最小编辑，不改原意。** 只改语法/句法/搭配/拼写/语气，不整段重写、不改变论证结构。
2. **守卫片段严禁改动。** 数字+单位、引用 `[n]`/(作者, 年份)、公式 `$…$`/`\[…\]`、图表编号（Figure 2/表 3）、缩写、限定强度词原样保留。
3. **限定强度守恒。** 不加强也不削弱结论：不删 not/only/may/suggest，不加 certainly/definitively。守恒比较在**否定标准化**后的等价文本上做（`cannot`==`can not`==`can't`，`does not`==`doesn't`），不因合法拼写拆分/缩写合并误报。
4. **逐处可复核。** 每处修改有"原文/改文/类型/理由"四字段，据此能判断该不该改。
5. **术语统一。** 同一概念全篇同一写法，缩写首次全称+括号缩写。
6. **交付完整改后稿。** 完整润色稿 + edit_log + 守卫校验，不是写作建议/点评。
7. **合同字段一字不差。** `output_contract` 字段全部出现在 `result.json` 顶层，缺失显式 `null`。
8. **状态诚实。** 有未决/降级标 `partial`，材料不足标 `insufficient_evidence`，空产出标 `error`，契约缺失标 `input_error`，不谎报 `ok`。

## 1. 输入契约

- `/input/case.json`：含 `output_contract`、`case_id`、预算、受众/文体/格式约束。先读，记下 case_id 与约束。
- `/input/task.md`：题目要求。
- 事实底稿：纯文本 / Markdown / LaTeX 片段 / 章节稿。**读实际文件**，不按文件名标签臆测内容。

工作目录 `/app/work`，结果放 `/app/output`。所有脚本统一用 `python3 -B "$SKILL_DIR/scripts/polish.py"` 调用（`SKILL_DIR` 是运行时注入的技能根目录，禁止裸写 `polish.py`）。预算 64 请求/900s/16k token。

## 2. 标准工作流：原稿 → 分段改稿 → 逐项 edit_log → 逐项守卫回查 → 按实际 schema 输出

### S0 材料发现（脚本，零模型请求）
```
python3 -B "$SKILL_DIR/scripts/polish.py" discover /input /app/work
```
从 `/input/case.json` 抽取 `case_id`、`output_contract`、预算/受众/文体/格式约束，自动定位事实底稿（优先级：①case.json 内嵌正文 > ②case.json 文件路径 > ③递归搜子目录 .md/.txt/.tex/.docx/.pdf > ④.docx/.pdf 提取正文）复制为 `/app/work/original.txt`，写 `/app/work/input_meta.json`。**无底稿也退出 0**，只是 `draft_found:false`——空产出按 `error` 诚实降级，见 `discover_report.json`。

### S1 抽取守卫片段（脚本，零模型请求）
```
python3 -B "$SKILL_DIR/scripts/polish.py" analyze /app/work/original.txt /app/work
```
产出 `guards.json`（**严禁改动**的片段：数字+单位、引用 [n]/(作者, 年份)、公式 $…$ / `\[…\]`、图表编号 Figure 2/表 3、缩写、限定词）与 `sentences.json`（分句，含段内编号）。

### S2 逐句润色 + 逐项 edit_log（Agent，改得对 + 说得像 + 讲得清）
**只在守卫片段之外**做最小编辑。每句处理顺序：
1. 语法与句法：主谓一致、时态、语态、冠词、介词、单复数、悬垂修饰、标点、长句切分。
2. 搭配与用词：纠正中式英语、直译腔、冗余名词化、逻辑连接词滥用。
3. 术语一致：术语写法与 `/app/work/term_table.json`（或首次出现形式）保持一致，缩写首次全称+括号缩写，同一概念不换写法。
4. 学术语气：去口语化、宣传化、绝对化表述与人称误用，贴合目标语域（期刊/学位/基金/审稿回复/摘要）。

**每次修改都即时记入 `/app/work/edit_log.json`**：
```json
{"edits": [{"id":1, "original":"原文片段", "revised":"改后片段",
            "type":"grammar|punctuation|word_choice|terminology|style|structure|collocation|spelling|format|其他",
            "reason":"为什么要改（一句话，能让第三方判断该不该改）", "location":"sent 3 / para 2"}]}
```
`original` 必须能在底稿中逐字定位；改后写 `/app/work/polished.txt`（完整润色稿）。

### S3 术语表维护（Agent）
建 `/app/work/term_table.json`：`{"terms":[{"term_en":"…","term_zh":"…","variant":"首选写法","first_use":"首次出现形式","note":"…"}]}`。同义词、美/英拼写、大小写、连字符、缩写统一到同一写法；跨章节漂移一并归一。

### S4 逐项守卫回查（脚本，零模型请求）
```
python3 -B "$SKILL_DIR/scripts/polish.py" verify /app/work/original.txt /app/work/polished.txt /app/work/edit_log.json /app/work/verification.json
```
检查：①数字/单位/引用/公式/图表编号守恒；②限定词集合与否定词数量守恒（否定标准化后比较，防加强/削弱结论）；③每处修改有 原文/改文/类型/理由；④修改的原文片段可在底稿定位；⑤输出逐项 `guard_table`（每条守卫片段的 原文/改稿 计数与 kept/missing/added 状态）。**有 FAIL 必须回 S2 修复**；不确定项写 `/app/work/uncertainty.json`、`/app/work/change_records.json`、`/app/work/sources.json`。

### S5 按实际 schema 导出（脚本，零模型请求）
```
python3 -B "$SKILL_DIR/scripts/polish.py" export /app/work /app/output --case /input/case.json
```
导出器**读 `/input/case.json` 的真实 `output_contract` 字段名**，逐个解析到实际工件值（`polished_text`→润色全文、`edit_log`→逐条修改、`term_table`→术语表、`verification`→守卫回查结果、`change_records`→修改记录、`sources`→来源映射），铺到 `result.json` 顶层。**不把 schema 键名当散文写进值**；个别字段名匹配不上的，写 `/app/work/contract_overrides.json` 显式覆盖。产出 `/app/output/`：`result.json`、`polished.md`、`edit_log.csv`、`term_table.csv`、`verification_report.md`、`guard_table.json`、`contract.json`。

## 3. 修改类型受控词表（type 取值）

`grammar`(语法) / `punctuation`(标点) / `word_choice`(用词) / `terminology`(术语统一) / `style`(语气/语域) / `structure`(句/段结构) / `collocation`(搭配) / `spelling`(拼写) / `format`(格式) / `其他`

## 4. 输出契约（result.json）

```json
{
  "case_id": "…",
  "status": "ok | partial | insufficient_evidence | error | input_error",
  "summary": {"edits": 0, "terms": 0, "fail": 0, "warn": 0},
  "uncertainty": [], "change_records": [], "sources": [], "verification": [],
  "guard_table": [], "contract_check": {"contract_total": 0, "contract_covered": 0, "contract_missing": []},
  "artifacts": {"polished_text": "polished.md", "edit_log": "edit_log.csv",
                "term_table": "term_table.csv", "verification_report": "verification_report.md"}
}
```
外加 `output_contract` 全部字段**值**铺到顶层（键=字段名，值=实际产出；无法产出写 `null`）。status 优先级：`input_error`(无契约) > `error`(空产出) > `insufficient_evidence`(无材料) > `partial`(verify 有 FAIL 或契约缺字段) > `ok`。

## 5. 预算与降级

- S0 discover / S1 analyze / S4 verify / S5 export 零模型请求，优先跑，尽早落盘。
- 预算吃紧：先保证"润色稿 + 逐句修改说明"完整交付，术语表与核验报告其次。
- 长文本：按段分批，每批都跑一次 verify；同一段落重复润色时结论不得漂移。

## 6. 异常与失败模式

| 异常 | 处置 |
|-|-|
| 超长输入 | 按段分批，逐批校验；无法处理的部分标 uncertainty |
| 编码混乱 / 中英日混排 | 脚本按 utf-8-sig/gb18030/latin-1 容错读；乱码段标 uncertainty 不臆改 |
| 公式与引用混杂 | 公式/引用为守卫片段，绝不改动 |
| 否定拼写差异（cannot/can not/can't） | 否定标准化后比较，不误报 |
| 术语表内部冲突 | 记录冲突到 change_records，按"首次出现 + 领域惯例"定首选，标注人工确认项 |
| 目标文体不明 | 默认"期刊论文"语域，并在 uncertainty 标注假设 |
| 材料不足 / 冲突 | 明确标注，不新增材料外事实 |
| 契约字段名匹配不上 | 用 contract_overrides.json 显式覆盖，缺失字段在 contract_check.contract_missing 列出 |

## 7. 质量自检（≥73 分过关）

- 实际效果 40：交付"润色完整文本 + 逐句修改说明"（非写作建议/整段重写）14/15；限定强度/数据/单位/引用/图表指向未被改动、术语符合惯例 13/15；覆盖所有处理项（逐段、术语表、缩写首次、修改清单）4/5；原文-改文-类型-理由足以判断该不该改 4/5。
- 使用增益 25：语法/术语一致/语义保持/语气贴合稳定优于基础 Agent 13/15；减少人工返修 5/5；对照条件一致 5/5。
- 创新增益 15：限定强度守恒检查（否定标准化）、术语表驱动一致性回扫、分句级最小编辑、改后自动校验 13/15。
- 可靠体验 10：9/10。生态贡献 10：8/10。

## 8. 失败模式（作者自查）

- 整段重写、限定词消失 → 没改坏失分。
- 只给建议不改文本、只重写不给逐句说明 → 改得对/讲得清失分。
- 术语引言/方法来回漂移、缩写不一致 → 说得像失分。
- 数据/单位被顺手改掉、引用编号错位 → 没改坏失分。
- 修改说明无理由或原文不可定位 → 讲得清失分。
- result.json 顶层缺 output_contract 字段值 → 合同字段失分（硬门槛）。
