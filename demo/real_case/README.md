# real_case — 真实稿件端到端示例

本目录演示「学术语言润色」Skill 在一例真实稿件上跑通的完整闭环，并附一个**守卫告警证明**（有意删除限定词 `significantly` 会被 `verify` 拦截）。

## 稿件

- `case.json` — 输入契约：`case_id`、`material`（指向 `original.txt`）、`output_contract`（4 个字段）。
- `original.txt` — 原稿（GNN 分子性质预测方法段，含 7 处数字/单位、4 处引文、3 处图表编号、1 个公式、限定词与否定词）。
- `polished.txt` — 润色后稿件（6 处修改，全部可定位；所有数字/单位/引文/公式/图表编号一字未动）。
- `edit_log.json` — 逐条修改记录（每条含 `original`/`revised`/`type`/`reason`/`location`）。
- `term_table.json` — 术语表（GNN/MLP/MAE/RMSE 首次使用全称 + 缩写）。

## 一条关键演示：否定归一化

原稿末句写作 `the method can not directly scale ...`，润色后改为 `cannot directly scale`（`E6`，`type=spelling`）。
`cannot`、`can not`、`can't` 在语义上等价，规范化后均映射为 `can not`，因此 `qualifier_conservation`
判定为 **PASS**（限定词 17 → 17、否定 3 → 3），不会把合法拼写订正误报为「删改限定词」。

## 运行结果（`output/`）

```text
discover → analyze → verify → export 全链路 exit 0
verify: fail=0, warn=0;  限定词 17→17;  否定 3→3;  7 项检查全部 PASS
export: status=ok;  contract 4/4 覆盖，无缺失
```

- `output/result.json` — 最终交付物，顶层已包含契约 4 个字段的**实际值**：`polished_text`、`edit_log`、`term_table`、`verification`。
- `output/verification_report.md` — 数字/单位/引用/公式/限定词**逐项比对表**（含 `guard_table`）。
- `output/edit_log.csv` / `output/term_table.csv` — 逐条记录与术语表。
- `output/guard_table.json` / `output/contract.json` — 守卫逐项表与字段→值映射。

## 守卫告警证明（`defect/`）

将 `polished.txt` 中的 `significantly `（第一个限定词）删除，得到 `defect/bad_polished.txt`，再回查：

```text
verify: fail=1
  FAIL qualifier_conservation :: 限定词被增删/替换(原17词, 改16词; 否定 原3→改3)。可能加强/削弱结论。
export: status=partial;  summary.fail=1
```

即：**删除一个强度限定词会被守卫捕获，且契约导出状态降级为 `partial`**。文件：`defect/verification_fail.json`、`defect/result_fail.json`。

## 复现证据（G1 / G3）

一键复现：`bash reproduce.sh`（在任意目录执行；按自身位置定位 `SKILL_DIR` 与 case 目录，可用 `PY`/`SKILL_DIR`/`WORK`/`OUT` 覆盖）。

| 证据 | 文件 | 内容 |
|---|---|---|
| 原输入 | `original.txt` · `case.json` · `edit_log.json` · `term_table.json` | 稿件与契约 |
| 输出 | `polished.txt` · `output/*`（正常）· `defect/*`（缺陷） | 改稿与逐项比对 |
| 日志 | `repro/repro.log` | 全链路命令 + 退出码（`Python 3.13.7`，每步 `exit=0`） |
| 工具版本 | `repro/repro.log` 首行 | `Python 3.13.7`；`polish.py` sha256 `5ab80cce…b080a` |
| hash | `repro/hashes.sha256` | 工具 + 12 个输入/输出文件 sha256 |