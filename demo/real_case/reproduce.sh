#!/usr/bin/env bash
# 写作02 润色 —— 可复现入口（正常样例 + 缺陷样例）
# 用法:  bash reproduce.sh
#   （在任意目录执行均可；脚本按自身位置定位 SKILL_DIR / case 目录）
# 环境变量可覆盖: SKILL_DIR / INPUT_DIR / WORK / OUT / PY
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"                      # demo/real_case
CASE_DIR="$HERE"
SKILL_DIR="${SKILL_DIR:-$(cd "$HERE/../.." && pwd)}"      # submission/
SCRIPT="$SKILL_DIR/scripts/polish.py"
if [ -z "${PY:-}" ]; then
  PY=""
  for c in python3 python; do
    v="$(command -v "$c" 2>/dev/null || true)"
    if [ -n "$v" ] && "$v" -c 'import sys; print(sys.version_info[0])' >/dev/null 2>&1; then
      PY="$v"; break
    fi
  done
  PY="${PY:-python3}"
fi
INPUT_DIR="${INPUT_DIR:-$CASE_DIR}"
WORK="${WORK:-$CASE_DIR/repro/work}"
OUT="${OUT:-$CASE_DIR/repro/out}"

rm -rf "$WORK" "$OUT"
mkdir -p "$WORK" "$OUT" "$HERE/repro"
LOG="$HERE/repro/repro.log"
: > "$LOG"

run() { { printf '\n$ %s\n' "$*"; "$@"; printf 'exit=%s\n' "$?"; } 2>&1 | tee -a "$LOG"; }

# ---- 工具版本 ----
run "$PY" --version
"$PY" -B -c 'import sys,hashlib;print("sys.executable:",sys.executable);print("polish.py sha256:",hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$SCRIPT"

# ---- 正常样例: S0→S5 ----
run "$PY" -B "$SCRIPT" discover "$INPUT_DIR" "$WORK"
run "$PY" -B "$SCRIPT" analyze  "$WORK/original.txt" "$WORK"
# S2/S3: 盲 Agent 按 SKILL 说明产出的改稿 + edit_log + 术语表（本样例已给出）
cp "$CASE_DIR/polished.txt"   "$WORK/polished.txt"
cp "$CASE_DIR/edit_log.json"  "$WORK/edit_log.json"
cp "$CASE_DIR/term_table.json" "$WORK/term_table.json"
run "$PY" -B "$SCRIPT" verify  "$WORK/original.txt" "$WORK/polished.txt" "$WORK/edit_log.json" "$WORK/verification.json"
run "$PY" -B "$SCRIPT" export  "$WORK" "$OUT" --case "$INPUT_DIR/case.json"

# ---- 缺陷样例: 有意删除 significantly ----
sed 's/significantly //' "$WORK/polished.txt" > "$WORK/polished_bad.txt"
run "$PY" -B "$SCRIPT" verify  "$WORK/original.txt" "$WORK/polished_bad.txt" "$WORK/edit_log.json" "$WORK/verification_bad.json"

# ---- 内置自检 ----
run "$PY" -B "$SCRIPT" selftest

# ---- sha256 证据清单 ----
mkdir -p "$HERE/repro"
HASHFILE="$HERE/repro/hashes.sha256"
cat > "$HASHFILE" <<EOF
# 写作02 润色 —— sha256 证据清单（工具 + 全部输入/输出）
$("$PY" --version 2>&1 | tr -d '\r\n')  scripts/polish.py
$("$PY" -B -c 'import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$SCRIPT")  scripts/polish.py
EOF
cd "$CASE_DIR"
{
  echo "$("$PY" --version 2>&1 | tr -d '\r\n')"
  sha256sum original.txt polished.txt edit_log.json term_table.json case.json \
            output/result.json output/guard_table.json output/verification_report.md \
            defect/bad_polished.txt defect/verification_fail.json defect/result_fail.json
} >> "$HASHFILE"

printf '\n== 完成。hash 清单见 %s ==\n' "$HASHFILE"
rm -rf "$WORK" "$OUT"
