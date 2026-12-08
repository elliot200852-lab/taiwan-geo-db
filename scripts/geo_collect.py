#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
geo_collect.py — 「認識台灣」一手資料蒐集包（geo-pipeline-diet-spec §3-1 第 1 項）

存在的理由：批次產線每區每關的 agent 都在手寫同一批 curl／python（BOCH 13 表、人口與面積、
區公所頁、Commons 候選），每支 150–650 步。這支把「蒐集與比對」一次跑完、原文落檔，
stdout 只印 ≤60 行摘要；判斷（讀原文、判讀主張）仍留給 agent。

用法（用 taiwan-geo-db/.venv/bin/python3，不新增套件）：
    .venv/bin/python3 scripts/geo_collect.py --county taoyuan --slug guishan --name 龜山區 \\
        --stage prep --out ~/MyWork/_workspace/geo-ty-b5/collect
    .venv/bin/python3 scripts/geo_collect.py --selftest

  --out      collect 根夾；腳本自建 <out>/<slug>/<stage>-<YYYYMMDD-HHMM>/ 並在 stdout 第 2 行印 OUTDIR: <路徑>（冒號；run_batch 兩種寫法都收）
             （各關各自一個夾；同一 <out>/<slug>/ 底下其他關的 boch-raw/ 是 BOCH 受阻時的備援副本）
  --stage    prep|writer|check|fresh|final。只影響輸出夾名與 BOCH 備援規則：
             check／fresh／final 落到備援副本＝「未獨立覆核」、BOCH 記 PARTIAL（不算已查證）。
  --sources  預設 docs/<county>-sources.yaml
             districts.<slug>.office_pages：整數＝桃園式 CMS `cp.aspx?n=N`；「/path?x=1」或完整 https 網址＝原樣抓（鄉鎮市公所 CMS 各異）。
             districts.<slug>.office_blocked："<原因>"＝已知公所站擋爬蟲（WAF 403／302 迴圈要 cookie／SSL 失敗）：不打、office 記 BLOCKED（附原因），不算失敗。
             population.format: xls（預設 csv）＝內政部戶政司月報 m0s8 一類 xls：xls_url、sheet、xls_cols（欄序號：district、households、pop、male、female）；里、鄰數查無＝None。
             districts.<slug>.en：英文區名（Commons 搜尋詞＝「<en> <縣市 id 首字大寫>」，如 Puli Township Nantou）。
  --skip / --only  以逗號分項：boch,pop,office,kw,commons,contact（例 --skip commons）
  --deadline 整支腳本牆鐘上限秒數（預設 1500）；超過的項目標 FAIL 並繼續收尾，不卡住
  --cache-from  額外的 BOCH 備援夾（含 boch-raw/ 的上層夾），可重複
  --commons-wait-single / --commons-wait-total  Commons 吃到 429 時願意等的秒數上限（單次 900／累計 1800；等完從同一請求接著做，超過才放棄、該項記 PARTIAL）
  --into <既有輸出夾>  補抓：只重跑 --only commons,contact，沿用已抓到的縮圖、只補缺的；有改善才換進該夾並改寫 SUMMARY.md／run.json

輸出（全部在 OUTDIR）：SUMMARY.md、boch.tsv、boch-diff.tsv、boch-raw/<表>.json、pop.json、
  office/<id>.html|.txt、office-index.tsv、kw-hits.md、commons.tsv、contact-<n>.jpg、run.json

退出碼：0＝全成功（STATUS: OK）｜10＝部分失敗（STATUS: PARTIAL）｜20＝全失敗（STATUS: FAIL）
        2＝參數或設定檔錯誤｜selftest 失敗＝1。
摘要最後一行一定是 `STATUS: OK|PARTIAL|FAIL ...` 並列出失敗項目。
office 項另有狀態 BLOCKED（站方擋爬蟲，非腳本失敗）：不計入失敗、不讓 STATUS 變 PARTIAL／FAIL，但 STATUS 行會註明「無公所一手」。

