#!/usr/bin/env python3
"""派工單機械填寫——範本槽位代換（geo-pipeline-diet-spec §3-2 實作順序 4、§3-3）。

存在的理由：批次產線每批的派工單是「範本＋agent 手填」，prep 龜山自寫 fill-briefs.py 再用 25 次
inline python 修（spec §2-7）。批號、縣市 id、城市碼、區名、slug、頁面 id、檔名、累計完成數、
已上線／尚未上線區名單……這些槽位可以從 batch.yaml 與 docs/<縣市>-sources.yaml 直接導出，
不必花模型步數。**只做機械填寫**；需要判斷的槽位原樣保留 `【填：…】`（所以既有的
`grep -c '【填'` 閘與 brief_lint 照樣擋得住）、列在摘要與 fill/*.todo.yaml，等模型階段補。腳本不編內容。

    .venv/bin/python3 scripts/fill_brief.py --batch <work>/batch.yaml --template district-common --slug guishan
    .venv/bin/python3 scripts/fill_brief.py --batch <work>/batch.yaml --template district --slug guishan   # 三份區單
    .venv/bin/python3 scripts/fill_brief.py --batch <work>/batch.yaml --template batch                      # 四份批級單
    .venv/bin/python3 scripts/fill_brief.py --audit          # 白名單 vs 現行範本對帳（範本改版後跑）
    .venv/bin/python3 scripts/fill_brief.py --selftest

檔案約定（<work>＝batch.yaml 所在夾；都可用參數蓋掉）：
  <work>/slots/<範本>[-<slug>].yaml   模型填的槽值檔（鍵＝槽內文字全文，或「全文#k」＝第 k 次出現）
  <work>/briefs/<cc>-b<N>-….md       填好的派工單（檔名＝批次檔名慣例，見 TEMPLATES）
  <work>/fill/<範本>[-<slug>].json   報告：每個槽怎麼來的、未填清單（含範本行號）
  <work>/fill/<範本>[-<slug>].todo.yaml  未填槽的骨架（值 null）；模型補完存成 slots/….yaml 後重跑

槽值檔語意（YAML 一層 mapping）：
  "槽內文字": "要填的字"          填入（全部出現處）；值為空字串＝只刪掉這個槽、不留字
  "槽內文字#2": "…"              只填第 2 次出現（同名槽不等於同值，個別出現處優先於全部出現處）
  "槽內文字": "<<DELETE_LINE>>"   整行刪掉（範本「沒有就刪此列／此行」的表格列、單行條目用）
  值 null／沒寫＝沒填，原樣保留。槽值檔鍵對不到任何槽＝槽名對不上＝exit 1、不寫檔（附近似槽名）。
  槽值檔的值蓋過機械值（模型明確要改才改）；值內含 `【填` 視為錯誤（會再製造殘留）。

batch.yaml（本批設定；run_batch.py 與 brief_lint.py 共用，欄位全部在此定義）：
  county: taoyuan            縣市 id（content/、docs/…-writing-plan.md、towns_status.py 參數）
  city_code: ty              城市碼（工作夾 geo-<城市碼>-…、派工單檔名前綴）≠ 縣市 id
  city_name: 桃園            城市名（標題「桃園批 5」）
  city_full: 桃園市          市名全稱
  total_districts: 13
  batch: 5
  date: "2026-12-04"         填單日；不讀系統時鐘（輸出要可重現）
  districts: [xinwu, guishan]        本批區 slug（順序＝批內順序）
  done_batches:              本批之前已上線；每批一項，區用 slug
    - {batch: 1, districts: [taoyuan-district, daxi]}
  pending_batches:           尚未上線（不含本批）
    - {batch: 6, districts: [pingzhen, guanyin]}
  culture_bureau: 桃園市政府文化局
  page_ids: {taoyuan-district: taoyuan-taoyuan}   slug→頁面 id 的例外；其餘＝<縣市 id>-<slug>
  sources: docs/taoyuan-sources.yaml  預設 docs/<county>-sources.yaml（區名、區公所網域、人口資料集）
  slot_defaults: {"槽內文字": "值"}    本批固定的槽值（機械值之後、槽值檔之前的層）
  lint: …                    見 brief_lint.py 檔頭

退出碼：0＝全填完（STATUS OK；輸出若有表格裸【填】另列 REVIEW，不改退出碼）｜1＝槽名對不上或值有誤（STATUS FAIL，不寫檔）
        4＝目標檔已存在且其【填】數少於這次將寫出的（下游已就地補過）→ 拒絕覆寫、不寫檔；確定要蓋掉加 --force
        2＝輸入缺漏／參數錯（不寫檔）｜3＝已寫檔、但還有未填的槽（STATUS PARTIAL；清單在摘要與 fill/*.todo.yaml）
不等人輸入、不連網、無逾時問題。
"""
import argparse
import difflib
import json
import re
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TPL_DIR = ROOT / "docs" / "batch-templates"
DELETE_LINE = "<<DELETE_LINE>>"
# 範本第 3 行的固定標記（整行；填單時程式看這個字串刪行，不看行號、不看內容）。字串本身不得含「【填」。
# brief_lint 也 import 這個常數。手動填單規則見 docs/BATCH-RUNBOOK.md「手動流程（備援）」。
TEMPLATE_MARK = "<!--TEMPLATE-ONLY-->"
# 槽名以此結尾＝選填備註槽：沒有 yaml／batch 預設值就解成空字串（只刪槽、不留字、不算未填）。
OPTIONAL_SUFFIX = "（選填）"

# 範本名 → (類型, 輸出檔名；{cc}＝城市碼)
TEMPLATES = {
    "prep-common": ("batch", "{cc}-b{N}-prep-common.md"),
    "accept-common": ("batch", "{cc}-b{N}-accept-common.md"),
    "chain-common": ("batch", "{cc}-b{N}-chain-common.md"),
    "final-acceptance": ("batch", "{cc}-b{N}-final-acceptance.md"),
    "district-common": ("district", "{cc}-b{N}-common-{slug}.md"),
    "district-writer": ("district", "{cc}-b{N}-{slug}.md"),
    "district-check": ("district", "{cc}-b{N}-check-{slug}.md"),
}
GROUPS = {"district": [k for k, v in TEMPLATES.items() if v[0] == "district"],
          "batch": [k for k, v in TEMPLATES.items() if v[0] == "batch"]}
GROUPS["all"] = GROUPS["batch"] + GROUPS["district"]


# ---------------------------------------------------------------- 槽位掃描

class SlotError(Exception):
    pass


