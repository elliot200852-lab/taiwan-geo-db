#!/usr/bin/env python3
"""各關讀本包——把批次產線各關「要先讀」的規格檔，逐字切出、拼成一份讀本。

存在的理由：「認識台灣」批次產線每支 agent 各自把 LESSONS、城市計畫、模板、HANDOFF
從頭翻一遍（LESSONS 被 8 支各讀 4–12 次、計畫被 9 支讀），compact 後再重讀。各關要讀的
切片其實固定，所以由程式一次切好，agent 讀一個檔。

    .venv/bin/python3 scripts/spec_pack.py --stage writer --county taoyuan --slug guishan \\
        --name 龜山區 --batch 5 --briefs ~/MyWork/_workspace/geo-ty-briefs/b5 --out <讀本檔>
    .venv/bin/python3 scripts/spec_pack.py --reconcile          # 只對帳 LESSONS 索引 vs 條目標籤
    .venv/bin/python3 scripts/spec_pack.py --verify-pack <讀本檔>  # 驗每一段都與原檔逐字相同
    .venv/bin/python3 scripts/spec_pack.py --selftest

硬規則：
  * 逐字：讀本每一段都包在 `<!--spec_pack …-->` … `<!--/spec_pack-->` 標記內，內文＝原檔指定行
    範圍的原樣文字（不 strip、不 NFKC、不改寫、不摘要、不重排；條目照原檔順序，不照索引順序）。
    標記外只有目錄、本說明、對帳表與「未納入清單」。`--verify-pack` 逐段回原檔比對。
  * LESSONS 三方對帳：索引表「條數」欄＝索引條號清單長度＝各條「- 關卡：」標籤算出的條號集合，
    且切出條數＝索引條數；任何不符 → STATUS: FAIL、讀本開頭寫退路句、exit 1（不默默少條）。
  * 不等人輸入：缺檔／缺參數一律印 ERROR 並非零退出。

關卡（--stage）與 LESSONS 標籤對應（LESSONS 標籤固定七個，見 STAGES 常數）：
  prep→prep｜redteam→prep｜slots→prep＋主對話｜writer→寫作｜check→查核｜fresh→fresh
  final→最後驗收｜chain→機械鏈｜lessons→全部條目（含「併入」墓碑條）

exit code：0＝STATUS OK｜1＝STATUS FAIL（LESSONS 切片對不上）｜2＝輸入缺漏／參數錯（沒寫讀本）
          3＝STATUS PARTIAL（讀本已寫，但有指定的節或檔沒抽到，列在「未納入清單」）
"""
import argparse
import datetime
import glob
import hashlib
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from townname import strip_district_suffix  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WS = Path.home() / "MyWork" / "_workspace"

TAGS = ["prep", "寫作", "查核", "fresh", "最後驗收", "機械鏈", "主對話"]
CITY_CODES = {"taoyuan": "TY", "taichung": "TC", "tainan": "TN", "kaohsiung": "KH", "nantou": "NT"}

# 各關要讀什麼。plan／wbt／handoff 的值是「節選擇器」；其餘鍵見 build_pack。
# 計畫節號：§N 連同其子節（§4 含 §4-A/B/C）；父節已收就不重複收子節（§1 與 §1-A）。
# 來源：各範本的「先讀」清單與 prep-common「本區重點」清單（2026-12-05 對照）。
STAGES = {
    "prep": dict(
        tags=["prep"], plan=["§1", "§1-A", "§2-A", "§2-B", "§3", "§4", "§8-2"], hits=True,
        handoff=True, prepcommon=True,
        later=["tpl_common", "tpl_writer", "tpl_check", "redteam_report?", "master", "briefs_out"]),
    "redteam": dict(
        tags=["prep"], plan=["§1", "§1-A", "§2-A", "§2-B", "§3", "§4", "§8-2"], hits=True,
        handoff=True, prepcommon=True, later=["master"]),
    "slots": dict(
        tags=["prep", "主對話"], hits=True, prepcommon=True,
        templates=["district-common", "district-writer", "district-check"],
        later=["redteam_report", "plan_note"]),
    "writer": dict(
        tags=["寫作"], wbt=["A", "B", "C", "E-0", "F", "G", "H", "I", "J", "K"],
        docs=["CONTENT-SPEC.md"], plan=["§1", "§1-A", "§2-A", "§2-B", "§3", "§4", "§5", "§7", "§8", "§9"],
        hits=True, handoff=True,
        later=["brief_common", "brief_slug", "redteam_report", "master", "benchmark"]),
    "check": dict(
        tags=["查核"], plan=["§1", "§1-A", "§2-A", "§2-B", "§3", "§4-B?", "§4-C", "§7", "§8-2"], hits=True,
        later=["brief_common", "brief_slug", "brief_check", "redteam_report", "master", "page", "factmap", "writer_report"]),
    "fresh": dict(
        tags=["fresh"], plan=["§1", "§1-A", "§2-A", "§2-B", "§3", "§4-B?", "§4-C", "§7", "§8-2"], hits=True,
        later=["brief_accept", "redteam_report", "master", "page", "factmap", "writer_report", "check_report", "fixes"]),
    "final": dict(
        tags=["最後驗收"], plan=["§1", "§1-A", "§2-A", "§4-A", "§4-B?", "§4-C", "§7", "§8-2"], hits=True,
        later=["brief_final", "master", "page"]),
    "chain": dict(
        tags=["機械鏈"], plan=["§3", "§4-B?", "§4-C", "§6"], hits=True, handoff="full",
        later=["brief_chain", "master"]),
    "lessons": dict(
        tags=TAGS, all_entries=True, plan=["§4-B", "§4-C"], runbook=["3."], final_c=True,
        later=["final_report"]),
}

# 「另讀」項目：讀本不收、但範本要求讀的檔，逐項列路徑與是否存在（{cc}＝城市碼小寫）
LATER = {
    "master": ("市級母本全文", "content/{county}/{county}.md"),
    "brief_common": ("寫作派工單・共同段", "@briefs:*-b{batch}-common-{slug}.md"),
    "brief_slug": ("寫作派工單・區段", "@briefs:*-b{batch}-{slug}.md"),
    "brief_check": ("查核派工單", "@briefs:*-b{batch}-check-{slug}.md"),
    "brief_accept": ("fresh 驗收派工單・共同段", "@briefs:*-b{batch}-accept-common.md"),
    "brief_final": ("最後驗收派工單", "@briefs:*-b{batch}-final-acceptance.md"),
    "brief_chain": ("上線機械鏈派工單", "@briefs:*-b{batch}-chain-common.md"),
    "tpl_common": ("範本 district-common（prep 填單用，整份 Read 前先 cp）", "docs/batch-templates/district-common.md"),
    "tpl_writer": ("範本 district-writer", "docs/batch-templates/district-writer.md"),
    "tpl_check": ("範本 district-check", "docs/batch-templates/district-check.md"),
    "briefs_out": ("（prep 產出）三份區派工單存放夾", "@briefs:."),
    "redteam_report": ("紅隊報告", "@ws:geo-kh-reviews/{county}-redteam-b{batch}-{slug}-*.md"),
    "redteam_report?": ("紅隊報告（prep 產出，此時可能尚未存在）", "@ws:geo-kh-reviews/{county}-redteam-b{batch}-{slug}-*.md"),
    "page": ("本頁內容檔", "content/{county}/{slug}.md"),
    "factmap": ("factmap", "@ws:geo-{cc}-b{batch}/{slug}-factmap.txt"),
    "writer_report": ("寫作端回報", "@ws:geo-{cc}-b{batch}/{slug}-writer-report.md"),
    "check_report": ("查核報告", "@ws:geo-{cc}-b{batch}/{slug}-check.md"),
    "fixes": ("修正紀錄", "@ws:geo-{cc}-b{batch}/{slug}-fixes.md"),
    "final_report": ("本批最後驗收報告（C 節）", "@ws:geo-{cc}-b{batch}/final-acceptance.md"),
    "benchmark": ("體例標竿頁（見寫作共同段 §0 第 8 項，頁名由 prep 填，程式無法解析）", None),
    "plan_note": ("本批紅隊報告與 collect／xref 輸出（slots 的主要輸入）", None),
}