網路規則（沿用計畫與 prep-common 限制④）：區公所 `curl -sL --compressed -m 40`、失敗重試 1 次、
不偽裝 UA；`tcmb.culture.tw` 禁抓；BOCH 全程 NFKC 比對；Commons 帶說明性 UA。
Commons／upload.wikimedia.org 的所有請求走 CommonsGate：全機共用一把檔案鎖（/tmp/taiwan-geo-db-commons.lock），任兩次請求
（含不同行程）相隔 ≥3.1 秒；吃到 429 依 Retry-After 等（單次 ≤900 秒、累計 ≤1800 秒；冷卻也寫在鎖檔裡，別的行程一起等），
等完從同一個請求接著做；超過上限才放棄（之後的請求不再發、該項 PARTIAL）。
"""
import argparse
import concurrent.futures as cf
import contextlib
import fcntl
import hashlib
import html as htmlmod
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs, unquote, quote

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from townname import strip_district_suffix  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
MANIFEST = ROOT / "site" / "img" / "manifest.json"

STAGES = ("prep", "writer", "check", "fresh", "final")
INDEPENDENT_STAGES = ("check", "fresh", "final")   # 這三關用到 BOCH 備援＝未獨立覆核
ITEMS = ("boch", "pop", "office", "kw", "commons", "contact")
BOCH_TABLES = ["1.1", "1.2", "1.3", "1.4", "2.1", "3.1", "3.2", "4.1", "4.2", "5.1", "5.2", "5.3", "6.1"]
BOCH_URL = "https://data.boch.gov.tw/opendata/v2/assetsCase/{}.json"
BOCH_PROBE_TABLE = "1.3"       # 小表（約 90KB），用來先探活；整站死了就不逐表等 200 秒
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
COMMONS_UA = "taiwan-geo-db-collect/1.0 (education; non-commercial classroom research)"   # 只放專案名與用途（站方 UA 政策要求可辨識的客戶端名；不放個人姓名與信箱）
COMMONS_GAP = 3.1              # 全機器共用的請求間隔（API 與縮圖一律；規格：≥3 秒）。原本縮圖 1.5 秒、兩區並行時合計約 80 次/分，是 429 的主因
COMMONS_LOCK = "/tmp/taiwan-geo-db-commons.lock"   # 固定路徑（不用 TMPDIR：各行程的暫存夾可能不同，鎖就失效）；裡面存上次請求時間與冷卻到何時
COMMONS_WAIT_SINGLE_S = 900    # 單次 429 願意等的上限。實測 Retry-After 多為 600，留 50% 餘裕；更長＝站方長封鎖，等下去只會卡住批次
COMMONS_WAIT_TOTAL_S = 1800    # 一次執行累計等待上限（約三次 600 秒）；超過就放棄、該項記 PARTIAL，交給 run_batch 稍後補抓
COMMONS_MAX_TRIES = 12         # 同一請求連吃限流的保險絲（實際由上面兩個等待上限先擋）
COMMONS_THUMB_WIDTH = 330      # imageinfo 的 iiurlwidth：站方標準縮圖寬（20,40,60,120,250,330,500,960,1280,1920,3840）；非標準寬要現場生成、較易 429
COMMONS_BITMAP = ("image/jpeg", "image/png", "image/webp", "image/tiff")
COMMONS_MAX_CANDIDATES = 30
COUNTY_NAMES = {"新北市", "臺北市", "桃園市", "臺中市", "臺南市", "高雄市", "宜蘭縣", "新竹縣", "苗栗縣",
                "彰化縣", "南投縣", "雲林縣", "嘉義縣", "屏東縣", "臺東縣", "花蓮縣", "澎湖縣", "基隆市",
                "新竹市", "嘉義市", "金門縣", "連江縣"}
EXIT = {"OK": 0, "PARTIAL": 10, "FAIL": 20}


# ───────────────────────── 小工具 ─────────────────────────

def nfkc(s):
    return unicodedata.normalize("NFKC", s or "")


def norm_name(s):
    """表六列名正規化：去空白、全形空白、※，台→臺，NFKC。"""
    s = nfkc(s).replace("　", "").replace("※", "")
    s = re.sub(r"\s+", "", s)
    return s.replace("台", "臺")


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Deadline:
    def __init__(self, seconds):
        self.t0 = time.time()
        self.limit = seconds

    def left(self):
        return self.limit - (time.time() - self.t0)

    def expired(self):
        return self.left() <= 0

    def cap(self, want):
        """curl -m 用：不超過剩餘時間（至少 5 秒，避免 0）。"""
        return max(5, min(want, int(self.left())))


def curl(url, out_path, max_time=40, extra=None, ua=None, head=False, dl=None, hdr=None):
    """回 (http_code, rc, err)。用 subprocess curl（與計畫指定的抓法一致）。hdr＝另存回應標頭的檔（讀 Retry-After 用）。"""
    if dl is not None:
        if dl.expired():
            return 0, -1, "deadline"
        max_time = dl.cap(max_time)
    cmd = ["curl", "-sL", "--compressed", "-m", str(max_time), "--connect-timeout", "20", "-w", "%{http_code}"]
    if head:
        cmd += ["-I"]
    if ua:
        cmd += ["-A", ua]
    if extra:
        cmd += extra
    if hdr:
        cmd += ["-D", str(hdr)]
    cmd += ["-o", str(out_path), url]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=max_time + 15)
    except subprocess.TimeoutExpired:
        return 0, -2, "subprocess-timeout"
    code = p.stdout.strip()[-3:]
    try:
        code = int(code)
    except ValueError:
        code = 0
    return code, p.returncode, (p.stderr or "").strip()[:200]


def retry_after(hdr_path, default=60):
    """讀 curl -D 存的標頭檔裡的 Retry-After（秒）；沒有就回 default。"""
    try:
        m = re.findall(r"(?im)^retry-after:\s*(\d+)", Path(hdr_path).read_text(errors="replace"))
        return int(m[-1]) if m else default
    except Exception:
        return default


class Log:
    """彙整每項的備註，供 SUMMARY 與 run.json。"""
    def __init__(self):
        self.lock = threading.Lock()
        self.notes = []

    def add(self, item, msg):
        with self.lock:
            self.notes.append(f"[{item}] {msg}")


# ───────────────────────── 人口與面積（純函式，selftest 可離線驗）─────────────────────────

def rank_desc(values, key):
    """競賽排名（1224）。values: {name: number}。回 name 的名次。"""
    v = values[key]
    return 1 + sum(1 for x in values.values() if x > v)


def to_int(s):
    s = (s or "").strip().replace(",", "")
    if not s:
        return None
    try:
        return int(float(s))
    except ValueError:
        return None


def parse_pop_rows(rows, cols):
    """rows: list[dict]（CSV DictReader）。回 {區名: {pop,male,female,households,li_now,...}}。"""
    out = {}
    for r in rows:
        d = norm_name(r.get(cols["district"], ""))
        if not d:
            continue
        e = out.setdefault(d, {"pop": 0, "male": 0, "female": 0, "households": None, "li_now": None,
                               "li_reg": None, "lin_now": None, "lin_reg": None})
        n = to_int(r.get(cols["pop"], "")) or 0
        e["pop"] += n
        sex = (r.get(cols["sex"], "") or "").strip()
        if sex == "男":
            e["male"] += n
        elif sex == "女":
            e["female"] += n
        for k, c in (("households", "households"), ("li_now", "li_now"), ("li_reg", "li_reg"),
                     ("lin_now", "lin_now"), ("lin_reg", "lin_reg")):
            v = to_int(r.get(cols[c], ""))
            if v is not None:
                e[k] = v
    return out


def parse_pop_xls(rows, xcols, city_name=""):
    """rows: 戶政司 m0s8 一類人口月報 xls 一張工作表的列（list of list）。欄序號 xcols＝{district,households,pop,male,female}。
    表頭列（非數字）與縣市合計列（區名為縣市名）略過；列名去 ※。里、鄰數此表沒有＝None（查無就不編）。
    回格式同 parse_pop_rows。"""
    def num(x):
        try:
            return int(float(str(x).replace(",", "").strip()))
        except (TypeError, ValueError):
            return None

    city = norm_name(city_name)
    out = {}
    for r in rows:
        if not r or len(r) <= max(xcols.values()):
            continue
        d = norm_name(str(r[xcols["district"]]))
        if not d or d in COUNTY_NAMES or d == city:
            continue
        p = num(r[xcols["pop"]])
        if p is None:
            continue
        out[d] = {"pop": p, "male": num(r[xcols["male"]]) or 0, "female": num(r[xcols["female"]]) or 0,
                  "households": num(r[xcols["households"]]), "li_now": None, "li_reg": None,
                  "lin_now": None, "lin_reg": None}
    return out


def parse_table6(rows, city):
    """rows: 表六一張工作表的列（list of list）。工作表上方有「縣市總表」、下方才是各縣市底下的區明細，
    同名縣市列會出現兩次；取「底下收得到最多區」的那一個。
    回 {區名: {pop_year_end, area}}、市列 {pop_year_end, area}；找不到 city 拋 ValueError。"""
    city = norm_name(city)

    def num(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None

    best = None
    for start, row in enumerate(rows):
        if not row or norm_name(str(row[0])) != city:
            continue
        crow = {"pop_year_end": num(row[1]) if len(row) > 1 else None, "area": num(row[2]) if len(row) > 2 else None}
        dist = {}
        for r2 in rows[start + 1:]:
            if not r2:
                continue
            nm = norm_name(str(r2[0]))
            if not nm:
                continue
            if nm in COUNTY_NAMES:
                break
            a = num(r2[2]) if len(r2) > 2 else None
            if a is None:
                continue
            dist[nm] = {"pop_year_end": num(r2[1]) if len(r2) > 1 else None, "area": a}
        if best is None or len(dist) > len(best[0]):
            best = (dist, crow)
    if best is None or not best[0]:
        raise ValueError(f"表六找不到縣市列或其底下沒有區：{city}")
    return best


def compute_pop(pop, t6, city_t6, name, pop_label, area_label):
    """整合人口與面積、算名次。回 pop.json 內容（dict）。"""
    name = norm_name(name)
    if name not in pop:
        raise ValueError(f"人口 CSV 找不到 {name}")
    if name not in t6:
        raise ValueError(f"表六找不到 {name}")
    dists = [d for d in pop if d in t6]
    P = {d: pop[d]["pop"] for d in dists}
    A = {d: t6[d]["area"] for d in dists}
    D = {d: P[d] / A[d] for d in dists}
    H = {d: pop[d]["households"] for d in dists if pop[d]["households"] is not None}
    LI = {d: pop[d]["li_now"] for d in dists if pop[d]["li_now"] is not None}
    LIN = {d: pop[d]["lin_now"] for d in dists if pop[d]["lin_now"] is not None}
    tot_pop = sum(pop[d]["pop"] for d in pop)
    tot_hh = sum(v for v in H.values())
    me = pop[name]
    res = {
        "name": name,
        "n_districts": len(dists),
        "pop_source": pop_label,
        "area_source": area_label,
        "population": me["pop"], "male": me["male"], "female": me["female"],
        "households": me["households"],
        "li_now": me["li_now"], "li_reg": me["li_reg"], "lin_now": me["lin_now"], "lin_reg": me["lin_reg"],
        "area_km2": t6[name]["area"],
        "pop_year_end_table6": t6[name]["pop_year_end"],
        "density": round(D[name], 2),
        "density_int": round(D[name]),
        "rank": {
            "population": rank_desc(P, name), "households": rank_desc(H, name) if name in H else None,
            "area_desc": rank_desc(A, name), "density": rank_desc(D, name),
            "li_now": rank_desc(LI, name) if name in LI else None,
            "lin_now": rank_desc(LIN, name) if name in LIN else None,
        },
        "city_total": {"population": tot_pop, "households": tot_hh,
                       "area_km2": city_t6.get("area") if city_t6 else None,
                       "area_km2_sum_of_districts": round(sum(A.values()), 4)},
        "share_area_pct": round(A[name] / city_t6["area"] * 100, 4) if city_t6 and city_t6.get("area") else None,
        "share_pop_pct": round(me["pop"] / tot_pop * 100, 4) if tot_pop else None,
        "all_districts": {d: {"pop": P[d], "area": A[d], "density": round(D[d], 2),
                              "households": pop[d]["households"]} for d in dists},
        "note": "人口數＝男女兩列相加；戶數與里鄰數取男列；密度＝人口÷表六面積自算（不用表六自己的密度欄）；"
                "名次：人口、戶數、密度、里、鄰由大到小；面積由大到小（area_desc）。",
    }
    return res


# ───────────────────────── BOCH（純函式）─────────────────────────

def boch_classify(records, city, dist):
    """回 (rows, counts)。每筆列：table 由呼叫端補。
    flags：D＝addresses 的 cityName＋distName 欄命中；A＝addresses 字串篩（distName 欄或地址文字含區名，且 cityName 同市或字串含市名）；
    （批 5 紅隊「distName 欄 9＝addresses 字串篩 9」的 A 即此定義，A⊇D；A−D＝distName 空白但地址文字有區名。）
    X＝地址字串含區名但城市不符（他縣市同名，通常不計，只列在差集供人判斷）；L＝只有 landlotList 命中。"""
    city, dist = nfkc(city), nfkc(dist)
    out = []
    for r in records:
        adds = r.get("addresses") or []
        D = A = X = False
        for a in adds:
            c, d, t = nfkc(a.get("cityName")), nfkc(a.get("distName")), nfkc(a.get("address"))
            t = d + " " + t      # 慣用的「addresses 字串篩」＝整個 addresses 欄序列化後找區名（含 distName 欄與地址文字）
            if c == city and d == dist:
                D = True
            if dist in t:
                if c == city or city in t:
                    A = True
                else:
                    X = True
        L = False
        if not (D or A):
            for lot in r.get("landlotList") or []:
                if nfkc(lot.get("cityName")) == city and nfkc(lot.get("distName")) == dist:
                    L = True
        if not (D or A or X or L):
            continue
        out.append((r, {"D": D, "A": A, "X": X, "L": L}))
    return out


def boch_dates(r):
    ds = []
    for a in r.get("announcementList") or []:
        d = (a.get("registerDate") or "")[:10]
        if d and d not in ds:
            ds.append(d)
    return ";".join(ds[:4])


def one_line(s):
    return re.sub(r"\s+", " ", nfkc(str(s or ""))).strip()


# ───────────────────────── HTML → 文字（區公所）─────────────────────────

class _TextHTML(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section", "article",
             "ul", "ol", "dd", "dt", "dl", "form", "header", "footer", "nav", "td", "th"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0
        self.title = ""
        self.in_title = False
        self.canonical = ""
        self.links = []          # (href, text)
        self._a_href = None
        self._a_text = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag == "title":
            self.in_title = True
        elif tag == "link" and (a.get("rel") or "").lower() == "canonical":
            self.canonical = a.get("href") or ""
        elif tag == "a":
            self._a_href = a.get("href")
            self._a_text = []
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1
        elif tag == "title":
            self.in_title = False
        elif tag == "a" and self._a_href is not None:
            self.links.append((self._a_href, re.sub(r"\s+", " ", "".join(self._a_text)).strip()))
            self._a_href = None
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.skip:
            return
        self.parts.append(data)
        if self._a_href is not None:
            self._a_text.append(data)


def html_to_text(raw_bytes, content_type=""):
    enc = "utf-8"
    m = re.search(rb"charset=[\"']?([A-Za-z0-9_-]+)", raw_bytes[:4096], re.I)
    if m:
        enc = m.group(1).decode("ascii", "ignore") or "utf-8"
    try:
        text = raw_bytes.decode(enc, errors="replace")
    except LookupError:
        text = raw_bytes.decode("utf-8", errors="replace")
    p = _TextHTML()
    try:
        p.feed(text)
    except Exception:
        pass
    body = "".join(p.parts)
    lines = [re.sub(r"[ \t　\xa0]+", " ", ln).strip() for ln in body.split("\n")]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines), re.sub(r"\s+", " ", htmlmod.unescape(p.title)).strip(), p.canonical, p.links


# ───────────────────────── 關鍵詞（純函式）─────────────────────────

KW_PATTERNS = [
    re.compile(r"(?:民國|清|明治|大正|昭和)?\s?\d{2,4}\s?年(?:\d{1,2}\s?月)?(?:\d{1,2}\s?日)?"),
    re.compile(r"\d{4}-\d{2}(?:-\d{2})?"),
    re.compile(r"\d[\d,]*(?:\.\d+)?\s?(?:km²|km2|平方公里|公頃|萬人|人|戶|里|鄰|件|%|％|公尺|公里|村|社|甲|座|間)"),
    re.compile(r"「([^」\n]{1,14})」"),
    re.compile(r"〈([^〉\n]{1,24})〉"),
]


def extract_keywords(plan_text, name, aliases=(), city_name=""):
    short = strip_district_suffix(name)
    if city_name and short == re.sub(r"[市縣]$", "", city_name):
        short = name    # 簡稱＝縣市名簡稱（南投市→南投）：改用全名定位，免得計畫每一行都算「提到本區」
    lines = [ln for ln in plan_text.splitlines() if short in ln]
    kws = []
    seen = set()

    def add(k, why):
        k = k.strip()
        if len(k) < 2 or k in seen:
            return
        seen.add(k)
        kws.append((k, why))

    add(name, "區名")
    add(short, "區名簡稱")
    for a in aliases:
        add(a, "別名")
    for ln in lines:
        for pat in KW_PATTERNS:
            for m in pat.finditer(ln):
                g = m.group(1) if pat.groups else m.group(0)
                if pat.groups:
                    add(g, "引號／書名號")
                else:
                    add(re.sub(r"\s+", "", g), "年份或數字")
    return kws[:200], len(lines)


def locate_keywords(kws, files):
    """files: {id: text}。回 (命中列表, 0 命中關鍵詞)。每命中留前後各 1 行，每詞最多 4 處。"""
    hits, zero = [], []
    split = {fid: t.splitlines() for fid, t in files.items()}
    for k, why in kws:
        n = 0
        for fid, ls in split.items():
            for i, ln in enumerate(ls):
                if k in ln or k in nfkc(ln):
                    if n < 4:
                        ctx = "\n".join(ls[max(0, i - 1): i + 2])
                        hits.append((k, why, fid, i + 1, ctx))
                    n += 1
        if n == 0:
            zero.append(k)
    return hits, zero


# ───────────────────────── Commons／站內使用（純函式）─────────────────────────

def commons_name_from_url(url):
    """從 Commons 圖片 URL（含 thumb 尺寸版）取正規化檔名；非 Commons 回 None。"""
    m = re.search(r"upload\.wikimedia\.org/wikipedia/commons/(?:thumb/)?[0-9a-f]/[0-9a-f]{2}/([^/?#]+)", url or "")
    if not m:
        m2 = re.search(r"commons\.wikimedia\.org/wiki/(?:File|檔案|Special:FilePath)[:/]([^/?#]+)", url or "")
        if not m2:
            return None
        m = m2
    n = unquote(m.group(1))
    return nfkc(n).replace("_", " ").strip().lower()


def site_image_usage(content_dir=CONTENT, manifest=MANIFEST):
    """回 {commons檔名(lower): set(頁 id)}。掃 content 頁 frontmatter 的 images 與 manifest.json。"""
    used = {}
    for p in sorted(Path(content_dir).rglob("*.md")):
        try:
            txt = p.read_text(encoding="utf-8")
        except Exception:
            continue
        if not txt.startswith("---"):
            continue
        end = txt.find("\n---", 3)
        if end < 0:
            continue
        try:
            fm = yaml.safe_load(txt[3:end]) or {}
        except Exception:
            continue
        pid = fm.get("id") or p.stem
        for im in fm.get("images") or []:
            n = commons_name_from_url(im.get("url", "") if isinstance(im, dict) else "")
            if n:
                used.setdefault(n, set()).add(str(pid))
    try:
        mf = json.loads(Path(manifest).read_text(encoding="utf-8"))
    except Exception:
        mf = {}
    for url, local in mf.items():
        n = commons_name_from_url(url)
        if n:
            m = re.match(r"img/([^/]+)/", str(local))
            used.setdefault(n, set()).add(m.group(1) if m else "manifest")
    return used


# ───────────────────────── 項 1：BOCH ─────────────────────────

def _valid_json_list(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return isinstance(d, list)
    except Exception:
        return False


def boch_fetch_table(t, rawdir, dl, log):
    """抓一張表到 rawdir/<t>.json。回 dict(status, fetched_at, tries, detail)。WAF／非 JSON 視為受阻，重試 2 次、間隔 5 秒。"""
    dst = rawdir / f"{t}.json"
    tmp = rawdir / f"{t}.json.part"
    last = ""
    for attempt in range(1, 4):
        if dl.expired():
            return {"status": "fail", "tries": attempt - 1, "detail": "deadline"}
        code, rc, err = curl(BOCH_URL.format(t), tmp, max_time=200, dl=dl)
        if code == 200 and rc == 0 and _valid_json_list(tmp):
            tmp.rename(dst)
            return {"status": "live", "fetched_at": now_str(), "tries": attempt, "bytes": dst.stat().st_size}
        last = f"http={code} rc={rc} {err}".strip()
        tmp.unlink(missing_ok=True)
        if attempt < 3:
            time.sleep(5)
    return {"status": "fail", "tries": 3, "detail": last}


def boch_find_cache(slug_root, cur_dir, t, extra_dirs):
    """在同批其他關的 boch-raw/ 找 t 的最新有效副本。回 (path, fetched_at) 或 None。"""
    cands = []
    roots = []
    if slug_root and slug_root.exists():
        roots += [d for d in slug_root.iterdir() if d.is_dir() and d.resolve() != cur_dir.resolve()]
    roots += [Path(x) for x in extra_dirs]
    for d in roots:
        f = d / "boch-raw" / f"{t}.json"
        if f.exists() and _valid_json_list(f):
            at = None
            meta = d / "boch-raw" / "fetch-times.json"
            if meta.exists():
                try:
                    m = json.loads(meta.read_text(encoding="utf-8")).get(t, {})
                    at = m.get("fetched_at")
                except Exception:
                    pass
            at = at or datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            cands.append((at, f))
    if not cands:
        return None
    cands.sort(key=lambda x: x[0], reverse=True)
    return cands[0][1], cands[0][0]


def run_boch(ctx):
    out, dl, log = ctx["outdir"], ctx["dl"], ctx["log"]
    city, name, stage = ctx["city_name"], ctx["name"], ctx["stage"]
    rawdir = out / "boch-raw"
    rawdir.mkdir(exist_ok=True)
    status = {}
    # 1) 探活：小表、短逾時、2 次
    probe = {"status": "fail"}
    for i in range(2):
        if dl.expired():
            break
        code, rc, err = curl(BOCH_URL.format(BOCH_PROBE_TABLE), rawdir / f"{BOCH_PROBE_TABLE}.json.part", max_time=60, dl=dl)
        if code == 200 and rc == 0 and _valid_json_list(rawdir / f"{BOCH_PROBE_TABLE}.json.part"):
            (rawdir / f"{BOCH_PROBE_TABLE}.json.part").rename(rawdir / f"{BOCH_PROBE_TABLE}.json")
            probe = {"status": "live", "fetched_at": now_str(), "tries": i + 1}
            break
        (rawdir / f"{BOCH_PROBE_TABLE}.json.part").unlink(missing_ok=True)
        probe = {"status": "fail", "tries": i + 1, "detail": f"http={code} rc={rc} {err}".strip()}
        if i == 0:
            time.sleep(5)
    status[BOCH_PROBE_TABLE] = probe
    live_ok = probe["status"] == "live"
    if not live_ok:
        log.add("boch", f"探活失敗（{BOCH_PROBE_TABLE}：{probe.get('detail', '')}），整項改走備援副本")
    # 2) 其餘表（4 併發）
    rest = [t for t in BOCH_TABLES if t != BOCH_PROBE_TABLE]
    if live_ok:
        with cf.ThreadPoolExecutor(max_workers=4) as ex:
            for t, res in zip(rest, ex.map(lambda x: boch_fetch_table(x, rawdir, dl, log), rest)):
                status[t] = res
    else:
        for t in rest:
            status[t] = {"status": "fail", "tries": 0, "detail": "probe-failed"}
    # 3) 失敗的表找備援
    slug_root = out.parent
    for t in BOCH_TABLES:
        if status[t]["status"] == "live":
            continue
        c = boch_find_cache(slug_root, out, t, ctx["cache_from"])
        if c:
            shutil.copyfile(c[0], rawdir / f"{t}.json")
            status[t] = {"status": "cached", "fetched_at": c[1], "from": str(c[0]), "tries": status[t].get("tries", 0),
                         "detail": status[t].get("detail", "")}
        else:
            status[t]["status"] = "missing"
    (rawdir / "fetch-times.json").write_text(json.dumps(status, ensure_ascii=False, indent=1), encoding="utf-8")

    # 4) 篩選
    rows, diff = [], []
    per_table_D, per_table_A = {}, {}
    n_missing = [t for t in BOCH_TABLES if status[t]["status"] == "missing"]
    for t in BOCH_TABLES:
        if status[t]["status"] == "missing":
            continue
        recs = json.loads((rawdir / f"{t}.json").read_text(encoding="utf-8"))
        at = status[t].get("fetched_at") or ""
        src = f"{t}.json@{at}" + ("(cached)" if status[t]["status"] == "cached" else "")
        for r, fl in boch_classify(recs, city, name):
            line = [f"{t} {nfkc(r.get('assetsClassifyName'))}", str(r.get("caseId", "")), one_line(r.get("caseName")),
                    "|".join(sorted({nfkc(a.get("distName")) for a in r.get("addresses") or [] if a.get("distName")})),
                    " / ".join(one_line(a.get("address")) for a in (r.get("addresses") or [])[:3]),
                    boch_dates(r), src,
                    "D" if fl["D"] else "-", "A" if fl["A"] else "-", "X" if fl["X"] else "-", "L" if fl["L"] else "-"]
            rows.append((fl, t, line))
            if fl["D"]:
                per_table_D[t] = per_table_D.get(t, 0) + 1
            if fl["A"]:
                per_table_A[t] = per_table_A.get(t, 0) + 1
    hdr = ["類別", "案號", "名稱", "distName", "地址（前3筆）", "公告日", "來源json@抓取時間", "D", "A", "X", "L"]
    (out / "boch.tsv").write_text("\n".join("\t".join(x) for x in [hdr] + [r[2] for r in rows]) + "\n", encoding="utf-8")
    diff_rows = [r for r in rows if (r[0]["D"] != r[0]["A"]) or r[0]["X"] or r[0]["L"]]
    (out / "boch-diff.tsv").write_text(
        "\n".join("\t".join(x) for x in [hdr] + [r[2] for r in diff_rows]) + "\n", encoding="utf-8")
    nD = sum(1 for r in rows if r[0]["D"])
    nA = sum(1 for r in rows if r[0]["A"])
    # 5) 狀態
    n_live = sum(1 for t in BOCH_TABLES if status[t]["status"] == "live")
    n_cached = sum(1 for t in BOCH_TABLES if status[t]["status"] == "cached")
    cached_times = sorted({status[t]["fetched_at"] for t in BOCH_TABLES if status[t]["status"] == "cached"})
    if n_missing and n_live + n_cached == 0:
        st = "FAIL"
    elif n_missing:
        st = "PARTIAL"
    elif n_cached and stage in INDEPENDENT_STAGES:
        st = "PARTIAL"
    else:
        st = "OK"
    info = {
        "status": st, "tables_live": n_live, "tables_cached": n_cached, "tables_missing": n_missing,
        "cached_times": cached_times, "count_dist": nD, "count_addr": nA, "count_diff": len(diff_rows),
        "by_table_dist": per_table_D, "by_table_addr": per_table_A,
        "not_independent": bool(n_cached and stage in INDEPENDENT_STAGES),
        "diff_preview": [r[2][:3] + [r[2][3], "".join(k for k in "DAXL" if r[0][k])] for r in diff_rows[:6]],
    }
    if n_cached:
        log.add("boch", f"BOCH=cached({', '.join(cached_times)}) {n_cached} 張" +
                ("；本關為獨立覆核關，記「未獨立覆核」，須走附錄 Z 手查" if stage in INDEPENDENT_STAGES else ""))
    if n_missing:
        log.add("boch", f"無備援、抓不到的表：{','.join(n_missing)}")
    return info


# ───────────────────────── 項 2：人口與面積 ─────────────────────────

def run_pop(ctx):
    import csv
    import io
    out, dl, log, cfg = ctx["outdir"], ctx["dl"], ctx["log"], ctx["cfg"]
    pcfg, acfg = cfg["population"], cfg["area"]
    is_xls = str(pcfg.get("format", "csv")).lower() == "xls"
    csv_path = out / ("pop-raw.xls" if is_xls else "pop-raw.csv")
    xls_path = out / "table6-raw.xls"
    purl = pcfg["xls_url"] if is_xls else pcfg["csv_url"]
    kind = "人口 xls" if is_xls else "CSV"
    errs = []
    pop = t6 = city_t6 = None
    code = rc = 0
    for attempt in (1, 2):
        code, rc, err = curl(purl, csv_path, max_time=60, dl=dl)
        if code == 200 and rc == 0 and csv_path.exists() and csv_path.stat().st_size > 200:
            try:
                if is_xls:
                    import xlrd
                    wb = xlrd.open_workbook(str(csv_path))
                    if pcfg.get("sheet") not in wb.sheet_names():
                        raise ValueError(f"找不到工作表 {pcfg.get('sheet')}（有 {wb.sheet_names()[:5]}…）")
                    sh = wb.sheet_by_name(pcfg["sheet"])
                    rows_x = [[c.value for c in sh.row(i)] for i in range(sh.nrows)]
                    pop = parse_pop_xls(rows_x, pcfg["xls_cols"], cfg.get("city_name", ""))
                    if not pop:
                        raise ValueError("xls 解析不到任何區")
                else:
                    text = csv_path.read_text(encoding=pcfg.get("encoding", "utf-8-sig"))
                    pop = parse_pop_rows(list(csv.DictReader(io.StringIO(text))), pcfg["cols"])
                    if not pop:
                        raise ValueError("CSV 解析不到任何區")
                break
            except Exception as e:
                errs.append(f"{kind} 解析：{e}")
                pop = None
        else:
            errs.append(f"{kind} http={code} rc={rc} {err}".strip())
        time.sleep(3)
    for attempt in (1, 2):
        code, rc, err = curl(acfg["xls_url"], xls_path, max_time=90, dl=dl)
        if code == 200 and rc == 0 and xls_path.exists() and xls_path.stat().st_size > 1000:
            try:
                import xlrd
                wb = xlrd.open_workbook(str(xls_path))
                sh = wb.sheet_by_name(acfg["sheet"]) if acfg.get("sheet") in wb.sheet_names() else wb.sheet_by_index(0)
                rows = [[c.value for c in sh.row(i)] for i in range(sh.nrows)]
                t6, city_t6 = parse_table6(rows, cfg["city_name"])
                break
            except Exception as e:
                errs.append(f"表六解析：{e}")
                t6 = None
        else:
            errs.append(f"表六 http={code} rc={rc} {err}".strip())
        time.sleep(3)
    info = {"errors": errs}
    if pop and t6:
        res = compute_pop(pop, t6, city_t6, ctx["name"], f"{pcfg['label']} {pcfg['month']}", f"{acfg['label']}")
        res["fetched_at"] = now_str()
        (out / "pop.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        info.update(status="OK", result=res)
    elif pop or t6:
        part = {"fetched_at": now_str(), "pop_ok": bool(pop), "table6_ok": bool(t6), "errors": errs}
        if pop and ctx["name_norm"] in pop:
            part["population_only"] = pop[ctx["name_norm"]]
        if t6 and ctx["name_norm"] in t6:
            part["area_only"] = t6[ctx["name_norm"]]
        (out / "pop.json").write_text(json.dumps(part, ensure_ascii=False, indent=1), encoding="utf-8")
        info.update(status="PARTIAL", result=None)
        log.add("pop", "只有一半來源成功：" + "；".join(errs))
    else:
        info.update(status="FAIL", result=None)
        log.add("pop", "兩個來源都失敗：" + "；".join(errs))
    return info


# ───────────────────────── 項 3：區公所 ─────────────────────────

_SSL_RC = (35, 51, 58, 59, 60, 77, 82, 83, 90, 91)   # curl：TLS 握手／憑證驗證類（不加 -k、不繞）


def classify_block(code, rc, body=b""):
    """站方擋爬蟲的辨識（純函式，selftest 離線驗）。回原因字串；不是「被擋」（一般失敗或成功）回 ""。
    403（含 WAF 簽章頁）｜重導迴圈（curl rc=47 或停在 3xx，通常要 cookie）｜TLS／憑證驗證失敗（rc 在 _SSL_RC）。"""
    if code == 403:
        if b"Web Application Firewall" in (body or b""):
            return "WAF 403（Web Application Firewall 簽章擋爬蟲）"
        return "HTTP 403 拒絕存取"
    if rc == 47 or 300 <= code < 400:
        return f"重導迴圈（curl rc={rc}、http={code}；通常要 cookie）"
    if rc in _SSL_RC:
        return f"SSL／憑證驗證失敗（curl rc={rc}）"
    return ""


def _fetch_page(url, pid, outdir, dl, source, hard_hosts, jar=None):
    """jar＝{"path": cookie 暫存檔, "on": bool}。第一次撞重導迴圈（rc=47）時才開 cookie jar（curl -c/-b，一般瀏覽器行為），之後同站都帶。"""
    odir = outdir / "office"
    html_path = odir / f"{pid}.html"
    rec = {"url": url, "id": pid, "source": source, "http": 0, "title": "", "canonical": "", "chars": 0,
           "fetched_at": "", "error": "", "blocked": ""}
    host = urlparse(url).hostname or ""
    note = "（已知難抓站）" if host in hard_hosts else ""
    code, rc, err = 0, 0, ""
    for attempt in (1, 2):
        if jar and jar["on"]:       # 需要 cookie 的站（如埔里）回應很慢（實測 12–40 秒），給長一點的上限
            code, rc, err = curl(url, html_path, max_time=90, extra=["-c", jar["path"], "-b", jar["path"]], dl=dl)
        else:
            code, rc, err = curl(url, html_path, max_time=40, extra=(["--max-redirs", "10"] if jar else None), dl=dl)
            if jar and (rc == 47 or 300 <= code < 400):
                jar["on"] = True
                code, rc, err = curl(url, html_path, max_time=90, extra=["-c", jar["path"], "-b", jar["path"]], dl=dl)
        if code == 200 and rc == 0 and html_path.exists():
            break
        if classify_block(code, rc, html_path.read_bytes()[:20000] if html_path.exists() else b""):
            break              # 被擋不重試：再打只是多敲一次
        if attempt == 1:
            time.sleep(2)
    rec["http"] = code
    rec["fetched_at"] = now_str()
    if code == 200 and rc == 0 and html_path.exists():
        raw = html_path.read_bytes()
        text, title, canon, links = html_to_text(raw)
        meta = f"<title> {title}\ncanonical {canon or '(無)'}\nurl {url}\nfetched {rec['fetched_at']}\nHTTP {code}\n---\n"
        (odir / f"{pid}.txt").write_text(meta + text + "\n", encoding="utf-8")
        rec.update(title=title, canonical=canon, chars=len(text), links=links)
    else:
        rec["blocked"] = classify_block(code, rc, html_path.read_bytes()[:20000] if html_path.exists() else b"")
        rec["error"] = (f"http={code} rc={rc} {err}".strip() + note).strip()
        if rec["blocked"]:
            rec["error"] = f"BLOCKED {rec['blocked']}｜" + rec["error"]
        html_path.unlink(missing_ok=True)
    return rec


def office_page_url(base, n):
    """sources.yaml 的 office_pages 一項 → (網址, 檔名 id)。
    整數（或純數字字串）＝桃園式 CMS 頁號 `cp.aspx?n=N`；「/…」路徑或「https://…」完整網址＝原樣用
    （縣內鄉鎮市公所 CMS 各異，不是每站都有 cp.aspx）。完整網址其網域不是本區 office_host 也照抓，由 sources.yaml 負責。"""
    t = str(n).strip()
    if t.isdigit():
        return f"{base}/cp.aspx?n={t}", f"n{t}"
    return urljoin(base + "/", t), "u" + hashlib.md5(t.encode()).hexdigest()[:8]


BLOCKED_SUMMARY = "公所站擋爬蟲，無公所一手"


def _write_office_index(out, recs):
    lines = ["url\tid\tsource\thttp\ttitle\tcanonical\tchars\tfetched_at\terror"]
    for r in recs:
        lines.append("\t".join(str(r.get(k, "")) for k in
                               ("url", "id", "source", "http", "title", "canonical", "chars", "fetched_at", "error")))
    (out / "office-index.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def blocked_result(reason, pages=None):
    return {"status": "BLOCKED", "pages": pages or [], "ok": 0, "bad": len(pages or []), "blocked_reason": reason}


def run_office(ctx):
    out, dl, log, cfg, dcfg = ctx["outdir"], ctx["dl"], ctx["log"], ctx["cfg"], ctx["dcfg"]
    (out / "office").mkdir(exist_ok=True)
    host = dcfg.get("office_host")
    if not host:
        log.add("office", "sources.yaml 沒有此區 office_host")
        return {"status": "FAIL", "pages": []}
    if host in cfg.get("blocked_hosts", []):
        return {"status": "FAIL", "pages": []}
    if dcfg.get("office_blocked"):       # 實查已知擋爬蟲：不打，記 BLOCKED 附原因（不偽裝 UA、不繞）
        why = str(dcfg["office_blocked"])
        log.add("office", f"BLOCKED（sources.yaml 標記，未發請求）：{why}；{BLOCKED_SUMMARY}")
        return blocked_result(why)
    hard = set(cfg.get("known_hard_hosts", []))
    base = f"https://{host}"
    recs = []
    jar_dir = tempfile.mkdtemp(prefix="geo_collect_jar_")
    jar = {"path": os.path.join(jar_dir, "cookies.txt"), "on": False}
    try:
        return _run_office_pages(ctx, host, base, hard, recs, jar)
    finally:
        shutil.rmtree(jar_dir, ignore_errors=True)


def _run_office_pages(ctx, host, base, hard, recs, jar):
    out, dl, log, cfg, dcfg = ctx["outdir"], ctx["dl"], ctx["log"], ctx["cfg"], ctx["dcfg"]
    recs.append(_fetch_page(base + "/", "home", out, dl, "home", hard, jar))
    if recs[0]["blocked"]:               # 首頁就被擋：整站視為擋爬蟲，不再逐頁敲
        why = recs[0]["blocked"]
        _write_office_index(out, recs)
        log.add("office", f"BLOCKED：{base}/ {why}；{BLOCKED_SUMMARY}")
        for r in recs:
            r.pop("links", None)
        return blocked_result(why, recs)
    seen = {base + "/"}
    wanted = []
    for n in dcfg.get("office_pages", []):
        u, pid = office_page_url(base, n)
        wanted.append((u, pid, "sources.yaml"))
    # 首頁連結發現
    kw = cfg.get("office_link_keywords", [])
    home = recs[0]
    if home["http"] == 200:
        known = {u for u, _, _ in wanted}
        found = []
        for href, text in home.get("links", []):
            if not href or not any(k in text for k in kw):
                continue
            u = urljoin(base + "/", href.strip())
            pu = urlparse(u)
            if pu.hostname != host or u in known or u in seen or u in [f[0] for f in found]:
                continue
            q = parse_qs(pu.query)
            pid = f"n{q['n'][0]}" if "n" in q else "x" + hashlib.md5(u.encode()).hexdigest()[:6]
            if pid in {w[1] for w in wanted}:
                continue
            found.append((u, pid, "discovered:" + text[:20]))
        wanted += found[:8]
    for u, pid, src in wanted:
        if dl.expired():
            recs.append({"url": u, "id": pid, "source": src, "http": 0, "title": "", "canonical": "", "chars": 0,
                         "fetched_at": now_str(), "error": "deadline"})
            continue
        time.sleep(0.3)
        recs.append(_fetch_page(u, pid, out, dl, src, hard, jar))
    _write_office_index(out, recs)
    ok = [r for r in recs if r["http"] == 200 and r["chars"] > 0]
    bad = [r for r in recs if r not in ok]
    for r in bad:
        log.add("office", f"{r['url']} 失敗：{r['error']}")
    required_bad = [r for r in bad if r["source"] in ("sources.yaml",)]
    blocked_bad = [r for r in bad if r["blocked"]]
    if bad and len(blocked_bad) == len(bad) and len(ok) <= 1:
        # 只有首頁（導覽）讀得到、其餘頁全被擋＝實質上沒有公所內文一手：記 BLOCKED，不當一般失敗
        why = f"首頁可讀（僅導覽）、內頁 {len(blocked_bad)} 頁全被擋：{blocked_bad[0]['blocked']}"
        log.add("office", f"BLOCKED：{why}；{BLOCKED_SUMMARY}")
        for r in recs:
            r.pop("links", None)
        return blocked_result(why, recs) | {"ok": len(ok), "bad": len(bad)}
    if not ok:
        st = "FAIL"
    elif bad and (required_bad or home["http"] != 200):
        st = "PARTIAL"
    elif bad:
        st = "PARTIAL"
    else:
        st = "OK"
    for r in recs:
        r.pop("links", None)
    return {"status": st, "pages": recs, "ok": len(ok), "bad": len(bad)}


# ───────────────────────── 項 4：關鍵詞定位 ─────────────────────────

def run_kw(ctx, office_info):
    out, log, cfg, dcfg = ctx["outdir"], ctx["log"], ctx["cfg"], ctx["dcfg"]
    plan = ROOT / cfg["plan"] if cfg.get("plan") else None
    if not plan or not plan.exists():
        log.add("kw", f"找不到計畫檔 {plan}")
        return {"status": "FAIL", "n_kw": 0, "n_hits": 0, "zero": []}
    files = {}
    for p in sorted((out / "office").glob("*.txt")):
        files[p.stem] = p.read_text(encoding="utf-8")
    if not files:
        if office_info.get("status") == "BLOCKED":       # 公所站擋爬蟲：沒文字可定位不是腳本失敗
            log.add("kw", f"沒有區公所文字檔可定位（office BLOCKED：{BLOCKED_SUMMARY}）")
            return {"status": "BLOCKED", "n_kw": 0, "n_hits": 0, "zero": []}
        log.add("kw", "沒有區公所文字檔可定位（office 項失敗）")
        return {"status": "FAIL", "n_kw": 0, "n_hits": 0, "zero": []}
    kws, nlines = extract_keywords(plan.read_text(encoding="utf-8"), ctx["name"], dcfg.get("aliases", []), cfg.get("city_name", ""))
    hits, zero = locate_keywords(kws, files)
    md = [f"# 關鍵詞定位（{ctx['name']}）", "",
          f"計畫檔提到「{strip_district_suffix(ctx['name'])}」的行 {nlines} 行；關鍵詞 {len(kws)} 個；命中 {len(kws) - len(zero)} 個；"
          f"文字檔 {len(files)} 份（檔名 = office/<id>.txt）。每詞最多留 4 處，前後各 1 行。", ""]
    last = None
    for k, why, fid, ln, ctxt in hits:
        if k != last:
            md.append(f"## {k}　〔{why}〕")
            last = k
        md.append(f"- `{fid}.txt:{ln}`")
        md.append("  > " + ctxt.replace("\n", "\n  > "))
    md += ["", "## 0 命中的關鍵詞（不等於不存在：可能在 PDF、他站、或寫法不同）", ""]
    md += [f"- {z}" for z in zero]
    (out / "kw-hits.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    st = "OK" if office_info.get("status") == "OK" else "PARTIAL"
    return {"status": st, "n_kw": len(kws), "n_hits": len(kws) - len(zero), "zero": zero[:10], "plan_lines": nlines}


# ───────────────────────── 項 5、6：Commons 與拼版 ─────────────────────────

class CommonsGate:
    """所有打 commons.wikimedia.org／upload.wikimedia.org 的請求都經過這裡（同一台機器上的所有行程共用）。
    ① 跨行程檔案鎖（fcntl.flock，鎖檔 COMMONS_LOCK）：同一時間只有一個行程在發請求。
       兩區並行 collect（run_batch）、各關自跑 geo_collect、補抓，全部排同一條隊，不會同時打。
    ② 全機共用的間隔與冷卻：鎖檔裡存「上次請求時間」與「冷卻到何時」。任何行程吃到 429 就寫下冷卻，
       其他行程拿到鎖後看到冷卻也先等（不重複去撞）。等待時不握鎖，別的行程不會被卡在鎖上。
    ③ 429 依 Retry-After 等：單次上限 max_single、累計上限 max_total；等完從同一個請求接著做（不放棄整項）。
       超過上限才放棄：之後的請求直接回 -429、不再發，呼叫端把該項記 PARTIAL（不換 UA、不繞道）。
    sleep／clock／http 可注入：selftest 不真等、不連網。沒有鎖檔可用（目錄不可寫）時退回行程內記憶，
    只失去跨行程，仍保有間隔與冷卻，並記 lock_error。"""

    def __init__(self, dl=None, max_single=None, max_total=None, gap=None, lock_path=None, sleep=None, clock=None, http=None,
                 max_tries=None, sticky_tries=True):
        self.max_tries = int(max_tries or COMMONS_MAX_TRIES)   # 同一請求連吃限流幾次就放掉這個請求
        self.sticky_tries = sticky_tries                        # False＝只放掉這一個請求、之後的照發（towns_status 驗圖用：一張還沒生好的縮圖不該讓後面全部不驗）
        self.dl = dl
        self.max_single = COMMONS_WAIT_SINGLE_S if max_single is None else max_single
        self.max_total = COMMONS_WAIT_TOTAL_S if max_total is None else max_total
        self.gap = COMMONS_GAP if gap is None else gap
        self.lock_path = str(lock_path or COMMONS_LOCK)
        self.sleep = sleep or time.sleep
        self.clock = clock or time.time
        self.http = http or self._curl
        self.waited = 0.0
        self.hits = 0
        self.retry_afters = []
        self.gave_up = ""
        self.n_req = 0
        self.lock_error = ""
        self._mem = {}

    def _curl(self, url, path, mt, head, hdr):
        return curl(url, path, max_time=mt, ua=COMMONS_UA, head=head, dl=self.dl, hdr=hdr)

    @contextlib.contextmanager
    def _locked(self):
        fd = None
        try:
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT, 0o666)
            fcntl.flock(fd, fcntl.LOCK_EX)
        except OSError as e:
            if fd is not None:
                os.close(fd)
            fd = None
            self.lock_error = f"{type(e).__name__}: {e}"
        st = self._mem
        if fd is not None:
            try:
                raw = os.read(fd, 4096)
                st = json.loads(raw.decode("utf-8")) if raw.strip() else {}
            except Exception:
                st = {}
        try:
            yield st
        finally:
            if fd is not None:
                try:
                    os.lseek(fd, 0, 0)
                    os.ftruncate(fd, 0)
                    os.write(fd, json.dumps(st).encode("utf-8"))
                except OSError:
                    pass
                fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)

    def request(self, url, path, mt=40, head=False, hdr=None):
        """回 (http_code, rc, err)。code＝-429：因限流放棄（本次執行之後的請求都不再發）。"""
        if self.gave_up:
            return -429, 0, "gate-gave-up"
        hdr = hdr or Path(str(path) + ".hdr")
        for _ in range(self.max_tries):
            wait = 0.0
            with self._locked() as st:
                now = self.clock()
                until = float(st.get("until", 0))
                if until > now:
                    wait = until - now                      # 別的行程（或自己上一次）吃到 429 留下的冷卻
                else:
                    pause = float(st.get("last", 0)) + self.gap - now
                    if pause > 0:
                        self.sleep(pause)
                    if self.dl is not None and self.dl.expired():
                        return 0, -1, "deadline"
                    code, rc, err = self.http(url, path, mt, head, hdr)
                    st["last"] = self.clock()
                    self.n_req += 1
                    if code != 429:
                        return code, rc, err
                    ra = retry_after(hdr)
                    self.hits += 1
                    self.retry_afters.append(ra)
                    st["until"] = st["last"] + ra + 1
                    wait = ra + 1
            if wait > self.max_single:
                self.gave_up = f"冷卻 {wait:.0f}s 超過單次等待上限 {self.max_single}s（Retry-After {self.retry_afters[-1] if self.retry_afters else '?'}）"
                return -429, 0, "wait-exceeds-single-cap"
            if self.waited + wait > self.max_total:
                self.gave_up = f"累計等待 {self.waited:.0f}s＋這次 {wait:.0f}s 超過累計上限 {self.max_total}s"
                return -429, 0, "wait-exceeds-total-cap"
            self.sleep(wait)
            self.waited += wait
        if self.sticky_tries:
            self.gave_up = f"同一請求連吃 {self.max_tries} 次限流"
        return -429, 0, "too-many-tries"

    def summary(self):
        return {"hits": self.hits, "waited_s": round(self.waited, 1), "retry_after": list(self.retry_afters),
                "gave_up": self.gave_up, "requests": self.n_req, "lock_error": self.lock_error}


class CommonsClient:
    def __init__(self, gate, workdir):
        self.gate, self.workdir = gate, workdir
        self.n = 0

    def api(self, params):
        qs = "&".join(f"{k}={quote(str(v))}" for k, v in {**params, "format": "json"}.items())
        p = self.workdir / f"api-{self.n}.json"
        hp = self.workdir / f"api-{self.n}.hdr"
        self.n += 1
        for _attempt in (1, 2):                              # 429 由 gate 等；這裡只重試一般失敗（5xx、逾時）
            code, rc, err = self.gate.request(f"{COMMONS_API}?{qs}", p, 40, hdr=hp)
            if code == 200 and rc == 0:
                try:
                    return json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    pass
            if code == -429 or (code == 0 and rc == -1):
                return None
        return None


def commons_prefilter(r):
    """資料面可用：有作者與授權、沒被他頁用、點陣圖、寬≥800。不符的不下載縮圖（省請求）。"""
    return bool(r["license"] and r["author"] and not r["used_by"] and r["mime"] in COMMONS_BITMAP and (r["w"] or 0) >= 800)


def run_commons(ctx, boch_future=None):
    out, dl, log, dcfg = ctx["outdir"], ctx["dl"], ctx["log"], ctx["dcfg"]
    cdl = ctx.get("commons_dl") or dl                       # Commons 的牆鐘上限＝--deadline＋允許的等待（等 429 的時間不吃掉別項）
    work = out / "commons-raw"
    work.mkdir(exist_ok=True)
    gate = ctx.get("commons_gate") or CommonsGate(cdl)
    cl = CommonsClient(gate, work)
    titles, why = [], {}

    def add(tt, w):
        for t in tt:
            if t not in why:
                why[t] = w
                titles.append(t)

    def rate_notes():
        sm = gate.summary()
        if sm["lock_error"]:
            log.add("commons", f"鎖檔不可用（{sm['lock_error']}）：退回行程內限流，沒有跨行程排隊")
        if sm["gave_up"]:
            log.add("commons", f"Wikimedia 限流：{sm['gave_up']}；已等 {sm['waited_s']}s、之後的請求不再發（縮圖狀態 -429），該項記 PARTIAL。"
                               f"run_batch 會在寫作前自動補抓；手動補抓：--only commons,contact --into <此夾>")
        elif sm["hits"]:
            log.add("commons", f"Wikimedia 回 429 共 {sm['hits']} 次（Retry-After {sm['retry_after']}s）：依 Retry-After 等了 {sm['waited_s']}s 後從同一個請求接著做，已完成")
        return sm

    errors = 0
    calls = 0
    subcats = []
    for cat in dcfg.get("commons_categories", []):
        d = cl.api({"action": "query", "list": "categorymembers", "cmtitle": cat, "cmtype": "file|subcat", "cmlimit": 60})
        calls += 1
        if d is None:
            errors += 1
            continue
        mem = d.get("query", {}).get("categorymembers", [])
        if not mem:
            log.add("commons", f"分類 {cat} 無內容或不存在")
        add([m["title"] for m in mem if m.get("ns") == 6], f"cat:{cat.replace('Category:', '')}")
        subcats += [(m["title"]) for m in mem if m.get("ns") == 14]
    for sc in subcats[:6]:      # 第一層子分類各取 10 張（地標、車站、地圖等）
        d = cl.api({"action": "query", "list": "categorymembers", "cmtitle": sc, "cmtype": "file", "cmlimit": 10})
        calls += 1
        if d is None:
            errors += 1
            continue
        add([m["title"] for m in d.get("query", {}).get("categorymembers", [])], f"subcat:{sc.replace('Category:', '')}")
    lat, lon = dcfg.get("lat"), dcfg.get("lon")
    if lat and lon:
        d = cl.api({"action": "query", "list": "geosearch", "gscoord": f"{lat}|{lon}", "gsradius": 5000,
                    "gsnamespace": 6, "gslimit": 40})
        calls += 1
        if d is None:
            errors += 1
        else:
            add([m["title"] for m in d.get("query", {}).get("geosearch", [])], "geo:5km")
    # 英文區名後接縣市 id（taoyuan→Taoyuan、new-taipei→New Taipei），不寫死城市
    terms = [dcfg.get("en", "") + " " + str(ctx["county"]).replace("-", " ").title() if dcfg.get("en") else "", ctx["name"]]
    for term in [t for t in terms if t.strip()]:
        d = cl.api({"action": "query", "list": "search", "srnamespace": 6, "srsearch": term, "srlimit": 20})
        calls += 1
        if d is None:
            errors += 1
            continue
        add([m["title"] for m in d.get("query", {}).get("search", [])], f"search:{term}")
    by_src = {}
    for t in titles:
        by_src.setdefault(why[t].split(":")[0], []).append(t)
    titles = []
    while any(by_src.values()) and len(titles) < COMMONS_MAX_CANDIDATES:      # 各來源輪流取，避免單一來源佔滿
        for k in list(by_src):
            if by_src[k] and len(titles) < COMMONS_MAX_CANDIDATES:
                titles.append(by_src[k].pop(0))
    if not titles:
        sm = rate_notes()
        return {"status": "FAIL" if errors else "PARTIAL", "n": 0, "usable": 0, "api_calls": calls, "errors": errors,
                "rows": [], "rate": sm, "reused": 0, "skipped": 0}
    info = {}
    for i in range(0, len(titles), 20):
        batch = titles[i:i + 20]
        # iiurlwidth 用站方標準縮圖寬（COMMONS_THUMB_WIDTH）：非標準寬要現場生成，是限流的主因之一
        d = cl.api({"action": "query", "prop": "imageinfo", "titles": "|".join(batch),
                    "iiprop": "url|extmetadata|size|mime", "iiurlwidth": COMMONS_THUMB_WIDTH})
        calls += 1
        if d is None:
            errors += 1
            continue
        for pg in (d.get("query", {}).get("pages") or {}).values():
            ii = (pg.get("imageinfo") or [None])[0]
            if ii:
                info[pg["title"]] = ii
    used = site_image_usage()
    rows = []
    for t in titles:
        ii = info.get(t)
        if not ii:
            continue
        em = ii.get("extmetadata") or {}

        def g(k):
            return re.sub(r"<[^>]+>", "", htmlmod.unescape((em.get(k) or {}).get("value", ""))).strip()

        fname = nfkc(t.replace("File:", "")).replace("_", " ").strip().lower()
        usedby = sorted(used.get(fname, set()))
        rows.append({"title": t, "why": why[t], "url": ii.get("url", ""), "thumb": ii.get("thumburl", ""),
                     "w": ii.get("width"), "h": ii.get("height"), "mime": ii.get("mime", ""),
                     "author": g("Artist"), "license": g("LicenseShortName"), "license_url": g("LicenseUrl"),
                     "credit": g("Credit"), "date": g("DateTimeOriginal") or g("DateTime"), "desc": g("ImageDescription")[:120],
                     "used_by": usedby, "head": 0})
    # 縮圖下載（upload.wikimedia.org）也走同一個閘（同鎖、同間隔、同冷卻）。
    # 只下載資料面可用的候選（commons_prefilter）；不符的記 -1、不發請求。補抓時（--into）已有的縮圖直接沿用。
    thumbs = out / "commons-raw" / "thumbs"
    thumbs.mkdir(exist_ok=True)
    reuse = ctx.get("commons_reuse") or {}
    n_reused = n_skip = 0
    for n, r in enumerate(rows, 1):
        r["n"] = n
        if cdl.expired():
            break
        # 不對原圖發 HEAD：實測 upload.wikimedia.org 對原圖 HEAD 會直接 429（Retry-After 600）。
        # 改以「縮圖 GET 回 200」當檔案可取得的證據（r["head"] 欄沿用此名，存縮圖 GET 狀態碼）。
        r["head"] = 0
        if not r["thumb"]:
            continue
        if not commons_prefilter(r):
            r["head"] = -1
            n_skip += 1
            continue
        tp = thumbs / f"{n:02d}.jpg"
        src = reuse.get(r["title"])
        if src and Path(src).exists():
            shutil.copyfile(src, tp)
            r["head"] = 200
            r["thumb_path"] = str(tp)
            n_reused += 1
            continue
        c2, _rc, _err = gate.request(r["thumb"], tp, 30, hdr=work / "up.hdr")
        r["head"] = c2
        r["thumb_path"] = str(tp) if c2 == 200 and tp.exists() else ""
    sm = rate_notes()
    hdr = ["n", "title", "來源(查詢)", "寬x高", "mime", "作者", "授權", "授權網址", "日期", "縮圖GET", "已被他頁用", "原圖URL", "說明"]
    lines = ["\t".join(hdr)]
    for r in rows:
        lines.append("\t".join([str(r["n"]), r["title"], r["why"], f"{r['w']}x{r['h']}", r["mime"], r["author"], r["license"],
                                r["license_url"], r["date"], str(r["head"]), ",".join(r["used_by"]) or "-", r["url"],
                                one_line(r["desc"])]))
    (out / "commons.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # 可用：縮圖 GET 200、有授權與作者、非他頁已用、是點陣圖且寬≥800
    for r in rows:
        r["usable"] = bool(r["head"] == 200 and commons_prefilter(r))
    usable = sum(1 for r in rows if r["usable"])
    n_head_bad = sum(1 for r in rows if r["head"] not in (200, -1))
    st = "OK" if rows and errors == 0 and n_head_bad == 0 else ("PARTIAL" if rows else "FAIL")
    if n_head_bad:
        log.add("commons", f"{n_head_bad} 張縮圖 GET 不是 200（-429＝限流略過、0＝無縮圖網址），這些不算可用")
    if n_skip:
        log.add("commons", f"{n_skip} 張資料面不符（缺作者／授權、他頁已用、非點陣圖或寬<800）：不下載縮圖，縮圖GET 欄記 -1")
    if errors:
        log.add("commons", f"{errors} 次 Commons API 失敗（已跳過）")
    return {"status": st, "n": len(rows), "usable": usable, "api_calls": calls, "errors": errors, "rows": rows,
            "rate": sm, "reused": n_reused, "skipped": n_skip}


PIL_SCRIPT = r'''
import json, sys
from PIL import Image, ImageDraw
cfg = json.load(open(sys.argv[1]))
CELL_W, CELL_H = 300, 230
COLS = 4
out = []
items = cfg["items"]
per = cfg["per_sheet"]
for si in range(0, len(items), per):
    chunk = items[si:si + per]
    rows = (len(chunk) + COLS - 1) // COLS
    sheet = Image.new("RGB", (COLS * CELL_W, rows * CELL_H), (245, 245, 245))
    dr = ImageDraw.Draw(sheet)
    try:
        font = None
        from PIL import ImageFont
        font = ImageFont.load_default(size=22)
    except Exception:
        font = None
    for i, it in enumerate(chunk):
        x, y = (i % COLS) * CELL_W, (i // COLS) * CELL_H
        try:
            im = Image.open(it["path"]).convert("RGB")
            im.thumbnail((CELL_W - 6, CELL_H - 34))
            sheet.paste(im, (x + 3, y + 30))
        except Exception:
            dr.text((x + 10, y + 100), "(thumb failed)", fill=(160, 0, 0))
        dr.rectangle([x, y, x + 54, y + 28], fill=(200, 30, 30))
        dr.text((x + 6, y + 2), "#%d" % it["n"], fill=(255, 255, 255), font=font)
    p = "%s-%d.jpg" % (cfg["prefix"], si // per + 1)
    sheet.save(p, quality=82)
    out.append(p)
print(json.dumps(out))
'''


def run_contact(ctx, commons_info):
    out, log = ctx["outdir"], ctx["log"]
    if commons_info is None:
        # Commons 這次沒跑（--skip commons／--only 沒含）＝沒有縮圖可拼，是「略過」不是失敗；
        # 回 SKIP 才不會把整體 STATUS 拉成 PARTIAL（2026-12 南投批 1 工具欠帳）。Commons 跑了卻沒縮圖仍是 FAIL。
        return {"status": "SKIP", "files": []}
    rows = [r for r in (commons_info or {}).get("rows", []) if r.get("thumb_path")]
    if not rows:
        log.add("contact", "沒有可拼的縮圖（Commons 項失敗或無候選）")
        return {"status": "FAIL", "files": []}
    cfgp = out / "commons-raw" / "contact-cfg.json"
    cfgp.write_text(json.dumps({"items": [{"n": r["n"], "path": r["thumb_path"]} for r in rows], "per_sheet": 20,
                                "prefix": str(out / "contact")}), encoding="utf-8")
    pys = []
    for cand in [sys.executable, "/usr/bin/python3", "/opt/homebrew/bin/python3", "/usr/local/bin/python3"]:
        if cand and Path(cand).exists() and cand not in pys:
            pys.append(cand)
    for py in pys:
        try:
            p = subprocess.run([py, "-I", "-c", PIL_SCRIPT, str(cfgp)], capture_output=True, text=True, timeout=120)
        except Exception:
            continue
        if p.returncode == 0:
            try:
                files = json.loads(p.stdout.strip().splitlines()[-1])
                return {"status": "OK", "files": files, "python": py}
            except Exception:
                pass
    log.add("contact", "找不到有 Pillow 的 python（venv 沒有；系統 python 也沒有）；縮圖散檔在 commons-raw/thumbs/")
    return {"status": "FAIL", "files": []}


# ───────────────────────── 摘要 ─────────────────────────

def overall(statuses):
    """BLOCKED（站方擋爬蟲）不算失敗：不參與判定；只剩 BLOCKED 時＝PARTIAL（什麼一手都沒拿到）。"""
    vals = [v for v in statuses.values() if v != "BLOCKED"]
    if not vals:
        return "PARTIAL"
    if all(v == "OK" for v in vals):
        return "OK"
    if all(v == "FAIL" for v in vals):
        return "FAIL"
    return "PARTIAL"


def status_line(items):
    """摘要最後一行。items＝已去掉 SKIP 的 {項: 狀態}。BLOCKED 另註明、不列入失敗／部分項目。"""
    bad = [f"{k}={v}" for k, v in items.items() if v not in ("OK", "BLOCKED")]
    blocked = [k for k, v in items.items() if v == "BLOCKED"]
    line = f"STATUS: {overall(items)}"
    if bad:
        line += "　失敗／部分項目：" + ", ".join(bad)
    if blocked:
        line += "　BLOCKED（非失敗）：" + ", ".join(f"{k}={BLOCKED_SUMMARY}" for k in blocked)
    return line


def fmt_rank(r):
    return "-" if r is None else str(r)


def commons_line(c, status="SKIP"):
    if not c:
        return f"## 5 Commons [{status}]"
    s = f"## 5 Commons [{c['status']}]　候選 {c['n']}、可用 {c['usable']}（縮圖 GET 200＋有作者授權＋未被他頁用＋寬≥800）、API {c['api_calls']} 次、失敗 {c['errors']}（commons.tsv）"
    rt = c.get("rate") or {}
    if rt.get("hits"):
        s += f"　429 {rt['hits']} 次（Retry-After {','.join(str(x) for x in rt['retry_after'])}s）、已等 {rt['waited_s']:.0f}s"
        if rt.get("gave_up"):
            s += f"、放棄：{rt['gave_up']}"
    elif rt.get("gave_up"):
        s += f"　放棄：{rt['gave_up']}"
    return s


def contact_line(ct, status="SKIP"):
    if not ct:
        return f"## 6 拼版 [{status}]"
    return f"## 6 拼版 [{ct['status']}]　" + (" ".join(ct["files"]) if ct["files"] else "無")


def build_summary(ctx, R, statuses, elapsed):
    L = []
    nm = ctx["name"]
    L.append(f"# geo_collect {nm}（{ctx['county']}/{ctx['slug']}）stage={ctx['stage']}　{now_str()}　耗時 {elapsed:.0f}s")
    L.append(f"OUTDIR: {ctx['outdir']}")
    L.append(f"腳本 sha256:{ctx['script_hash']}（git {ctx['git']}）　設定 {ctx['sources_rel']}")
    b = R.get("boch")
    if b:
        L.append(f"## 1 BOCH [{b['status']}]　live {b['tables_live']}/13、備援 {b['tables_cached']}、缺 {len(b['tables_missing'])}")
        L.append(f"- 件數：distName 篩 {b['count_dist']}｜addresses 篩 {b['count_addr']}｜差集（含他縣市同名、只有地號）{b['count_diff']} 件（boch-diff.tsv）")
        L.append("- distName 各表：" + (" ".join(f"{k}:{v}" for k, v in b['by_table_dist'].items()) or "無") +
                 "　addresses 各表：" + (" ".join(f"{k}:{v}" for k, v in b['by_table_addr'].items()) or "無"))
        for p in b["diff_preview"]:
            L.append(f"  差集 {p[0]}｜{p[1]}｜{p[2]}｜dist={p[3]}｜旗標 {p[4]}")
        if b["cached_times"]:
            L.append(f"- BOCH=cached({', '.join(b['cached_times'])})" + ("　**未獨立覆核**：走附錄 Z 手查，不算已查證" if b["not_independent"] else ""))
        if b["tables_missing"]:
            L.append(f"- 缺表（無備援）：{','.join(b['tables_missing'])}")
    else:
        L.append(f"## 1 BOCH [{statuses.get('boch', 'SKIP')}]")
    p = R.get("pop")
    if p and p.get("result"):
        r = p["result"]
        rk = r["rank"]
        L.append(f"## 2 人口與面積 [{p['status']}]　{r['pop_source']}／{r['area_source']}")
        L.append(f"- 人口 {r['population']:,}（男 {r['male']:,}／女 {r['female']:,}）第 {rk['population']}｜戶 {r['households']:,} 第 {fmt_rank(rk['households'])}｜"
                 f"里 {r['li_now']}（戶籍 {r['li_reg']}）第 {fmt_rank(rk['li_now'])}｜鄰 {r['lin_now']}（戶籍 {r['lin_reg']}）第 {fmt_rank(rk['lin_now'])}")
        L.append(f"- 面積 {r['area_km2']} km²（由大到小第 {rk['area_desc']}）｜密度 {r['density']}≈{r['density_int']:,} 人/km²（第 {rk['density']}）｜"
                 f"占全市面積 {r['share_area_pct']}%、人口 {r['share_pop_pct']}%（表六 114 年底人口 {r['pop_year_end_table6']:,.0f}）")
        c = r["city_total"]
        L.append(f"- 全市 {c['population']:,} 人、{c['households']:,} 戶、{c['area_km2']} km²（區面積加總 {c['area_km2_sum_of_districts']}）；共 {r['n_districts']} 區　→ pop.json")
    else:
        L.append(f"## 2 人口與面積 [{statuses.get('pop', 'SKIP')}]　" + ("；".join((p or {}).get("errors", [])) or ""))
    o = R.get("office")
    if o and o["status"] == "BLOCKED":
        L.append(f"## 3 區公所 [BLOCKED]　{BLOCKED_SUMMARY}（原因：{o.get('blocked_reason', '?')}）；公所句一律不得寫成「公所記」，標【無法覆核】")
    elif o:
        L.append(f"## 3 區公所 [{o['status']}]　成功 {o.get('ok', 0)} 頁／失敗 {o.get('bad', 0)} 頁（office-index.tsv；網址｜title｜字數｜HTTP）")
        for pg in o["pages"][:14]:
            tail = pg["error"] if pg["error"] else ""
            L.append(f"- {pg['url']}｜{pg['title'][:30] or '-'}｜{pg['chars']}｜{pg['http']}{'｜' + tail if tail else ''}")
        if len(o["pages"]) > 14:
            L.append(f"- …另 {len(o['pages']) - 14} 頁見 office-index.tsv")
    else:
        L.append(f"## 3 區公所 [{statuses.get('office', 'SKIP')}]")
    k = R.get("kw")
    if k:
        L.append(f"## 4 關鍵詞定位 [{k['status']}]　計畫提到本區 {k.get('plan_lines', 0)} 行→關鍵詞 {k['n_kw']}、命中 {k['n_hits']}（kw-hits.md）")
        if k["zero"]:
            L.append("- 0 命中（前 10；不等於不存在）：" + "、".join(k["zero"]))
    else:
        L.append(f"## 4 關鍵詞定位 [{statuses.get('kw', 'SKIP')}]")
    c = R.get("commons")
    L.append(commons_line(c, statuses.get("commons", "SKIP")))
    ct = R.get("contact")
    L.append(contact_line(ct, statuses.get("contact", "SKIP")))
    notes = ctx["log"].notes
    if notes:
        L.append("## 備註")
        for n in notes[:12]:
            L.append("- " + n[:200])
        if len(notes) > 12:
            L.append(f"- …另 {len(notes) - 12} 則見 run.json")
    L.append(status_line({k: v for k, v in statuses.items() if v != "SKIP"}))
    if len(L) > 60:
        extra = len(L) - 59
        L = L[:58] + [f"…（摘要超過 60 行，截去 {extra} 行，完整見 run.json）", L[-1]]
    return "\n".join(L)


# ───────────────────────── 補抓（--into）：只重跑 Commons 與拼版，結果套回原輸出夾 ─────────────────────────

def load_commons_reuse(target):
    """回 {title: 既有縮圖路徑}：只收上次縮圖 GET＝200 且檔案還在的（補抓時不重抓，只補缺的）。"""
    reuse = {}
    tsv = Path(target) / "commons.tsv"
    if not tsv.exists():
        return reuse
    for ln in tsv.read_text(encoding="utf-8").splitlines()[1:]:
        c = ln.split("\t")
        if len(c) > 9 and c[9] == "200" and c[0].isdigit():
            fp = Path(target) / "commons-raw" / "thumbs" / f"{int(c[0]):02d}.jpg"
            if fp.exists():
                reuse[c[1]] = str(fp)
    return reuse


def finish_backfill(a, ctx, R, statuses, target, staging, t0):
    """補抓結果套回原輸出夾。只有「縮圖 200 的張數沒變少」才換掉舊的 commons.tsv／commons-raw／contact 並改寫 SUMMARY.md、run.json；
    否則原夾不動、只記一筆（避免一次放棄的補抓把上次已抓到的蓋掉）。回退出碼（以 commons／contact 的有效狀態為準）。"""
    new = R.get("commons") or {}
    old_ok = len(load_commons_reuse(target))
    new_ok = sum(1 for r in (new.get("rows") or []) if r.get("head") == 200)
    improved = bool(new.get("rows")) and new_ok >= old_ok
    log = ctx["log"]
    sp, rp = target / "SUMMARY.md", target / "run.json"
    run = json.loads(rp.read_text(encoding="utf-8"))
    merged = dict(run.get("statuses") or {})
    ct = R.get("contact") or {}
    contact_swapped = False
    old_lines = sp.read_text(encoding="utf-8").splitlines()
    old_commons_line = next((x for x in old_lines if x.startswith("## 5 Commons")), "## 5 Commons [?]")
    if improved:
        shutil.rmtree(target / "commons-raw", ignore_errors=True)
        shutil.move(str(staging / "commons-raw"), str(target / "commons-raw"))
        shutil.move(str(staging / "commons.tsv"), str(target / "commons.tsv"))
        merged["commons"] = new["status"]
        if ct.get("files"):
            for f in target.glob("contact-*.jpg"):
                f.unlink()
            files = []
            for f in sorted(staging.glob("contact-*.jpg")):
                shutil.move(str(f), str(target / f.name))
                files.append(str(target / f.name))
            ct["files"] = files
            merged["contact"] = ct["status"]
            contact_swapped = True
    stamp = now_str()
    new_notes = list(log.notes)
    out_l = []
    for ln in old_lines:
        if ln.startswith("STATUS:"):
            continue
        if improved and ln.startswith("## 5 Commons"):
            ln = commons_line(new) + f"　（{stamp} 補抓）"
        elif contact_swapped and ln.startswith("## 6 拼版"):
            ln = contact_line(ct)
        elif improved and (ln.startswith("- [commons]") or (contact_swapped and ln.startswith("- [contact]"))):
            continue
        out_l.append(ln)
    if not any(x.startswith("## 備註") for x in out_l):
        out_l.append("## 備註")
    for n in new_notes:
        out_l.append("- " + n[:200])
    if not improved:
        out_l.append(f"- [commons] {stamp} 補抓未改善（縮圖 200：原 {old_ok} → 補抓 {new_ok}），原輸出沒動")
    items = {k: v for k, v in merged.items() if v != "SKIP"}
    out_l.append(status_line(items))
    sp.write_text("\n".join(out_l) + "\n", encoding="utf-8")
    run["statuses"] = merged
    if improved:
        run.setdefault("results", {})["commons"] = {k: v for k, v in new.items() if k != "rows"}
        if contact_swapped:
            run["results"]["contact"] = ct
        run["notes"] = [n for n in run.get("notes", []) if not n.startswith("[commons]") and not (contact_swapped and n.startswith("[contact]"))]
    run["notes"] = (run.get("notes") or []) + log.notes
    run.setdefault("backfills", []).append({"t": stamp, "improved": improved, "thumbs_ok_before": old_ok, "thumbs_ok_after": new_ok,
                                            "commons_status": new.get("status"), "rate": new.get("rate"), "elapsed_s": round(time.time() - t0, 1)})
    rp.write_text(json.dumps(run, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    shutil.rmtree(staging, ignore_errors=True)
    eff = {k: merged[k] for k in ("commons", "contact") if k in merged and merged[k] != "SKIP"}
    print(f"# geo_collect {ctx['name']}（{ctx['county']}/{ctx['slug']}）--into 補抓 Commons　{stamp}　耗時 {time.time() - t0:.0f}s")
    print(f"OUTDIR: {target}")
    print((commons_line(new) + f"　（{stamp} 補抓）") if improved else (old_commons_line + f"　（{stamp} 補抓未改善：縮圖 200 原 {old_ok} → {new_ok}；放棄原因：{(new.get('rate') or {}).get('gave_up') or '無'}）"))
    if ct.get("files") and contact_swapped:
        print(contact_line(ct))
    print(status_line(eff))
    return EXIT[overall(eff)]


# ───────────────────────── 主流程 ─────────────────────────

def main_run(a):
    t0 = time.time()
    sources = Path(a.sources) if a.sources else ROOT / "docs" / f"{a.county}-sources.yaml"
    if not sources.exists():
        print(f"ERROR 找不到設定檔 {sources}", file=sys.stderr)
        return 2
    cfg = yaml.safe_load(sources.read_text(encoding="utf-8"))
    dcfg = (cfg.get("districts") or {}).get(a.slug)
    if not dcfg:
        print(f"ERROR 設定檔沒有 districts.{a.slug}", file=sys.stderr)
        return 2
    if dcfg.get("name") != a.name:
        print(f"ERROR --name {a.name} 與設定檔 {dcfg.get('name')} 不符", file=sys.stderr)
        return 2
    if a.stage not in STAGES:
        print("ERROR --stage 必須是 " + "|".join(STAGES), file=sys.stderr)
        return 2
    skip = set(filter(None, (a.skip or "").split(",")))
    only = set(filter(None, (a.only or "").split(",")))
    bad = (skip | only) - set(ITEMS)
    if bad:
        print(f"ERROR 未知項目 {bad}；可用 {','.join(ITEMS)}", file=sys.stderr)
        return 2
    enabled = [i for i in ITEMS if (not only or i in only) and i not in skip]
    ts = datetime.now().strftime("%Y%m%d-%H%M")
    target = None
    if a.into:
        target = Path(a.into).expanduser().resolve()
        if not (target / "SUMMARY.md").exists() or not (target / "run.json").exists():
            print(f"ERROR --into {target} 不是 geo_collect 的輸出夾（缺 SUMMARY.md／run.json）", file=sys.stderr)
            return 2
        if not only or not set(enabled) <= {"commons", "contact"}:
            print("ERROR --into 只能搭配 --only commons,contact（補抓不重跑其他項）", file=sys.stderr)
            return 2
        outdir = target / f"_commons-backfill-{ts}"       # 先在暫存夾跑；有改善才換進原夾
    else:
        outdir = Path(a.out).expanduser().resolve() / a.slug / f"{a.stage}-{ts}"
    outdir.mkdir(parents=True, exist_ok=True)
    try:
        gh = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip() or "?"
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "scripts/geo_collect.py"], capture_output=True, text=True, timeout=10).stdout.strip()
        git = gh + ("+modified" if dirty else "")
    except Exception:
        git = "?"
    dl = Deadline(a.deadline)
    log = Log()
    ctx = {"outdir": outdir, "dl": dl, "log": log, "cfg": cfg, "dcfg": dcfg, "county": a.county, "slug": a.slug, "name": a.name,
           "name_norm": norm_name(a.name), "city_name": cfg["city_name"], "stage": a.stage, "cache_from": a.cache_from or [],
           "script_hash": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12], "git": git,
           "sources_rel": str(sources.relative_to(ROOT)) if str(sources).startswith(str(ROOT)) else str(sources)}
    R, statuses = {}, {}
    # Commons：全機共用的閘（跨行程鎖＋間隔＋429 冷卻）。牆鐘上限＝--deadline＋允許的等待，等 429 的時間不吃掉其他項的 --deadline
    cdl = Deadline(a.deadline + a.commons_wait_total)
    ctx["commons_dl"] = cdl
    ctx["commons_gate"] = CommonsGate(cdl, max_single=a.commons_wait_single, max_total=a.commons_wait_total)
    if target:
        ctx["commons_reuse"] = load_commons_reuse(target)
    guard = lambda name, fn: _guard(name, fn, log)
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        futs = {}
        if "boch" in enabled:
            futs["boch"] = ex.submit(guard("boch", lambda: run_boch(ctx)))
        if "pop" in enabled:
            futs["pop"] = ex.submit(guard("pop", lambda: run_pop(ctx)))
        if "office" in enabled:
            futs["office"] = ex.submit(guard("office", lambda: run_office(ctx)))
        if "commons" in enabled:
            futs["commons"] = ex.submit(guard("commons", lambda: run_commons(ctx)))
        if "kw" in enabled:        # kw 只等 office，不等 Commons（Commons 可能在等 429 冷卻，別拖住其他項）
            def _kw():
                off = futs["office"].result() if "office" in futs else None
                return guard("kw", lambda: run_kw(ctx, off or {"status": "FAIL"}))()
            futs["kw"] = ex.submit(_kw)
        for k, f in futs.items():
            R[k] = f.result()
    if "contact" in enabled:
        R["contact"] = guard("contact", lambda: run_contact(ctx, R.get("commons")))()
    for i in ITEMS:
        statuses[i] = (R[i] or {}).get("status", "FAIL") if i in R and R[i] else ("SKIP" if i not in enabled else "FAIL")
    if target:
        return finish_backfill(a, ctx, R, statuses, target, outdir, t0)
    summary = build_summary(ctx, R, statuses, time.time() - t0)
    (outdir / "SUMMARY.md").write_text(summary + "\n", encoding="utf-8")
    run = {"args": vars(a), "script_sha256_12": ctx["script_hash"], "git": git, "elapsed_s": round(time.time() - t0, 1),
           "statuses": statuses, "notes": log.notes,
           "results": {k: ({kk: vv for kk, vv in v.items() if kk not in ("rows",)} if isinstance(v, dict) else v) for k, v in R.items()}}
    (outdir / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    shutil.rmtree(outdir / "commons-raw" / "thumbs", ignore_errors=True) if a.drop_thumbs else None
    print(summary)
    st = overall({k: v for k, v in statuses.items() if v != "SKIP"})
    return EXIT[st]


def _guard(name, fn, log):
    def run():
        try:
            return fn()
        except Exception as e:  # 任何一項炸掉＝該項 FAIL，其餘照跑
            import traceback
            log.add(name, f"例外 {type(e).__name__}: {e} | {traceback.format_exc().splitlines()[-3][:150]}")
            return {"status": "FAIL"}
    return run


# ───────────────────────── selftest（離線，固定 fixture）─────────────────────────

# 桃園市政府民政局 115 年 10 月人口檔（資料集 168351）：區、里現有、里戶籍、鄰現有、鄰戶籍、戶數（男列）、男、女。
# 對照值：計畫 §7、批 5 紅隊報告（龜山 190,727 人第 5、89,323 戶、36 里 918 鄰；新屋 49,772 人、20,423 戶、23 里 271 鄰）。
_FIX_POP = [
    ("桃園區", 85, 85, 1794, 1793, 211818, 229384, 249096), ("中壢區", 91, 91, 2005, 2000, 192943, 213148, 225601),
    ("大溪區", 28, 28, 679, 679, 37990, 47193, 46058), ("楊梅區", 41, 41, 1014, 1004, 75705, 91126, 92068),
    ("蘆竹區", 39, 39, 690, 689, 71446, 83851, 86961), ("大園區", 22, 22, 431, 429, 39699, 46309, 45495),
    ("龜山區", 36, 36, 918, 912, 89323, 93354, 97373), ("八德區", 52, 52, 1377, 1377, 90142, 106813, 110065),
    ("龍潭區", 32, 32, 906, 906, 51599, 62664, 63873), ("平鎮區", 46, 46, 1495, 1487, 91055, 111646, 115140),
    ("新屋區", 23, 23, 271, 271, 20423, 26190, 23582), ("觀音區", 24, 24, 419, 417, 32797, 40260, 38198),
    ("復興區", 10, 10, 125, 125, 4184, 6855, 6417),
]
# 表六 114 年底（桃園段＋前後鄰列，列名保留全形空白、※、多重空白的原樣）：面積取自計畫 §7。
_FIX_T6 = [
    ["臺  北  市　", 2439507.0, 271.7997, 8975.38], ["　北投區　", 235678.0, 56.8216, 4147.68],
    ["桃  園  市　", 2355106.0, 1220.954, 1928.9], ["　桃園區　", 478487.0, 34.8046, 13747.8],
    ["　中壢區　", 439213.0, 76.52, 5739.8], ["    大溪區", 93799.0, 105.1206, 892.3],
    ["    楊梅區", 182837.0, 89.1229, 2051.5], ["　蘆竹區　", 170556.0, 75.5025, 2258.9],
    ["　大園區　", 89713.0, 87.3925, 1026.6], ["　龜山區　", 188328.0, 72.0177, 2615.0],
    ["　八德區　", 216058.0, 33.7111, 6409.1], ["　龍潭區　", 127360.0, 75.2341, 1692.8],
    ["　平鎮區　", 228210.0, 47.7532, 4778.9], ["　新屋區　", 49723.0, 85.0166, 584.9],
    ["　觀音區　", 77526.0, 87.9807, 881.2], ["※復興區　", 13296.0, 350.7775, 37.9],
    ["臺  中  市　", 2868465.0, 2214.8968, 1295.1], ["　中　區　", 18029.0, 0.8803, 20480.5],
]


# 南投縣 115 年 10 月底（戶政司 m0s8 工作表「南投縣」的列形：表頭 3 列＋縣合計列＋13 鄉鎮市，信義、仁愛帶 ※）。
_FIX_XLS_POP = [
    ["", "", "中華民國115年10月底", "", ""], ["區  域  別", "戶    數", "人        口        數", "", ""], ["", "", "計", "男", "女"],
    ["南投縣", 190704.0, 465596.0, 236016.0, 229580.0],
    ["南投市", 38566.0, 95342.0, 47319.0, 48023.0], ["埔里鎮", 31167.0, 75552.0, 37201.0, 38351.0],
    ["草屯鎮", 38386.0, 98245.0, 48795.0, 49450.0], ["竹山鎮", 21087.0, 49337.0, 25077.0, 24260.0],
    ["集集鎮", 4440.0, 10194.0, 5246.0, 4948.0], ["名間鄉", 13553.0, 34054.0, 17897.0, 16157.0],
    ["鹿谷鄉", 7772.0, 15280.0, 8131.0, 7149.0], ["中寮鄉", 5623.0, 12736.0, 6955.0, 5781.0],
    ["魚池鄉", 5746.0, 13942.0, 7294.0, 6648.0], ["國姓鄉", 7041.0, 15694.0, 8462.0, 7232.0],
    ["水里鄉", 7123.0, 15252.0, 7947.0, 7305.0], ["※信義鄉", 5239.0, 14766.0, 7875.0, 6891.0],
    ["※仁愛鄉", 4961.0, 15202.0, 7817.0, 7385.0],
]
# 同縣表六 114 年底面積（research.md §A3）。
_FIX_XLS_T6 = [["南投縣", 0.0, 4106.436, 0.0]] + [[n, 0.0, a, 0.0] for n, a in (
    ("南投市", 71.6021), ("埔里鎮", 162.2227), ("草屯鎮", 104.0327), ("竹山鎮", 247.3339), ("集集鎮", 49.7268),
    ("名間鄉", 83.0955), ("鹿谷鄉", 141.8981), ("中寮鄉", 146.6541), ("魚池鄉", 121.3735), ("國姓鄉", 175.7042),
    ("水里鄉", 106.8424), ("信義鄉", 1422.4188), ("仁愛鄉", 1273.5312))]


class _FakeClock:
    """假時鐘：sleep 只把時間往前撥、不真等。"""
    def __init__(self, t=1_000_000.0):
        self.t, self.sleeps = t, []

    def now(self):
        return self.t

    def sleep(self, x):
        self.sleeps.append(round(x, 3))
        self.t += x


_GATE_CHILD = r"""
import sys, time, importlib.util
spec = importlib.util.spec_from_file_location("gc", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
lock, logf, tag, n, gap = sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), float(sys.argv[6])
def http(url, path, mt, head, hdr):
    t0 = time.time(); time.sleep(0.04); t1 = time.time()
    with open(logf, "a") as f:
        f.write("%.4f %.4f %s\n" % (t0, t1, tag))
    return 200, 0, ""