def scan_slots(line):
    """回傳 [(start, end, inner)]；括號配對（槽內可巢狀 `【…】`，如「R<n>【寫作前改】」）。
    槽不得跨行：到行尾還沒配上 → SlotError。"""
    out, i, key = [], 0, "【填："
    while True:
        s = line.find(key, i)
        if s < 0:
            return out
        j, depth = s + len(key), 1
        while j < len(line) and depth:
            c = line[j]
            if c == "【":
                depth += 1
            elif c == "】":
                depth -= 1
            j += 1
        if depth:
            raise SlotError(f"槽未在同一行收尾：{line[s:s + 40]}")
        out.append((s, j, line[s + len(key):j - 1]))
        i = j


# ---------------------------------------------------------------- 批次設定

def _need(cfg, key):
    if key not in cfg or cfg[key] in (None, ""):
        raise ValueError(f"batch.yaml 缺 {key}")
    return cfg[key]


class Batch:
    """batch.yaml ＋ sources.yaml 導出的全部機械值。"""

    def __init__(self, path, sources_path=None, root=ROOT):
        self.path = Path(path)
        cfg = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        if not isinstance(cfg, dict):
            raise ValueError("batch.yaml 不是 mapping")
        self.cfg = cfg
        self.county = str(_need(cfg, "county"))
        self.cc = str(_need(cfg, "city_code"))
        self.city_name = str(_need(cfg, "city_name"))
        self.city_full = str(_need(cfg, "city_full"))
        self.total = int(_need(cfg, "total_districts"))
        self.N = int(_need(cfg, "batch"))
        self.date = str(_need(cfg, "date"))
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.date):
            raise ValueError(f"batch.yaml date 要 YYYY-MM-DD：{self.date}")
        self.slugs = [str(x) for x in _need(cfg, "districts")]
        self.done = [(int(b["batch"]), [str(s) for s in b["districts"]]) for b in (cfg.get("done_batches") or [])]
        self.pending = [(int(b["batch"]), [str(s) for s in b["districts"]]) for b in (cfg.get("pending_batches") or [])]
        self.bureau = cfg.get("culture_bureau")
        self.page_ids = {str(k): str(v) for k, v in (cfg.get("page_ids") or {}).items()}
        self.defaults = {str(k): str(v) for k, v in (cfg.get("slot_defaults") or {}).items()}
        sp = sources_path or cfg.get("sources") or f"docs/{self.county}-sources.yaml"
        sp = Path(sp)
        if not sp.is_absolute():
            sp = Path(root) / sp
        if not sp.is_file():
            raise FileNotFoundError(f"sources.yaml 不在：{sp}")
        self.sources = yaml.safe_load(sp.read_text(encoding="utf-8")) or {}
        self.dists = self.sources.get("districts") or {}
        for s in self.slugs + [s for _, ss in self.done + self.pending for s in ss]:
            if s not in self.dists or not self.dists[s].get("name"):
                raise ValueError(f"sources.yaml 沒有區 {s}（或缺 name）")
        self.done_before = sum(len(ss) for _, ss in self.done)
        self.done_after = int(cfg["done_after"]) if cfg.get("done_after") else self.done_before + len(self.slugs)

    def name(self, slug):
        return self.dists[slug]["name"]

    def pid(self, slug):
        return self.page_ids.get(slug) or f"{self.county}-{slug}"

    def host(self, slug):
        return self.dists[slug].get("office_host")

    # ---- 區名單的排版：已上線一律「批 N（A・B）」一種（2026-12-05 起不再有「批 N A・B（共 N 區）」那種）
    def online_b(self, with_count=False):   # 批 1（桃園區・大溪區）、批 2（…）
        if not self.done:
            return None
        t = "、".join(f"批 {b}（" + "・".join(self.name(s) for s in ss) + "）" for b, ss in self.done)
        return t + (f"共 {self.done_before} 區" if with_count else "")

    def pending_list(self):      # 〈平鎮區〉〈觀音區〉（批 6）、…
        if not self.pending:
            return None
        return "、".join("".join(f"〈{self.name(s)}〉" for s in ss) + f"（批 {b}）" for b, ss in self.pending)


# ---------------------------------------------------------------- 機械槽白名單
# 規則：只收「能從 batch.yaml／sources.yaml 直接導出」且批 5 人工填法對該槽（同範本）單一值的槽。
# 其餘一律留給模型。每個解析器回傳字串，或 None＝這個情境下做不了（照未填處理，並記原因）。
# ctx＝dict(B=Batch, tpl=範本名, kind=batch|district, slug=本行所屬區或 None, before=槽前同行文字, nd=本批區數)

PER_DISTRICT = set()     # 需要「某一區」才有值的槽名（批級單 nd>1 時走表格列複製或留空）
MECH = {}


def mech(*names, per_district=False):
    def deco(fn):
        for n in names:
            MECH[n] = fn
            if per_district:
                PER_DISTRICT.add(n)
        return fn
    return deco


def _ye(ctx):
    """年底：一律「2025-12（114 年底）」一種格式（2026-12-05 起；之前依範本名有 ym／roc／both 三種）。"""
    y = str(ctx["B"].sources.get("area", {}).get("year_end") or "")
    m = re.fullmatch(r"(\d{4})-(\d{2})", y)
    if not m:
        return None
    return f"{y}（{int(m.group(1)) - 1911} 年底）"


def _own_first(ctx):
    B = ctx["B"]
    order = list(B.slugs)
    if ctx["kind"] == "district" and ctx["slug"] in order:
        order.remove(ctx["slug"])
        order.insert(0, ctx["slug"])
    return order


def _pop(ctx):
    return ctx["B"].sources.get("population") or {}


def _names_dot(ctx):
    return "・".join(ctx["B"].name(x) for x in ctx["B"].slugs)