HEAD_RE = re.compile(r"^(#{1,6})[ \t]+(.*?)\s*$")
ENTRY_RE = re.compile(r"^\*\*(L\d+)\*\*")
TOMB_RE = re.compile(r"^\*\*L\d+\*\*\s*併入\s*L\d+")
TAGLINE_RE = re.compile(r"^- 關卡：(.+?)\s*$")
INDEX_ROW_RE = re.compile(r"^\|\s*`?([^`|]+?)`?\s*\|\s*(\d+)\s*\|\s*(.+?)\s*\|\s*$")


class InputError(Exception):
    """輸入缺漏——印 ERROR、exit 2、不寫讀本。"""


def read_text(path):
    return Path(path).read_text(encoding="utf-8", newline="")


def nlines(text):
    ls = text.splitlines(keepends=True)
    if ls and not ls[-1].endswith(("\n", "\r")):
        ls[-1] += "\n"
    return ls


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def blen(s):
    return len(s.encode("utf-8"))


def headings(lines):
    """(行號, 層級, 標題)；略過程式碼區塊內的 # 行。"""
    out, fence = [], False
    for i, l in enumerate(lines, 1):
        s = l.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            fence = not fence
            continue
        if fence:
            continue
        m = HEAD_RE.match(l)
        if m:
            out.append((i, len(m.group(1)), m.group(2)))
    return out


def trim_end(lines, a, b):
    while b >= a and not lines[b - 1].strip():
        b -= 1
    return b


def section_range(lines, hs, pred):
    """第一個標題符合 pred 的節：(起, 迄, 標題)；迄＝下一個「同級或更高」標題之前。找不到回 None。"""
    for k, (ln, lv, title) in enumerate(hs):
        if pred(title):
            end = len(lines)
            for ln2, lv2, _ in hs[k + 1:]:
                if lv2 <= lv:
                    end = ln2 - 1
                    break
            return ln, trim_end(lines, ln, end), title
    return None


def plan_pred(tok):
    n = re.escape(tok.lstrip("§"))
    rx = re.compile(r"^§" + n + r"(?![-0-9A-Za-z])")  # §3 不可命中 §3-P
    return lambda t: bool(rx.match(t))


def label_pred(prefix):
    rx = re.compile(r"^" + re.escape(prefix) + r"(?![0-9A-Za-z])")
    return lambda t: bool(rx.match(t))


class Seg:
    """讀本裡的一段：來源檔、行範圍、標籤。內文永遠由原檔行範圍重新切出（不經任何改寫）。"""

    def __init__(self, src, lines, a, b, label, note=""):
        self.src, self.a, self.b, self.label, self.note = src, a, b, label, note
        self.text = "".join(lines[a - 1:b])

    @property
    def bytes(self):
        return blen(self.text)

    def render(self):
        attr = f'src="{self.src}" lines="{self.a}-{self.b}" label="{self.label}" sha256="{sha(self.text)}"'
        return f"<!--spec_pack {attr} -->\n{self.text}<!--/spec_pack-->\n"


class HitSeg:
    """計畫中提到本區名或別名的行，逐行原文，附行號與所屬節名（grep -n 風格）。"""

    def __init__(self, src, lines, picks, label):
        self.src, self.label = src, label
        self.picks = picks  # [(行號, 所屬標題或 None)]
        rows, last = [], object()
        for n, ctx in picks:
            if ctx != last:
                rows.append(f"<!-- in: {ctx or '（檔首）'} -->\n")
                last = ctx
            rows.append(f"{n}: {lines[n - 1].rstrip(chr(10)).rstrip(chr(13))}\n")
        self.text = "".join(rows)
        self.a = self.b = 0

    @property
    def bytes(self):
        return blen(self.text)

    def render(self):
        attr = f'src="{self.src}" hits="{len(self.picks)}" label="{self.label}" sha256="{sha(self.text)}"'
        return f"<!--spec_pack {attr} -->\n{self.text}<!--/spec_pack-->\n"


# ───────────────────────── LESSONS ─────────────────────────

def parse_lessons(text):
    """回傳 dict：lines、entries（依原檔順序）、index（標籤→(宣告條數, 條號清單)）、sections、問題清單。"""
    lines = nlines(text)
    hs = headings(lines)
    problems = []
    # 索引表
    index, idx_range = {}, None
    sec = section_range(lines, hs, lambda t: t.startswith("關卡索引"))
    if not sec:
        problems.append("找不到「關卡索引」節")
    else:
        idx_range = (sec[0], sec[1])
        for i in range(sec[0], sec[1] + 1):
            m = INDEX_ROW_RE.match(lines[i - 1])
            if m and m.group(1) != "關卡":
                ids = [x.strip() for x in m.group(3).split("、") if x.strip()]
                index[m.group(1)] = (int(m.group(2)), ids)
    # 條目：從 **Lnn** 起，到下一條／下一個標題／EOF 止（不以「- 關卡：」收尾）
    heads = [h[0] for h in hs]
    starts = [i for i, l in enumerate(lines, 1) if ENTRY_RE.match(l)]
    entries = []
    for k, s in enumerate(starts):
        nxt = [x for x in heads if x > s]
        limit = min([starts[k + 1] - 1] if k + 1 < len(starts) else [len(lines)])
        if nxt:
            limit = min(limit, nxt[0] - 1)
        e = trim_end(lines, s, limit)
        eid = ENTRY_RE.match(lines[s - 1]).group(1)
        tags, tagline_n = None, 0
        for i in range(s, e + 1):
            m = TAGLINE_RE.match(lines[i - 1])
            if m:
                tagline_n += 1
                tags = [x.strip() for x in m.group(1).split("｜") if x.strip()]
        ent = dict(id=eid, a=s, b=e, tags=tags, tomb=bool(TOMB_RE.match(lines[s - 1])), tagline_n=tagline_n)
        # 所屬 ## 節
        sh = [h for h in hs if h[1] == 2 and h[0] < s]
        ent["section"] = sh[-1] if sh else None
        entries.append(ent)
    # 檢查
    seen = {}
    for e in entries:
        if e["id"] in seen:
            problems.append(f"條號重複：{e['id']}（行 {seen[e['id']]}、{e['a']}）")
        seen[e["id"]] = e["a"]
        if e["tagline_n"] > 1:
            problems.append(f"{e['id']} 有多行「- 關卡：」")
        if e["tags"] is None:
            if not e["tomb"]:
                problems.append(f"{e['id']} 沒有「- 關卡：」行、也不是「併入」墓碑條")
        else:
            bad = [t for t in e["tags"] if t not in TAGS]
            if bad:
                problems.append(f"{e['id']} 的關卡標籤不在七個之內：{bad}")
    by_tag = {t: [e["id"] for e in entries if e["tags"] and t in e["tags"]] for t in TAGS}
    if index:
        miss = [t for t in TAGS if t not in index]
        extra = [t for t in index if t not in TAGS]
        if miss:
            problems.append(f"索引表缺標籤列：{miss}")
        if extra:
            problems.append(f"索引表有七個標籤以外的列：{extra}")
        for t, (n, ids) in index.items():
            if n != len(ids):
                problems.append(f"索引「{t}」宣告 {n} 條，但條號清單有 {len(ids)} 個")
            if len(set(ids)) != len(ids):
                problems.append(f"索引「{t}」條號清單有重複")
            if t in by_tag:
                a, b = set(ids), set(by_tag[t])
                if a != b:
                    problems.append(f"索引「{t}」與各條標籤不一致：只在索引={sorted(a - b)}；只在條目標籤={sorted(b - a)}")
            absent = [i for i in ids if i not in seen]
            if absent:
                problems.append(f"索引「{t}」列了不存在的條號：{absent}")
    return dict(lines=lines, hs=hs, index=index, idx_range=idx_range, entries=entries,
                by_tag=by_tag, problems=problems)


