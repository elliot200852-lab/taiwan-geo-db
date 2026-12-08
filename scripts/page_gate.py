#!/usr/bin/env python3
"""寫好的區頁機械收稿閘（geo-pipeline-diet-spec §3-2 實作順序 6；取代 RUNBOOK 步驟 4 收稿閘、寫作端自寫 count.py、
查核項 A 與 M-頁名／M-互指的機械部分）。

存在的理由：收稿閘過去是 towns_status＋fact_gate 三段式＋build＋手 grep，寫作、查核、主對話各跑一遍。
這裡一次跑完；**每條檢查註明依據（LESSONS 條號或模板／規格節）**，失敗列「檔名:行號＋原因」，結果寫 gate.md，
stdout 只給摘要與路徑。只收程式判得準的條；判不準的只標 REVIEW，不擋。

    .venv/bin/python3 scripts/page_gate.py --county taoyuan --slug guishan --work <work夾> [--out <gate.md>]
    .venv/bin/python3 scripts/page_gate.py --county taoyuan --slug guishan --work <work夾> --page <別處的區頁.md>
    .venv/bin/python3 scripts/page_gate.py --coverage [--out <geo-lessons-coverage.md>]   # 產 LESSONS 覆蓋清單（不查頁）
    .venv/bin/python3 scripts/page_gate.py --selftest
    .venv/bin/python3 scripts/page_gate.py <頁.md> --cross <同批別區頁.md>[,…]   # 同批互驗（單跑，不跑 gate；也可加在上面的完整 gate 指令後，結果併入 gate.md）

同批互驗（--cross）：列出本頁出現「對方區名」（全名與剝尾後名，如 集集鎮／集集）的行號與原句片段，並標是否在引號（「」『』〈〉《》）內：
  在引號內＝INFO（多半是引文，例如來源原文的四至）；不在引號內＝REVIEW（寫手可能寫到對方頁的內容）。**不改 PASS／FAIL 判定與 exit code。**
  對方區名取對方頁 front matter 的 name；剝尾用 townname.strip_district_suffix（剝一個「區鎮鄉市」，剝完少於 2 字不剝）。

輸入：頁＝content/<county>/<slug>.md（或 --page）；factmap＝<work>/<slug>-factmap.txt（或 --factmap）。
輸出：gate.md（預設 <work>/gate.md，可用 --out 改）。**不動 repo 的 site/、content/**：build 與兩支 shell/py 閘都在
暫存目錄的隔離副本裡跑（取代規格寫的「build 後 git restore site/」——不碰 site/ 就沒有要還原的東西）。
--page 給的頁會蓋在隔離副本的 content/<county>/<slug>.md 上（跨頁圖重複、另見、頁名都以「這份頁取代原頁」計）。

判定三級：
  FAIL    可機械判定的錯 → exit 1
  REVIEW  命中但要人／模型判（用詞、國字年份、年號、〈頁名〉歸類、fact_gate 的「?」、另見 PARTIAL／AMBIGUOUS…）→ 列出、不影響 exit
  SKIP    條件不具備、這項沒跑（--no-fetch、--no-build、build 失敗、網路逾時…）→ 無 FAIL 且有 SKIP 時 exit 3
退出碼：0＝無 FAIL（REVIEW 另列）｜1＝有 FAIL｜2＝輸入缺漏／參數錯（不寫檔）｜3＝無 FAIL 但有項目 SKIP
不等人輸入；除 fact_gate --fetch（有逾時、逾時只算 SKIP）外不連網。--no-fetch 完全離線。
缺 factmap＝G15 FAIL（寫作階段規定要交）。

覆蓋清單（--coverage）：LESSONS 關卡索引裡標「寫作」或「查核」的每一條，分「完全覆蓋／部分覆蓋／無法機械檢查」三類；
分類寫在本檔 COVER_FULL／COVER_PART，判「完全」的標準＝寫手面向的子句全被一條 FAIL／確定輸出的規則檢完，寧嚴勿鬆。
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True   # 不在 scripts/__pycache__ 留 towns_status 的 pyc
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from townname import strip_district_suffix  # noqa: E402
import towns_status as ts  # noqa: E402  (只借常數、parse、body_chars、check_image_dup；不改它)

SECTIONS = ["定位速覽", "自然地理", "人文地理", "教學特點", "說書稿切分提示"]
REQ_FM = ["id", "name", "county", "type"]
IMG_SECTIONS = {"自然地理", "人文地理"}
BODY_BAND = (4500, 5200)          # 模板 §A；帶外只 REVIEW，底線 2500 才 FAIL
TEACH_TARGET = 0.35               # 模板 §A（規格底線 0.330 才 FAIL）
LI_TOTAL = 9                      # 模板 E-0：3 段 × 3 條
FETCH_TIMEOUT = 900
BUILD_TIMEOUT = 180

# 規則表：id → (依據, 標題)。每個 finding 與覆蓋清單都引這張表。
RULES = {
    "G01": ("模板 §I；towns_status.parse", "frontmatter 可解析、必備欄位、id 前綴"),
    "G02": ("模板 §I（章節順序固定）；towns_status", "五個章節齊全且順序固定"),
    "G03": ("CONTENT-SPEC §正文結構；L58；模板 §A", "正文字數（body_chars；<2500 FAIL，帶外 REVIEW）"),
    "G04": ("CONTENT-SPEC（教學特點 ≥1/3）；L58；模板 §A", "教學特點佔比（<33.0% FAIL，<35% REVIEW）"),
    "G05": ("CONTENT-SPEC；模板 §A", "定位速覽 ≤150 字"),
    "G06": ("L66", "速覽前 10 字內有縣市全名"),
    "G07": ("CONTENT-SPEC；L59；模板 §G；L73", "圖 6–10 張、url／license／author 三欄、section 值"),
    "G08": ("模板 §G；L76；towns_status.check_image_dup", "圖 URL 跨頁重複（豁免＝image-url-dup-baseline）"),
    "G09": ("模板 §B；memory feedback_avoid_ai_prose_antithesis", "禁對立翻轉句式（前三型 FAIL，『不是 X，是 Y』REVIEW）"),
    "G10": ("模板 §B（正文兩節不准 bullet）", "自然地理／人文地理不得有清單"),
    "G11": ("L50；模板 §I", "教學特點：探究 5＋跨科 6＋五年級即用 6；五年級即用行首標籤與粗體小標"),
    "G12": ("L52；模板 E-0", "說書稿 3 段、四欄槽位、素材錨點 ≥3、禁則 ≥40 字"),
    "G13": ("模板 E-0（收稿驗法）", "build 後 blockquote 內 <li> 共 9"),
    "G14": ("scripts/check-duplicate-titles.sh", "五年級即用小標逐字重複"),
    "G15": ("fact_gate.py；L01；L57；L61；L62", "fact_gate：抽取項皆有答、引文命中來源（「?」＝人工）"),
    "G16": ("L13（M-頁名）", "〈頁名〉歸類與 source-titles／頁名比對"),
    "G17": ("L45；L47；site_xref.py --page", "另見／頁已寫過／見〈X〉目標必須是已上線頁"),
    "G18": ("模板 §C", "年份用阿拉伯數字（國字年份 REVIEW）"),
    "G19": ("L23", "清曆／日本年號出現處（REVIEW，要確認已換算並標清曆／日治）"),
    "G20": ("L77", "用詞：獵奇貶抑詞、引號外的日治官方用語（REVIEW）"),
    "G21": ("RUNBOOK 同批互驗（L47）", "同批互驗 --cross：本頁引號外出現對方區名（REVIEW；只有給 --cross 才跑）"),
}

# --- 覆蓋清單的人工分類（只列「有機器檢查到的」；其餘一律歸「無法機械檢查」） ---
# 完全＝寫手面向的子句全被 FAIL／確定輸出的規則檢完。寧嚴勿鬆：寫手日後可以不讀這幾條。
COVER_FULL = {
    "L59": ("G03、G04、G07、G08",
            "頁面端：圖數 6–10、字數線、教學比、三欄授權全是 FAIL 規則；『派工單與閘不一致』那半由 brief_lint 與閘本身當標準，寫手不用判"),
}
COVER_PART = {
    "L01": ("G15", "只檢數字／年份／機構項有指向 sources 與引文命中；『X 記』敘述句、PDF 頁碼、括號罩多事實要人讀"),
    "L13": ("G16", "只做〈頁名〉歸類與 source-titles／站內頁名比對；外部頁 <title>、文資案名、書名要人工或 curl"),
    "L23": ("G19", "只列年號出現處；換算對不對、有沒有標清曆／日治要人判"),
    "L45": ("G17", "另見目標是否為已上線頁、目標頁內有無逐字句；『指去的內容真的有』與比較句要人讀"),
    "L47": ("G17", "只檢另見目標是否已上線；同批互驗（互 grep 區名）本閘不做"),
    "L50": ("G11", "5＋6＋6 條數與標籤格式；題幹前提數字要有來源、族群題只問資料怎麼寫，要人判"),
    "L51": ("G17", "另見指向未上線頁會被擋（教學段同掃）；年份帶主詞、同源多說並陳要人判"),
    "L52": ("G12", "3 段、素材錨點 ≥3、禁則 ≥40 字；錨點指得到來源、禁則逐條對派工單、簡稱分開要人判"),
    "L57": ("G15", "只檢 factmap 與正文對得上；sources 只列用到的、說書稿／圖說同步改數字要人判"),
    "L58": ("G03、G04", "字數以 body_chars 為準並印距 5,000／距 35% 的剩餘；壓字時刪互指括號是否唯一出處要人判"),
    "L61": ("G15", "fact_gate 已處理 --compressed 與無副檔名 PDF；仍標『?』者列在 REVIEW、要人開"),
    "L62": ("G15", "取不到內文者列 REVIEW 不判 FAIL；另找官方交叉、二進位來源人工核"),
    "L66": ("G06", "只檢速覽前 10 字有縣市全名；上線後前 N 名位移的預告回報屬機械鏈"),
    "L73": ("G07", "只檢 license／author 欄位有填；Commons extmetadata 與作者名對檔案頁要人工"),
    "L76": ("G07、G08", "換圖後授權欄位與去重閘會重跑；原檔 HEAD 200 不驗"),
    "L77": ("G20", "只列命中詞供人判；引號外的日治官方用語與是否標『當時官方用語』及說話者要人判"),
}


# ---------------------------------------------------------------- 讀頁
def read_page(path):
    """回 dict：text、lines、fm、sections（ts.parse 同款）、sec_lines（章節 → [(行號, 行)]）、body_start。"""
    text = Path(path).read_text(encoding="utf-8")
    lines = text.splitlines()
    fm, sections = ts.parse(Path(path))
    sec_lines, cur, in_fm, fm_end = {}, None, False, 0
    for i, ln in enumerate(lines, 1):
        if i == 1 and ln.strip() == "---":
            in_fm = True
            continue
        if in_fm:
            if ln.strip() == "---":
                in_fm, fm_end = False, i
            continue
        h = re.match(r"^##\s+(.+?)\s*$", ln)
        if h:
            cur = h.group(1).strip()
            sec_lines.setdefault(cur, [])
            continue
        if cur is not None:
            sec_lines[cur].append((i, ln))
    return {"text": text, "lines": lines, "fm": fm, "sections": sections, "sec_lines": sec_lines,
            "body_start": fm_end + 1, "path": str(path)}


class Report:
    def __init__(self):
        self.items = []   # (level, rule, where, msg)
        self.notes = []   # 一般資訊行（距上限等）
        self.tables = []  # 額外表格（標題, 行們）

    def add(self, level, rule, where, msg):
        self.items.append((level, rule, where, msg))

    def count(self, level):
        return sum(1 for it in self.items if it[0] == level)

    def by_rule(self, rule):
        return [it for it in self.items if it[1] == rule]


def img_line_nos(pg):
    """frontmatter 內每張圖（「- url:」行）的檔案行號，依序。"""
    out = []
    for i, ln in enumerate(pg["lines"][:max(pg["body_start"], 1)], 1):
        if re.match(r"^\s*-\s+url:", ln):
            out.append(i)
    return out


def cjk(s):
    return len(ts._CJK_RE.findall(s))


def line_of(text, offset, base=0):
    return text.count("\n", 0, offset) + 1 + base


# ---------------------------------------------------------------- 純文字規則（不需 build）
def check_text_rules(pg, rep, county_id, is_county_page):
    rel = pg["path"]
    fm, sections = pg["fm"], pg["sections"]
    # G01
    if fm is None:
        rep.add("FAIL", "G01", rel, "frontmatter 壞掉：" + sections.get("_err", "原因不明"))
        return False
    miss = [k for k in REQ_FM if not fm.get(k)]
    if miss:
        rep.add("FAIL", "G01", rel, "frontmatter 缺欄位：" + "、".join(miss))
    pid = str(fm.get("id") or "")
    if pid and not (pid == county_id or pid.startswith(county_id + "-")):
        rep.add("FAIL", "G01", rel + ":id", f"id「{pid}」不是縣市前綴「{county_id}-」")
    # G02
    absent = [s for s in SECTIONS if s not in pg["sec_lines"]]
    present = [s for s in pg["sec_lines"] if s in SECTIONS]
    if absent:
        rep.add("FAIL", "G02", rel, "缺章節：" + "、".join(absent))
    elif present != SECTIONS:
        rep.add("FAIL", "G02", rel, "章節順序不對：" + "→".join(present) + "（固定順序：" + "→".join(SECTIONS) + "）")
    empty = [s for s in SECTIONS if s in pg["sec_lines"] and not sections.get(s)]
    if empty:
        rep.add("FAIL", "G02", rel, "章節內容為空：" + "、".join(empty))

    # G03／G04
    chars = ts.body_chars(sections)
    teach = len(re.sub(r"\s", "", sections.get("教學特點", "")))
    ratio = teach / chars if chars else 0
    if chars < ts.MIN_BODY_CHARS:
        rep.add("FAIL", "G03", rel, f"正文 {chars} 字，底線 {ts.MIN_BODY_CHARS}")
    elif chars < BODY_BAND[0] or chars > BODY_BAND[1]:
        rep.add("REVIEW", "G03", rel, f"正文 {chars} 字，模板建議 {BODY_BAND[0]}–{BODY_BAND[1]}（底線 {ts.MIN_BODY_CHARS} 已過）")
    if ratio < ts.MIN_TEACHING_RATIO:
        rep.add("FAIL", "G04", rel, f"教學特點佔 {ratio*100:.1f}%，底線 {ts.MIN_TEACHING_RATIO*100:.1f}%（修法是砍〈人文地理〉，不是加教學特點）")
    elif ratio < TEACH_TARGET:
        rep.add("REVIEW", "G04", rel, f"教學特點佔 {ratio*100:.1f}%，模板目標 {TEACH_TARGET*100:.0f}%（底線已過）")
    rep.notes.append(f"字數：body_chars={chars}（距 5,000 餘 {5000 - chars:+d}；距底線 {ts.MIN_BODY_CHARS} 餘 {chars - ts.MIN_BODY_CHARS:+d}）；"
                     f"教學特點 {teach} 字＝{ratio*100:.1f}%（距 35% 餘 {teach - int(0.35 * chars + 0.999)} 字、{(ratio - 0.35)*100:+.1f} 個百分點）")

    # G05／G06
    lede = sections.get("定位速覽", "")
    n_lede = cjk(lede)
    if n_lede > ts.MAX_LEDE_CHARS:
        ln = pg["sec_lines"]["定位速覽"][0][0] if pg["sec_lines"].get("定位速覽") else 0
        rep.add("FAIL", "G05", f"{rel}:{ln}", f"定位速覽 {n_lede} 字，上限 {ts.MAX_LEDE_CHARS}")
    county_name = str(fm.get("county") or "")
    head10 = re.sub(r"\s", "", lede)[:10]
    if county_name and county_name not in head10 and not is_county_page:
        ln = next((n for n, l in pg["sec_lines"].get("定位速覽", []) if l.strip()), 0)
        rep.add("FAIL", "G06", f"{rel}:{ln}", f"速覽前 10 字「{head10}」內沒有縣市全名「{county_name}」")

    # G07（圖）
    imgs = fm.get("images") or []
    img_line = next((i for i, l in enumerate(pg["lines"], 1) if l.startswith("images:")), 0)
    n_img = len(imgs)
    if n_img < ts.MIN_IMAGES or n_img > ts.MAX_IMAGES:
        rep.add("FAIL", "G07", f"{rel}:{img_line}", f"圖 {n_img} 張，規格 {ts.MIN_IMAGES}–{ts.MAX_IMAGES}")
    seen = {}
    iln = img_line_nos(pg)
    for i, im in enumerate(imgs):
        im = im or {}
        img_line = iln[i] if i < len(iln) else img_line
        miss = [k for k in ("url", "license", "author") if not im.get(k)]
        if miss:
            rep.add("FAIL", "G07", f"{rel}:{img_line}", f"圖 #{i} 缺 {'/'.join(miss)}")
        sec = im.get("section")
        if sec not in IMG_SECTIONS:
            rep.add("FAIL", "G07", f"{rel}:{img_line}", f"圖 #{i} section「{sec}」只准 自然地理／人文地理")
        u = im.get("url")
        if u:
            if u in seen:
                rep.add("FAIL", "G07", f"{rel}:{img_line}", f"圖 #{i} 與 #{seen[u]} 同一 URL（頁內重複）")
            seen.setdefault(u, i)

    # G09 AI 腔（只掃正文章節，行號換算回檔案）
    for sec, sl in pg["sec_lines"].items():
        for (n, ln) in sl:
            for k, (pat, label) in enumerate(ts._AI_PROSE_PATTERNS):
                for m in pat.finditer(ln):
                    lvl = "REVIEW" if k == 3 else "FAIL"
                    rep.add(lvl, "G09", f"{rel}:{n}", f"{label}：{m.group(0)[:34]}")

    # G10 正文兩節不准清單
    for sec in ("自然地理", "人文地理"):
        for (n, ln) in pg["sec_lines"].get(sec, []):
            if re.match(r"^\s*(?:[-*+]\s+|\d+[.)、]\s+)", ln):
                rep.add("FAIL", "G10", f"{rel}:{n}", f"〈{sec}〉出現清單項：{ln.strip()[:30]}")

    # G11 教學特點
    check_teaching(pg, rep)
    # G12 說書稿
    check_storytelling(pg, rep)

    # G18／G19／G20（REVIEW）
    scan_review_terms(pg, rep)
    return True


def check_teaching(pg, rep):
    rel = pg["path"]
    sl = pg["sec_lines"].get("教學特點")
    if sl is None:
        return
    subs, cur = {}, None
    sub_ln = {}
    for n, ln in sl:
        h = re.match(r"^###\s+(.+?)\s*$", ln)
        if h:
            cur = h.group(1).strip()
            subs[cur] = []
            sub_ln[cur] = n
        elif cur is not None:
            subs[cur].append((n, ln))
    need = [("探究問題", 5, re.compile(r"^\d+[.)、]\s*\S")),
            ("跨科連結", 6, re.compile(r"^[-*+]\s+\S")),
            ("五年級即用", 6, re.compile(r"^[-*+]\s+\S"))]
    for name, want, pat in need:
        if name not in subs:
            rep.add("FAIL", "G11", rel, f"教學特點缺「### {name}」")
            continue
        got = [(n, l) for n, l in subs[name] if pat.match(l.strip())]
        if len(got) != want:
            rep.add("FAIL", "G11", f"{rel}:{sub_ln[name]}", f"〈{name}〉{len(got)} 條，規格 {want} 條（L50）")
        if name == "五年級即用":
            for n, l in got:
                if not re.search(r"【五年級(?:地理|歷史)】", l):
                    rep.add("FAIL", "G11", f"{rel}:{n}", "五年級即用缺行首標籤【五年級地理】／【五年級歷史】")
                elif not re.search(r"\*\*[^*]+\*\*", l):
                    rep.add("FAIL", "G11", f"{rel}:{n}", "五年級即用缺粗體小標 **…**（check-duplicate-titles 靠它抽題）")


def check_storytelling(pg, rep):
    rel = pg["path"]
    sl = pg["sec_lines"].get("說書稿切分提示")
    if sl is None:
        return
    hdr = re.compile(r"^>\s*🗣\s*\*\*切分段落\*\*[：:]")
    blocks = []
    for idx, (n, ln) in enumerate(sl):
        if hdr.match(ln):
            blocks.append([n, idx, []])
        elif blocks and ln.lstrip().startswith(">"):
            blocks[-1][2].append((n, ln))
    if len(blocks) != 3:
        rep.add("FAIL", "G12", rel, f"說書稿 {len(blocks)} 段，規格 3 段（模板 E-0）")
    for bn, (n0, idx0, body) in enumerate(blocks, 1):
        # 標題行下一行必須是裸 `>`（E-0 ⚠）
        nxt = sl[idx0 + 1][1].strip() if idx0 + 1 < len(sl) else ""
        if nxt != ">":
            rep.add("FAIL", "G12", f"{rel}:{n0}", f"第 {bn} 段標題下一行要是裸「>」（否則 build 會糊成一個 <p>）")
        fields = {}
        for n, ln in body:
            m = re.match(r"^>\s*[-*]\s*(素材錨點|長度|禁則)[：:](.*)$", ln)
            if m:
                fields[m.group(1)] = (n, m.group(2).strip())
        for f in ("素材錨點", "長度", "禁則"):
            if f not in fields:
                rep.add("FAIL", "G12", f"{rel}:{n0}", f"第 {bn} 段缺「- {f}：」bullet（四欄槽位，模板 E-0）")
        if "素材錨點" in fields:
            n, v = fields["素材錨點"]
            # 錨點之間有人用「；」有人用「、」分；取最寬鬆的切法，連這樣都不到 3 條才是真的不足
            k = len([x for x in re.split(r"[；;、]", v) if x.strip()])
            if k < 3:
                rep.add("FAIL", "G12", f"{rel}:{n}", f"第 {bn} 段素材錨點切成 {k} 條（以「；」「、」分），規格 ≥3 條（L52）")
        if "禁則" in fields:
            n, v = fields["禁則"]
            if cjk(v) < 40:
                rep.add("FAIL", "G12", f"{rel}:{n}", f"第 {bn} 段禁則 {cjk(v)} 字，L52 要 ≥40 字專屬內容")
            if "不擬人" not in v:
                rep.add("REVIEW", "G12", f"{rel}:{n}", f"第 {bn} 段禁則沒有固定句「不擬人、不編未查證的數字與情節」")


_FOREIGN_YEAR = re.compile(r"[〇零一二三四五六七八九]{4}年|民國[〇零一二三四五六七八九十百]+年")
_ERA = re.compile(r"(?:明治|大正|昭和|光緒|乾隆|嘉慶|道光|咸豐|同治|康熙|雍正|順治|萬曆|崇禎|永曆|永樂|宣統)\s*(?:\d+|[元〇一二三四五六七八九十]+)\s*年")
_COLOR = re.compile(r"蠻|原始(?!資料|檔|文獻|碼|頁|數據|版|紀錄|記錄|來源|文件|原文|稿)|神祕|神秘|野性|與世隔絕|獵奇")
_RIFAN = re.compile(r"理蕃|蕃[人社地界]|生蕃|熟蕃|番[人社地界]|討伐|蠻")
_QUOTE = re.compile(r"[「『][^」』]*[」』]")


def _outside_quotes(line):
    return _QUOTE.sub(lambda m: "　" * len(m.group(0)), line)


def scan_review_terms(pg, rep):
    rel = pg["path"]
    for sec, sl in pg["sec_lines"].items():
        for n, ln in sl:
            out = _outside_quotes(ln)
            for m in _FOREIGN_YEAR.finditer(out):
                rep.add("REVIEW", "G18", f"{rel}:{n}", f"國字年份「{m.group(0)}」在引號外（模板 §C 要阿拉伯數字；引號內的原文不報）")
            for m in _ERA.finditer(out):
                near = out[max(0, m.start() - 16):m.end() + 16]
                if re.search(r"(?<!\d)(?:1[0-9]{3}|20[0-9]{2})(?!\d)|西元", near):
                    continue   # 附近已有西元年＝已換算，不報
                rep.add("REVIEW", "G19", f"{rel}:{n}", f"年號「{m.group(0)}」在引號外：要先換算西元並標清曆／日治")
            for m in _COLOR.finditer(ln):
                rep.add("REVIEW", "G20", f"{rel}:{n}", f"用詞「{m.group(0)}」（獵奇／貶抑詞；『原始資料』類合理用法請略過）")
            for m in _RIFAN.finditer(out):
                if m.group(0) != "蠻":
                    rep.add("REVIEW", "G20", f"{rel}:{n}", f"日治官方用語「{m.group(0)}」在引號外（L77：只准引號內並標說話者）")


# ---------------------------------------------------------------- 同批互驗（--cross）
_QUOTE_PAIRS = {"「": "」", "『": "』", "〈": "〉", "《": "》"}


def _quote_spans(line):
    """行內所有成對引號的 (起, 迄) 區間（含括號本身；不跨行）。"""
    spans = []
    for op, cl in _QUOTE_PAIRS.items():
        for m in re.finditer(re.escape(op) + "[^" + re.escape(cl) + "]*" + re.escape(cl), line):
            spans.append((m.start(), m.end()))
    return spans


def cross_scan(page_path, other_paths):
    """回 [(行號, 對方區名, 命中字串, 是否在引號內, 原句片段)]。同一行同一對方只報一次（全名優先於剝尾名）。"""
    pg = Path(page_path).read_text(encoding="utf-8").splitlines()
    hits = []
    for op in other_paths:
        try:
            fm, _ = ts.parse(Path(op))
        except Exception:
            fm = {}
        name = str((fm or {}).get("name") or "").strip()
        if not name:
            m = re.search(r"^name:\s*(\S+)", Path(op).read_text(encoding="utf-8"), re.M)
            name = m.group(1) if m else Path(op).stem
        forms = sorted({name, strip_district_suffix(name)}, key=len, reverse=True)
        for n, ln in enumerate(pg, 1):
            # 每個出現位置都看（長名先佔位，剝尾名落在長名裡面的不重算）；任一次在引號外＝REVIEW。
            spans, taken = _quote_spans(ln), []
            occ = []
            for f in forms:
                i = ln.find(f)
                while i >= 0:
                    if not any(a <= i < b for a, b in taken):
                        taken.append((i, i + len(f)))
                        occ.append((i, f, any(a <= i < b for a, b in spans)))
                    i = ln.find(f, i + 1)
            if not occ:
                continue
            out = [o for o in occ if not o[2]]
            i, f, _ = (out or sorted(occ))[0]
            inq = not out
            snip = ln.strip()
            j = snip.find(f, max(0, i - (len(ln) - len(ln.lstrip()))))
            j = j if j >= 0 else snip.find(f)
            snip = ("…" if j > 20 else "") + snip[max(0, j - 20):j + len(f) + 30] + ("…" if j + len(f) + 30 < len(snip) else "")
            hits.append((n, name, f, inq, snip))
    return sorted(hits)


def render_cross(hits, page_path):
    L = []
    for n, name, f, inq, snip in hits:
        L.append(f"{'INFO' if inq else 'REVIEW'} {page_path}:{n}｜對方「{name}」命中「{f}」｜{'在引號內' if inq else '不在引號內'}｜{snip}")
    return L


# ---------------------------------------------------------------- 圖跨頁重複（借 towns_status）
def check_image_dup_rule(pg, rep, tree, rel_md):
    old = (ts.ROOT, ts.CONTENT, ts.DUP_BASELINE)
    ts.ROOT, ts.CONTENT, ts.DUP_BASELINE = tree, tree / "content", tree / "docs" / "image-url-dup-baseline.txt"
    try:
        unit = {"md": rel_md, "_images_raw": (pg["fm"] or {}).get("images") or [], "images_bad": [], "done": True}
        ts.check_image_dup([{"units": [unit]}])
    finally:
        ts.ROOT, ts.CONTENT, ts.DUP_BASELINE = old
    iln = img_line_nos(pg)
    for msg in unit["images_bad"]:
        m = re.match(r"#(\d+):", msg)
        ln = iln[int(m.group(1))] if m and int(m.group(1)) < len(iln) else 0
        rep.add("FAIL", "G08", f"{pg['path']}:{ln}", msg)


# ---------------------------------------------------------------- 隔離建置樹
def make_tree(tmp, county, slug, page_src, root=ROOT):
    t = Path(tmp) / "taiwan-geo-db"
    (t / "scripts").mkdir(parents=True)
    (t / "docs").mkdir()
    (t / "site" / "img").mkdir(parents=True)
    shutil.copytree(root / "content", t / "content")
    dst = t / "content" / county / f"{slug}.md"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(page_src, dst)
    for f in ("build.py", "source-titles.yaml", "check-duplicate-titles.sh", "hero-prompts.yaml", "search-golden.json"):
        if (root / "scripts" / f).exists():
            shutil.copyfile(root / "scripts" / f, t / "scripts" / f)
    for f in ("title-dup-baseline.txt", "image-url-dup-baseline.txt"):
        if (root / "docs" / f).exists():
            shutil.copyfile(root / "docs" / f, t / "docs" / f)
    if (root / "site" / "img" / "manifest.json").exists():
        shutil.copyfile(root / "site" / "img" / "manifest.json", t / "site" / "img" / "manifest.json")
    shutil.copytree(root / "site" / "data", t / "site" / "data")
    sib = root.parent / "taiwan-arts-db"
    if sib.exists():
        os.symlink(sib, Path(tmp) / "taiwan-arts-db")
    return t


def run_build(tree):
    try:
        p = subprocess.run([sys.executable, "-B", "scripts/build.py"], cwd=tree, capture_output=True, text=True,
                           timeout=BUILD_TIMEOUT)
    except subprocess.TimeoutExpired:
        return False, f"build 逾時 {BUILD_TIMEOUT}s"
    if p.returncode != 0:
        return False, "build 退出碼 %d：%s" % (p.returncode, (p.stderr or p.stdout).strip().splitlines()[-1:] or "")
    return True, ""


def count_li(html_text):
    """回 (含 🗣 的 blockquote 數, 各塊 <li> 數 list, 全部 blockquote 內 <li> 總數)。"""
    blocks = re.findall(r"<blockquote>(.*?)</blockquote>", html_text, re.S)
    story = [b for b in blocks if "切分段落" in b]
    return len(story), [len(re.findall(r"<li>", b)) for b in story], sum(len(re.findall(r"<li>", b)) for b in blocks)


def check_built_li(rep, tree, pid, rel):
    h = tree / "site" / "pages" / f"{pid}.html"
    if not h.exists():
        rep.add("FAIL", "G13", rel, f"build 後沒有 site/pages/{pid}.html（id 重複或 frontmatter 被 build 略過）")
        return
    nb, per, total = count_li(h.read_text(encoding="utf-8"))
    # build 會把相鄰的 3 段併成同一個 blockquote（實測），所以只認「全頁 blockquote 內 <li> 共 9」，不要求塊數
    if total != LI_TOTAL or sum(per) != LI_TOTAL:
        rep.add("FAIL", "G13", rel, f"build 後 blockquote 內 <li> 共 {total}（說書稿塊 {nb} 個、各含 {per}），規格 {LI_TOTAL}＝3 段×3 條（E-0：糊成一行時 <li> 會少）")


def check_dup_titles(rep, tree, pg_rel, titles):
    p = subprocess.run(["bash", "scripts/check-duplicate-titles.sh"], cwd=tree, capture_output=True, text=True, timeout=60)
    if p.returncode == 0:
        return
    err = p.stderr
    labels = re.findall(r"^  ▪ (.+)$", err, re.M)
    mine = [lb for lb in labels if lb in titles]
    for lb in mine:
        hit = re.search(re.escape(pg_rel) + r":(\d+)", err)
        rep.add("FAIL", "G14", f"{pg_rel}:{hit.group(1) if hit else 0}", f"五年級即用小標與他頁逐字重複：「{lb}」")
    for lb in labels:
        if lb not in mine:
            rep.add("REVIEW", "G14", "全站", f"他頁既有的小標重複（非本頁）：「{lb}」")
    if not labels:
        rep.add("REVIEW", "G14", "全站", "check-duplicate-titles.sh 非 0 退出但解析不到小標：" + err.strip()[:80])


def teaching_titles(pg):
    out = set()
    for n, ln in pg["sec_lines"].get("教學特點", []):
        if "【五年級" in ln:
            m = re.search(r"\*\*(.+?)\*\*", ln)
            if m:
                out.add(m.group(1))
    return out


# ---------------------------------------------------------------- fact_gate
def parse_fact_gate(out, rc):
    """回 (fails[list of str], qs[list of str], summary str)。"""
    fails, qs, summary = [], [], ""
    for ln in out.splitlines():
        s = ln.strip()
        if s.startswith("?"):
            qs.append(s.lstrip("? ").strip())
        elif s.startswith("✓"):
            summary = s
        elif s.startswith("✗ 機械閘未過"):
            summary = s
        elif re.match(r"^(缺答|答「|答案不是|sources 編號|引文不足|引文不在|✗ 對照表)", s):
            fails.append(s)
        elif s.startswith("⚠"):
            qs.append(s)
    return fails, qs, summary


def run_fact_gate(rep, page, factmap, fetch, rel):
    if not Path(factmap).exists():
        rep.add("FAIL", "G15", rel, f"缺 factmap：{factmap}（寫作階段規定要交）")
        return
    cmd = [sys.executable, "-B", str(HERE / "fact_gate.py"), str(page), "--map", str(factmap)]
    if fetch:
        cmd.append("--fetch")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=FETCH_TIMEOUT if fetch else 120)
    except subprocess.TimeoutExpired:
        rep.add("SKIP", "G15", rel, f"fact_gate 逾時（{FETCH_TIMEOUT}s）；引文命中未驗")
        return
    fails, qs, summary = parse_fact_gate(p.stdout + p.stderr, p.returncode)
    for f in fails:
        m = re.search(r"\bL(\d+)\b", f)
        rep.add("FAIL", "G15", f"{rel}:{m.group(1) if m else 0}", f[:160])
    if p.returncode not in (0, 1):
        rep.add("REVIEW", "G15", rel, f"fact_gate 退出碼 {p.returncode}：{(p.stderr or p.stdout).strip()[-100:]}")
    elif p.returncode == 1 and not fails:
        rep.add("FAIL", "G15", rel, "fact_gate 退出 1 但解析不到失敗項：" + summary[:80])
    for q in qs:
        rep.add("REVIEW", "G15", rel, "（『?』交人工）" + q[:150])
    if not fetch:
        rep.add("SKIP", "G15", rel, "--no-fetch：引文命中來源未驗，只驗了每項都有答")
    rep.notes.append("fact_gate：" + (summary or f"rc={p.returncode}"))


# ---------------------------------------------------------------- 〈頁名〉歸類（G16）
def load_source_titles(root):
    p = root / "scripts" / "source-titles.yaml"
    try:
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    return {str(k): str(v) for k, v in d.items()}


def title_segments(title):
    """標題可被接受的「頁名」寫法：整串、去尾括號註記、強分隔（｜|）各段、弱分隔（-－—；數字間的 - 不算）各段。"""
    t = title.strip()
    segs = {t, re.sub(r"[（(][^）)]*[）)]\s*$", "", t).strip()}
    for strong in re.split(r"\s*[｜|]\s*", t):
        if strong.strip():
            segs.add(strong.strip())
            for part in re.split(r"\s*(?:(?<!\d)-(?!\d)|[－—])\s*", strong):
                if part.strip():
                    segs.add(part.strip())
    segs.discard("")
    return segs


def own_source_segments(pg, root):
    """本頁 sources 在 source-titles.yaml 裡的標題各段（供 G16、G17 判斷〈X〉是不是來源頁名）。"""
    st = load_source_titles(root)
    out = {}
    for u in (pg["fm"] or {}).get("sources") or []:
        if str(u) in st:
            for sg in title_segments(st[str(u)]):
                out.setdefault(sg, str(u))
    return out


def classify_names(pg, tree, rep):
    """回表格行；不明歸類只 REVIEW，不 FAIL（文資案名、書名、PDF 名無法機械判）。"""
    fm = pg["fm"] or {}
    names = set()
    import json
    try:
        idx = json.loads((tree / "site" / "data" / "pages-index.json").read_text(encoding="utf-8"))["pages"]
        names |= {str(p.get("name")) for p in idx if p.get("name")}
    except Exception:
        pass
    try:
        th = json.loads((tree / "site" / "data" / "themes-index.json").read_text(encoding="utf-8"))["themes"]
        names |= {str(t.get("name")) for t in th if t.get("name")}
    except Exception:
        pass
    names |= set(pg["sec_lines"])
    st = load_source_titles(tree)
    own_segs = own_source_segments(pg, tree)
    all_segs = {}
    for u, t in st.items():
        for sg in title_segments(t):
            all_segs.setdefault(sg, u)
    rows, unk = [], []
    seen = set()
    for sec, sl in pg["sec_lines"].items():
        for n, ln in sl:
            for m in re.finditer(r"〈([^〉]+)〉", ln):
                nm = m.group(1)
                if (nm, n) in seen:
                    continue
                seen.add((nm, n))
                if nm in names or strip_district_suffix(nm) in names:
                    rows.append((nm, n, "a 站內頁名", "pages-index／主題／本頁 ##", "符"))
                elif nm in own_segs:
                    rows.append((nm, n, "b 外部來源頁名", own_segs[nm][:50], "符"))
                elif nm in all_segs:
                    rows.append((nm, n, "b 外部來源頁名", "他頁 sources（非本頁 sources）：" + all_segs[nm][:40], "符"))
                else:
                    near = [sg for sg in all_segs if len(sg) >= 4 and (sg in nm or nm in sg)]
                    if near:
                        rows.append((nm, n, "b? 近似未符", "近似段：" + near[0][:30], "不符？"))
                        rep.add("REVIEW", "G16", f"{pg['path']}:{n}", f"〈{nm}〉與 source-titles 段「{near[0][:30]}」近似但不等（L13：正文頁名要等於標題的一段）")
                    else:
                        rows.append((nm, n, "c 文資案名／書名／PDF 名／未歸類", "—", "人工"))
                        unk.append(f"{nm}:{n}")
    if unk:
        rep.add("REVIEW", "G16", pg["path"], f"〈…〉 {len(unk)} 處無法機械歸類（文資案名、書名、PDF 名或頁名不在表內），逐條見 gate.md 頁名表")
    return rows


# ---------------------------------------------------------------- site_xref（G17）
def parse_xref_tsv(tsv_text):
    """回 [(行, 目標, 判定, 細節)]，只取 see-also 列。"""
    out = []
    for ln in tsv_text.splitlines():
        c = ln.split("\t")
        if len(c) >= 7 and c[0] == "see-also":
            out.append((c[2], c[4], c[5], c[6]))
    return out


def run_xref(rep, tree, county, slug, rel_md, tmp, pg_rel, own_segs=None):
    outd = Path(tmp) / "xref-out"
    cmd = [sys.executable, "-B", str(HERE / "site_xref.py"), "--county", county, "--slug", slug,
           "--page", rel_md, "--out", str(outd), "--root", str(tree)]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    tsvp = outd / "xref.tsv"
    if p.returncode not in (0, 3) or not tsvp.exists():
        rep.add("SKIP", "G17", pg_rel, f"site_xref 失敗（rc={p.returncode}）：{(p.stderr or p.stdout).strip()[-100:]}")
        return 0
    rows = parse_xref_tsv(tsvp.read_text(encoding="utf-8"))
    for ln, tgt, st, detail in rows:
        w = f"{pg_rel}:{ln}"
        kind = detail.split("｜")[0]
        if st == "MISSING" and kind not in ("另見", "見") and tgt in (own_segs or {}):
            # 「〈X〉頁寫…」的 X 是本頁 sources 的來源頁名（例：北水分署〈石門水庫〉頁寫…），不是站內另見
            rep.add("REVIEW", "G17", w, f"〈{tgt}〉是本頁來源頁名（{kind}句型誤中 site_xref 的「頁寫」規則），非站內另見")
        elif st == "MISSING":
            rep.add("FAIL", "G17", w, f"〈{tgt}〉站內沒有這個頁名（另見只准指向已上線頁；L45／L47）")
        elif st in ("PARTIAL", "AMBIGUOUS"):
            rep.add("REVIEW", "G17", w, f"〈{tgt}〉判定 {st}（只有名稱包含的頁／跨市同名），要人判")
        elif st == "FOUND":
            probes = re.findall(r"→(\d+) 處", detail)
            if probes and all(x == "0" for x in probes):
                rep.add("REVIEW", "G17", w, f"〈{tgt}〉頁在，但引號字句在目標頁全部未命中（L45）")
        else:
            rep.add("REVIEW", "G17", w, f"〈{tgt}〉未知判定 {st}")
    return len(rows)


# ---------------------------------------------------------------- 主流程
def gate(county, slug, page, factmap, fetch, build=True, root=ROOT):
    """回 (Report, extra dict)。page 是檔案路徑。"""
    rep = Report()
    pg = read_page(page)
    rel_md = f"content/{county}/{slug}.md"
    pg["path"] = rel_md            # 報告一律用 repo 相對路徑，方便對 content/
    fm = pg["fm"]
    is_county_page = bool(fm) and str(fm.get("id") or "") == county
    ok = check_text_rules(pg, rep, county, is_county_page)
    extra = {"names": [], "xref_rows": None, "li": None}
    run_fact_gate(rep, page, factmap, fetch, rel_md)
    if not ok:
        return rep, extra
    with tempfile.TemporaryDirectory(prefix="page_gate_") as tmp:
        try:
            tree = make_tree(tmp, county, slug, page, root)
        except Exception as e:  # noqa: BLE001
            rep.add("SKIP", "G13", rel_md, f"建隔離樹失敗：{e}")
            return rep, extra
        check_image_dup_rule(pg, rep, tree, rel_md)
        if build:
            b_ok, why = run_build(tree)
            if not b_ok:
                for r in ("G13", "G14", "G16", "G17"):
                    rep.add("SKIP", r, rel_md, "隔離 build 失敗：" + str(why)[:100])
            else:
                check_built_li(rep, tree, str(fm.get("id")), rel_md)
                check_dup_titles(rep, tree, rel_md, teaching_titles(pg))
                extra["names"] = classify_names(pg, tree, rep)
                extra["xref_rows"] = run_xref(rep, tree, county, slug, rel_md, tmp, rel_md, own_source_segments(pg, tree))
        else:
            for r in ("G13", "G14", "G16", "G17"):
                rep.add("SKIP", r, rel_md, "--no-build：這項需要 build 後的頁面，沒跑")
    return rep, extra


def render(rep, extra, county, slug, src_note):
    nf, nr, ns = rep.count("FAIL"), rep.count("REVIEW"), rep.count("SKIP")
    status = "FAIL" if nf else ("PARTIAL" if ns else "PASS")
    L = [f"# page_gate・{county}/{slug}", "",
         f"STATUS: {status}｜FAIL {nf}／REVIEW {nr}／SKIP {ns}", f"頁：{src_note}", ""]
    for n in rep.notes:
        L.append(f"- {n}")
    L += ["", "## 規則總表（依據｜結果）", "", "| 規則 | 依據 | 檢查 | FAIL | REVIEW | SKIP |", "|---|---|---|---|---|---|"]
    for rid, (src, title) in RULES.items():
        c = {lv: sum(1 for it in rep.by_rule(rid) if it[0] == lv) for lv in ("FAIL", "REVIEW", "SKIP")}
        L.append(f"| {rid} | {src} | {title} | {c['FAIL']} | {c['REVIEW']} | {c['SKIP']} |")
    for lv, head in (("FAIL", "## FAIL（必修；檔:行｜規則｜原因）"), ("REVIEW", "## REVIEW（要人判，不擋）"), ("SKIP", "## SKIP（沒跑）")):
        L += ["", head, ""]
        its = [it for it in rep.items if it[0] == lv]
        if not its:
            L.append("- 無")
        for _, rid, where, msg in its:
            L.append(f"- `{where}`｜{rid}（{RULES[rid][0]}）｜{msg}")
    if extra.get("names"):
        L += ["", "## 〈頁名〉表（L13 M-頁名；〈頁名〉｜行號｜類別｜比對來源｜符／不符）", ""]
        for nm, n, cat, srcs, res in extra["names"]:
            L.append(f"- 〈{nm}〉｜{n}｜{cat}｜{srcs}｜{res}")
    return "\n".join(L) + "\n", status


def atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmpn = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_gate_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmpn, path)


# ---------------------------------------------------------------- 覆蓋清單
def lessons_entries(lessons_path):
    """回 ([條號 in 關卡索引『寫作』∪『查核』, 依序], {條號: 一句摘要})。"""
    txt = Path(lessons_path).read_text(encoding="utf-8")
    nums = []
    for row in re.finditer(r"^\|\s*`(寫作|查核)`\s*\|[^|]*\|([^|]*)\|", txt, re.M):
        nums += re.findall(r"L\d+", row.group(2))
    uniq = sorted(set(nums), key=lambda s: int(s[1:]))
    summ = {}
    for m in re.finditer(r"^\*\*(L\d+)\*\*\s*(.+)$", txt, re.M):
        s = re.sub(r"\*\*|`", "", m.group(2))
        s = re.split(r"[。（]", s, maxsplit=1)[0]
        summ[m.group(1)] = (s[:44] + "…") if len(s) > 44 else s
    return uniq, summ


def classify_lessons(uniq):
    full = [n for n in uniq if n in COVER_FULL]
    part = [n for n in uniq if n in COVER_PART and n not in COVER_FULL]
    none = [n for n in uniq if n not in COVER_FULL and n not in COVER_PART]
    return full, part, none


def render_coverage(uniq, summ):
    full, part, none = classify_lessons(uniq)
    assert len(full) + len(part) + len(none) == len(uniq)
    L = ["# LESSONS 寫作／查核條目 × page_gate 覆蓋清單", "",
         f"來源：docs/LESSONS-towns.md 關卡索引標「寫作」或「查核」的條目，共 {len(uniq)} 條。由 `page_gate.py --coverage` 產生，分類寫在 page_gate.py 的 COVER_FULL／COVER_PART。",
         "", "判準：**完全覆蓋**＝寫手面向的子句全被 FAIL／確定輸出的規則檢完，寫手之後可以不讀；**部分覆蓋**＝閘只管其中幾句，其餘仍要讀；**無法機械檢查**＝要讀來源或判語意，閘碰不到。判不準一律往「部分」「無法」放。",
         "", "## 計數", "",
         f"- 完全覆蓋：{len(full)} 條", f"- 部分覆蓋：{len(part)} 條", f"- 無法機械檢查：{len(none)} 條",
         f"- 合計：{len(full) + len(part) + len(none)} 條（＝關卡索引寫作∪查核 {len(uniq)} 條）", "",
         f"## 一、完全覆蓋（{len(full)}）", ""]
    for n in full:
        L.append(f"- {n}｜{summ.get(n, '')}｜規則 {COVER_FULL[n][0]}｜{COVER_FULL[n][1]}")
    L += ["", f"## 二、部分覆蓋（{len(part)}）— 括號內是閘「沒管」的部分", ""]
    for n in part:
        L.append(f"- {n}｜{summ.get(n, '')}｜規則 {COVER_PART[n][0]}｜{COVER_PART[n][1]}")
    L += ["", f"## 三、無法機械檢查（{len(none)}）", ""]
    for n in none:
        L.append(f"- {n}｜{summ.get(n, '')}")
    return "\n".join(L) + "\n", (len(full), len(part), len(none))


def check_cover_tables(uniq):
    bad = []
    for n, (rules, _) in list(COVER_FULL.items()) + list(COVER_PART.items()):
        for r in re.findall(r"G\d+", rules):
            if r not in RULES:
                bad.append(f"{n} 引了不存在的規則 {r}")
        if uniq and n not in uniq:
            bad.append(f"{n} 不在關卡索引寫作∪查核")
    return bad


# ---------------------------------------------------------------- selftest
def _good_page(county="測試市", slug="ok", extra_lede=""):
    cj = "文字內容測試用的一段話，沿著河谷往南走，地形逐漸變平。"
    def para(k):
        return (cj * k)
    imgs = "\n".join(
        f"  - url: https://example.org/img{i}.jpg\n    title: \"圖{i}\"\n    source: Wikimedia Commons\n    license: CC BY-SA 4.0\n    author: \"作者{i}\"\n    section: {'自然地理' if i % 2 else '人文地理'}"
        for i in range(6))
    qa = "\n".join(f"{i}. 「第{i}題？」——請觀察一個現象，再討論可能的原因與限制條件。" for i in range(1, 6))
    cross = "\n".join(f"- **科目{i}**：請學生用資料算一算，再比較差異，並寫下判斷的理由。" for i in range(6))
    five = "\n".join(f"- 【五年級地理】**小標{i}**：請學生在地圖上標出位置，再討論原因。" for i in range(6))
    def story(k):
        return (f"> 🗣 **切分段落**：〈自然地理〉第{k}段。\n>\n> - 素材錨點：事實甲；事實乙；事實丙。\n> - 長度：約 5 分鐘。\n"
                f"> - 禁則：不擬人、不編未查證的數字與情節；{'不寫鄰區的頁與主軸，只引原句並標頁名，敘事者為虛構並註明' }。\n")
    body = (f"## 定位速覽\n\n{county}的測試區位在河谷南側{extra_lede}。\n\n## 自然地理\n\n{para(40)}\n\n## 人文地理\n\n{para(40)}\n\n"
            f"## 教學特點\n\n### 探究問題\n\n{qa}\n\n### 跨科連結\n\n{cross}\n\n### 五年級即用\n\n{five}\n\n"
            f"## 說書稿切分提示\n\n{story(1)}\n{story(2)}\n{story(3)}")
    # 教學特點補量，讓比例過 0.35
    body = body.replace("請學生用資料算一算，再比較差異，並寫下判斷的理由。", "請學生用資料算一算，再比較差異，並寫下判斷的理由。" + cj * 14)
    fm = f"---\nid: {county}-{slug}\nname: 測試區\ncounty: {county}\ntype: 區\nimages:\n{imgs}\nsources:\n  - https://example.org/a\n---\n"
    return fm + body


def selftest():
    ok_all = True

    def check(name, cond, detail=""):
        nonlocal ok_all
        print(("PASS " if cond else "FAIL ") + name + (f"｜{detail}" if detail and not cond else ""))
        ok_all = ok_all and cond

    with tempfile.TemporaryDirectory(prefix="page_gate_st_") as tmp:
        tmp = Path(tmp)
        tree = tmp / "repo"
        (tree / "content" / "測試市").mkdir(parents=True)
        (tree / "docs").mkdir()
        (tree / "docs" / "image-url-dup-baseline.txt").write_text("# x\n")
        (tree / "content" / "測試市" / "other.md").write_text(
            "---\nid: 測試市-other\nname: 他區\ncounty: 測試市\ntype: 區\nimages:\n  - url: https://example.org/img1.jpg\n---\n## 定位速覽\n甲\n", encoding="utf-8")
        good = tmp / "good.md"
        good.write_text(_good_page(), encoding="utf-8")
        fmap = tmp / "ok-factmap.txt"
        fmap.write_text("# 空\n", encoding="utf-8")

        def run_rules(path, county="測試市"):
            rep = Report()
            pg = read_page(path)
            pg["path"] = "content/測試市/x.md"
            check_text_rules(pg, rep, county, False)
            return rep

        rep = run_rules(good)
        fails = [(it[1], it[3]) for it in rep.items if it[0] == "FAIL"]
        check("乾淨頁文字規則無 FAIL", not fails, str(fails[:3]))

        # 破壞頁：同時違反多類
        bad = _good_page()
        bad = bad.replace("測試市的測試區位在河谷南側", "這裡位在河谷南側")                       # G06
        bad = bad.replace("### 跨科連結", "### 跨科連結\n\n- **多一條**：多出來的跨科條目。")          # G11 跨科 7
        bad = bad.replace("- 【五年級地理】**小標0**", "- **小標0**")                              # G11 缺標籤
        bad = bad.replace("## 自然地理\n\n", "## 自然地理\n\n- 清單項不該在這\n\n", 1)                   # G10
        bad = bad.replace("不擬人、不編未查證的數字與情節；不寫鄰區的頁與主軸，只引原句並標頁名，敘事者為虛構並註明", "不擬人", 1)  # G12 禁則短
        bad = bad.replace("author: \"作者1\"", "author: \"\"", 1)                                  # G07 缺 author
        bad = bad.replace("## 人文地理\n\n", "## 人文地理\n\n這不是巧合，而是設計。\n\n", 1)               # G09
        bp = tmp / "bad.md"
        bp.write_text(bad, encoding="utf-8")
        rep = run_rules(bp)
        got = {it[1] for it in rep.items if it[0] == "FAIL"}
        check("破壞頁抓到 G06／G07／G09／G10／G11／G12", {"G06", "G07", "G09", "G10", "G11", "G12"} <= got, str(sorted(got)))

        short = tmp / "short.md"
        short.write_text(_good_page().replace("文字內容測試用的一段話，沿著河谷往南走，地形逐漸變平。", "短。"), encoding="utf-8")
        rep = run_rules(short)
        got = {it[1] for it in rep.items if it[0] == "FAIL"}
        check("字數不足抓到 G03", "G03" in got, str(sorted(got)))

        # 圖跨頁重複（借 towns_status，fixture 樹）
        pg = read_page(good)
        rep = Report()
        check_image_dup_rule(pg, rep, tree, "content/測試市/ok.md")
        check("跨頁圖重複抓到 G08", any(it[1] == "G08" for it in rep.items), str(rep.items[:1]))
        check("check_image_dup 還原 towns_status 模組常數", ts.ROOT == ROOT and ts.CONTENT == ROOT / "content")

        # fact_gate 輸出解析
        out = "✗ 機械閘未過：2/9 條對不上\n  缺答  #3 [year] L45 2026\n  引文不在來源正文裡  #4 [qty] L50 72公里 → sources [1] 引文 'x'\n?  無法取得來源（逾時／二進位／TCMB），交查核端人工開  #5 [org] L60 某局 → sources [2]\n"
        f, q, s = parse_fact_gate(out, 1)
        check("fact_gate 解析：2 失敗、1 個『?』", len(f) == 2 and len(q) == 1, f"{f}{q}")
        rep = Report()
        run_fact_gate(rep, good, tmp / "nofile.txt", False, "content/測試市/ok.md")
        check("缺 factmap＝G15 FAIL", any(it[:2] == ("FAIL", "G15") for it in rep.items))

        # <li> 計數
        html_ok = "<blockquote><p>🗣 切分段落</p><ul><li>a</li><li>b</li><li>c</li></ul></blockquote>" * 3
        check("li 計數：3 塊各 3", count_li(html_ok) == (3, [3, 3, 3], 9))
        check("li 計數：併成 1 塊含 9 條也算", count_li("<blockquote>🗣 切分段落<ul>" + "<li>x</li>" * 9 + "</ul></blockquote>")[2] == 9)
        check("li 計數：糊成一行會被數出來", count_li("<blockquote><p>🗣 切分段落 糊</p></blockquote>")[2] == 0)

        # xref 解析
        tsv = "kind\tfile\tline\theading\tterm\tscope\ttext\tgrade\nsee-also\tc/x.md\t12\t人文\t蘆竹區\tMISSING\t另見｜x｜html:無｜（無）｜句\nmention\ta\t1\th\tt\ts\tx\tg\n"
        check("xref 解析只取 see-also", parse_xref_tsv(tsv) == [("12", "蘆竹區", "MISSING", "另見｜x｜html:無｜（無）｜句")])

        # REVIEW 掃描
        p = tmp / "rev.md"
        p.write_text(_good_page().replace("沿著河谷往南走", "一九六〇年的光緒 20 年，日治時期稱「理蕃」，沿著河谷往南走", 1), encoding="utf-8")
        rep = run_rules(p)
        rv = {it[1] for it in rep.items if it[0] == "REVIEW"}
        check("REVIEW 掃描：G18 國字年份、G19 年號；引號內『理蕃』不報 G20", {"G18", "G19"} <= rv and "G20" not in rv, str(sorted(rv)))

        # 同批互驗 --cross：引號內 INFO、引號外 REVIEW；不改 exit
        pa, pb = tmp / "xa.md", tmp / "xb.md"
        pa.write_text("---\nid: t-aa\nname: 甲鎮\n---\n## 自然地理\n國圖記：「北接乙鄉，南臨丙市。」\n本鎮東邊是乙鄉的山。\n與新市無關，北區也不報。\n", encoding="utf-8")
        pb.write_text("---\nid: t-bb\nname: 乙鄉\ncounty: 測\ntype: 鄉\n---\n## 自然地理\n", encoding="utf-8")
        ch = cross_scan(pa, [pb])
        check("cross：引號內 1 筆 INFO、引號外 1 筆 REVIEW（全名「乙鄉」；剝尾名只剝一字故同行不重報）", [(h[0], h[3]) for h in ch] == [(6, True), (7, False)], str(ch))
        pc = tmp / "xc.md"
        pc.write_text("---\nid: t-cc\nname: 新市區\n---\n## 自然地理\n", encoding="utf-8")
        ch = cross_scan(pa, [pc])
        check("cross：對方「新市區」剝尾名「新市」命中本頁第 8 行（不在引號）", [(h[0], h[2], h[3]) for h in ch] == [(8, "新市", False)], str(ch))
        check("cross：北區不剝尾", strip_district_suffix("北區") == "北區" and strip_district_suffix("集集鎮") == "集集" and strip_district_suffix("新市") == "新市")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main([str(pa), "--cross", str(pb)])
        check("cross 單跑：exit 0、輸出含 INFO 與 REVIEW", rc == 0 and "INFO" in buf.getvalue() and "REVIEW" in buf.getvalue(), buf.getvalue())

        # 覆蓋清單
        lp = ROOT / "docs" / "LESSONS-towns.md"
        if lp.exists():
            uniq, summ = lessons_entries(lp)
            check("覆蓋清單：關卡索引解析到 >60 條", len(uniq) > 60, str(len(uniq)))
            bad_cov = check_cover_tables(uniq)
            check("覆蓋表引用的規則與條號都存在", not bad_cov, str(bad_cov))
            txt, (a, b, c) = render_coverage(uniq, summ)
            check("覆蓋清單三類加總＝總條數", a + b + c == len(uniq) and a >= 1)
        else:
            print("SKIP 覆蓋清單（找不到 docs/LESSONS-towns.md）")

        # render 與 exit 邏輯
        rep = Report()
        rep.add("SKIP", "G13", "x", "y")
        t, st = render(rep, {}, "c", "s", "p")
        check("只有 SKIP 時 STATUS=PARTIAL", st == "PARTIAL")
        rep.add("FAIL", "G01", "x", "y")
        check("有 FAIL 時 STATUS=FAIL", render(rep, {}, "c", "s", "p")[1] == "FAIL")

    print("SELFTEST " + ("OK" if ok_all else "FAILED"))
    return 0 if ok_all else 1


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="區頁機械收稿閘")
    ap.add_argument("page_pos", nargs="?", metavar="頁.md", help="（搭配 --cross 單跑）本頁路徑")
    ap.add_argument("--cross", help="同批別區頁（逗號分隔多份）：列出本頁出現對方區名的行（引號內＝INFO，引號外＝REVIEW；不改 PASS／FAIL）")
    ap.add_argument("--county")
    ap.add_argument("--slug")
    ap.add_argument("--work", help="work 夾；factmap 預設 <work>/<slug>-factmap.txt，gate.md 預設寫到 <work>/gate.md")
    ap.add_argument("--page", help="區頁路徑；預設 content/<county>/<slug>.md")
    ap.add_argument("--factmap")
    ap.add_argument("--out", help="gate.md（或 --coverage 時的覆蓋清單）輸出路徑")
    ap.add_argument("--no-fetch", action="store_true", help="fact_gate 不連網（引文命中不驗，記 SKIP）")
    ap.add_argument("--no-build", action="store_true", help="不跑隔離 build（G13／G14／G16／G17 記 SKIP）")
    ap.add_argument("--coverage", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()
    if a.coverage:
        lp = ROOT / "docs" / "LESSONS-towns.md"
        if not lp.exists():
            print(f"ERROR 找不到 {lp}")
            return 2
        uniq, summ = lessons_entries(lp)
        bad = check_cover_tables(uniq)
        if bad:
            print("ERROR 覆蓋表與 LESSONS 不一致：" + "；".join(bad))
            return 2
        txt, (f, p, n) = render_coverage(uniq, summ)
        out = Path(a.out) if a.out else ROOT.parent / "_workspace" / "geo-lessons-coverage.md"
        atomic_write(out, txt)
        print(f"覆蓋清單：完全 {f}／部分 {p}／無法機械檢查 {n}（共 {len(uniq)} 條）\n輸出：{out}")
        return 0

    cross_paths = [Path(x.strip()) for x in (a.cross or "").split(",") if x.strip()]
    if a.cross is not None:
        miss = [str(x) for x in cross_paths if not x.is_file()]
        if not cross_paths or miss:
            print(f"ERROR --cross 的檔不存在或沒給：{miss or a.cross}")
            return 2
        if not (a.county and a.slug):                       # 單跑：只做互驗
            pp = Path(a.page or a.page_pos or "")
            if not pp.is_file():
                print("ERROR --cross 單跑要給本頁路徑（位置參數或 --page）")
                return 2
            hits = cross_scan(pp, cross_paths)
            print(f"page_gate --cross {pp}：對方 {len(cross_paths)} 頁｜命中 {len(hits)} 行（INFO {sum(1 for h in hits if h[3])}／REVIEW {sum(1 for h in hits if not h[3])}；不影響 PASS／FAIL）")
            for ln in render_cross(hits, pp):
                print("  " + ln)
            return 0
    if not a.county or not a.slug:
        print("ERROR 要給 --county 與 --slug（或 --selftest／--coverage）")
        return 2
    page = Path(a.page) if a.page else ROOT / "content" / a.county / f"{a.slug}.md"
    if not page.exists():
        print(f"ERROR 找不到頁：{page}")
        return 2
    if not (a.work or a.out):
        print("ERROR 要給 --work 或 --out（gate.md 寫哪裡）")
        return 2
    factmap = Path(a.factmap) if a.factmap else (Path(a.work) / f"{a.slug}-factmap.txt" if a.work else None)
    if factmap is None:
        print("ERROR 要給 --factmap 或 --work")
        return 2
    out = Path(a.out) if a.out else Path(a.work) / "gate.md"
    if a.work and not Path(a.work).is_dir():
        print(f"ERROR --work 不是資料夾：{a.work}")
        return 2

    rep, extra = gate(a.county, a.slug, page, factmap, not a.no_fetch, not a.no_build)
    cross_lines = []
    if cross_paths:                                         # 併入 gate.md：引號內 INFO 寫 notes，引號外 REVIEW 加進清單（G21）；不改判定
        for h in cross_scan(page, cross_paths):
            if h[3]:
                rep.notes.append(f"INFO 同批互驗 {page}:{h[0]}｜對方「{h[1]}」命中「{h[2]}」（在引號內）｜{h[4]}")
            else:
                rep.add("REVIEW", "G21", f"{page}:{h[0]}", f"同批互驗：對方「{h[1]}」命中「{h[2]}」（不在引號內）｜{h[4]}")
    text, status = render(rep, extra, a.county, a.slug, str(page))
    atomic_write(out, text)
    print(f"page_gate {a.county}/{a.slug}：{status}｜FAIL {rep.count('FAIL')}／REVIEW {rep.count('REVIEW')}／SKIP {rep.count('SKIP')}")
    for lv, rid, where, msg in [it for it in rep.items if it[0] == "FAIL"][:25]:
        print(f"  FAIL {rid} {where}｜{msg[:110]}")
    if rep.count("FAIL") > 25:
        print(f"  …另 {rep.count('FAIL') - 25} 條 FAIL 見 gate.md")
    print(f"輸出：{out}")
    if rep.count("FAIL"):
        return 1
    return 3 if rep.count("SKIP") else 0


if __name__ == "__main__":
    sys.exit(main())