MECH_SIMPLE = {
    "批號": lambda c: str(c["B"].N),
    "縣市 id，例 taoyuan": lambda c: c["B"].county,
    "城市碼，例 ty": lambda c: c["B"].cc,
    "城市代號，例 TY": lambda c: c["B"].cc.upper(),
    "城市名": lambda c: c["B"].city_name,
    "市名全稱": lambda c: c["B"].city_full,
    "市名": lambda c: c["B"].city_full,
    "該市總區數": lambda c: str(c["B"].total),
    # 「N區」「N區中的名次」這類會被照抄進頁面的單位字：市（含直轄市）＝區；縣＝鄉鎮市（南投縣 13 鄉鎮市）
    "該市總區數與單位": lambda c: str(c["B"].total) + ("鄉鎮市" if c["B"].city_full.endswith("縣") else "區"),
    "累計完成數": lambda c: str(c["B"].done_after),
    "日期": lambda c: c["B"].date,
    "YYYYMMDD": lambda c: c["B"].date.replace("-", ""),
    "頁數": lambda c: str(c["nd"]),
    "城市寫作計畫路徑，例 docs/taoyuan-writing-plan.md": lambda c: f"docs/{c['B'].county}-writing-plan.md",
    "城市寫作計畫路徑": lambda c: f"docs/{c['B'].county}-writing-plan.md",
    "母本檔名": lambda c: c["B"].cfg.get("master_file") or c["B"].county,
    "市級母本檔名": lambda c: c["B"].cfg.get("master_file") or c["B"].county,
    "地方文化局名": lambda c: c["B"].bureau,
    "年底": _ye,
    "月份": lambda c: str(_pop(c).get("month") or "") or None,
    "人口資料月份": lambda c: str(_pop(c).get("month") or "") or None,
    "YYYY-MM": lambda c: str(_pop(c).get("month") or "") or None,
    "機關與資料集名稱": lambda c: _pop(c).get("label"),
    "CSV 網址": lambda c: _pop(c).get("csv_url"),
    "已上線各區名": lambda c: "、".join(c["B"].name(x) for _, ss in c["B"].done for x in ss) or None,
    "已上線批次與區名": lambda c: c["B"].online_b(),
    "已上線批次與區名、累計區數": lambda c: c["B"].online_b(with_count=True),
    "單區／兩區平行": lambda c: "單區" if c["nd"] == 1 else "兩區平行",
    # 批次句裡「區名＋單區／平行」的四種寫法（各範本措辭不同；值照批 5 人工填法：名單用「・」、模式字樣依措辭）
    "區名；兩區批寫「平行」": lambda c: _names_dot(c) + ("；平行" if c["nd"] > 1 else ""),
    "區名；單區寫「單區」、兩區批寫「平行」": lambda c: _names_dot(c) + ("；單區" if c["nd"] == 1 else "；平行"),
    "區名；單區批寫「單區」、兩區批寫「兩區平行」": lambda c: "單區" if c["nd"] == 1 else "兩區平行",
    "本批區名；單區批寫「單區」、兩區批寫「兩區平行」": lambda c: _names_dot(c) + ("，單區" if c["nd"] == 1 else "，兩區平行"),
    "單區 1 支／兩區各 1 支": lambda c: "單區 1 支" if c["nd"] == 1 else "兩區各 1 支",
    "本批新 id 清單": lambda c: "、".join(f"`{c['B'].pid(s)}`" for s in c["B"].slugs),
    "新 id 清單": lambda c: "、".join(f"`{c['B'].pid(s)}`" for s in c["B"].slugs),
    "本批新 id 夾清單": lambda c: "、".join(f"`{c['B'].pid(s)}`" for s in c["B"].slugs),
    "人口來源機關與月份（YYYY-MM，全市各頁月份鎖死，批與批之間不換月）": lambda c: (lambda lab, mo: f"{re.split('[（(]', lab)[0]}，{mo}" if lab and mo else None)(str(_pop(c).get("label") or ""), str(_pop(c).get("month") or "")),
}
for _k, _f in MECH_SIMPLE.items():
    MECH[_k] = _f


def _pending(ctx):
    B = ctx["B"]
    base = B.pending_list()
    if base is None:
        return None
    if ctx["kind"] == "district" and ctx["nd"] > 1:   # 區單：同批另一區也不得另見（批 5 查核單人工寫法）
        others = [s for s in B.slugs if s != ctx["slug"]]
        return "".join(f"〈{B.name(s)}〉" for s in others) + "（同批）、" + base
    return base


MECH["尚未上線區名單"] = _pending


def _dataset_url(ctx):
    m = re.search(r"資料集\s*(\d+)", str(_pop(ctx).get("label") or ""))
    return f"https://data.gov.tw/dataset/{m.group(1)}" if m else None


MECH["data.gov.tw 資料集網址"] = _dataset_url


def _host_suffix(h):
    """office_host → 共同後綴（去掉開頭 www. 與第一段）。後綴不足三段（如 gov.tw）＝各公所各有自己的網域，回 None。
    桃園 www.guishan.tycg.gov.tw → tycg.gov.tw；縣內各鄉鎮各自 www.<x>.gov.tw 的 → None（不憑空寫成 *.gov.tw）。"""
    labels = (h or "").split(".")
    if labels and labels[0] == "www":
        labels = labels[1:]
    suf = labels[1:]
    return ".".join(suf) if len(suf) >= 3 else None


def _domain(ctx):
    h = ctx["B"].host(ctx["slug"]) if ctx["slug"] else None
    if not h:
        host_list = [ctx["B"].host(s) for s in ctx["B"].slugs]
        h = host_list[0] if host_list and all(host_list) else None
        if h and len({_host_suffix(x) for x in host_list}) != 1:
            return None
    suf = _host_suffix(h)
    return f"`*.{suf}`" if suf else None


MECH["區公所網域，例 `*.<市政府網域>`"] = _domain

# ---- 每區槽（per_district）；ctx["slug"] 為 None 時回 None（批級單且 nd>1 又不在表格列內）
MECH["slug"] = lambda c: c["slug"]
MECH["id"] = lambda c: c["B"].pid(c["slug"]) if c["slug"] else None
MECH["區名"] = lambda c: c["B"].name(c["slug"]) if c["slug"] else None
MECH["區名全稱"] = MECH["區名"]
MECH["行政區類別，區／鄉／鎮／市"] = lambda c: (lambda n: n[-1] if n and n[-1] in "區鄉鎮市" else None)(c["B"].name(c["slug"])) if c["slug"] else None   # frontmatter type＝區名最後一字（南投起：鄉、鎮、市）
MECH["每區一列"] = MECH["區名"]
MECH["區名（兩區批兩列）"] = MECH["區名"]
MECH["區公所網址"] = lambda c: c["B"].host(c["slug"]) if c["slug"] else None
MECH["區公所網址（城市計畫 §1）"] = MECH["區公所網址"]
MECH["區公所網域"] = MECH["區公所網址"]
MECH["b<批號>-<slug>"] = lambda c: f"b{c['B'].N}-{c['slug']}" if c["slug"] else None
for _n in ("slug", "id", "區名", "區名全稱", "行政區類別，區／鄉／鎮／市", "每區一列", "區名（兩區批兩列）", "區公所網址", "區公所網址（城市計畫 §1）",
           "區公所網域", "b<批號>-<slug>"):
    PER_DISTRICT.add(_n)


def _fname_list(pattern):
    def f(ctx):
        B = ctx["B"]
        slugs = [ctx["slug"]] if ctx["slug"] else B.slugs if ctx["kind"] == "batch" else []
        if not slugs:
            return None
        names = [pattern.format(cc=B.cc, N=B.N, slug=s) for s in slugs]
        return ("`、`" if ctx["before"].count("`") % 2 else "、").join(names)   # 在行內反引號裡＝每個檔名各自包反引號
    return f