def reconcile_table(P):
    rows = ["| 標籤 | 索引宣告條數 | 索引清單長度 | 條目標籤算出 | 結果 |", "|---|---|---|---|---|"]
    tot_i = tot_e = 0
    for t in TAGS:
        n, ids = P["index"].get(t, (None, []))
        got = len(P["by_tag"][t])
        ok = n is not None and n == len(ids) == got and set(ids) == set(P["by_tag"][t])
        rows.append(f"| {t} | {n} | {len(ids)} | {got} | {'OK' if ok else 'FAIL'} |")
        tot_i += n or 0
        tot_e += got
    ents = P["entries"]
    tagged = [e for e in ents if e["tags"]]
    tombs = [e["id"] for e in ents if e["tags"] is None and e["tomb"]]
    rows.append(f"| 合計（標籤出現次數） | {tot_i} | | {tot_e} | {'OK' if tot_i == tot_e else 'FAIL'} |")
    rows.append("")
    rows.append(f"條目標題共 {len(ents)} 個＝有「- 關卡：」標籤 {len(tagged)} 條＋「併入」墓碑條 {len(tombs)} 條"
                f"（{'、'.join(tombs) or '無'}；規則＝無關卡行且首行為「**Lnn** 併入 Lmm」，不寫死條號）。")
    return "\n".join(rows) + "\n", tot_i, tot_e


def lessons_segments(P, src, tags, everything=False):
    """回傳 (segs, 對帳文字, 條數資訊, 問題清單)。條目照原檔順序；節標題與節前言逐字帶上但不計條數。"""
    lines, ents = P["lines"], P["entries"]
    exp_idx = set()
    for t in tags:
        exp_idx |= set(P["index"].get(t, (0, []))[1])
    exp_tag = set()
    for t in tags:
        exp_tag |= set(P["by_tag"][t])
    if everything:
        pick = [e for e in ents]
        exp_idx = {e["id"] for e in ents}
        exp_tag = set(exp_idx)
    else:
        pick = [e for e in ents if e["id"] in exp_idx]
    problems = list(P["problems"])
    if len(pick) != len(exp_idx):
        problems.append(f"切出 {len(pick)} 條，索引算出 {len(exp_idx)} 條")
    if not everything and len(pick) != len(exp_tag):
        problems.append(f"切出 {len(pick)} 條，條目標籤算出 {len(exp_tag)} 條")
    got = {e["id"] for e in pick}
    if got != exp_idx:
        problems.append(f"條號集合不符：缺 {sorted(exp_idx - got)}；多 {sorted(got - exp_idx)}")
    segs, cur = [], None
    for e in pick:
        sec = e["section"]
        if sec and sec != cur:
            cur = sec
            # 節標題＋節前言（標題到該節第一條之間，逐字；第十節的適用條件與交叉指引在這裡）
            first = min(x["a"] for x in ents if x["section"] == sec)
            b = trim_end(lines, sec[0], first - 1)
            segs.append(Seg(src, lines, sec[0], b, f"節標題：{sec[2][:30]}"))
        segs.append(Seg(src, lines, e["a"], e["b"], e["id"]))
    return segs, problems, len(pick)


# ───────────────────────── 組讀本 ─────────────────────────

def find_one(pattern):
    hits = sorted(glob.glob(os.path.expanduser(pattern)))
    return Path(hits[0]) if hits else None


def default_aliases(name, county_name=""):
    """預設別名＝區名去掉區／鄉／鎮／市；但簡稱等於縣市名簡稱的不收（南投市→「南投」＝南投縣，會讓計畫每一行都算「提到本區」）。"""
    stem = strip_district_suffix(name)
    if len(stem) < 2 or stem == name or (county_name and stem == re.sub(r"[市縣]$", "", county_name)):
        return []
    return [stem]


def county_name_of(root, county):
    """content/<county>/<county>.md frontmatter 的 name（讀不到回空字串）。"""
    p = Path(root) / "content" / county / f"{county}.md"
    if p.is_file():
        m = re.search(r"^name:\s*(\S+)", read_text(p), re.M)
        if m:
            return m.group(1)
    return ""