g = m.CommonsGate(None, gap=gap, lock_path=lock, http=http)
for i in range(n):
    g.request("u", "/dev/null")
"""


def _fake_commons_world(state):
    """替身 curl：只認 Commons API／縮圖網址。state 控制縮圖的 429：thumb_429={縮圖檔名: [Retry-After, ...]}（依序吃光才回 200）。"""
    def fake_curl(url, out_path, max_time=40, extra=None, ua=None, head=False, dl=None, hdr=None):
        state.setdefault("log", []).append(url)
        q = parse_qs(urlparse(url).query)
        if "upload.wikimedia.org" in url:
            name = url.rsplit("/", 1)[-1]
            seq = state.get("thumb_429", {}).get(name) or []
            if seq:
                ra = seq.pop(0)
                if hdr:
                    Path(hdr).write_text(f"HTTP/2 429 \r\nretry-after: {ra}\r\n\r\n")
                return 429, 0, ""
            Path(out_path).write_bytes(b"JPEG-" + name.encode())
            state.setdefault("thumb_ok", []).append(name)
            return 200, 0, ""
        if state.get("api_429"):
            ra = state["api_429"].pop(0)
            if hdr:
                Path(hdr).write_text(f"HTTP/2 429 \r\nretry-after: {ra}\r\n\r\n")
            return 429, 0, ""
        if q.get("list") == ["categorymembers"]:
            body = {"query": {"categorymembers": [{"ns": 6, "title": f"File:T{i}.jpg"} for i in range(1, 5)]}}
        elif q.get("list") == ["search"]:
            body = {"query": {"search": []}}
        elif q.get("prop") == ["imageinfo"]:
            pages = {}
            for i, t in enumerate(q["titles"][0].split("|")):
                nm = t.replace("File:", "")
                pages[str(i)] = {"title": t, "imageinfo": [{"url": f"https://upload.wikimedia.org/orig/{nm}", "thumburl": f"https://upload.wikimedia.org/thumb/{nm}",
                                                           "width": 1200, "height": 800, "mime": "image/jpeg",
                                                           "extmetadata": {"Artist": {"value": "A"}, "LicenseShortName": {"value": "CC BY 4.0"}}}]}
            body = {"query": {"pages": pages}}
        else:
            body = {}
        Path(out_path).write_text(json.dumps(body), encoding="utf-8")
        return 200, 0, ""
    return fake_curl


def selftest_commons(check):
    """Commons 閘（鎖、間隔、429 冷卻、PARTIAL、補抓）。全部用替身 HTTP 與假時鐘，不連網、不真等。"""
    tmp = Path(tempfile.mkdtemp(prefix="geo_collect_commons_selftest_"))
    try:
        lock = tmp / "lock"

        def gate(clk, calls, resp, **kw):
            def http(url, path, mt, head, hdr):
                calls.append(clk.now())
                r = resp.pop(0) if resp else 200
                if r == 200:
                    return 200, 0, ""
                Path(hdr).write_text(f"HTTP/2 429 \r\nretry-after: {r}\r\n\r\n")
                return 429, 0, ""
            return CommonsGate(None, gap=kw.pop("gap", 3.1), lock_path=kw.pop("lock", lock), sleep=clk.sleep, clock=clk.now, http=http, **kw)

        # 1) 429（Retry-After 600）→ 冷卻 → 從同一個請求接著做、成功
        lock.unlink(missing_ok=True)
        clk, calls = _FakeClock(), []
        g = gate(clk, calls, [600])
        code = g.request("u", tmp / "o")[0]
        check("閘1 429 後等 Retry-After＋1 再從同一請求接著做→200", (code, len(calls), 601.0 in clk.sleeps, g.hits, g.gave_up, round(g.waited)), (200, 2, True, 1, "", 601))
        # 2) 單次 Retry-After 超過上限→放棄；之後不再發請求
        lock.unlink(missing_ok=True)
        clk, calls = _FakeClock(), []
        g = gate(clk, calls, [2000])
        code = g.request("u", tmp / "o")[0]
        code2 = g.request("u", tmp / "o")[0]
        check("閘2 單次上限（900）：Retry-After 2000→放棄、沒有真的去等、之後請求不再發", (code, code2, len(calls), bool(g.gave_up), 2001.0 in clk.sleeps), (-429, -429, 1, True, False))
        # 3) 累計上限：三次 600（每次 601）→前兩次等、第三次超過 1800 放棄
        lock.unlink(missing_ok=True)
        clk, calls = _FakeClock(), []
        g = gate(clk, calls, [600, 600, 600])
        code = g.request("u", tmp / "o")[0]
        check("閘3 累計上限（1800）：等兩次（1202s）後第三次放棄", (code, round(g.waited), g.hits, "累計" in g.gave_up), (-429, 1202, 3, True))
        # 4) 請求間隔：連續請求至少相隔 gap
        lock.unlink(missing_ok=True)
        clk, calls = _FakeClock(), []
        g = gate(clk, calls, [])
        for _ in range(4):
            g.request("u", tmp / "o")
        check("閘4 連續請求間隔 ≥3.1 秒", all(b - a >= 3.1 - 1e-6 for a, b in zip(calls, calls[1:])), True)
        # 5) 冷卻跨行程共用：另一個行程（同鎖檔）留下冷卻 50 秒→這個閘先等到冷卻結束才發請求
        lock.unlink(missing_ok=True)
        clk, calls = _FakeClock(), []
        lock.write_text(json.dumps({"last": clk.now(), "until": clk.now() + 50}))
        g = gate(clk, calls, [])
        code = g.request("u", tmp / "o")[0]
        check("閘5 別的行程留下的冷卻：等完才發（不去撞）", (code, calls[0] >= 1_000_050.0, g.hits), (200, True, 0))
        # 6) 兩個真行程同時打：請求在時間上不重疊、間隔 ≥ gap；對照組（各用各的鎖）會重疊（證明這個測法抓得到）
        script = Path(__file__).resolve()

        def two_procs(tag, lock_a, lock_b, gap, n):
            logf = tmp / f"{tag}.log"
            logf.unlink(missing_ok=True)
            ps = [subprocess.Popen([sys.executable, "-c", _GATE_CHILD, str(script), str(lk), str(logf), t, str(n), str(gap)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                  for t, lk in (("A", lock_a), ("B", lock_b))]
            errs = [pp.communicate(timeout=120)[1].decode()[-200:] for pp in ps]
            rows = sorted((float(x.split()[0]), float(x.split()[1]), x.split()[2]) for x in logf.read_text().splitlines()) if logf.exists() else []
            return rows, errs
        rows, errs = two_procs("locked", tmp / "shared.lock", tmp / "shared.lock", 0.2, 5)
        overlap = sum(1 for a, b in zip(rows, rows[1:]) if b[0] < a[1])
        check("閘6 兩個行程共用鎖：10 個請求都發出、彼此不重疊、間隔 ≥ gap", (len(rows), overlap, all(b[0] - a[0] >= 0.2 - 0.02 for a, b in zip(rows, rows[1:])), {r[2] for r in rows}), (10, 0, True, {"A", "B"}), )
        rows, errs = two_procs("unlocked", tmp / "x.lock", tmp / "y.lock", 0.0, 8)
        overlap2 = sum(1 for a, b in zip(rows, rows[1:]) if b[0] < a[1])
        check("閘6 對照：各用各的鎖（＝沒有跨行程鎖）時請求會重疊（測法抓得到）", overlap2 > 0, True)
        # 7) 沒有鎖檔可用（目錄不存在）：退回行程內限流、不崩、記 lock_error
        clk, calls = _FakeClock(), []
        g = gate(clk, calls, [5], lock=tmp / "no_such_dir" / "lock")
        code = g.request("u", tmp / "o")[0]
        check("閘7 鎖檔不可用：退回行程內（仍會依 Retry-After 等）、記 lock_error", (code, bool(g.lock_error), g.hits), (200, True, 1))

        # 8) 整條 main_run（--only commons）：429 等完續做／超過上限 PARTIAL／補抓套回
        import io
        import types
        sy = tmp / "src.yaml"
        sy.write_text(yaml.safe_dump({"city_name": "測試市", "districts": {"tst": {"name": "測試區", "commons_categories": ["Category:Test"]}}}, allow_unicode=True), encoding="utf-8")
        real_curl, real_time, real_sleep, real_lock, real_gap = curl, time.time, time.sleep, COMMONS_LOCK, COMMONS_GAP
        warp = [0.0]
        slept = []

        def fsleep(x):
            slept.append(x)
            warp[0] += x

        def run_main(state, out, only="commons", into=None, single=900, total=1800):
            globals()["curl"] = _fake_commons_world(state)
            a = types.SimpleNamespace(sources=str(sy), county="x", slug="tst", name="測試區", stage="prep", out=str(out), skip=None, only=only, deadline=1500,
                                      cache_from=None, drop_thumbs=False, commons_wait_single=single, commons_wait_total=total, into=into)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main_run(a)
            return rc, buf.getvalue()
        try:
            time.time = lambda: real_time() + warp[0]
            time.sleep = fsleep
            globals()["COMMONS_LOCK"] = str(tmp / "world.lock")
            globals()["COMMONS_GAP"] = 0.0
            # 8a 縮圖 #2 吃 429（600）→ 等 601 秒 → 從同一請求接著做、全部完成
            st = {"thumb_429": {"T2.jpg": [600]}}
            rc, txt = run_main(st, tmp / "o1")
            d1 = next((tmp / "o1" / "tst").glob("prep-*"))
            n_t2 = sum(1 for u in st["log"] if u.endswith("/T2.jpg"))
            check("閘8a main_run：429 等完接著做→STATUS OK、退出碼 0、T2 縮圖請求兩次、四張都下載", (rc, "429 1 次" in txt, 601 in slept, n_t2, len(st["thumb_ok"])), (0, True, True, 2, 4))
            # 8b 縮圖 #3 吃 429（600）、首跑用短上限（60/120，run_batch 首跑的設定）→ 放棄、PARTIAL、之後的縮圖不再請求
            slept.clear()
            st = {"thumb_429": {"T3.jpg": [600]}}
            rc, txt = run_main(st, tmp / "o2", single=60, total=120)
            d2 = next((tmp / "o2" / "tst").glob("prep-*"))
            tsv = (d2 / "commons.tsv").read_text(encoding="utf-8").splitlines()
            heads = [ln.split("\t")[9] for ln in tsv[1:]]
            check("閘8b main_run：超過上限→PARTIAL（退出碼 10）、前兩張 200、之後記 -429 且不再請求、沒有去等 601 秒", (rc, heads, any(u.endswith("/T4.jpg") for u in st["log"]), 601 in slept, "放棄" in txt), (10, ["200", "200", "-429", "-429"], False, False, True))
            before = (d2 / "commons.tsv").read_bytes()
            # 8c 補抓但立刻又被冷卻擋（鎖檔裡的冷卻 600 秒 > 單次上限 60）：沒有改善→原夾不動、只記一筆
            st = {}
            rc, txt = run_main(st, tmp / "o2", only="commons", into=str(d2), single=60, total=120)
            check("閘8c 補抓被冷卻擋：未改善→原 commons.tsv 沒動、SUMMARY 記一筆、暫存夾已清、退出碼 10", (rc, (d2 / "commons.tsv").read_bytes() == before, "補抓未改善" in (d2 / "SUMMARY.md").read_text(encoding="utf-8"),
                  not list(d2.glob("_commons-backfill-*")), "STATUS: PARTIAL" in txt), (10, True, True, True, True))
            # 8d 冷卻過了（時間往後撥）→ 補抓：只補缺的兩張（沿用前兩張）、改善、套回原夾、STATUS OK
            warp[0] += 700
            st = {}
            rc, txt = run_main(st, tmp / "o2", only="commons", into=str(d2))
            thumbs_req = [u.rsplit("/", 1)[-1] for u in st["log"] if "upload.wikimedia.org" in u]
            sm = (d2 / "SUMMARY.md").read_text(encoding="utf-8")
            run = json.loads((d2 / "run.json").read_text(encoding="utf-8"))
            heads = [ln.split("\t")[9] for ln in (d2 / "commons.tsv").read_text(encoding="utf-8").splitlines()[1:]]
            check("閘8d 補抓成功：只請求缺的兩張縮圖、套回原夾（tsv 四張 200、SUMMARY 5 號行 OK、STATUS OK、run.json 有 backfills）、退出碼 0",
                  (rc, sorted(thumbs_req), heads, "## 5 Commons [OK]" in sm, "STATUS: OK" in sm, len(run.get("backfills", [])), run["statuses"]["commons"]),
                  (0, ["T3.jpg", "T4.jpg"], ["200"] * 4, True, True, 2, "OK"))
            check("閘8d 補抓後縮圖檔四張都在原夾", len(list((d2 / "commons-raw" / "thumbs").glob("*.jpg"))), 4)
            # 8e API 階段吃 429（600）：等完從同一個 API 請求接著做→成功
            st = {"api_429": [600]}
            slept.clear()
            rc, txt = run_main(st, tmp / "o3")
            check("閘8e main_run：API 請求吃 429 一樣等完接著做→OK", (rc, 601 in slept), (0, True))
        finally:
            time.time, time.sleep = real_time, real_sleep
            globals()["curl"] = real_curl
            globals()["COMMONS_LOCK"], globals()["COMMONS_GAP"] = real_lock, real_gap
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def selftest():
    fails = []

    def check(label, got, want):
        if got != want:
            fails.append(f"{label}: got {got!r} want {want!r}")

    cols = {"district": "區域別", "sex": "性別", "pop": "人口數", "households": "戶數", "li_now": "li", "li_reg": "lr",
            "lin_now": "ni", "lin_reg": "nr"}
    rows = []
    for d, li, lr, ni, nr, hh, m, f in _FIX_POP:
        rows.append({"區域別": d, "li": str(li), "lr": str(lr), "ni": str(ni), "nr": str(nr), "戶數": str(hh), "性別": "男", "人口數": str(m)})
        rows.append({"區域別": d, "li": "", "lr": "", "ni": "", "nr": "", "戶數": "", "性別": "女", "人口數": str(f)})
    pop = parse_pop_rows(rows, cols)
    t6, city6 = parse_table6(_FIX_T6, "桃園市")
    check("t6 區數（取縣市總表之外、底下收得到區的那一列）", len(t6), 13)
    check("t6 不含臺中市中區", "中區" in t6, False)
    check("t6 市面積", city6["area"], 1220.954)
    check("t6 復興（※前綴）", t6["復興區"]["area"], 350.7775)
    # 計畫 §7 的 13 區人口
    plan_pop = {"桃園區": 478480, "中壢區": 438749, "大溪區": 93251, "楊梅區": 183194, "蘆竹區": 170812, "大園區": 91804,
                "龜山區": 190727, "八德區": 216878, "龍潭區": 126537, "平鎮區": 226786, "新屋區": 49772, "觀音區": 78458, "復興區": 13272}
    for d, v in plan_pop.items():
        check(f"人口 {d}", pop[d]["pop"], v)
    check("全市人口", sum(p["pop"] for p in pop.values()), 2358720)
    gs = compute_pop(pop, t6, city6, "龜山區", "fixture", "fixture")
    check("龜山 戶", gs["households"], 89323)
    check("龜山 里/鄰", (gs["li_now"], gs["lin_now"], gs["lin_reg"]), (36, 918, 912))
    check("龜山 名次 人口/面積/密度", (gs["rank"]["population"], gs["rank"]["area_desc"], gs["rank"]["density"]), (5, 10, 5))
    check("龜山 戶數名次", gs["rank"]["households"], 5)
    check("龜山 里名次", gs["rank"]["li_now"], 7)
    check("龜山 密度", gs["density_int"], 2648)
    check("龜山 占比", round(gs["share_area_pct"], 2), 5.90)
    check("全市戶數", gs["city_total"]["households"], 1009124)
    xs = compute_pop(pop, t6, city6, "新屋區", "fixture", "fixture")
    check("新屋 名次 人口/面積", (xs["rank"]["population"], xs["rank"]["area_desc"]), (12, 6))
    check("新屋 戶/里/鄰", (xs["households"], xs["li_now"], xs["lin_now"]), (20423, 23, 271))
    check("新屋 密度", xs["density_int"], 585)
    dx = compute_pop(pop, t6, city6, "大溪區", "fixture", "fixture")
    check("大溪 人口名次/面積名次", (dx["rank"]["population"], dx["rank"]["area_desc"]), (9, 2))
    check("大溪 密度", round(dx["density"]), 887)
    fx = compute_pop(pop, t6, city6, "復興區", "fixture", "fixture")
    check("復興 人口/面積/密度名次", (fx["rank"]["population"], fx["rank"]["area_desc"], fx["rank"]["density"]), (13, 1, 13))
    check("復興 占比", round(fx["share_area_pct"], 2), 28.73)
    check("norm_name", norm_name("※復興區　"), "復興區")
    check("norm_name 台", norm_name("台  北  市"), "臺北市")

    # 南投：戶政司 m0s8 xls 人口（離線 fixture＝工作表列形；不連網）
    xcols = {"district": 0, "households": 1, "pop": 2, "male": 3, "female": 4}
    xpop = parse_pop_xls(_FIX_XLS_POP, xcols, "南投縣")
    check("xls 區數（略表頭與縣合計列）", len(xpop), 13)
    check("xls 不含縣合計列", "南投縣" in xpop, False)
    check("xls 集集 人口/男/女/戶", (xpop["集集鎮"]["pop"], xpop["集集鎮"]["male"], xpop["集集鎮"]["female"], xpop["集集鎮"]["households"]), (10194, 5246, 4948, 4440))
    check("xls ※ 去除", "信義鄉" in xpop and "※信義鄉" not in xpop, True)
    check("xls 全縣人口（區加總不重複計縣合計）", sum(v["pop"] for v in xpop.values()), 465596)
    xt6, xcity6 = parse_table6(_FIX_XLS_T6, "南投縣")
    xjj = compute_pop(xpop, xt6, xcity6, "集集鎮", "fixture", "fixture")
    check("xls 集集 名次 人口/戶/面積", (xjj["rank"]["population"], xjj["rank"]["households"], xjj["rank"]["area_desc"]), (13, 13, 13))
    check("xls 里鄰查無＝None 不編", (xjj["li_now"], xjj["lin_now"], xjj["rank"]["li_now"], xjj["rank"]["lin_now"]), (None, None, None, None))
    check("xls 全縣戶數", xjj["city_total"]["households"], 190704)
    # BLOCKED：站方擋爬蟲的辨識與不拖垮整體狀態
    check("block 403 WAF", classify_block(403, 0, b"This transfer is blocked by a Web Application Firewall").startswith("WAF 403"), True)
    check("block 403 一般", classify_block(403, 0, b"x"), "HTTP 403 拒絕存取")
    check("block 302 迴圈 rc=47", classify_block(302, 47, b"").startswith("重導迴圈"), True)
    check("block SSL rc=60", classify_block(0, 60, b"").startswith("SSL"), True)
    check("非被擋：200／404／逾時", (classify_block(200, 0), classify_block(404, 0), classify_block(0, 28)), ("", "", ""))
    check("overall BLOCKED 不算失敗", overall({"pop": "OK", "office": "BLOCKED", "boch": "OK"}), "OK")
    check("overall 有 FAIL 仍 PARTIAL", overall({"pop": "OK", "office": "BLOCKED", "boch": "FAIL"}), "PARTIAL")
    check("overall 只剩 BLOCKED", overall({"office": "BLOCKED"}), "PARTIAL")
    sl = status_line({"pop": "OK", "office": "BLOCKED"})
    check("STATUS 行註明無公所一手", sl.startswith("STATUS: OK") and "公所站擋爬蟲，無公所一手" in sl and "失敗／部分項目" not in sl, True)
    _tmp = Path(tempfile.mkdtemp(prefix="geo_collect_selftest_"))
    try:
        _log = Log()
        _ro = run_office({"outdir": _tmp, "dl": Deadline(30), "log": _log, "cfg": {}, "dcfg": {"office_host": "www.jiji.gov.tw", "office_blocked": "WAF 403"}})
        check("office_blocked 標記＝BLOCKED 且不發請求", (_ro["status"], _ro["pages"], _ro["blocked_reason"]), ("BLOCKED", [], "WAF 403"))
        check("office_blocked 備註含無公所一手", any("無公所一手" in n for n in _log.notes), True)
        check("kw 遇 office BLOCKED＝BLOCKED（不是 FAIL）",
              run_kw({"outdir": _tmp, "log": _log, "cfg": {"plan": "scripts/geo_collect.py"}, "dcfg": {}, "name": "集集鎮"}, _ro)["status"], "BLOCKED")
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)

    # BOCH：distName 與 addresses 兩種篩的差集；NFKC；他縣市同名
    compat = "獵"   # 「獵」相容字
    recs = [
        {"caseId": "1", "caseName": "龜山憲光二村", "addresses": [{"cityName": "桃園市", "distName": "龜山區", "address": "桃園市龜山區文化三路"}]},
        {"caseId": "2", "caseName": "只有地址文字", "addresses": [{"cityName": "桃園市", "distName": "", "address": "桃園市龜山區某路1號"}]},
        {"caseId": "3", "caseName": "他縣市同名", "addresses": [{"cityName": "新北市", "distName": "新店區", "address": "新北市新店區龜山區段"}]},
        {"caseId": "4", "caseName": "行政區欄有、地址無", "addresses": [{"cityName": "桃園市", "distName": "龜山區", "address": "某段100地號"}]},
        {"caseId": "5", "caseName": "地號在龜山", "addresses": [{"cityName": "新北市", "distName": "林口區", "address": "x"}],
         "landlotList": [{"cityName": "桃園市", "distName": "龜山區", "landNo": "a", "landSerialNo": "1"}]},
        {"caseId": "6", "caseName": "無關", "addresses": [{"cityName": "桃園市", "distName": "新屋區", "address": "新屋"}]},
        {"caseId": "7", "caseName": "相容字 桃園市" + compat, "addresses": [{"cityName": "桃園市", "distName": "龜山區", "address": "桃園市龜山區"}]},
    ]
    res = {r["caseId"]: fl for r, fl in boch_classify(recs, "桃園市", "龜山區")}
    check("BOCH 命中案號", sorted(res), ["1", "2", "3", "4", "5", "7"])
    check("BOCH D 計數", sum(1 for f in res.values() if f["D"]), 3)
    check("BOCH A 計數", sum(1 for f in res.values() if f["A"]), 4)
    check("案 2 只有 A（distName 空白、地址文字有區名）", (res["2"]["D"], res["2"]["A"]), (False, True))
    check("案 4 D 與 A 皆是（A⊇D）", (res["4"]["D"], res["4"]["A"]), (True, True))
    check("案 3 為 X（他縣市同名）", (res["3"]["X"], res["3"]["A"]), (True, False))
    check("案 5 為 L（只有地號）", res["5"]["L"], True)
    check("NFKC 相容字", nfkc("桃園" + compat), "桃園獵")

    # HTML → 文字、title、canonical
    h = ("<html><head><title> 桃園市龜山區公所-認識本區 </title><link rel='canonical' href='https://x/cp.aspx?n=1'>"
         "<style>a{}</style></head><body><nav><a href='/cp.aspx?n=7692'>本所沿革</a></nav>"
         "<p>全區總面積 72.0177平方公里</p><script>var a=1;</script><div>龜崙社<br>民國 55 年</div></body></html>")
    txt, title, canon, links = html_to_text(h.encode("utf-8"))
    check("html title", title, "桃園市龜山區公所-認識本區")
    check("html canonical", canon, "https://x/cp.aspx?n=1")
    check("html 去 script/style", ("var a" in txt or "a{}" in txt), False)
    check("html 內文", "全區總面積 72.0177平方公里" in txt and "龜崙社" in txt, True)
    check("html 連結", links, [("/cp.aspx?n=7692", "本所沿革")])
    _plan = "南投縣有十三鄉鎮市。\n草屯鎮在南投縣。\n南投市是縣治「南投市公所」。"
    _k1, _n1 = extract_keywords(_plan, "南投市", [], "南投縣")
    _k2, _n2 = extract_keywords(_plan, "草屯鎮", [], "南投縣")
    check("簡稱＝縣名簡稱（南投市）只定位含全名的行", (_n1, _n2), (1, 1))
    check("office_pages 整數＝cp.aspx", office_page_url("https://x.tycg.gov.tw", 6261), ("https://x.tycg.gov.tw/cp.aspx?n=6261", "n6261"))
    _u1, _p1 = office_page_url("https://www.puli.gov.tw", "/Content_List.aspx?n=5")
    _u2, _p2 = office_page_url("https://www.puli.gov.tw", "https://other.gov.tw/a/b")
    check("office_pages 路徑／完整網址原樣用", (_u1, _u2, _p1 != _p2 and _p1.startswith("u")), ("https://www.puli.gov.tw/Content_List.aspx?n=5", "https://other.gov.tw/a/b", True))

    # 關鍵詞
    plan = "批 5 龜山：面積 72.0177 km²、民國 55 年自新路村分出陸光村，〈本所沿革〉記龜崙社；「竹林山寺」。\n他區：中壢 91 里\n"
    kws, n = extract_keywords(plan, "龜山區", ["龜崙社"])
    kw_set = {k for k, _ in kws}
    check("關鍵詞行數", n, 1)
    check("關鍵詞含區名", {"龜山區", "龜山"} <= kw_set, True)
    check("關鍵詞含數字年份書名號引號", {"72.0177km²", "民國55年", "本所沿革", "竹林山寺"} <= kw_set, True)
    check("關鍵詞不含他區行", "91里" in kw_set, False)
    hits, zero = locate_keywords([("龜崙社", "x"), ("不存在詞", "x")], {"n7692": "a\n龜崙社早期\nb"})
    check("定位命中", (len(hits), hits[0][3], zero), (1, 2, ["不存在詞"]))

    # Commons 檔名、站內使用
    u = "https://upload.wikimedia.org/wikipedia/commons/thumb/b/b7/Fengshukeng_%E6%A5%93_-_panoramio.jpg/1280px-Fengshukeng_%E6%A5%93_-_panoramio.jpg"
    u0 = "https://upload.wikimedia.org/wikipedia/commons/b/b7/Fengshukeng_%E6%A5%93_-_panoramio.jpg"
    check("Commons 檔名（縮圖與原圖同檔）", commons_name_from_url(u), commons_name_from_url(u0))
    check("Commons 非 Commons", commons_name_from_url("https://example.com/a.jpg"), None)
    tmp = Path(tempfile.mkdtemp(prefix="geo_collect_selftest_"))
    try:
        (tmp / "a.md").write_text("---\nid: t-a\nimages:\n  - url: " + u + "\n    title: x\n---\n內文\n", encoding="utf-8")
        used = site_image_usage(tmp, tmp / "none.json")
        check("站內使用", used.get(commons_name_from_url(u0)), {"t-a"})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 429 處置
    hp = Path(tempfile.mkdtemp(prefix="geo_collect_selftest_")) / "h.txt"
    try:
        hp.write_text("HTTP/2 429 \r\nretry-after: 600\r\ncontent-type: text/html\r\n\r\n")
        check("Retry-After 解析", retry_after(hp), 600)
        check("Retry-After 缺省", retry_after(hp.with_name("none.txt"), default=42), 42)
    finally:
        shutil.rmtree(hp.parent, ignore_errors=True)
    selftest_commons(check)

    # 狀態與退出碼
    check("overall OK", overall({"a": "OK", "b": "OK"}), "OK")
    check("overall PARTIAL", overall({"a": "OK", "b": "FAIL"}), "PARTIAL")
    check("overall FAIL", overall({"a": "FAIL", "b": "FAIL"}), "FAIL")
    check("退出碼互異", len(set(EXIT.values())), 3)
    # contact：Commons 沒跑＝SKIP（不拉 PARTIAL）；Commons 跑了卻沒縮圖＝仍 FAIL
    _cl = type("L", (), {"add": lambda self, *a: None})()
    _cx = {"outdir": Path(tempfile.gettempdir()), "log": _cl}
    check("contact 跳過 Commons＝SKIP", run_contact(_cx, None)["status"], "SKIP")
    check("contact Commons 跑了無縮圖＝FAIL", run_contact(_cx, {"status": "FAIL", "rows": []})["status"], "FAIL")
    _st = {"boch": "OK", "pop": "OK", "commons": "SKIP", "contact": "SKIP"}
    check("跳過 Commons 後整體 STATUS", overall({k: v for k, v in _st.items() if v != "SKIP"}), "OK")
    check("rank 競賽排名", rank_desc({"a": 5, "b": 5, "c": 1}, "c"), 3)

    if fails:
        print("SELFTEST FAIL")
        for f in fails:
            print(" -", f)
        return 1
    print("SELFTEST OK")
    return 0


def main():
    ap = argparse.ArgumentParser(description="一手資料蒐集包（BOCH、人口面積、區公所、Commons）")
    ap.add_argument("--county")
    ap.add_argument("--slug")
    ap.add_argument("--name")
    ap.add_argument("--stage")
    ap.add_argument("--out")
    ap.add_argument("--sources")
    ap.add_argument("--skip")
    ap.add_argument("--only")
    ap.add_argument("--deadline", type=int, default=1500)
    ap.add_argument("--cache-from", action="append")
    ap.add_argument("--drop-thumbs", action="store_true", help="跑完刪 commons-raw/thumbs（省空間）")
    ap.add_argument("--commons-wait-single", type=int, default=COMMONS_WAIT_SINGLE_S, help="Commons 單次 429 最長願意等的秒數（預設 %(default)s；超過就放棄該項記 PARTIAL）")
    ap.add_argument("--commons-wait-total", type=int, default=COMMONS_WAIT_TOTAL_S, help="Commons 一次執行累計最長等待秒數（預設 %(default)s）")
    ap.add_argument("--into", help="補抓：既有輸出夾（含 SUMMARY.md／run.json）。只重跑 --only commons,contact、沿用已抓到的縮圖，有改善才換進該夾並改寫 SUMMARY／run.json")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    for k in ("county", "slug", "name", "stage") + (() if a.into else ("out",)):
        if not getattr(a, k):
            ap.error(f"--{k} 必填")
    return main_run(a)


if __name__ == "__main__":
    sys.exit(main())