MECH["區段派工單檔名"] = _fname_list("{cc}-b{N}-{slug}.md")
MECH["本批區段派工單檔名"] = MECH["區段派工單檔名"]
MECH["寫作共同段檔名"] = _fname_list("{cc}-b{N}-common-{slug}.md")


def _redteam(ctx):
    B = ctx["B"]
    if not ctx["slug"]:
        return None
    return f"~/MyWork/_workspace/geo-kh-reviews/{B.county}-redteam-b{B.N}-{ctx['slug']}-{B.date.replace('-', '')}.md"


MECH["紅隊報告路徑"] = _redteam
PER_DISTRICT.add("紅隊報告路徑")


def _names_desc(ctx):
    B = ctx["B"]
    desc = "單區" if ctx["nd"] == 1 else "兩區平行"
    if ctx["kind"] == "district":
        return desc
    return "・".join(B.name(s) for s in B.slugs) + "，" + desc


for _n in ("區名；單區批寫「單區」、兩區批寫「兩區平行」", "本批區名；單區批寫「單區」、兩區批寫「兩區平行」"):
    MECH[_n] = _names_desc


def _batch_names(ctx):          # 本批區名清單（區單：本區排第一）；已上線各區另有槽「已上線各區名」，不再共用槽名
    return "、".join(ctx["B"].name(x) for x in _own_first(ctx))


MECH["本批區名清單"] = _batch_names
# 「第一區」「第二區」一律光名字、不加〈〉（只有 `_pending` 的「尚未上線」名單才加〈〉）
MECH["第一區"] = lambda c: c["B"].name(c["B"].slugs[0]) if c["nd"] >= 2 else None
MECH["第二區"] = lambda c: c["B"].name(c["B"].slugs[1]) if c["nd"] >= 2 else None
_BIMODAL = re.compile(r"^單區批?寫「(.*)」[；、]兩區批寫「(.*)」$", re.S)


def resolve_mech(inner, ctx):
    """回傳 (值或 None, 來源標籤)。"""
    if inner in MECH:
        v = MECH[inner](ctx)
        return (str(v), "mech") if v not in (None, "") else (None, "mech-unavailable")
    m = _BIMODAL.match(inner)
    if m:
        return (m.group(1) if ctx["nd"] == 1 else m.group(2)), "mech-bimodal"
    if inner.endswith(OPTIONAL_SUFFIX):
        return "", "mech-optional"
    return None, "judgment"


# ---------------------------------------------------------------- 主流程

def expand_rows(lines, B, kind, slug):
    """批級單、本批多區：含「每區」槽的表格列依區複製；回傳 [(行文, 該行所屬區 slug 或 None, 範本行號)]。"""
    out = []
    for n, ln in enumerate(lines, 1):
        if kind == "district":
            out.append((ln, slug, n))
            continue
        if len(B.slugs) == 1:
            out.append((ln, B.slugs[0], n))
            continue
        slots = [s[2] for s in scan_slots(ln)]
        if ln.lstrip().startswith("|") and any(s in PER_DISTRICT for s in slots):
            for sl in B.slugs:
                out.append((ln, sl, n))
        else:
            out.append((ln, None, n))
    return out


def fill_one(B, tpl_name, slug, slots_yaml, tpl_dir):
    """回傳 dict(text, entries, unknown, bad, nd)；不寫檔。"""
    kind = TEMPLATES[tpl_name][0]
    path = Path(tpl_dir) / f"{tpl_name}.md"
    if not path.is_file():
        raise FileNotFoundError(f"範本不在：{path}")
    raw = path.read_text(encoding="utf-8").split("\n")
    # 刪範本標記行（看內容、不看行號；該行的槽不算槽）
    dropped = [i for i, l in enumerate(raw) if l.strip() == TEMPLATE_MARK]
    lines = [l for i, l in enumerate(raw) if i not in dropped]
    offs = [i + 1 for i in range(len(raw)) if i not in dropped]      # 範本行號
    rows = expand_rows(lines, B, kind, slug)
    rows = [(t, s, offs[n - 1]) for (t, s, n) in rows]
    # 先掃出現次數（同名槽第 k 次，整份展開後計）
    seen, occ_total = {}, {}
    scanned = []
    for t, s, ln in rows:
        sl = scan_slots(t)
        scanned.append(sl)
        for _, _, inner in sl:
            occ_total[inner] = occ_total.get(inner, 0) + 1
    valid_keys = set(occ_total) | {f"{k}#{i}" for k, n in occ_total.items() for i in range(1, n + 1)}
    unknown = sorted(k for k in slots_yaml if k not in valid_keys)
    bad = []
    nd = len(B.slugs)
    entries, out_lines = [], []
    for (t, s, ln), sl in zip(rows, scanned):
        res, pos, delete = [], 0, False
        for st, en, inner in sl:
            seen[inner] = seen.get(inner, 0) + 1
            k = seen[inner]
            ctx = dict(B=B, tpl=tpl_name, kind=kind, slug=s, before=t[:st], nd=nd)
            src, val = None, None
            keyk = f"{inner}#{k}"
            if keyk in slots_yaml and slots_yaml[keyk] is not None:
                val, src = slots_yaml[keyk], "yaml#k"
            elif inner in slots_yaml and slots_yaml[inner] is not None:
                val, src = slots_yaml[inner], "yaml"
            elif inner in B.defaults:
                val, src = B.defaults[inner], "batch.slot_defaults"
            else:
                val, src = resolve_mech(inner, ctx)
            if val is not None and not isinstance(val, (str, int, float)):
                bad.append(f"槽值必須是字串：{inner[:40]}（{type(val).__name__}）")
                val = None
            if val is not None:
                val = str(val)
                if "【填" in val:
                    bad.append(f"槽值含「【填」：{inner[:40]}")
                    val = None
            ent = dict(text=inner, occ=k, of=occ_total[inner], tpl_line=ln, source=src, filled=val is not None)
            if val is None and src == "mech-unavailable":
                ent["reason"] = "本情境無法機械導出（每區槽出現在多區批的批級單、缺 batch.yaml 欄位或前文認不出）"
            entries.append(ent)
            res.append((st, en, val))
            if val == DELETE_LINE:
                delete = True
        if delete:
            continue
        new, last = [], 0
        for st, en, val in res:
            new.append(t[last:st])
            new.append(val if val is not None else t[st:en])
            last = en
        new.append(t[last:])
        out_lines.append("".join(new))
    return dict(text="\n".join(out_lines), entries=entries, unknown=unknown, bad=bad, dropped=len(dropped))


def slot_key(e):
    return e["text"] if e["of"] == 1 else f"{e['text']}#{e['occ']}"