def build_pack(a, root):
    """回傳 (讀本文字, 摘要 dict)。拋 InputError＝輸入缺漏。"""
    st = STAGES[a.stage]
    docs = root / "docs"
    lessons_path = docs / "LESSONS-towns.md"
    if not lessons_path.is_file():
        raise InputError(f"找不到 {lessons_path}")
    cc = (a.city_code or "").lower()
    briefs = Path(os.path.expanduser(a.briefs)) if a.briefs else None
    if briefs and not briefs.is_dir():
        raise InputError(f"--briefs 不是資料夾：{briefs}")
    if not cc and briefs:
        for f in sorted(briefs.glob("*.md")):
            m = re.match(r"^([a-z]{1,4})-b\d+-", f.name)
            if m:
                cc = m.group(1)
                break
    if not cc:
        cc = CITY_CODES.get(a.county, "").lower()
    name = a.name
    if not name:
        pg = root / "content" / a.county / f"{a.slug}.md"
        if pg.is_file():
            m = re.search(r"^name:\s*(\S+)", read_text(pg), re.M)
            name = m.group(1) if m else None
    plan_path = docs / f"{a.county}-writing-plan.md"
    if (st.get("plan") or st.get("hits")) and not plan_path.is_file():
        raise InputError(f"找不到城市計畫 {plan_path}")
    if st.get("hits") and not name:
        raise InputError("沒有 --name（區名），且 content 內也讀不到——請補 --name 龜山區")
    aliases = [x.strip() for x in (a.aliases or "").split(",") if x.strip()]
    if name and not aliases:
        aliases = default_aliases(name, county_name_of(root, a.county))

    sections = []   # (來源標題, [Seg 或 HitSeg])
    missing = []    # 未納入清單（要讀但沒抽到）
    notes = []      # 刻意不收的東西

    # ── LESSONS ──
    ltext = read_text(lessons_path)
    P = parse_lessons(ltext)
    lsrc = os.path.relpath(lessons_path, root)
    lsegs, lprob, lcount = lessons_segments(P, lsrc, st["tags"], everything=st.get("all_entries", False))
    rec_txt, tot_i, tot_e = reconcile_table(P)
    if tot_i != tot_e:
        lprob.append(f"七標籤合計：索引 {tot_i}、條目標籤 {tot_e}")
    lines = P["lines"]
    pre = []
    rd = next((i for i, l in enumerate(lines, 1) if l.startswith("> **讀法**")), None)
    if rd:
        pre.append(Seg(lsrc, lines, rd, rd, "LESSONS 讀法"))
    else:
        missing.append("LESSONS 檔頭「> **讀法**」行未找到")
    if st.get("all_entries") and P["idx_range"]:
        hdr_end = P["idx_range"][1]
        pre = [Seg(lsrc, lines, 1, trim_end(lines, 1, P["idx_range"][0] - 1), "LESSONS 檔頭"),
               Seg(lsrc, lines, P["idx_range"][0], hdr_end, "LESSONS 關卡索引")]
    sections.append((f"LESSONS（{'、'.join(st['tags']) if not st.get('all_entries') else '全部條目'}）", pre + lsegs))

    # ── 城市計畫 ──
    plan_ranges = []
    if st.get("plan") or st.get("hits"):
        plines = nlines(read_text(plan_path))
        phs = headings(plines)
        psrc = os.path.relpath(plan_path, root)
        got = []
        rxn = None
        if name:
            rxn = re.compile("|".join(re.escape(t) for t in [name] + [x for x in aliases if x != name]))
        for tok in st.get("plan", []):
            filt = tok.endswith("?")
            r = section_range(plines, phs, plan_pred(tok.rstrip("?")))
            if not r:
                missing.append(f"計畫 {tok.rstrip('?')}（{psrc} 找不到標題以「{tok.rstrip('?')}」開頭的節）")
            else:
                got.append((tok, r, filt))
        kept = []
        for tok, (s, e, title), filt in sorted(got, key=lambda x: (x[1][0], -x[1][1])):
            if kept and s >= kept[-1][1][0] and e <= kept[-1][1][1]:
                kept[-1][0].append(tok)   # 含於父節，不重複收
                continue
            kept.append(([tok], (s, e, title), filt))
        psegs = []
        for toks, (s, e, title), filt in kept:
            if filt and rxn:
                # 條目過濾：標題＋「提到本區名／別名、或題名詞見於本區計畫行／本區頁、或〔…〕跨區備忘」的頂層條目（`- ` 起頭，連同縮排續行），逐字；其餘條目只列代號
                items = [i for i in range(s, e + 1) if plines[i - 1].startswith("- ")]
                first = items[0] if items else e + 1
                head_e = trim_end(plines, s, first - 1)
                psegs.append(Seg(psrc, plines, s, head_e, f"{toks[0].rstrip('?')}｜{title[:30]}（節首）"))
                plan_ranges.append((s, head_e))
                dropped = []
                # 「本區語料」＝計畫裡本區名／別名所在的行（節外）＋本區已寫的內容檔；條目的題名詞出現其中＝本區適用
                corpus = "".join(l for n_, l in enumerate(plines, 1) if not (s <= n_ <= e) and rxn.search(l))
                pgf = root / "content" / a.county / f"{a.slug}.md"
                if pgf.is_file():
                    corpus += read_text(pgf)
                for k, i in enumerate(items):
                    j = trim_end(plines, i, (items[k + 1] - 1) if k + 1 < len(items) else e)
                    blk = "".join(plines[i - 1:j])
                    mt = re.search(r"\*\*(.+?)\*\*", plines[i - 1])
                    ttl = re.sub(r"（[^）]*）", "", re.sub(r"^Y\d+\s*", "", mt.group(1))).strip() if mt else ""
                    terms = {ttl, ttl[-2:], ttl[:3] if len(ttl) >= 6 else ""} - {""}
                    if ttl.startswith("〔"):
                        keep = True    # 〔…〕通則／更正／待決＝跨區備忘，一律收
                    else:
                        keep = bool(rxn.search(blk)) or any(t in corpus for t in terms)
                    if keep:
                        psegs.append(Seg(psrc, plines, i, j, f"{toks[0].rstrip('?')}｜條目：{plines[i - 1][2:30].strip()}"))
                        plan_ranges.append((i, j))
                    else:
                        mb = re.search(r"\*\*(.+?)\*\*", plines[i - 1])
                        dropped.append((mb.group(1) if mb else plines[i - 1][2:22]).strip()[:22])
                if dropped:
                    notes.append(f"計畫 {toks[0].rstrip('?')} 只收「提到本區名／別名、題名詞見於本區計畫行或本區頁、〔…〕跨區備忘」的條目；其餘 {len(dropped)} 條未收（想看請讀 {psrc} 第 {s}–{e} 行）：" + "；".join(dropped))
                continue
            lab = "＋".join(t.rstrip("?") for t in toks) + "｜" + title[:40]
            psegs.append(Seg(psrc, plines, s, e, lab, "含 " + "、".join(toks[1:]) if len(toks) > 1 else ""))
            plan_ranges.append((s, e))
        if psegs:
            sections.append(("城市計畫（節）", psegs))
        if st.get("hits") and name:
            terms = [name] + [x for x in aliases if x != name]
            rx = re.compile("|".join(re.escape(t) for t in terms))
            picks, inside = [], 0
            for i, l in enumerate(plines, 1):
                if rx.search(l):
                    if any(s <= i <= e for s, e in plan_ranges):
                        inside += 1
                        continue
                    ctx = None
                    for ln, lv, t in phs:
                        if ln <= i:
                            ctx = "#" * lv + " " + t
                    picks.append((i, ctx))
            cap = a.max_hit_lines
            if len(picks) > cap:
                notes.append(f"計畫提到本區名的行共 {len(picks)} 行（不含已在上列節內的 {inside} 行），只收前 {cap} 行；其餘請 `grep -n '{name}' {psrc}`")
                picks = picks[:cap]
            if picks:
                hit = HitSeg(psrc, plines, picks, f"計畫提到〈{'／'.join(terms)}〉的行（節外）")
                sections.append((f"城市計畫提到本區名的行（節外；節內另有 {inside} 行已在上列節內）", [hit]))
            else:
                notes.append(f"計畫沒有節外的行提到〈{'／'.join(terms)}〉（節內 {inside} 行已在上列節內）")

    # ── writing-brief-template ──
    if st.get("wbt"):
        wp = docs / "writing-brief-template.md"
        if not wp.is_file():
            missing.append(f"{wp} 不存在")
        else:
            wl = nlines(read_text(wp))
            whs = headings(wl)
            wsrc = os.path.relpath(wp, root)
            segs = []
            for tok in st["wbt"]:
                r = section_range(wl, whs, label_pred(tok + "."))
                if r:
                    segs.append(Seg(wsrc, wl, r[0], r[1], f"模板 §{tok}｜{r[2][:30]}"))
                else:
                    missing.append(f"模板 §{tok}（{wsrc} 找不到標題「{tok}.」）")
            if segs:
                sections.append(("writing-brief-template（指定節）", segs))
    # ── 其他全文檔 ──
    for fn in st.get("docs", []):
        p = docs / fn
        if p.is_file():
            l = nlines(read_text(p))
            sections.append((fn + "（全文）", [Seg(os.path.relpath(p, root), l, 1, trim_end(l, 1, len(l)), fn)]))
        else:
            missing.append(f"{p} 不存在")
    # ── HANDOFF ──
    if st.get("handoff"):
        hp = docs / "HANDOFF-towns-expansion.md"
        code = (cc or "").upper()
        if not hp.is_file():
            missing.append(f"{hp} 不存在")
        elif not code:
            missing.append(f"HANDOFF §0-<城市碼>（沒有 --city-code，也推不出 {a.county} 的城市碼）")
        else:
            hl = nlines(read_text(hp))
            hhs = headings(hl)
            r = section_range(hl, hhs, lambda t: re.match(r"^0-" + code + r"[.\s]", t) is not None)
            if r:
                hs_, he_, _t = r
                if st["handoff"] != "full":
                    kids = [(ln, t) for ln, lv, t in hhs if hs_ < ln <= he_ and lv == 3]
                    if kids:
                        for kn, kt in kids:
                            kend = he_
                            for ln2, lv2, _ in hhs:
                                if ln2 > kn and lv2 <= 3:
                                    kend = min(he_, ln2 - 1)
                                    break
                            notes.append(f"HANDOFF §0-{code} 的「{kt[:24]}」子節（{blen(''.join(hl[kn - 1:kend]))} bytes）不收（逐批進度流水帳，要看請讀 {os.path.relpath(hp, root)} 第 {kn}–{kend} 行；chain 關才收全節）")
                        he_ = trim_end(hl, hs_, kids[0][0] - 1)
                sections.append((f"HANDOFF §0-{code}", [Seg(os.path.relpath(hp, root), hl, hs_, he_, f"HANDOFF §0-{code}")]))
            else:
                missing.append(f"HANDOFF §0-{code}（找不到標題）")
    # ── BATCH-RUNBOOK／final-acceptance C 節（lessons 關）──
    if st.get("runbook"):
        rp = docs / "BATCH-RUNBOOK.md"
        if rp.is_file():
            rl = nlines(read_text(rp))
            rhs = headings(rl)
            segs = []
            for tok in st["runbook"]:
                r = section_range(rl, rhs, lambda t, tok=tok: t.startswith(tok))
                if r:
                    segs.append(Seg(os.path.relpath(rp, root), rl, r[0], r[1], f"RUNBOOK｜{r[2][:30]}"))
                else:
                    missing.append(f"BATCH-RUNBOOK 「{tok}」節")
            if segs:
                sections.append(("BATCH-RUNBOOK（指定節）", segs))
        else:
            missing.append(f"{rp} 不存在")
    if st.get("final_c"):
        fp = docs / "batch-templates" / "final-acceptance.md"
        if fp.is_file():
            fl = nlines(read_text(fp))
            r = section_range(fl, headings(fl), label_pred("C."))
            if r:
                sections.append(("final-acceptance 範本 C 節", [Seg(os.path.relpath(fp, root), fl, r[0], r[1], "final-acceptance §C")]))
            else:
                missing.append("final-acceptance 範本 C 節")
        else:
            missing.append(f"{fp} 不存在")
    # ── 範本全文 ──
    if st.get("templates"):
        segs = []
        for t in st["templates"]:
            p = docs / "batch-templates" / f"{t}.md"
            if p.is_file():
                l = nlines(read_text(p))
                segs.append(Seg(os.path.relpath(p, root), l, 1, trim_end(l, 1, len(l)), t))
            else:
                missing.append(f"{p} 不存在")
        if segs:
            sections.append(("批次範本（全文）", segs))
    # ── prep-common（共同段＋本區那一段）──
    if st.get("prepcommon"):
        pcs = []
        if briefs:
            f = find_one(str(briefs / f"*-b{a.batch}-prep-common.md"))
            if f is None and a.batch is None:
                f = find_one(str(briefs / "*-prep-common.md"))
            if f:
                pcs = prepcommon_segments(f, name, root, notes, missing)
            else:
                missing.append(f"prep-common 派工單（{briefs}/*-b{a.batch}-prep-common.md）")
        else:
            missing.append("prep-common 派工單（沒給 --briefs）")
        if pcs:
            sections.append(("prep-common 派工單（共同段＋本區重點中屬於本區的那一段）", pcs))

    # ── 另讀清單 ──
    later = []
    fmt = dict(county=a.county, slug=a.slug, batch=a.batch if a.batch is not None else "*", cc=cc or "??")
    for key in st.get("later", []):
        lab, pat = LATER[key]
        if pat is None:
            later.append((lab, "（無法由程式解析）", None))
            continue
        pat = pat.format(**fmt)
        if pat.startswith("@briefs:"):
            if not briefs:
                later.append((lab, "（沒給 --briefs）", None))
                continue
            full = str(briefs / pat[8:])
        elif pat.startswith("@ws:"):
            full = str(Path(os.path.expanduser(a.ws)) / pat[4:])
        else:
            full = str(root / pat)
        f = find_one(full) if ("*" in full) else (Path(full) if Path(full).exists() else None)
        later.append((lab, str(f) if f is not None else full, f is not None))

    problems = lprob
    status = "OK"
    if missing:
        status = "PARTIAL"
    if problems:
        status = "FAIL"
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    out = []
    out.append(f"# 讀本・{a.stage}・{a.slug}（{name or '—'}）")
    out.append("")
    if problems:
        out.append("> ⚠ **切片失敗，改讀 `docs/LESSONS-towns.md` 全文**（下列 LESSONS 切片與索引對不上，不可當作完整）：")
        for p in problems:
            out.append(f"> - {p}")
        out.append("")
    out.append(f"> 由 `scripts/spec_pack.py` 於 {now} 產生。**每段都包在 `<!--spec_pack …-->` 標記內，內文是原檔指定行範圍的逐字原文**；"
               "標記外只有目錄、對帳表與「未納入清單」。節標題與 LESSONS 各節前言（含適用條件）逐字帶上。")
    out.append(f"> 條目照原檔順序（不是索引的數字序）。`.venv/bin/python3 scripts/spec_pack.py --verify-pack <本檔>` 可逐段回原檔驗證。")
    out.append(f"> 腳本沒列到的，不等於不存在；STATUS 不是 OK 的項目請走附錄 Z 手查。")
    out.append("")
    toc = ["## 目錄", "", "| # | 來源 | 範圍 | bytes |", "|---|---|---|---|"]
    k = 0
    body_parts = []
    total_bytes = 0
    for title, segs in sections:
        body_parts.append(f"\n## 【{title}】\n\n")
        if title.startswith("LESSONS"):
            body_parts.append("### LESSONS 對帳（三方：索引條數欄／索引條號清單／各條標籤）\n\n" + rec_txt + "\n")
            body_parts.append(f"本關切出 {lcount} 條；條目照原檔順序。\n\n")
        for sg in segs:
            k += 1
            rng = f"{sg.a}-{sg.b}" if sg.a else f"{len(sg.picks)} 行"
            toc.append(f"| {k} | {sg.src}｜{sg.label} | {rng} | {sg.bytes} |")
            body_parts.append(sg.render() + "\n")
            total_bytes += sg.bytes
    out += toc
    out.append(f"| | 合計逐字內文 | | {total_bytes} |")
    out.append("")
    out += ["".join(body_parts)]
    out.append("\n## 未納入清單\n")
    out.append("### 範本要求讀、但沒抽到的項目（影響 STATUS）\n")
    out += [f"- {m}" for m in missing] or ["- 無"]
    out.append("\n### 刻意不收的東西\n")
    out += [f"- {n}" for n in notes] or ["- 無"]
    out.append("\n### 另讀（讀本不收，請另行 Read；path 後的 ✓＝存在、✗＝不存在）\n")
    for lab, pth, ex in later:
        out.append(f"- {lab}：`{pth}` {'' if ex is None else ('✓' if ex else '✗')}")
    if not later:
        out.append("- 無")
    out.append("")
    text = "\n".join(out)
    nseg = sum(len(s) for _, s in sections)
    return text, dict(status=status, problems=problems, missing=missing, notes=notes, sections=sections,
                      lcount=lcount, total_bytes=total_bytes, pack_bytes=blen(text), nseg=nseg,
                      tot_i=tot_i, tot_e=tot_e, later=later, P=P, name=name, cc=cc)


