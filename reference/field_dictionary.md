# 字段字典 — 润色结果字段

## edit_log.json
| 字段 | 类型 | 必填 | 含义 |
|-|-|-|-|
| edits[] | list | 是 | 修改清单 |
| edits[].id | int | 是 | 唯一编号 |
| edits[].original | string | 是 | 原文片段（须在底稿中可定位） |
| edits[].revised | string | 是 | 改后片段 |
| edits[].type | string | 是 | 受控词表：grammar/punctuation/word_choice/terminology/style/structure/collocation/spelling/format/其他 |
| edits[].reason | string | 是 | 修改理由 |
| edits[].location | string | 否 | 句号 sN |

## 守卫片段（guards，严禁改动）
`number_unit`（数字+单位）/ `citation`（[n]/(作者, 年份)）/ `figref`（Figure 2/表 3）/ `formula`（$…$/\[…\]）/ `acronym`（缩写）/ `qualifier`（限定强度词，含否定词 NEGATORS 与限定词 QUALIFIERS）。

## 核验检查项（verify）
`number_unit_conservation` / `citation_conservation` / `figref_conservation` / `formula_conservation`（multiset 守恒）/ `qualifier_conservation`（限定词集合+否定词数量守恒）/ `edit_log_completeness`（四字段齐全+类型受控）/ `edit_locatable`（原文片段在底稿可定位）。

## 状态优先级
`input_error`(无契约) > `insufficient_evidence`(无材料) > `partial`(有 fail 或契约缺字段) > `ok`。

## 修正说明（edit_log）可定位性
`edits[].original` 必须能在底稿中逐字定位（`edit_locatable` 校验）；`edits[].location` 记句号 `sN`/段号 `para N`。