def load_slots(path):
    if not path or not Path(path).is_file():
        return {}
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if d is None:
        return {}
    if not isinstance(d, dict):
        raise ValueError(f"槽值檔不是 mapping：{path}")
    return {str(k): v for k, v in d.items()}


def bare_table_cells(text):
    """輸出裡「表格格內的裸【填】」（`|` 包夾、沒有槽名，fill_brief 不處理）。
    回傳 [(輸出行號, 欄名, 格內文字)]；欄名取同一張表第一列（表頭）對應欄，找不到給「?」。"""
    out, head = [], None
    for i, ln in enumerate(text.split("\n"), 1):
        st = ln.strip()
        if not st.startswith("|"):
            head = None
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", st)[1:-1]] if st.endswith("|") else [c.strip() for c in re.split(r"(?<!\\)\|", st)[1:]]
        if head is None:
            head = cells
        for j, c in enumerate(cells):
            if re.search(r"【填(?!：)", c):
                out.append((i, head[j] if j < len(head) else "?", c[:30]))
    return out


def size_limit(B, out_name, work_cfg=None):
    """體積上限 bytes；同源 brief_lint.SIZE_KB／role_of／batch.yaml lint.size_kb、lint.kb。回傳 (role, limit_bytes 或 None)。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import brief_lint as bl          # 延遲 import：brief_lint 檔頭 import 本檔，頂層互 import 會循環
    role, _ = bl.role_of(out_name, B.cc, B.N)
    cfg = B.cfg.get("lint") or {}
    kb = int(cfg.get("kb") or 1000)
    sizes = {**bl.SIZE_KB, **(cfg.get("size_kb") or {})}
    return role, (sizes[role] * kb if role in sizes else None)


def write_atomic(p, s):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(s, encoding="utf-8")
    tmp.replace(p)


def todo_yaml(tpl_name, slug, unfilled):
    L = [f"# 未填槽骨架（{tpl_name}{'/' + slug if slug else ''}）。把 null 換成字串；補完存成 slots/{tpl_name}{'-' + slug if slug else ''}.yaml 再重跑 fill_brief。",
         "# 空字串＝只刪槽；\"<<DELETE_LINE>>\"＝整行刪；null／不寫＝沒填。鍵不可改。"]
    for e in unfilled:
        L.append(f"# 範本 L{e['tpl_line']}" + (f"（{e['reason']}）" if e.get("reason") else ""))
        L.append(f"{json.dumps(slot_key(e), ensure_ascii=False)}: null")
    return "\n".join(L) + "\n"


def run_template(a, B, tpl_name, slug):
    work = Path(a.work)
    name = f"{tpl_name}-{slug}" if TEMPLATES[tpl_name][0] == "district" else tpl_name
    sp = a.slots if a.slots and len(a._tpls) == 1 else work / "slots" / f"{name}.yaml"
    slots = load_slots(sp)
    r = fill_one(B, tpl_name, slug, slots, a.templates)
    r["name"], r["slots_file"] = name, str(sp)
    r["tpl"], r["slug"] = tpl_name, (slug if TEMPLATES[tpl_name][0] == "district" else None)
    r["out"] = Path(a.out_dir) / TEMPLATES[tpl_name][1].format(cc=B.cc, N=B.N, slug=slug)
    return r


def make_parser():
    ap = argparse.ArgumentParser(description="派工單機械填寫（槽位代換）；細節見檔頭說明")
    ap.add_argument("--batch", help="batch.yaml 路徑")
    ap.add_argument("--template", help="範本名（逗號分隔）或 district｜batch｜all；範本在 docs/batch-templates/")
    ap.add_argument("--slug", help="區 slug（區單必填；批級單可省）")
    ap.add_argument("--slots", help="槽值檔（只在單一範本時有效）；預設 <work>/slots/<範本>[-<slug>].yaml")
    ap.add_argument("--work", help="工作夾；預設＝batch.yaml 所在夾")
    ap.add_argument("--out-dir", dest="out_dir", help="派工單輸出夾；預設 <work>/briefs")
    ap.add_argument("--templates", default=str(TPL_DIR), help="範本夾；預設 docs/batch-templates")
    ap.add_argument("--sources", help="sources.yaml；預設 batch.yaml 的 sources 或 docs/<county>-sources.yaml")
    ap.add_argument("--force", action="store_true", help="目標輸出檔已存在且其【填】數少於這次將寫出的（下游已就地補過）時，預設拒絕覆寫；加此旗才覆寫")
    ap.add_argument("--audit", action="store_true", help="白名單槽名 vs 範本對帳（不填單）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    return ap


def audit(tpl_dir):
    found = set()
    for t in TEMPLATES:
        p = Path(tpl_dir) / f"{t}.md"
        if not p.is_file():
            print(f"ERROR 範本不在：{p}")
            return 2
        for ln in p.read_text(encoding="utf-8").split("\n"):
            if ln.strip() == TEMPLATE_MARK:
                continue
            for _, _, inner in scan_slots(ln):
                found.add(inner)
    stale = sorted(k for k in MECH if k not in found)
    for t in TEMPLATES:
        ls = (Path(tpl_dir) / f"{t}.md").read_text(encoding="utf-8").split("\n")
        if sum(1 for l in ls if l.strip() == TEMPLATE_MARK) != 1 or "【填" in TEMPLATE_MARK:
            print(f"  範本標記行不是恰好 1 行：{t}")
            stale.append(f"{t}:TEMPLATE_MARK")
    bimodal = sum(1 for f in found if _BIMODAL.match(f))
    print(f"audit: 範本槽名 {len(found)} 種；白名單 {len(MECH)} 條；單雙區二選一槽 {bimodal} 種")
    for k in stale:
        print(f"  白名單找不到槽名（範本改版？）：{k}")
    print(f"STATUS: {'FAIL' if stale else 'OK'}")
    return 1 if stale else 0


def main(argv=None):
    a = make_parser().parse_args(argv)
    if a.selftest:
        return selftest()
    if a.audit:
        return audit(a.templates)
    if not a.batch or not a.template:
        print("ERROR 需要 --batch 與 --template（或 --audit／--selftest）")
        return 2
    bp = Path(a.batch)
    if not bp.is_file():
        print(f"ERROR batch.yaml 不在：{bp}")
        return 2
    a.work = a.work or str(bp.resolve().parent)
    a.out_dir = a.out_dir or str(Path(a.work) / "briefs")
    try:
        B = Batch(bp, a.sources, a.root)
    except (ValueError, FileNotFoundError, yaml.YAMLError) as e:
        print(f"ERROR {e}")
        return 2
    tpls = []
    for t in a.template.split(","):
        tpls += GROUPS.get(t.strip(), [t.strip()])
    bad = [t for t in tpls if t not in TEMPLATES]
    if bad:
        print(f"ERROR 未知範本：{bad}；可用：{sorted(TEMPLATES)}＋district／batch／all")
        return 2
    a._tpls = tpls
    if any(TEMPLATES[t][0] == "district" for t in tpls):
        if not a.slug:
            print("ERROR 區單範本需要 --slug")
            return 2
        if a.slug not in B.slugs:
            print(f"ERROR --slug {a.slug} 不在本批 districts {B.slugs}")
            return 2
    for t in tpls:
        if not (Path(a.templates) / f"{t}.md").is_file():
            print(f"ERROR 範本不在：{Path(a.templates) / (t + '.md')}")
            return 2
    results, worst, n_bare = [], 0, 0
    try:
        for t in tpls:
            results.append(run_template(a, B, t, a.slug))
    except (ValueError, FileNotFoundError, SlotError, yaml.YAMLError) as e:
        print(f"ERROR {e}")
        return 2
    # 先全部驗完才寫檔：任一範本槽名對不上＝整次不寫
    fail = [r for r in results if r["unknown"] or r["bad"]]
    lines = []
    for r in results:
        es = r["entries"]
        n_opt = sum(1 for e in es if e["filled"] and e["source"] == "mech-optional")
        n_mech = sum(1 for e in es if e["filled"] and e["source"].startswith("mech")) - n_opt
        n_yaml = sum(1 for e in es if e["filled"] and e["source"].startswith("yaml"))
        n_def = sum(1 for e in es if e["filled"] and e["source"] == "batch.slot_defaults")
        unfilled = [e for e in es if not e["filled"]]
        r["unfilled"] = unfilled
        lines.append(f"[{r['name']}] 槽 {len(es)}：機械 {n_mech}、選填留空 {n_opt}、batch 預設 {n_def}、槽值檔 {n_yaml}、未填 {len(unfilled)}")
        if r["unknown"]:
            for k in r["unknown"]:
                near = difflib.get_close_matches(k, [slot_key(e) for e in es], n=1, cutoff=0.6)
                lines.append(f"  槽名對不上：{k[:60]}" + (f"（近似：{near[0][:60]}）" if near else ""))
        for m in r["bad"]:
            lines.append(f"  值有誤：{m}")
    if fail:
        lines.append("STATUS: FAIL（槽名對不上或值有誤；沒有寫任何檔）")
        print("\n".join(lines))
        return 1
    if not a.force:
        refuse = []
        for r in results:
            if r["out"].is_file():
                old_n = r["out"].read_text(encoding="utf-8").count("【填")
                new_n = r["text"].count("【填")
                if old_n < new_n:
                    refuse.append((r, old_n, new_n))
        if refuse:
            for r, o, n in refuse:
                lines.append(f"拒絕覆寫：{r['out']} 現有【填 {o} 處、這次將寫出 {n} 處（下游已就地補過；覆寫會蓋回）")
            lines.append("STATUS: REFUSED（沒有寫任何檔；確定要蓋掉就加 --force）")
            print("\n".join(lines))
            return 4
    for r in results:
        write_atomic(r["out"], r["text"])
        fdir = Path(a.work) / "fill"
        rep = dict(template=r["name"], out=str(r["out"]), slots_file=r["slots_file"],
                   total=len(r["entries"]), unfilled=[dict(key=slot_key(e), text=e["text"], occurrence=e["occ"], tpl_line=e["tpl_line"], reason=e.get("reason")) for e in r["unfilled"]],
                   slots=[dict(text=e["text"], occurrence=e["occ"], tpl_line=e["tpl_line"], source=e["source"]) for e in r["entries"]])
        write_atomic(fdir / f"{r['name']}.json", json.dumps(rep, ensure_ascii=False, indent=1))
        todo = fdir / f"{r['name']}.todo.yaml"
        if r["unfilled"]:
            write_atomic(todo, todo_yaml(r["tpl"], r["slug"], r["unfilled"]))
        elif todo.exists():
            todo.unlink()
        n = len(r["unfilled"])
        bare = bare_table_cells(r["text"])
        n_bare += len(bare)
        lines.append(f"OUT={r['out']} ({len(r['text'].encode('utf-8')):,} bytes；刪範本行 {r['dropped']}；殘留 `【填` {r['text'].count('【填')} 處)")
        nb = len(r["text"].encode("utf-8"))
        try:
            role, lim = size_limit(B, Path(r["out"]).name)
        except Exception as e:                                   # 量不出上限不擋填單
            role, lim = None, None
            lines.append(f"  體積：（量不出上限：{e}）")
        if lim:
            lines.append(f"  體積：{nb:,} bytes；{role} 上限 {lim:,}，剩餘 {lim - nb:,} bytes" + ("（已超限！）" if nb > lim else ""))
        else:
            lines.append(f"  體積：{nb:,} bytes（此檔角色 {role} 無體積上限）")
        if bare:
            lines.append(f"  REVIEW 表格裸【填】 {len(bare)} 格（fill_brief 不處理；就地補後別重跑，重跑需 --force）：")
            for ln_no, col, txt in bare[:8]:
                lines.append(f"    輸出 L{ln_no} 欄「{col}」：{txt}")
            if len(bare) > 8:
                lines.append(f"    …餘 {len(bare) - 8} 格")
        lines.append(f"REPORT={fdir / (r['name'] + '.json')}" + (f"  TODO={todo}" if n else ""))
        if n:
            worst = 3
            lines.append(f"  還有 {n} 個槽沒填（留給模型階段；原樣保留 `【填：…】`）：")
            for e in r["unfilled"][:12]:
                lines.append(f"    L{e['tpl_line']} {e['text'][:46]}" + ("…" if len(e['text']) > 46 else "") + (f" #{e['occ']}" if e["of"] > 1 else ""))
            if n > 12:
                lines.append(f"    …餘 {n - 12} 項見 REPORT／TODO")
    lines.append("STATUS: " + ("PARTIAL（有未填槽）" if worst == 3 else "OK") + (f"；REVIEW 表格裸【填】共 {n_bare} 格" if n_bare else ""))
    if len(lines) > 60:
        lines = lines[:58] + ["…（輸出超過 60 行，其餘見各 REPORT）", lines[-1]]
    print("\n".join(lines))
    return worst


# ---------------------------------------------------------------- selftest

_SRC = """county: demo
city_name: 示範
plan: docs/demo-writing-plan.md
population: {label: "示範市民政局（政府資料開放平臺資料集 777）", month: "2026-10", csv_url: "https://x/y.csv"}
area: {label: x, year_end: "2025-12"}
districts:
  aa: {name: 甲區, office_host: www.aa.demo.gov.tw}
  bb: {name: 乙區, office_host: www.bb.demo.gov.tw}
  cc: {name: 丙區, office_host: www.cc.demo.gov.tw}
  dd: {name: 丁區, office_host: www.dd.demo.gov.tw}