def prepcommon_segments(f, name, root, notes, missing):
    l = nlines(read_text(f))
    hs = headings(l)
    src = str(f)
    try:
        src = os.path.relpath(f, root) if str(f).startswith(str(root)) else str(f)
    except ValueError:
        pass
    r = section_range(l, hs, lambda t: t.startswith("本區重點"))
    segs = []
    if not r:
        missing.append(f"{f.name} 找不到「本區重點」節——改整檔收入")
        return [Seg(src, l, 1, trim_end(l, 1, len(l)), "prep-common 全文")]
    s, e, _ = r
    kids = [(ln, lv, t) for ln, lv, t in hs if s < ln <= e and lv >= 3]
    segs.append(Seg(src, l, 1, trim_end(l, 1, s - 1), "共同段（本區重點之前）"))
    first = kids[0][0] if kids else e + 1
    segs.append(Seg(src, l, s, trim_end(l, s, first - 1), "本區重點・節首"))
    own = None
    for k, (ln, lv, t) in enumerate(kids):
        end = e
        for ln2, lv2, _ in kids[k + 1:]:
            if lv2 <= lv:
                end = ln2 - 1
                break
        end = trim_end(l, ln, end)
        if name and (f"〈{name}〉" in t or name in t) and own is None:
            own = (ln, end, t)
            segs.append(Seg(src, l, ln, end, f"本區重點・{t[:30]}"))
        elif lv == min(x[1] for x in kids):
            notes.append(f"prep-common 「{t}」段（{blen(''.join(l[ln - 1:end]))} bytes）是別區的重點，不收")
    if not own:
        missing.append(f"prep-common 「本區重點」下找不到屬於〈{name}〉的段")
    if e < len(l):
        segs.append(Seg(src, l, e + 1, trim_end(l, e + 1, len(l)), "共同段（本區重點之後）"))
    return segs


