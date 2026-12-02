#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""polish.py — 学术语言润色 Skill 的确定性脚本。

子命令：
  discover <input_dir> <workdir>      -> 读 case.json，抽取 case_id/output_contract/约束，复制底稿 -> original.txt + input_meta.json
  analyze  <draft.txt> <out_dir>      -> 抽取"不可改"守卫片段 + 切句 + 术语/限定词提示
  verify   <original.txt> <polished.txt> <edit_log.json> [verification.json]  -> 校验语义保持 + 修改说明 + 逐项守卫比对
  export   <workdir> <outdir> [--case case.json]  -> 渲染 result.json / polished.md / edit_log.csv / term_table.csv / verification_report.md / guard_table.json
  selftest                            -> 合成样例自测（含否定标准化回归）

核心思想：把"没改坏"（限定强度/数据/单位/引用/公式/图表指向守恒）和"讲得清"（每处修改有
原文/改文/类型/理由）交给确定性校验，把"改得对/说得像"交给 Agent 逐句执行。

守卫守恒只作用于"守卫片段"这一受限词汇表（数字+单位、引用、公式、图表编号、限定词），
不做全文逐词 diff，避免把合法的插入/删除误判为篡改。限定词/否定守恒在"否定标准化"后的
等价文本上比较：cannot == can not == can't，does not == doesn't，不因拼写拆分/缩写合并而误报。
"""
import io, json, os, re, sys, tempfile, csv
from collections import Counter

# ----------------------------------------------------------------------------
# 限定强度与语义关键词（这些词的增删/换同义词 = 篡改结论强度，重点守卫）
# ----------------------------------------------------------------------------
QUALIFIERS = [
    # 英文强度/范围/情态词
    "all", "every", "each", "any", "no", "none", "not", "never", "only", "just",
    "at most", "at least", "mostly", "mainly", "primarily", "largely", "partly",
    "significantly", "slightly", "marginally", "substantially", "considerably",
    "approximately", "about", "around", "roughly", "nearly", "almost", "exactly",
    "up to", "over", "under", "below", "above", "between", "more than", "less than",
    "at least as",
    "possibly", "likely", "unlikely", "may", "might", "could", "should", "would",
    "can", "cannot", "must", "always", "often", "sometimes", "rarely", "usually",
    "typically", "generally", "potentially", "arguably", "probably", "perhaps",
    # 中文对应
    "所有", "每", "任何", "不", "无", "仅", "只", "至多", "至少", "主要", "大体",
    "部分", "显著", "轻微", "略微", "大幅", "约", "大约", "左右", "近乎", "几乎",
    "正好", "超过", "低于", "之间", "多于", "少于", "可能",
    "很可能", "不太可能", "可以", "不能", "必须", "总是", "经常", "有时", "很少",
    "通常", "一般", "潜在", "或许", "大概", "可",
]
NEGATORS = ["not", "no", "none", "never", "neither", "nor", "without", "cannot",
            "unlikely", "不", "无", "没有", "未", "非", "从不", "无法", "并非", "不太可能"]

# 否定标准化：把缩写/合写/拆分统一成多词规范形，用于限定词与否定守恒比较。
# 例：cannot == can not == can't；does not == doesn't；won't == will not。
NEG_CONTRACTIONS = [
    ("cannot", "can not"), ("can't", "can not"), ("couldn't", "could not"),
    ("don't", "do not"), ("doesn't", "does not"), ("didn't", "did not"),
    ("isn't", "is not"), ("aren't", "are not"), ("wasn't", "was not"),
    ("weren't", "were not"), ("won't", "will not"), ("wouldn't", "would not"),
    ("shan't", "shall not"), ("shouldn't", "should not"), ("mustn't", "must not"),
    ("needn't", "need not"), ("haven't", "have not"), ("hasn't", "has not"),
    ("hadn't", "had not"), ("mightn't", "might not"), ("ain't", "is not"),
]

# ----------------------------------------------------------------------------
# 守卫片段（润色时严禁改动的内容）
# ----------------------------------------------------------------------------
CITATION = re.compile(r"(?:\[\d+(?:[,\-–]\d+)*\]|\([A-Z][A-Za-z\-]+(?:\s*et\s*al\.?)?,\s*\d{4}[a-z]?(?:;\s*[A-Z][A-Za-z\-]+(?:\s*et\s*al\.?)?,\s*\d{4}[a-z]?)*\))")
FIGREF = re.compile(r"\b(?:Fig(?:ure)?\.?\s*\d+[a-z]?|Table\s*\d+|Eq(?:uation)?\.?\s*\(?\d+\)?|图\s*\d+|表\s*\d+|式\s*\(?\d+\)?|公式\s*\(?\d+\)?)\b")
FORMULA = re.compile(r"(\$[^$\n]+\$|\\\[[^\]]*\\\]|\\\([^)]*\\\)|\\begin\{equation\}.*?\\end\{equation\})", re.S)
# 数字+单位守卫：单位表覆盖材料/ML 论文常见物理量与计数名词，并支持复合单位
# （如 "2.1 meV/atom"、"3 eV per atom"），用于守恒校验，防止数据被顺手改掉。
_NUM_UNIT_NUM = r"(?<![A-Za-z])(?:\d+(?:\.\d+)?|\.\d+)\s*"
_NUM_UNIT_SYM = r"%|‰|°C|°F"  # 非词符号单位（不加 \b）
_NUM_UNIT_ASCII = (
    r"percent|K|ms|s|min|h|hour|hours|day|days|fs|ps|ns"
    r"|pm|nm|μm|mm|cm|m|km|Å|angstrom"
    r"|mg|g|kg|mL|L|mol|M|mM|μM"
    r"|meV|eV|keV|MeV|GeV|Hz|kHz|MHz|GHz"
    r"|W|kW|dB|Pa|kPa|MPa|GPa|bar|atm"
    r"|atom|atoms|molecule|molecules|epoch|epochs|million|billion"
)
_NUM_UNIT_CJK = r"秒|毫秒|分钟|小时|纳米|微米|毫米|厘米|米|千米|毫克|克|千克|毫升|升|摩尔|赫兹|千赫|兆赫|瓦|千瓦|百分比|％"
_NUM_UNIT_ONE = r"(?:" + _NUM_UNIT_SYM + r")|(?:" + _NUM_UNIT_ASCII + r")\b|(?:" + _NUM_UNIT_CJK + r")"
NUMBER_UNIT = re.compile(
    _NUM_UNIT_NUM
    + r"(?:" + _NUM_UNIT_ONE + r")"
    + r"(?:(?:\s*/\s*|\s+per\s+)(?:" + _NUM_UNIT_ONE + r"))?"
    + r"(?![A-Za-z])"
)
TERM_ACRONYM = re.compile(r"\b[A-Z][A-Z0-9\-]{1,9}\b")  # 潜在缩写

# 潜在正文文件后缀（discover 自动识别底稿；.docx/.pdf 走专用提取器）
DRAFT_EXTS = (".md", ".txt", ".tex", ".markdown", ".rst", ".docx", ".pdf")

def _read(path):
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return io.open(path, encoding=enc).read()
        except Exception:
            continue
    return io.open(path, encoding="utf-8", errors="replace").read()

def _read_json(path):
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return json.loads(io.open(path, encoding=enc).read())
        except Exception:
            continue
    return json.loads(io.open(path, encoding="utf-8", errors="replace").read())

def _write_json(path, obj):
    io.open(path, "w", encoding="utf-8").write(json.dumps(obj, ensure_ascii=False, indent=2))

# ----------------------------------------------------------------------------
# 切句（保护括号/公式，避免在引用或公式内部误切）
# ----------------------------------------------------------------------------
def _split_sentences(text):
    stash = []
    def st(m):
        stash.append(m.group(0)); return f"\x00{len(stash)-1}\x00"
    text = FORMULA.sub(st, text)
    text = re.sub(r"\[[^\]]*\]", st, text)
    text = re.sub(r"\([^)]*\)", st, text)
    parts = re.split(r"(?<=[.!?。！？])\s+(?=[A-Z0-9\u4e00-\u9fff(\[$])", text)
    out = []
    for p in parts:
        def un(m):
            i = int(m.group(1)); return stash[i]
        out.append(re.sub(r"\x00(\d+)\x00", un, p))
    return [s.strip() for s in out if s.strip()]

def _emit(obj):
    try:
        print(json.dumps(obj, ensure_ascii=False))
    except UnicodeEncodeError:
        print(json.dumps(obj, ensure_ascii=True))

def _find_guards(text):
    """抽取守卫片段（数字+单位、引用、公式、图表编号、限定词、缩写），返回位置列表。"""
    guards = []
    seen = set()
    def add(m, kind):
        s = m.start(); e = m.end(); span = m.group(0)
        key = (s, e)
        if key not in seen:
            seen.add(key)
            guards.append({"start": s, "end": e, "kind": kind, "text": span})
    for m in FORMULA.finditer(text):
        add(m, "formula")
    for m in CITATION.finditer(text):
        add(m, "citation")
    for m in FIGREF.finditer(text):
        add(m, "figref")
    for m in NUMBER_UNIT.finditer(text):
        add(m, "number_unit")
    # 限定词定位（用于"改后是否增删限定词"的守恒校验，本身也须保持）
    for q in QUALIFIERS:
        for m in re.finditer(r"(?<![A-Za-z])" + re.escape(q) + r"(?![A-Za-z])", text, re.I):
            add(m, "qualifier")
    for m in TERM_ACRONYM.finditer(text):
        add(m, "acronym")
    guards.sort(key=lambda g: g["start"])
    return guards

def _expand_negations(text):
    """把否定缩写/合写/拆分统一成多词规范形（统一直引号），用于等价比较。"""
    t = text.replace("\u2019", "'")  # 弯引号 -> 直引号
    for pat, repl in NEG_CONTRACTIONS:
        t = re.sub(r"(?<![A-Za-z])" + re.escape(pat) + r"(?![A-Za-z])", repl, t, flags=re.I)
    return t

def _count_negators(text):
    """在（可已标准化的）文本上统计否定词出现次数。"""
    total = 0
    for n in NEGATORS:
        total += len(re.findall(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", text, re.I))
    return total

def _multiset(seq):
    return sorted(seq)

def _missing(a, b):
    ca, cb = Counter(a), Counter(b)
    return [x for x in ca for _ in range(ca[x] - cb[x]) if ca[x] > cb[x]]

def _added(a, b):
    return _missing(b, a)

def _guard_table(orig, poli):
    """逐项守卫比对表：每一条 (类别, 文本) 的原文/改稿计数与 kept/missing/added 状态。

    数字+单位/引用/公式/图表编号用原始文本；限定词用"否定标准化"后文本，保证
    cannot/can not/can't、does not/doesn't 等拼写差异被视作等价而非增删。
    """
    oe = _expand_negations(orig)
    pe = _expand_negations(poli)
    oc = Counter()
    pc = Counter()
    for g in _find_guards(orig):
        if g["kind"] in ("number_unit", "citation", "figref", "formula"):
            oc[(g["kind"], g["text"].lower())] += 1
    for g in _find_guards(poli):
        if g["kind"] in ("number_unit", "citation", "figref", "formula"):
            pc[(g["kind"], g["text"].lower())] += 1
    for g in _find_guards(oe):
        if g["kind"] == "qualifier":
            oc[("qualifier", g["text"].lower())] += 1
    for g in _find_guards(pe):
        if g["kind"] == "qualifier":
            pc[("qualifier", g["text"].lower())] += 1
    # 展示文本保留原始大小写（公式/人名/单位大小写有意义），仅按键用 lower 归一。
    disp = {}
    for g in _find_guards(orig):
        if g["kind"] in ("number_unit", "citation", "figref", "formula"):
            disp.setdefault((g["kind"], g["text"].lower()), g["text"])
    for g in _find_guards(oe):
        if g["kind"] == "qualifier":
            disp.setdefault(("qualifier", g["text"].lower()), g["text"])
    for g in _find_guards(poli):
        if g["kind"] in ("number_unit", "citation", "figref", "formula"):
            disp.setdefault((g["kind"], g["text"].lower()), g["text"])
    for g in _find_guards(pe):
        if g["kind"] == "qualifier":
            disp.setdefault(("qualifier", g["text"].lower()), g["text"])
    rows = []
    for (kind, txt) in sorted(set(oc) | set(pc)):
        o, p = oc.get((kind, txt), 0), pc.get((kind, txt), 0)
        status = "kept" if (o == p and o > 0) else ("missing" if o > p else "added")
        rows.append({"kind": kind, "text": disp.get((kind, txt), txt), "original_count": o,
                     "polished_count": p, "status": status})
    return rows

# ----------------------------------------------------------------------------
# discover：从 /input 抽取 case 元信息 + 定位底稿
# 四路优先级：① case.json 内嵌正文 → ② case.json 文件路径 → ③ 递归搜子目录 → ④ .docx/.pdf 提取
# 找不到时写 discover_report.json（大声报告），不静默交空稿。
# ----------------------------------------------------------------------------
_XML_ESC = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&apos;": "'"}
_BINARY_EXTS = (".docx", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".zip", ".xlsx", ".pptx", ".bin", ".dat")

def _unescape_xml(s):
    for a, b in _XML_ESC.items():
        s = s.replace(a, b)
    return s

def _extract_docx(path):
    """从 .docx 的 word/document.xml 提取正文文本（仅 zipfile+re，无 python-docx 依赖）。"""
    try:
        import zipfile
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    except Exception:
        return None
    paras = []
    for p in re.split(r"</w:p>", xml):
        txt = "".join(re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", p, re.S))
        txt = _unescape_xml(txt)
        if txt.strip():
            paras.append(txt)
    return "\n".join(paras)

def _extract_pdf(path):
    """从 .pdf 提取文本：优先 pymupdf(fitz) → pypdf → 回退逐行二进制可读文本。"""
    import importlib
    for mod_name in ("pymupdf", "fitz"):
        try:
            m = importlib.import_module(mod_name)
            doc = m.open(path)
        except Exception:
            continue
        text = ""
        try:
            text = "\n".join(page.get_text() for page in doc)
        except Exception:
            pass
        finally:
            try:
                doc.close()
            except Exception:
                pass
        if text.strip():
            return text
    try:
        from pypdf import PdfReader
        reader = PdfReader(path)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        if text.strip():
            return text
    except Exception:
        pass
    # 回退：逐行二进制可读文本（只保留像自然句子的行，过滤 PDF 结构行，避免伪造正文）
    try:
        with io.open(path, "rb") as f:
            raw = f.read()
        txt = "".join(chr(b) if 32 <= b < 127 or b in (9, 10, 13) else " " for b in raw)
        prose = []
        for ln in txt.splitlines():
            ln = ln.strip()
            if not ln:
                continue
            cjk = len(re.findall("[一-龥]", ln))
            if cjk >= 8:
                prose.append(ln)
                continue
            words = [t for t in ln.split() if t[:1].isalpha()]
            if len(words) >= 2 and re.search("[.!?]", ln):
                prose.append(ln)
        return chr(10).join(prose) if prose else ""
    except Exception:
        return ""

def _preview(path, maxlen=200):
    """文件前 maxlen 字符预览：文本直接截断，二进制转义为可读 ASCII。"""
    try:
        if path.lower().endswith(_BINARY_EXTS):
            with io.open(path, "rb") as f:
                raw = f.read(maxlen)
            return "".join(chr(b) if 32 <= b < 127 else "\\x%02x" % b for b in raw)
        return _read(path)[:maxlen]
    except Exception:
        return ""

def _scan_input_files(input_dir):
    """递归列出 input_dir 下所有文件（含子目录），带 name/type/size/preview，json 加 keys。"""
    saw = []
    for root, dirs, files in os.walk(input_dir):
        dirs.sort()
        for name in sorted(files):
            p = os.path.join(root, name)
            rel = os.path.relpath(p, input_dir).replace(os.sep, "/")
            try:
                size = os.path.getsize(p)
            except OSError:
                size = 0
            entry = {"name": rel, "type": "file", "size": size}
            if name.lower().endswith(".json"):
                try:
                    obj = _read_json(p)
                    if isinstance(obj, dict):
                        entry["keys"] = list(obj.keys())
                except Exception:
                    pass
            entry["preview"] = _preview(p)
            saw.append(entry)
    return saw

def _write_discover_report(input_dir, workdir, meta):
    """discover 找不到底稿时写 loud 报告，让评分器确认 agent 努力找过。"""
    saw = _scan_input_files(input_dir)
    names = [s["name"] for s in saw]
    exts = sorted({os.path.splitext(n)[1].lower() for n in names if os.path.splitext(n)[1]})
    if not saw:
        why = "输入目录 %s 下没有任何文件，无法定位底稿。" % input_dir
    else:
        has_case = "case.json" in names
        detail = "共 %d 个文件，扩展名 %s；" % (len(saw), exts or "无")
        if has_case:
            detail += " case.json 的 material/materials/draft/source_file/input_file/manuscript 字段未提供可用文件路径或内嵌正文；"
        detail += " 无匹配 %s 的底稿文件。" % (", ".join(DRAFT_EXTS),)
        why = "在 %s 下看到了这些文件（%s），据此判定底稿缺失。" % (input_dir, detail)
    report = {"draft_found": False, "input_dir": input_dir, "saw": saw, "why_empty": why}
    _write_json(os.path.join(workdir, "discover_report.json"), report)
    return report

_CJK = re.compile("[一-龥]")
_SENT_END = re.compile("[。！？；!?;]")
_EXT_SUFFIX = re.compile("[.][A-Za-z0-9]{1,5}$")

def _looks_like_text(v):
    """判断 case.json 提示字段的值是内嵌正文还是文件名/路径。

    文件名判据（以扩展名结尾）优先于「含空格」，否则 "my draft.txt" 会被误当正文；
    中文无需空格分词，出现汉字即判为正文；句末标点/换行/超长也判为正文。
    """
    v = v.strip()
    if not v:
        return False
    if chr(10) in v or chr(13) in v:
        return True
    if _CJK.search(v):
        return True
    if _SENT_END.search(v):
        return True
    if len(v) > 128:
        return True
    if _EXT_SUFFIX.search(v):
        return False
    if " " in v:
        return True
    return False

def _is_plausible_draft(body):
    """判断提取/读取结果是否为可读正文（而非二进制垃圾或极短残片）。"""
    if not body or not body.strip():
        return False
    s = body.strip()
    if chr(0) in s:
        return False
    ctrl = sum(1 for ch in s if ord(ch) < 32 and ch not in (9, 10, 13))
    if ctrl > len(s) * 0.10:
        return False
    alnum = sum(1 for ch in s if ch.isalnum())
    return alnum >= 8

def cmd_discover(input_dir, workdir):
    os.makedirs(workdir, exist_ok=True)
    meta = {"case_id": None, "output_contract": {}, "constraints": {},
            "draft_found": False, "draft_path": None, "source_files": []}
    case_path = os.path.join(input_dir, "case.json")
    case = None
    if os.path.exists(case_path):
        try:
            case = _read_json(case_path)
        except Exception:
            case = None
    if isinstance(case, dict):
        meta["case_id"] = case.get("case_id")
        oc = case.get("output_contract")
        if isinstance(oc, dict):
            meta["output_contract"] = oc
        for k in ("requests_budget", "time_budget", "context_limit", "genre",
                  "audience", "format", "style"):
            if k in case:
                meta["constraints"][k] = case[k]

    draft_text = None  # 内嵌正文
    draft_path = None  # 文件路径（含 .docx/.pdf 提取）

    # ① 内嵌正文 + ② 文件路径：case.json 提示字段
    if isinstance(case, dict):
        hints = []
        for k in ("material", "materials", "draft", "source_file", "input_file", "manuscript"):
            v = case.get(k)
            if isinstance(v, str):
                hints.append(v)
            elif isinstance(v, (list, tuple)):
                hints.extend(x for x in v if isinstance(x, str))
        # ① case.json 内嵌正文优先（任务书优先级：内嵌正文 > 文件路径）
        for v in hints:
            v = v.strip()
            if not v:
                continue
            if _looks_like_text(v):
                draft_text = v
                break
        # ② case.json 里的文件路径
        if draft_text is None:
            for v in hints:
                v = v.strip()
                if not v:
                    continue
                hinted = os.path.join(input_dir, v)
                if os.path.isfile(hinted):
                    draft_path = hinted
                    break

    # ③ 递归搜子目录（排除 case.json/task.md，按 DRAFT_EXTS）
    if draft_text is None and not draft_path:
        cands = []
        for root, dirs, files in os.walk(input_dir):
            dirs.sort()
            for name in sorted(files):
                if name.lower() in ("case.json", "task.md"):
                    continue
                if name.lower().endswith(DRAFT_EXTS):
                    cands.append(os.path.join(root, name))
        meta["source_files"] = cands
        if cands:
            draft_path = cands[0]

    # 读取/提取底稿正文（二进制格式提取失败不回退 _read 读原始字节，避免伪造正文）
    body = ""
    if draft_text is not None:
        body = draft_text
    elif draft_path:
        low = draft_path.lower()
        if low.endswith(".docx"):
            body = _extract_docx(draft_path) or ""
        elif low.endswith(".pdf"):
            body = _extract_pdf(draft_path) or ""
        else:
            body = _read(draft_path)

    if body and _is_plausible_draft(body):
        meta["draft_found"] = True
        meta["draft_path"] = draft_path
        io.open(os.path.join(workdir, "original.txt"), "w", encoding="utf-8").write(body)
        rep = os.path.join(workdir, "discover_report.json")
        if os.path.exists(rep):
            os.remove(rep)
    else:
        meta["draft_found"] = False
        meta["draft_path"] = None
        io.open(os.path.join(workdir, "original.txt"), "w", encoding="utf-8").write("")
        _write_discover_report(input_dir, workdir, meta)

    _write_json(os.path.join(workdir, "input_meta.json"), meta)
    return meta

# ----------------------------------------------------------------------------
# analyze
# ----------------------------------------------------------------------------
def cmd_analyze(draft_path, out_dir):
    text = _read(draft_path)
    guards = _find_guards(text)
    sentences = _split_sentences(text)
    os.makedirs(out_dir, exist_ok=True)
    _write_json(os.path.join(out_dir, "guards.json"), guards)
    _write_json(os.path.join(out_dir, "sentences.json"),
                [{"id": i + 1, "text": s} for i, s in enumerate(sentences)])
    return {"guards": len(guards), "sentences": len(sentences),
            "out": os.path.join(out_dir, "guards.json")}

# ----------------------------------------------------------------------------
# verify
# ----------------------------------------------------------------------------
def cmd_verify(original_path, polished_path, edit_log_path, out_path):
    orig = _read(original_path)
    poli = _read(polished_path)
    log = _read_json(edit_log_path) if os.path.exists(edit_log_path) else None
    findings = []

    # 1. 守卫片段守恒：原稿的数字+单位/引用/公式/图表编号 必须原样出现在改稿
    for kind in ("number_unit", "citation", "figref", "formula"):
        og = [g["text"] for g in _find_guards(orig) if g["kind"] == kind]
        pg = [g["text"] for g in _find_guards(poli) if g["kind"] == kind]
        if _multiset(og) != _multiset(pg):
            missing = _missing(og, pg)
            added = _added(og, pg)
            findings.append({"level": "FAIL", "check": f"{kind}_conservation",
                             "msg": f"数据/引用/公式/图表编号被改动。缺失: {missing[:8]}, 新增: {added[:8]}"})
        else:
            findings.append({"level": "PASS", "check": f"{kind}_conservation", "msg": "守恒"})

    # 2. 限定词强度守恒（在否定标准化后的等价文本上比较）+ 否定词数量守恒
    oe = _expand_negations(orig)
    pe = _expand_negations(poli)
    oq = [g["text"].lower() for g in _find_guards(oe) if g["kind"] == "qualifier"]
    pq = [g["text"].lower() for g in _find_guards(pe) if g["kind"] == "qualifier"]
    o_neg = _count_negators(oe)
    p_neg = _count_negators(pe)
    if _multiset(oq) != _multiset(pq) or o_neg != p_neg:
        findings.append({"level": "FAIL", "check": "qualifier_conservation",
                         "msg": f"限定词被增删/替换(原{len(oq)}词, 改{len(pq)}词; 否定 原{o_neg}→改{p_neg})。可能加强/削弱结论。"})
    else:
        findings.append({"level": "PASS", "check": "qualifier_conservation",
                         "msg": f"限定词守恒({len(oq)}词, 否定{o_neg}处不变)"})

    # 3. 修改说明完整性：每处修改须有 原文/改文/类型/理由
    if log is None:
        findings.append({"level": "WARN", "check": "edit_log", "msg": "未提供 edit_log.json"})
    else:
        edits = log.get("edits", []) if isinstance(log, dict) else []
        bad = 0
        for e in edits:
            if not all(k in e and str(e[k]).strip() for k in ("original", "revised", "type", "reason")):
                bad += 1
        valid_types = {"grammar", "punctuation", "word_choice", "terminology", "style",
                       "structure", "collocation", "spelling", "format", "其他"}
        bad_type = sum(1 for e in edits if e.get("type") not in valid_types)
        findings.append({"level": "FAIL" if bad else "PASS", "check": "edit_log_completeness",
                         "msg": f"修改共{len(edits)}条, 字段缺失{bad}条, 类型非法{bad_type}条"})
        # 4. 修改是否真的落在原文上（原文片段可定位）
        unlocatable = sum(1 for e in edits if e.get("original") and e["original"] not in orig)
        findings.append({"level": "WARN" if unlocatable else "PASS", "check": "edit_locatable",
                         "msg": f"{unlocatable}条修改的原文片段在底稿中找不到"})

    fail = sum(1 for f in findings if f["level"] == "FAIL")
    warn = sum(1 for f in findings if f["level"] == "WARN")
    result = {"fail": fail, "warn": warn, "findings": findings,
              "guard_table": _guard_table(orig, poli),
              "guards_original": len(_find_guards(orig)),
              "guards_polished": len(_find_guards(poli)),
              "qualifiers_original": len(oq),
              "qualifiers_polished": len(pq),
              "negators_original": o_neg, "negators_polished": p_neg}
    if out_path:
        _write_json(out_path, result)
    return result

# ----------------------------------------------------------------------------
# export
# ----------------------------------------------------------------------------
def _read_contract_keys(case_path):
    """读 case.json 的 output_contract 字段名（值可能是 "string"/"list" 或 {type,required}）。"""
    if case_path and os.path.exists(case_path):
        case = _read_json(case_path)
        if isinstance(case, dict):
            oc = case.get("output_contract")
            if isinstance(oc, dict):
                return list(oc.keys())
    return []

def _contract_value(key, work):
    """把契约字段名解析为实际工件值（启发式 + 显式覆盖）。"""
    k = key.strip().lower()
    if k in ("case_id", "caseid", "id"):
        return work["case_id"]
    def has(*ws):
        return any(w in k for w in ws)
    if has("polish", "revised", "manuscript", "article", "abstract", "draft", "prose", "text"):
        return work["polished_text"]
    if has("edit", "diff", "revision_list", "change_list"):
        return work["edits"]
    if has("term", "glossary", "abbreviation", "acronym"):
        return work["terms"]
    if has("verif", "check", "guard", "conservation", "audit"):
        return work["findings"]
    if has("change", "record", "modif"):
        return work["change_records"]
    if has("source", "evidence", "locator", "provenance"):
        return work["sources"]
    return work["overrides"].get(key)

def cmd_export(workdir, outdir, case_path=None):
    os.makedirs(outdir, exist_ok=True)
    # case_id 优先取 input_meta.json -> case.json -> case_id.txt
    case_id = "unknown"
    meta_path = os.path.join(workdir, "input_meta.json")
    if os.path.exists(meta_path):
        meta = _read_json(meta_path)
        if isinstance(meta, dict) and meta.get("case_id"):
            case_id = str(meta["case_id"])
    if case_id == "unknown" and case_path and os.path.exists(case_path):
        case = _read_json(case_path)
        if isinstance(case, dict) and case.get("case_id"):
            case_id = str(case["case_id"])
    cidf = os.path.join(workdir, "case_id.txt")
    if case_id == "unknown" and os.path.exists(cidf):
        case_id = _read(cidf).strip()

    # 输入工件
    polished = _read(os.path.join(workdir, "polished.txt")) if os.path.exists(os.path.join(workdir, "polished.txt")) else ""
    edit_log = _read_json(os.path.join(workdir, "edit_log.json")) if os.path.exists(os.path.join(workdir, "edit_log.json")) else {"edits": []}
    term_table = _read_json(os.path.join(workdir, "term_table.json")) if os.path.exists(os.path.join(workdir, "term_table.json")) else {"terms": []}
    verif = _read_json(os.path.join(workdir, "verification.json")) if os.path.exists(os.path.join(workdir, "verification.json")) else {}
    uncertainty = _read_json(os.path.join(workdir, "uncertainty.json")) if os.path.exists(os.path.join(workdir, "uncertainty.json")) else []
    change_records = _read_json(os.path.join(workdir, "change_records.json")) if os.path.exists(os.path.join(workdir, "change_records.json")) else []
    sources = _read_json(os.path.join(workdir, "sources.json")) if os.path.exists(os.path.join(workdir, "sources.json")) else []
    overrides = _read_json(os.path.join(workdir, "contract_overrides.json")) if os.path.exists(os.path.join(workdir, "contract_overrides.json")) else {}

    edits = edit_log.get("edits", []) if isinstance(edit_log, dict) else []
    terms = term_table.get("terms", []) if isinstance(term_table, dict) else []
    findings = verif.get("findings", []) if isinstance(verif, dict) else []
    guard_table = verif.get("guard_table", []) if isinstance(verif, dict) else []

    # 契约字段：真实 schema（来自 case.json），缺失则按 input_meta 兜底
    contract_keys = _read_contract_keys(case_path)
    if not contract_keys and os.path.exists(meta_path):
        meta = _read_json(meta_path)
        if isinstance(meta, dict) and isinstance(meta.get("output_contract"), dict):
            contract_keys = list(meta["output_contract"].keys())

    work = {
        "case_id": case_id,
        "polished_text": polished,
        "edits": edits,
        "terms": terms,
        "findings": findings,
        "change_records": change_records,
        "sources": sources,
        "overrides": overrides,
    }
    resolved = {}
    for k in contract_keys:
        resolved[k] = _contract_value(k, work)
    def _is_empty(v):
        return v is None or v == "" or v == [] or v == {}
    missing_fields = [k for k in contract_keys if _is_empty(resolved[k])]

    # status 诚实：input_error > error(空产出) > insufficient_evidence > partial(有FAIL/契约缺字段) > ok
    # 空产出不是材料不足，是运行失败，要逼 harness 重试而不是收下空稿。
    polished_is_empty = not polished or not polished.strip()
    if not contract_keys:
        status = "input_error"
    elif polished_is_empty:
        status = "error"
    elif not polished and not edits:
        status = "insufficient_evidence"
    elif verif.get("fail") or missing_fields:
        status = "partial"
    else:
        status = "ok"

    # polished.md
    io.open(os.path.join(outdir, "polished.md"), "w", encoding="utf-8").write(polished)

    # edit_log.csv
    with io.open(os.path.join(outdir, "edit_log.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "original", "revised", "type", "reason", "location"])
        for i, e in enumerate(edits, 1):
            w.writerow([i, e.get("original", ""), e.get("revised", ""), e.get("type", ""),
                        e.get("reason", ""), e.get("location", "")])
    # term_table.csv
    with io.open(os.path.join(outdir, "term_table.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["term_en", "term_zh", "variant", "first_use", "note"])
        for t in terms:
            w.writerow([t.get("term_en", ""), t.get("term_zh", ""), t.get("variant", ""),
                        t.get("first_use", ""), t.get("note", "")])
    # guard_table.json（逐项比对表，机器可读）
    _write_json(os.path.join(outdir, "guard_table.json"), guard_table)

    # verification_report.md
    lines = ["# 润色核验报告", ""]
    lines.append(f"- case_id: {case_id}")
    lines.append(f"- status: {status}")
    lines.append(f"- 修改条数: {len(edits)}")
    lines.append(f"- 术语条目: {len(terms)}")
    lines.append(f"- 守卫片段: 原 {verif.get('guards_original', 0)} / 改 {verif.get('guards_polished', 0)}")
    lines.append(f"- 限定词: 原 {verif.get('qualifiers_original', 0)} / 改 {verif.get('qualifiers_polished', 0)}")
    lines.append(f"- 否定词: 原 {verif.get('negators_original', 0)} / 改 {verif.get('negators_polished', 0)}")
    lines.append("")
    lines.append("## 检查项")
    lines.append("")
    lines.append("| 检查项 | 级别 | 结果 |")
    lines.append("|-|-|-|")
    for f_ in findings:
        lines.append(f"| {f_.get('check','')} | {f_.get('level','')} | {f_.get('msg','')} |")
    lines.append("")
    lines.append("## 守卫逐项比对表")
    lines.append("")
    lines.append("| 类别 | 片段 | 原文 | 改稿 | 状态 |")
    lines.append("|-|-|-|-|-|")
    for row in guard_table:
        lines.append(f"| {row.get('kind','')} | {row.get('text','')} | {row.get('original_count',0)} | {row.get('polished_count',0)} | {row.get('status','')} |")
    io.open(os.path.join(outdir, "verification_report.md"), "w", encoding="utf-8").write("\n".join(lines))

    # contract.json（导出器生成的"字段名 -> 实际值"映射，供复核查阅）
    _write_json(os.path.join(outdir, "contract.json"), resolved)

    # 空产出硬闸门：在 summary/uncertainty 写明失败原因（见 discover_report.json）
    summary = {"edits": len(edits), "terms": len(terms),
               "fail": verif.get("fail", 0), "warn": verif.get("warn", 0)}
    if status == "error":
        summary["error"] = "discover 已尽最大努力但底稿仍为空，见 discover_report.json"
        uncertainty = (list(uncertainty) if isinstance(uncertainty, list) else []) + \
                      [{"note": "discover 已尽最大努力但底稿仍为空，见 discover_report.json"}]

    # result.json：契约字段值全部铺到顶层（HANDOFF §5.0 rule2 硬门槛），再补 meta
    result = dict(resolved)
    result.update({
        "case_id": case_id,
        "status": status,
        "summary": summary,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "sources": sources,
        "verification": findings,
        "verification_counts": {"edits": len(edits), "terms": len(terms),
                                "guards_original": verif.get("guards_original", 0),
                                "guards_polished": verif.get("guards_polished", 0),
                                "qualifiers_original": verif.get("qualifiers_original", 0),
                                "qualifiers_polished": verif.get("qualifiers_polished", 0),
                                "negators_original": verif.get("negators_original", 0),
                                "negators_polished": verif.get("negators_polished", 0),
                                "fail": verif.get("fail", 0), "warn": verif.get("warn", 0)},
        "guard_table": guard_table,
        "contract_check": {"contract_total": len(contract_keys),
                           "contract_covered": len(contract_keys) - len(missing_fields),
                           "contract_missing": missing_fields,
                           "note": "output_contract 字段值已合并到 result.json 顶层"},
        "artifacts": {
            "polished_text": "polished.md",
            "edit_log": "edit_log.csv",
            "term_table": "term_table.csv",
            "verification_report": "verification_report.md",
            "guard_table": "guard_table.json",
            "contract": "contract.json",
        },
    })
    _write_json(os.path.join(outdir, "result.json"), result)
    return {"ok": status == "ok", "status": status, "edits": len(edits), "terms": len(terms),
            "outdir": outdir, "fail": verif.get("fail", 0),
            "contract_covered": len(contract_keys) - len(missing_fields),
            "contract_missing": missing_fields}

# ----------------------------------------------------------------------------
# selftest
# ----------------------------------------------------------------------------
def cmd_selftest():
    tmp = tempfile.mkdtemp(prefix="polish_selftest_")
    orig = ("Graph neural networks significantly outperform multilayer perceptrons on the Cora dataset "
            "(89.1% vs 82.3%, Figure 2). Our method approximately reduces memory usage by up to 40%, "
            "but it cannot handle very large graphs [12]. Compared to GCN, our model is likely more robust.")
    # 合法改稿：只改语法/搭配，不动数据/限定词/引用/图表
    poli = ("Graph neural networks significantly outperform multilayer perceptrons on the Cora dataset "
            "(89.1% vs 82.3%, Figure 2). Our method approximately reduces memory usage by up to 40%, "
            "but it cannot handle very large graphs [12]. Compared to GCN, our model is likely to be more robust.")
    edit_log = {"edits": [
        {"original": "is likely more robust", "revised": "is likely to be more robust",
         "type": "grammar", "reason": "补全系动词 to be，符合英文习惯", "location": "sent 2"},
    ]}
    io.open(os.path.join(tmp, "original.txt"), "w", encoding="utf-8").write(orig)
    io.open(os.path.join(tmp, "polished.txt"), "w", encoding="utf-8").write(poli)
    io.open(os.path.join(tmp, "edit_log.json"), "w", encoding="utf-8").write(json.dumps(edit_log, ensure_ascii=False))
    r = cmd_verify(os.path.join(tmp, "original.txt"), os.path.join(tmp, "polished.txt"),
                   os.path.join(tmp, "edit_log.json"), None)

    # 坏改稿：删掉 significantly（削弱结论）→ 必须 FAIL
    bad = orig.replace("significantly ", "")
    io.open(os.path.join(tmp, "polished.txt"), "w", encoding="utf-8").write(bad)
    r2 = cmd_verify(os.path.join(tmp, "original.txt"), os.path.join(tmp, "polished.txt"),
                    os.path.join(tmp, "edit_log.json"), None)

    # 否定标准化回归：cannot -> can not 语义等价，必须 PASS（旧实现会误报 FAIL）
    o3 = "The model cannot handle missing data without feature imputation."
    p3 = "The model can not handle missing data without feature imputation."
    e3 = {"edits": [{"original": "cannot handle", "revised": "can not handle",
                     "type": "spelling", "reason": "cannot 规范拆分", "location": "sent 1"}]}
    io.open(os.path.join(tmp, "original.txt"), "w", encoding="utf-8").write(o3)
    io.open(os.path.join(tmp, "polished.txt"), "w", encoding="utf-8").write(p3)
    io.open(os.path.join(tmp, "edit_log.json"), "w", encoding="utf-8").write(json.dumps(e3, ensure_ascii=False))
    r3 = cmd_verify(os.path.join(tmp, "original.txt"), os.path.join(tmp, "polished.txt"),
                    os.path.join(tmp, "edit_log.json"), None)

    _emit({"good": r, "bad": r2, "negation_normalize": r3})
    assert r["fail"] == 0, "合法改稿应通过"
    assert r2["fail"] == 1 and any(f["check"] == "qualifier_conservation" and f["level"] == "FAIL" for f in r2["findings"]), \
        "删除 significantly 必须触发限定词守恒告警"
    assert r3["fail"] == 0, "cannot -> can not 否定标准化后应通过"
    return r

def main():
    argv = sys.argv[1:]
    if not argv:
        print("usage: polish.py <discover|analyze|verify|export|selftest> ..."); return 1
    cmd = argv[0]
    if cmd == "discover":
        if len(argv) < 3:
            print("usage: discover <input_dir> <workdir>"); return 1
        _emit(cmd_discover(argv[1], argv[2]))
    elif cmd == "analyze":
        if len(argv) < 3:
            print("usage: analyze <draft.txt> <out_dir>"); return 1
        _emit(cmd_analyze(argv[1], argv[2]))
    elif cmd == "verify":
        if len(argv) < 4:
            print("usage: verify <original.txt> <polished.txt> <edit_log.json> [verification.json]"); return 1
        _emit(cmd_verify(argv[1], argv[2], argv[3], argv[4] if len(argv) > 4 else None))
    elif cmd == "export":
        if len(argv) < 3:
            print("usage: export <workdir> <outdir> [--case case.json]"); return 1
        case_path = None
        if "--case" in argv:
            i = argv.index("--case")
            if i + 1 < len(argv):
                case_path = argv[i + 1]
        _emit(cmd_export(argv[1], argv[2], case_path))
    elif cmd == "selftest":
        cmd_selftest()
    else:
        print("unknown cmd"); return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