"""
_BATCH = """county: demo
city_code: dm
city_name: 示範
city_full: 示範市
total_districts: 4
batch: 2
date: "2026-01-02"
districts: [bb, cc]
done_batches: [{batch: 1, districts: [aa]}]
pending_batches: [{batch: 3, districts: [dd]}]
culture_bureau: 示範市文化局
sources: SRC
"""
_T_DIST = """用途：區單
給誰：Opus
<!--TEMPLATE-ONLY-->
# 【填：城市名】批 【填：批號】 派工單・【填：區名】（【填：日期】；本批【填：單區／兩區平行】）
這是【填：市名全稱】【填：該市總區數】區的第【填：批號】批（【填：本批區名清單】）；【填：已上線批次與區名】已上線。
已上線各區別處：本市已上線各區頁（【填：已上線各區名】）。
slug `【填：slug】`、id `【填：id】`、網域 【填：區公所網域，例 `*.<市政府網域>`】。年底 【填：年底】。備註【填：人口月份備註（選填）】。
兩區：【填：第一區】與【填：第二區】。
R 清單：【填：R 清單逐條「R<n>【寫作前改】或【上線時回填】＋一行處理」】
同名槽兩次：【填：N】；第二次：【填：N】。
單雙：【填：單區批寫「A 單」、兩區批寫「B 雙」】
刪列：| 【填：沒有就刪此列】 |
尚未：【填：尚未上線區名單】
"""
_T_BATCH = """用途：批級
<!--TEMPLATE-ONLY-->
| 區 | slug | id |
|---|---|---|
| 【填：區名（兩區批兩列）】 | `【填：slug】` | `【填：id】` |
批 【填：批號】；檔 `【填：區段派工單檔名】`。
單槽跨區：【填：id】
"""


def selftest():
    import io
    import contextlib
    fails = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)

    def quiet(argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            r = main(argv)
        return r, buf.getvalue()

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        work = tmp / "work"
        tpl = tmp / "tpl"
        work.mkdir()
        tpl.mkdir()
        (tmp / "src.yaml").write_text(_SRC, encoding="utf-8")
        (work / "batch.yaml").write_text(_BATCH.replace("SRC", str(tmp / "src.yaml")), encoding="utf-8")
        (tpl / "district-common.md").write_text(_T_DIST, encoding="utf-8")
        (tpl / "prep-common.md").write_text(_T_BATCH, encoding="utf-8")
        base = ["--batch", str(work / "batch.yaml"), "--templates", str(tpl)]
        outp = work / "briefs" / "dm-b2-common-bb.md"

        # 1. 無槽值檔：寫檔、exit 3；第 3 行（這是範本）被刪；機械槽填好；判斷槽原樣
        code, o = quiet(base + ["--template", "district-common", "--slug", "bb"])
        check(code == 3, f"無槽值檔應 exit 3，得 {code}")
        t = outp.read_text(encoding="utf-8") if outp.exists() else ""
        check("TEMPLATE-ONLY" not in t, "第 3 行（標記行）沒刪")
        check(t.startswith("用途：區單\n給誰：Opus\n# 示範批 2 派工單・乙區（2026-01-02；本批兩區平行）"), "標題機械槽沒填對：" + t[:80])
        check("這是示範市4區的第2批（乙區、丙區）；批 1（甲區）已上線。" in t, "批次句（本批區名清單 own-first／已上線批次與區名）不對：" + t.split("\n")[2])
        check("本市已上線各區頁（甲區）" in t, "已上線各區名沒機械填：" + t.split("\n")[3])
        check("slug `bb`、id `demo-bb`、網域 `*.demo.gov.tw`。年底 2025-12（114 年底）。備註。" in t, "slug／id／網域／年底／選填備註：" + t.split("\n")[4])
        check("兩區：乙區與丙區。" in t, "第一區／第二區要光名字（無〈〉）：" + t.split("\n")[5])
        check("R 清單：【填：R 清單逐條「R<n>【寫作前改】或【上線時回填】＋一行處理」】" in t, "巢狀槽沒整個保留")
        check("單雙：B 雙" in t, "單雙區二選一沒選對")
        check("〈丙區〉（同批）、〈丁區〉（批 3）" in t, "區單尚未名單要加同批另一區：" + t.split("尚未：")[1])
        check("【填：N】；第二次：【填：N】" in t, "N 不該被機械填")
        check("未填" in o and "STATUS: PARTIAL" in o, "摘要沒列未填／PARTIAL")
        check(o.count("\n") <= 60, "stdout 超過 60 行")
        todo = work / "fill" / "district-common-bb.todo.yaml"
        td = yaml.safe_load(todo.read_text(encoding="utf-8")) if todo.exists() else {}
        check("N#1" in td and "N#2" in td and not any("備註" in k for k in td), f"todo 骨架鍵（選填備註不該在內）：{list(td)[:6]}")
        check(all(v is None for v in td.values()), "todo 值要是 null")

        # 2. 槽值檔：#k 個別、全部出現處、空字串、DELETE_LINE → 全填完 exit 0；不含 `【填`
        (work / "slots").mkdir()
        # 巢狀槽的鍵＝槽內文字（含內層【】），要與範本一致
        sl = {"N#1": "第一個", "N#2": "第二個", "已上線各區名": "丙區、丁區、戊區",
              "R 清單逐條「R<n>【寫作前改】或【上線時回填】＋一行處理」": "無",
              "沒有就刪此列": "<<DELETE_LINE>>"}
        (work / "slots" / "district-common-bb.yaml").write_text(yaml.safe_dump(sl, allow_unicode=True), encoding="utf-8")
        code, o = quiet(base + ["--template", "district-common", "--slug", "bb"])
        t = outp.read_text(encoding="utf-8")
        check(code == 0, f"全填完應 exit 0，得 {code}\n{o}")
        check("【填" not in t, "還有殘留 【填")
        check("同名槽兩次：第一個；第二次：第二個。" in t, "N#1／N#2 個別填")
        check("刪列" not in t, "DELETE_LINE 沒整行刪")
        check("本市已上線各區頁（丙區、丁區、戊區）" in t and "第2批（乙區、丙區）" in t, "槽值檔要能覆蓋機械槽（已上線各區名）、且不波及本批區名清單")
        check(not (work / "fill" / "district-common-bb.todo.yaml").exists(), "全填完 todo 要清掉")

        # 3. 槽名對不上 → exit 1、不寫檔（先刪舊輸出）
        outp.unlink()
        (work / "slots" / "district-common-bb.yaml").write_text(yaml.safe_dump({"N#9": "x", "不存在的槽": "y"}, allow_unicode=True), encoding="utf-8")
        code, o = quiet(base + ["--template", "district-common", "--slug", "bb"])
        check(code == 1 and not outp.exists() and "槽名對不上" in o and "STATUS: FAIL" in o, f"未知鍵應 exit 1 且不寫檔：{code}")
        # 3b. 值含 【填 → exit 1
        (work / "slots" / "district-common-bb.yaml").write_text(yaml.safe_dump({"N#1": "還要 【填：x】"}, allow_unicode=True), encoding="utf-8")
        code, o = quiet(base + ["--template", "district-common", "--slug", "bb"])
        check(code == 1 and not outp.exists(), f"值含【填 應 exit 1：{code}")
        (work / "slots" / "district-common-bb.yaml").unlink()

        # 4. 輸入缺漏 → exit 2、不寫檔
        for argv, why in ((["--batch", str(work / "nope.yaml"), "--template", "district-common", "--slug", "bb"], "batch.yaml 不在"),
                          (base + ["--template", "district-common"], "區單缺 --slug"),
                          (base + ["--template", "district-common", "--slug", "zz"], "slug 不在本批"),
                          (base + ["--template", "nope", "--slug", "bb"], "未知範本"),
                          (["--batch", str(work / "batch.yaml"), "--templates", str(tmp / "empty"), "--template", "prep-common"], "範本夾缺檔")):
            code, o = quiet(argv)
            check(code == 2, f"{why} 應 exit 2，得 {code}")
        check(not (work / "briefs" / "dm-b2-check-bb.md").exists(), "exit 2 不該寫檔")

        # 5. 批級單、兩區：表格列依區複製；跨區單槽 id 不機械填；檔名清單用 `、` 串
        code, o = quiet(base + ["--template", "prep-common"])
        t = (work / "briefs" / "dm-b2-prep-common.md").read_text(encoding="utf-8")
        check(code == 3, f"批級單 exit {code}")
        check("| 乙區 | `bb` | `demo-bb` |" in t and "| 丙區 | `cc` | `demo-cc` |" in t, "表格列沒依區複製")
        check("`dm-b2-bb.md`、`dm-b2-cc.md`" in t, "檔名清單：" + [l for l in t.split("\n") if "批 2；檔" in l][0])
        check("單槽跨區：【填：id】" in t, "多區批級單的非表格 id 槽不該亂填")

        # 6. 單區批：批級單不複製、per-district 槽直接填
        b1 = _BATCH.replace("districts: [bb, cc]", "districts: [bb]").replace("SRC", str(tmp / "src.yaml"))
        (work / "b1.yaml").write_text(b1, encoding="utf-8")
        code, o = quiet(["--batch", str(work / "b1.yaml"), "--templates", str(tpl), "--template", "prep-common", "--out-dir", str(work / "o1")])
        t = (work / "o1" / "dm-b2-prep-common.md").read_text(encoding="utf-8")
        check(code == 0 and "單槽跨區：demo-bb" in t and t.count("乙區") == 1, f"單區批 exit {code}")

        # 7. 巢狀／跨行槽掃描
        check([x[2] for x in scan_slots("a【填：x【y】z】b【填：q】")] == ["x【y】z", "q"], "巢狀槽掃描")
        try:
            scan_slots("a【填：沒收尾")
            check(False, "跨行槽應丟 SlotError")
        except SlotError:
            pass
        # 7b. 網域後綴：桃園式 www.<x>.tycg.gov.tw → tycg.gov.tw；縣內各鄉鎮各自 www.<x>.gov.tw → None（不寫成 *.gov.tw）
        check(_host_suffix("www.guishan.tycg.gov.tw") == "tycg.gov.tw" and _host_suffix("puli.nantou.gov.tw") == "nantou.gov.tw"
              and _host_suffix("www.caotun.gov.tw") is None and _host_suffix("") is None, "網域後綴 _host_suffix")
        # 7c. 「N區／N鄉鎮市」單位：市＝區、縣＝鄉鎮市
        _mk = lambda full: {"B": type("B", (), {"total": 13, "city_full": full})()}
        check(MECH["該市總區數與單位"](_mk("桃園市")) == "13區" and MECH["該市總區數與單位"](_mk("南投縣")) == "13鄉鎮市", "該市總區數與單位")
        # 8. audit：白名單有、範本沒有 → FAIL
        code, o = quiet(["--audit", "--templates", str(tpl)])
        check(code == 2, f"audit 缺範本應 exit 2：{code}")
        # 9. 表格裸【填】→ REVIEW 與欄名、行號；體積行；防蓋回（exit 4）／--force
        (tpl / "district-check.md").write_text("用途：查核\n# 標題 【填：區名（兩區批兩列）】\n| 項目 | 字數 | 備註 |\n|---|---|---|\n| 自然 | 約 900 | 【填】 |\n| 人文 | 【填】 | x |\n\n- 條目：【填】\n", encoding="utf-8")
        chk = work / "briefs" / "dm-b2-check-bb.md"
        code, o = quiet(base + ["--template", "district-check", "--slug", "bb"])
        check("REVIEW 表格裸【填】 2 格" in o and "L5 欄「備註」" in o and "L6 欄「字數」" in o, "裸【填】沒列欄名／行號：" + o)
        check("剩餘 " in o and "bytes" in o, "沒印體積／剩餘 bytes：" + o)
        n0 = chk.read_text(encoding="utf-8").count("【填")
        chk.write_text(chk.read_text(encoding="utf-8").replace("| 約 900 | 【填】 |", "| 約 900 | 已補 |"), encoding="utf-8")
        code, o = quiet(base + ["--template", "district-check", "--slug", "bb"])
        check(code == 4 and "STATUS: REFUSED" in o and "已補" in chk.read_text(encoding="utf-8"), f"下游補過應拒絕覆寫 exit 4：{code}")
        code, o = quiet(base + ["--template", "district-check", "--slug", "bb", "--force"])
        check(code != 4 and "已補" not in chk.read_text(encoding="utf-8") and chk.read_text(encoding="utf-8").count("【填") == n0, f"--force 應覆寫：{code}")
        # 9b. 剩餘 bytes 同源 brief_lint：區段（writer）上限 30KB；common 55KB
        _B = Batch(work / "batch.yaml", None, str(ROOT))
        check(size_limit(_B, "dm-b2-common-bb.md") == ("common", 55000) and size_limit(_B, "dm-b2-bb.md") == ("writer", 30000)
              and size_limit(_B, "dm-b2-check-bb.md") == ("check", 28000) and size_limit(_B, "dm-b2-prep-common.md")[1] is None, "size_limit 與 brief_lint 常數不同源")
    for f in fails:
        print("SELFTEST FAIL:", f)
    print(f"selftest: {'FAIL ' + str(len(fails)) + ' 項' if fails else 'OK'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