# ───────────────────────── 驗證 ─────────────────────────

MARK_RE = re.compile(r'<!--spec_pack (.*?) -->\n(.*?)<!--/spec_pack-->\n', re.S)
ATTR_RE = re.compile(r'(\w+)="(.*?)"')


def verify_pack(pack_path, root):
    """回傳 (ok, 逐段報告 list, 段數, 位元組)。每段回原檔：行範圍原樣相同、sha 相同。"""
    text = read_text(pack_path)
    rep, ok, n, nb = [], True, 0, 0
    cache = {}
    for m in MARK_RE.finditer(text):
        at = dict(ATTR_RE.findall(m.group(1)))
        body = m.group(2)
        n += 1
        nb += blen(body)
        src = at.get("src", "")
        sp = Path(src) if os.path.isabs(src) else root / src
        if not sp.is_file():
            rep.append(f"FAIL {at.get('label')}: 原檔不存在 {sp}")
            ok = False
            continue
        if sp not in cache:
            cache[sp] = nlines(read_text(sp))
        sl = cache[sp]
        if "lines" in at:
            a, b = (int(x) for x in at["lines"].split("-"))
            want = "".join(sl[a - 1:b])
        else:
            rows = []
            for ln in body.splitlines(keepends=True):
                if ln.startswith("<!-- in:"):
                    continue
                mm = re.match(r"^(\d+): (.*?)(\r?\n)$", ln, re.S)
                if not mm:
                    rows.append(None)
                    continue
                rows.append(mm.group(1))
            want = ""
            for ln, r in zip([x for x in body.splitlines(keepends=True) if not x.startswith("<!-- in:")], rows):
                if r is None:
                    want = None
                    break
                want += f"{r}: " + sl[int(r) - 1].rstrip("\r\n") + "\n"
            body = "".join(x for x in body.splitlines(keepends=True) if not x.startswith("<!-- in:"))
        if want is None or body != want:
            rep.append(f"FAIL {at.get('label')}: 內文與原檔不同（{src}）")
            ok = False
        elif sha(m.group(2)) != at.get("sha256"):
            rep.append(f"FAIL {at.get('label')}: sha256 不符")
            ok = False
        else:
            rep.append(f"ok   {at.get('label')}")
    if n == 0:
        ok = False
        rep.append("FAIL 讀本內沒有任何 spec_pack 標記段")
    return ok, rep, n, nb


# ───────────────────────── CLI ─────────────────────────

def make_parser():
    ap = argparse.ArgumentParser(description="各關讀本包（逐字切片）；細節見檔頭說明")
    ap.add_argument("--stage", choices=sorted(STAGES))
    ap.add_argument("--county", help="縣市 id，例 taoyuan")
    ap.add_argument("--slug", help="區 slug，例 guishan")
    ap.add_argument("--name", help="區名，例 龜山區（沒給就嘗試讀 content/<county>/<slug>.md 的 name）")
    ap.add_argument("--aliases", help="別名，逗號分隔；預設＝區名去掉區／鄉／鎮／市")
    ap.add_argument("--batch", type=int, help="批號 N")
    ap.add_argument("--briefs", help="該批派工單資料夾（含 <cc>-b<N>-prep-common.md 等）")
    ap.add_argument("--city-code", dest="city_code", help="城市碼，例 ty（預設由 briefs 檔名或縣市推）")
    ap.add_argument("--out", help="讀本輸出檔（單一檔案）")
    ap.add_argument("--max-hit-lines", type=int, default=200, help="計畫「提到本區名的行」上限（預設 200）")
    ap.add_argument("--reconcile", action="store_true", help="只對帳 LESSONS（索引 vs 條目標籤），不寫讀本")
    ap.add_argument("--verify-pack", dest="verify_pack", help="驗證某讀本每一段與原檔逐字相同")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    ap.add_argument("--ws", default=str(WS), help=argparse.SUPPRESS)
    return ap


def main(argv=None):
    ap = make_parser()
    a = ap.parse_args(argv)
    root = Path(a.root)
    if a.selftest:
        return selftest()
    try:
        if a.verify_pack:
            pp = Path(os.path.expanduser(a.verify_pack))
            if not pp.is_file():
                raise InputError(f"找不到讀本 {pp}")
            ok, rep, n, nb = verify_pack(pp, root)
            bad = [r for r in rep if r.startswith("FAIL")]
            for r in bad[:20]:
                print(r)
            print(f"verify-pack: {n} 段、{nb} bytes 內文，{'全部與原檔逐字相同' if ok else str(len(bad)) + ' 段不符'}")
            print(f"STATUS: {'OK' if ok else 'FAIL'}")
            return 0 if ok else 1
        if a.reconcile:
            lp = root / "docs" / "LESSONS-towns.md"
            if not lp.is_file():
                raise InputError(f"找不到 {lp}")
            P = parse_lessons(read_text(lp))
            txt, ti, te = reconcile_table(P)
            print(txt, end="")
            for p in P["problems"]:
                print("PROBLEM:", p)
            ok = not P["problems"] and ti == te
            print(f"STATUS: {'OK' if ok else 'FAIL'}")
            return 0 if ok else 1
        for req in ("stage", "county", "slug", "out"):
            if not getattr(a, req):
                raise InputError(f"缺 --{req}")
        if a.stage != "lessons" and a.batch is None:
            raise InputError("缺 --batch")
        text, info = build_pack(a, root)
    except InputError as e:
        print(f"ERROR: {e}")
        print("STATUS: FAIL（沒有寫讀本）")
        return 2
    out = Path(os.path.expanduser(a.out))
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    st = info["status"]
    print(f"spec_pack stage={a.stage} slug={a.slug} name={info['name']} county={a.county}")
    print(f"讀本：{out}")
    print(f"大小：{info['pack_bytes']} bytes（逐字內文 {info['total_bytes']} bytes；{info['nseg']} 段）")
    for title, segs in info["sections"]:
        print(f"  - {title}：{len(segs)} 段、{sum(s.bytes for s in segs)} bytes")
    P = info["P"]
    print(f"LESSONS：切出 {info['lcount']} 條；七標籤索引合計 {info['tot_i']}／條目標籤合計 {info['tot_e']}")
    for p in info["problems"][:8]:
        print(f"  LESSONS 問題：{p}")
    for m in info["missing"][:10]:
        print(f"  未納入：{m}")
    print(f"STATUS: {st}" + (f"（{len(info['problems'])} 項 LESSONS 問題）" if info["problems"] else "")
          + (f"（{len(info['missing'])} 項未納入）" if info["missing"] and not info["problems"] else ""))
    return {"OK": 0, "PARTIAL": 3, "FAIL": 1}[st]


# ───────────────────────── selftest ─────────────────────────

LESSONS_FIX = """# 教訓清單（fixture）

> **讀法**：「例：」行只是出處。

## 關卡索引

| 關卡 | 條數 | 條號 |
|---|---|---|
| `prep` | 2 | L01、L04 |
| `寫作` | 3 | L01、L02、L05 |
| `查核` | 2 | L02、L03 |
| `fresh` | 1 | L03 |
| `最後驗收` | 1 | L05 |
| `機械鏈` | 1 | L05 |
| `主對話` | 1 | L04 |

## 一、甲

**L01** 第一條　含　全形空白　與結尾空白
- 例：〔批 1〕
- 關卡：prep｜寫作

**L02** 第二條，後面還有
- 關卡：寫作｜查核
- M 項：關卡行之後還有內容。

**L03** 第三條。
- 關卡：查核｜fresh

## 二、乙（有適用條件）

> 本節前言：只在有題材時適用。

**L05** 亂序條（索引是數字序、原檔在 L04 前）。
- 關卡：寫作｜最後驗收｜機械鏈

**L04** 第四條。
- 關卡：主對話｜prep
- 作廢：關卡行後的補充行。

**L06** 併入 L05。
"""

PLAN_FIX = """# 計畫

## §1 總則
總則內容龜山。

### §1-A 深入探討
子節內容。

## §2 逐區主軸表

### §2-A 跨區大題
2A 內容

### §2-B 區主軸
| 龜山區 | 主軸（桃園大圳灌區） |

## §3 批次分組
3 內容（只有龜山）

## §3-P 模型分派
3P 不該被 §3 收進來

## §4 口徑
### §4-B 逐題
題前說明
- **Y1 桃仔園**：龜山區 FILTER_KEEP_NAME。
  續行 FILTER_CONT
- **Y2 河運**：FILTER_DROP 與本區無關。
- **Y3 桃園大圳**：FILTER_KEEP_TOPIC（題名詞在本區計畫行）。
- **〔跨區備忘〕**：FILTER_KEEP_NOTE。

## §7 來源
7 內容

## §9 紅隊
```
## 假標題在程式碼區塊內
```
9 內容：龜山區
"""

WBT_FIX = """# 模板

## A. 篇幅
A 內容

## B. 文風
B 內容

## E. 說書稿與撞題

### E-0. 新制
E0 內容

### E-1. 舊制
E1 內容（不該被收）

## F. 事實
F 內容
"""

PREP_FIX = """# prep 共同段
共同段內容

## 範本與工具指標
指標內容

## 本區重點（計畫節）
節首說明

#### 〈新屋區〉的重點
新屋專屬 XINWU_ONLY

#### 〈龜山區〉的重點
龜山專屬 GUISHAN_ONLY

## 回報
回報內容
"""


def _w(p, s):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf-8", newline="")


def _mk(tmp):
    root = Path(tmp) / "repo"
    d = root / "docs"
    _w(d / "LESSONS-towns.md", LESSONS_FIX)
    _w(d / "demo-writing-plan.md", PLAN_FIX)
    _w(d / "writing-brief-template.md", WBT_FIX)
    _w(d / "CONTENT-SPEC.md", "# 規格\n內容\n")
    _w(d / "HANDOFF-towns-expansion.md", "# H\n\n## 0-DM. 示範批\n內容 DM\n\n### 進度斷點\nHANDOFF_LOG 流水帳\n\n## 0-XX. 別市\n別市內容\n")
    for t in ("district-common", "district-writer", "district-check", "final-acceptance"):
        _w(d / "batch-templates" / f"{t}.md", f"# {t}\n\n## C. 新增教訓\nC 內容\n")
    _w(d / "BATCH-RUNBOOK.md", "# R\n\n## 3. 步驟\n步驟內容\n\n## 4. 其他\n其他\n")
    b = Path(tmp) / "briefs"
    _w(b / "dm-b1-prep-common.md", PREP_FIX)
    return root, b


def _run(root, b, tmp, stage, extra=()):
    out = Path(tmp) / f"pack-{stage}.md"
    argv = ["--stage", stage, "--county", "demo", "--slug", "guishan", "--name", "龜山區", "--batch", "1",
            "--briefs", str(b), "--out", str(out), "--root", str(root), "--ws", str(Path(tmp) / "ws"), *extra]
    return main(argv), out


def selftest():
    import io
    import contextlib
    fails = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)
    check(CITY_CODES.get("nantou") == "NT", "CITY_CODES 要有南投 NT")
    check(default_aliases("南投市", "南投縣") == [] and default_aliases("埔里鎮", "南投縣") == ["埔里"]
          and default_aliases("龜山區", "桃園市") == ["龜山"], "預設別名不收等於縣市簡稱的")

    def quiet(fn, *a, **k):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            r = fn(*a, **k)
        return r, buf.getvalue()

    with tempfile.TemporaryDirectory() as tmp:
        root, b = _mk(tmp)
        # 1. 各關：writer 3 條（L01、L02、L05），順序照原檔（L01、L02、L05），不是索引序之外的
        code, out = quiet(_run, root, b, tmp, "writer")[0]
        txt = out.read_text(encoding="utf-8")
        check(code in (0, 3), f"writer exit={code}")
        ids = re.findall(r'label="(L\d+)"', txt)
        check(ids == ["L01", "L02", "L05"], f"writer 條號 {ids}")
        check("§3-P" not in "".join(re.findall(r'label="([^"]*)"', txt)) and "3P 不該被" not in txt, "§3 誤收 §3-P")
        check("E1 內容（不該被收）" not in txt and "E0 內容" in txt, "E-0 切到 E-1 之前")
        check("假標題在程式碼區塊內" in txt, "程式碼區塊內的 # 行被當標題")
        check("本節前言：只在有題材時適用" in txt, "節前言沒帶上")
        ok, rep, n, nb = verify_pack(out, root)
        check(ok and n > 5, f"verify-pack writer：{rep[:3]}")
        # 2. prep：L04 在 L05 之後（原檔順序）；prep-common 只留本區
        (code, out), _ = quiet(_run, root, b, tmp, "prep")
        txt = out.read_text(encoding="utf-8")
        ids = re.findall(r'label="(L\d+)"', txt)
        check(ids == ["L01", "L04"], f"prep 條號 {ids}")
        check("GUISHAN_ONLY" in txt and "XINWU_ONLY" not in txt, "prep-common 本區過濾")
        check("內容 DM" in txt and "別市內容" not in txt, "HANDOFF §0-DM 只收該市")
        check("HANDOFF_LOG" not in txt and "進度斷點" in txt, "非 chain 關 HANDOFF 應只收子節之前，並在未收清單點名")
        ok, rep, n, nb = verify_pack(out, root)
        check(ok, f"verify-pack prep：{rep[:3]}")
        # 3. lessons：全部 6 個標題（含墓碑）
        (code, out), _ = quiet(_run, root, b, tmp, "lessons")
        ids = re.findall(r'label="(L\d+)"', out.read_text(encoding="utf-8"))
        check(ids == ["L01", "L02", "L03", "L05", "L04", "L06"], f"lessons 條號 {ids}")
        # 3b. check 關：§4-B 條目過濾（點名收、題名詞收、〔…〕備忘收、其餘不收、續行跟著）
        (code, out2), _ = quiet(_run, root, b, tmp, "check")
        t2 = out2.read_text(encoding="utf-8")
        check(all(k in t2 for k in ("FILTER_KEEP_NAME", "FILTER_CONT", "FILTER_KEEP_TOPIC", "FILTER_KEEP_NOTE")) and "FILTER_DROP" not in t2,
              "§4-B 條目過濾結果不符")
        check("Y2 河運" in t2.split("## 未納入清單")[-1], "被濾掉的條目沒列在未納入清單")
        ok, rep, n, nb = verify_pack(out2, root)
        check(ok, f"verify-pack check：{rep[:3]}")
        # 3c. chain 關：HANDOFF 收全節
        (code, out3), _ = quiet(_run, root, b, tmp, "chain")
        check("HANDOFF_LOG" in out3.read_text(encoding="utf-8"), "chain 關 HANDOFF 應收全節")
        # 4. 竄改讀本 → verify 要抓到
        pk = Path(tmp) / "pack-tamper.md"
        pk.write_text(txt.replace("新屋", "新X", 1).replace("內容 DM", "內容 DX"), encoding="utf-8")
        ok, rep, n, nb = verify_pack(pk, root)
        check(not ok, "竄改讀本沒被 verify-pack 抓到")
        # 5. 改壞索引一格（條數欄）→ FAIL＋退路句＋exit 1
        lp = root / "docs" / "LESSONS-towns.md"
        orig = lp.read_text(encoding="utf-8")
        lp.write_text(orig.replace("| `寫作` | 3 |", "| `寫作` | 4 |"), encoding="utf-8")
        (code, out), o = quiet(_run, root, b, tmp, "writer")
        check(code == 1, f"改壞條數欄 exit={code}")
        check("改讀 `docs/LESSONS-towns.md` 全文" in out.read_text(encoding="utf-8"), "退路句沒寫")
        check("STATUS: FAIL" in o, "stdout 沒有 STATUS: FAIL")
        # 6. 索引清單少一個條號（條數欄同步改，仍與標籤不一致）→ FAIL
        lp.write_text(orig.replace("| `寫作` | 3 | L01、L02、L05 |", "| `寫作` | 2 | L01、L02 |"), encoding="utf-8")
        (code, out), _ = quiet(_run, root, b, tmp, "writer")
        check(code == 1, f"索引少一條 exit={code}")
        # 7. 條目標籤少一個（索引沒改）→ FAIL
        lp.write_text(orig.replace("- 關卡：寫作｜查核\n", "- 關卡：查核\n"), encoding="utf-8")
        (code, out), _ = quiet(_run, root, b, tmp, "writer")
        check(code == 1, f"條目標籤被拿掉 exit={code}")
        # 8. 標籤七個以外 → FAIL
        lp.write_text(orig.replace("- 關卡：查核｜fresh", "- 關卡：查核｜亂標"), encoding="utf-8")
        (code, out), _ = quiet(_run, root, b, tmp, "check")
        check(code == 1, f"未知標籤 exit={code}")
        lp.write_text(orig, encoding="utf-8")
        # 9. 缺 LESSONS → exit 2；缺 briefs 夾 → exit 2；缺 --name 且推不出 → exit 2
        lp.unlink()
        (code, _), o = quiet(_run, root, b, tmp, "writer")
        check(code == 2 and "ERROR" in o, f"缺 LESSONS exit={code}")
        lp.write_text(orig, encoding="utf-8")
        (code, _), _ = quiet(_run, root, Path(tmp) / "nope", tmp, "prep")
        check(code == 2, f"缺 briefs exit={code}")
        r, _ = quiet(main, ["--stage", "fresh", "--county", "demo", "--slug", "x", "--batch", "1",
                            "--out", str(Path(tmp) / "x.md"), "--root", str(root)])
        check(r == 2, f"缺 --name exit={r}")
        # 10. 缺計畫節 → PARTIAL（exit 3），讀本仍寫出並列在未納入
        pl = root / "docs" / "demo-writing-plan.md"
        pl.write_text(PLAN_FIX.replace("## §7 來源\n7 內容\n", ""), encoding="utf-8")
        (code, out), _ = quiet(_run, root, b, tmp, "check")
        check(code == 3 and "計畫 §7" in out.read_text(encoding="utf-8"), f"缺 §7 exit={code}")
        # 11. --reconcile
        r, o = quiet(main, ["--reconcile", "--root", str(root)])
        check(r == 0 and "STATUS: OK" in o, f"reconcile exit={r}")
        # 12. stdout ≤60 行
        (code, out), o = quiet(_run, root, b, tmp, "writer")
        check(len(o.splitlines()) <= 60, "stdout 超過 60 行")
    for f in fails:
        print("SELFTEST FAIL:", f)
    print(f"selftest: {'FAIL ' + str(len(fails)) + ' 項' if fails else 'OK'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
