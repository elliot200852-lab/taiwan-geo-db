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

  --out      collect 根夾；腳本自建 <out>/<slug>/<stage>-<YYYYMMDD-HHMM>/ 並在 stdout 印 OUTDIR=...
             （各關各自一個夾；同一 <out>/<slug>/ 底下其他關的 boch-raw/ 是 BOCH 受阻時的備援副本）
  --stage    prep|writer|check|fresh|final。只影響輸出夾名與 BOCH 備援規則：
             check／fresh／final 落到備援副本＝「未獨立覆核」、BOCH 記 PARTIAL（不算已查證）。
  --sources  預設 docs/<county>-sources.yaml
  --skip / --only  以逗號分項：boch,pop,office,kw,commons,contact（例 --skip commons）
  --deadline 整支腳本牆鐘上限秒數（預設 1500）；超過的項目標 FAIL 並繼續收尾，不卡住
  --cache-from  額外的 BOCH 備援夾（含 boch-raw/ 的上層夾），可重複

輸出（全部在 OUTDIR）：SUMMARY.md、boch.tsv、boch-diff.tsv、boch-raw/<表>.json、pop.json、
  office/<id>.html|.txt、office-index.tsv、kw-hits.md、commons.tsv、contact-<n>.jpg、run.json

退出碼：0＝全成功（STATUS: OK）｜10＝部分失敗（STATUS: PARTIAL）｜20＝全失敗（STATUS: FAIL）
        2＝參數或設定檔錯誤｜selftest 失敗＝1。
摘要最後一行一定是 `STATUS: OK|PARTIAL|FAIL ...` 並列出失敗項目。

網路規則（沿用計畫與 prep-common 限制④）：區公所 `curl -sL --compressed -m 40`、失敗重試 1 次、
不偽裝 UA；`tcmb.culture.tw` 禁抓；BOCH 全程 NFKC 比對；Commons 帶說明性 UA、API 間隔 ≥3 秒。
"""
import argparse
import concurrent.futures as cf
import hashlib
import html as htmlmod
import json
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
COMMONS_UA = "taiwan-geo-db-collect/1.0 (education; non-commercial classroom research)"
COMMONS_GAP = 3.1              # Commons API 間隔（規格：≥3 秒）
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


class RateLimit:
    """Wikimedia 429 處置：Retry-After ≤20 秒就等一次；更長（常見 600 秒）＝本次執行內不再打該站，
    後續請求直接記為 skipped。不換 UA、不繞道（遵守站方限流）。"""
    def __init__(self):
        self.until = 0.0
        self.hits = 0

    def blocked(self):
        return time.time() < self.until

    def note(self, seconds):
        self.hits += 1
        self.until = max(self.until, time.time() + seconds)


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


def extract_keywords(plan_text, name, aliases=()):
    short = re.sub(r"[區鄉鎮市]$", "", name)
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
    csv_path, xls_path = out / "pop-raw.csv", out / "table6-raw.xls"
    errs = []
    pop = t6 = city_t6 = None
    code = rc = 0
    for attempt in (1, 2):
        code, rc, err = curl(pcfg["csv_url"], csv_path, max_time=60, dl=dl)
        if code == 200 and rc == 0 and csv_path.exists() and csv_path.stat().st_size > 200:
            try:
                text = csv_path.read_text(encoding=pcfg.get("encoding", "utf-8-sig"))
                pop = parse_pop_rows(list(csv.DictReader(io.StringIO(text))), pcfg["cols"])
                if not pop:
                    raise ValueError("CSV 解析不到任何區")
                break
            except Exception as e:
                errs.append(f"CSV 解析：{e}")
                pop = None
        else:
            errs.append(f"CSV http={code} rc={rc} {err}".strip())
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

def _fetch_page(url, pid, outdir, dl, source, hard_hosts):
    odir = outdir / "office"
    html_path = odir / f"{pid}.html"
    rec = {"url": url, "id": pid, "source": source, "http": 0, "title": "", "canonical": "", "chars": 0,
           "fetched_at": "", "error": ""}
    host = urlparse(url).hostname or ""
    note = "（已知難抓站）" if host in hard_hosts else ""
    code, rc, err = 0, 0, ""
    for attempt in (1, 2):
        code, rc, err = curl(url, html_path, max_time=40, dl=dl)
        if code == 200 and rc == 0 and html_path.exists():
            break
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
        rec["error"] = (f"http={code} rc={rc} {err}".strip() + note).strip()
        html_path.unlink(missing_ok=True)
    return rec


def run_office(ctx):
    out, dl, log, cfg, dcfg = ctx["outdir"], ctx["dl"], ctx["log"], ctx["cfg"], ctx["dcfg"]
    (out / "office").mkdir(exist_ok=True)
    host = dcfg.get("office_host")
    if not host:
        log.add("office", "sources.yaml 沒有此區 office_host")
        return {"status": "FAIL", "pages": []}
    if host in cfg.get("blocked_hosts", []):
        return {"status": "FAIL", "pages": []}
    hard = set(cfg.get("known_hard_hosts", []))
    base = f"https://{host}"
    recs = []
    recs.append(_fetch_page(base + "/", "home", out, dl, "home", hard))
    seen = {base + "/"}
    wanted = []
    for n in dcfg.get("office_pages", []):
        u = f"{base}/cp.aspx?n={n}"
        wanted.append((u, f"n{n}", "sources.yaml"))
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
        recs.append(_fetch_page(u, pid, out, dl, src, hard))
    lines = ["url\tid\tsource\thttp\ttitle\tcanonical\tchars\tfetched_at\terror"]
    for r in recs:
        lines.append("\t".join(str(r.get(k, "")) for k in
                               ("url", "id", "source", "http", "title", "canonical", "chars", "fetched_at", "error")))
    (out / "office-index.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    ok = [r for r in recs if r["http"] == 200 and r["chars"] > 0]
    bad = [r for r in recs if r not in ok]
    for r in bad:
        log.add("office", f"{r['url']} 失敗：{r['error']}")
    required_bad = [r for r in bad if r["source"] in ("sources.yaml",)]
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
        log.add("kw", "沒有區公所文字檔可定位（office 項失敗）")
        return {"status": "FAIL", "n_kw": 0, "n_hits": 0, "zero": []}
    kws, nlines = extract_keywords(plan.read_text(encoding="utf-8"), ctx["name"], dcfg.get("aliases", []))
    hits, zero = locate_keywords(kws, files)
    md = [f"# 關鍵詞定位（{ctx['name']}）", "",
          f"計畫檔提到「{re.sub('[區鄉鎮市]$', '', ctx['name'])}」的行 {nlines} 行；關鍵詞 {len(kws)} 個；命中 {len(kws) - len(zero)} 個；"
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

class CommonsClient:
    def __init__(self, dl, workdir, rl):
        self.dl, self.workdir, self.last, self.rl = dl, workdir, 0.0, rl
        self.n = 0

    def api(self, params):
        if self.rl.blocked():
            return None
        wait = COMMONS_GAP - (time.time() - self.last)
        if wait > 0:
            time.sleep(wait)
        qs = "&".join(f"{k}={quote(str(v))}" for k, v in {**params, "format": "json"}.items())
        p = self.workdir / f"api-{self.n}.json"
        hp = self.workdir / f"api-{self.n}.hdr"
        self.n += 1
        for attempt in (1, 2):
            code, rc, err = curl(f"{COMMONS_API}?{qs}", p, max_time=40, ua=COMMONS_UA, dl=self.dl, hdr=hp)
            self.last = time.time()
            if code == 200 and rc == 0:
                try:
                    return json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    pass
            if code == 429:
                ra = retry_after(hp)
                if ra > 20:
                    self.rl.note(ra)
                    return None
                time.sleep(ra + 1)
            else:
                time.sleep(COMMONS_GAP)
        return None


def run_commons(ctx, boch_future=None):
    out, dl, log, dcfg = ctx["outdir"], ctx["dl"], ctx["log"], ctx["dcfg"]
    work = out / "commons-raw"
    work.mkdir(exist_ok=True)
    rl = RateLimit()
    cl = CommonsClient(dl, work, rl)
    titles, why = [], {}

    def add(tt, w):
        for t in tt:
            if t not in why:
                why[t] = w
                titles.append(t)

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
    terms = [dcfg.get("en", "") + " Taoyuan" if dcfg.get("en") else "", ctx["name"]]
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
        return {"status": "FAIL" if errors else "PARTIAL", "n": 0, "usable": 0, "api_calls": calls, "errors": errors,
                "rows": []}
    info = {}
    for i in range(0, len(titles), 20):
        batch = titles[i:i + 20]
        d = cl.api({"action": "query", "prop": "imageinfo", "titles": "|".join(batch),
                    "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 300})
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
    # HEAD 狀態與縮圖下載（upload.wikimedia.org）：每次請求間隔 ≥1.5 秒；429 依 Retry-After 處置（見 RateLimit）
    thumbs = out / "commons-raw" / "thumbs"
    thumbs.mkdir(exist_ok=True)
    last_up = [0.0]

    def up_curl(url, path, mt, head=False):
        if rl.blocked():
            return -429, 0          # -429＝因限流本次不再請求
        code = rc = 0
        for _try in range(2):
            w = 1.5 - (time.time() - last_up[0])
            if w > 0:
                time.sleep(w)
            hp = work / "up.hdr"
            code, rc, _ = curl(url, path, max_time=mt, ua=COMMONS_UA, head=head, dl=dl, hdr=hp)
            last_up[0] = time.time()
            if code != 429:
                break
            ra = retry_after(hp)
            if ra > 20:
                rl.note(ra)
                break
            time.sleep(ra + 1)
        return code, rc

    for n, r in enumerate(rows, 1):
        r["n"] = n
        if dl.expired():
            break
        # 不對原圖發 HEAD：實測 upload.wikimedia.org 對原圖 HEAD 會直接 429（Retry-After 600）。
        # 改以「縮圖 GET 回 200」當檔案可取得的證據（r["head"] 欄沿用此名，存縮圖 GET 狀態碼）。
        r["head"] = 0
        if r["thumb"]:
            tp = thumbs / f"{n:02d}.jpg"
            c2, _ = up_curl(r["thumb"], tp, 30)
            r["head"] = c2
            r["thumb_path"] = str(tp) if c2 == 200 and tp.exists() else ""
    if rl.hits:
        log.add("commons", f"Wikimedia 回 429（Retry-After 長）：本次不再請求，之後的縮圖狀態記 -429；{rl.hits} 次觸發。稍後（約 10 分鐘）重跑 --only commons,contact")
    hdr = ["n", "title", "來源(查詢)", "寬x高", "mime", "作者", "授權", "授權網址", "日期", "縮圖GET", "已被他頁用", "原圖URL", "說明"]
    lines = ["\t".join(hdr)]
    for r in rows:
        lines.append("\t".join([str(r["n"]), r["title"], r["why"], f"{r['w']}x{r['h']}", r["mime"], r["author"], r["license"],
                                r["license_url"], r["date"], str(r["head"]), ",".join(r["used_by"]) or "-", r["url"],
                                one_line(r["desc"])]))
    (out / "commons.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # 可用：縮圖 GET 200、有授權與作者、非他頁已用、是點陣圖且寬≥800
    for r in rows:
        r["usable"] = bool(r["head"] == 200 and r["license"] and r["author"] and not r["used_by"]
                           and r["mime"] in ("image/jpeg", "image/png", "image/webp", "image/tiff") and (r["w"] or 0) >= 800)
    usable = sum(1 for r in rows if r["usable"])
    n_head_bad = sum(1 for r in rows if r["head"] != 200)
    st = "OK" if rows and errors == 0 and n_head_bad == 0 else ("PARTIAL" if rows else "FAIL")
    if n_head_bad:
        log.add("commons", f"{n_head_bad} 張縮圖 GET 不是 200（-429＝限流略過、0＝無縮圖網址），這些不算可用")
    if errors:
        log.add("commons", f"{errors} 次 Commons API 失敗（已跳過）")
    return {"status": st, "n": len(rows), "usable": usable, "api_calls": calls, "errors": errors, "rows": rows}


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
    vals = list(statuses.values())
    if all(v == "OK" for v in vals):
        return "OK"
    if all(v == "FAIL" for v in vals):
        return "FAIL"
    return "PARTIAL"


def fmt_rank(r):
    return "-" if r is None else str(r)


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
    if o:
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
    if c:
        L.append(f"## 5 Commons [{c['status']}]　候選 {c['n']}、可用 {c['usable']}（縮圖 GET 200＋有作者授權＋未被他頁用＋寬≥800）、API {c['api_calls']} 次、失敗 {c['errors']}（commons.tsv）")
    else:
        L.append(f"## 5 Commons [{statuses.get('commons', 'SKIP')}]")
    ct = R.get("contact")
    if ct:
        L.append(f"## 6 拼版 [{ct['status']}]　" + (" ".join(ct["files"]) if ct["files"] else "無"))
    else:
        L.append(f"## 6 拼版 [{statuses.get('contact', 'SKIP')}]")
    notes = ctx["log"].notes
    if notes:
        L.append("## 備註")
        for n in notes[:12]:
            L.append("- " + n[:200])
        if len(notes) > 12:
            L.append(f"- …另 {len(notes) - 12} 則見 run.json")
    bad = [f"{k}={v}" for k, v in statuses.items() if v != "OK" and v != "SKIP"]
    L.append(f"STATUS: {overall({k: v for k, v in statuses.items() if v != 'SKIP'})}" + (f"　失敗／部分項目：{', '.join(bad)}" if bad else ""))
    if len(L) > 60:
        extra = len(L) - 59
        L = L[:58] + [f"…（摘要超過 60 行，截去 {extra} 行，完整見 run.json）", L[-1]]
    return "\n".join(L)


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
    guard = lambda name, fn: _guard(name, fn, log)
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {}
        if "boch" in enabled:
            futs["boch"] = ex.submit(guard("boch", lambda: run_boch(ctx)))
        if "pop" in enabled:
            futs["pop"] = ex.submit(guard("pop", lambda: run_pop(ctx)))
        if "office" in enabled:
            futs["office"] = ex.submit(guard("office", lambda: run_office(ctx)))
        if "commons" in enabled:
            futs["commons"] = ex.submit(guard("commons", lambda: run_commons(ctx)))
        for k, f in futs.items():
            R[k] = f.result()
    if "kw" in enabled:
        R["kw"] = guard("kw", lambda: run_kw(ctx, R.get("office") or {"status": "FAIL"}))()
    if "contact" in enabled:
        R["contact"] = guard("contact", lambda: run_contact(ctx, R.get("commons")))()
    for i in ITEMS:
        statuses[i] = (R[i] or {}).get("status", "FAIL") if i in R and R[i] else ("SKIP" if i not in enabled else "FAIL")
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
    rl = RateLimit()
    check("限流前不封鎖", rl.blocked(), False)
    rl.note(600)
    check("限流後封鎖", rl.blocked(), True)

    # 狀態與退出碼
    check("overall OK", overall({"a": "OK", "b": "OK"}), "OK")
    check("overall PARTIAL", overall({"a": "OK", "b": "FAIL"}), "PARTIAL")
    check("overall FAIL", overall({"a": "FAIL", "b": "FAIL"}), "FAIL")
    check("退出碼互異", len(set(EXIT.values())), 3)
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
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    for k in ("county", "slug", "name", "stage", "out"):
        if not getattr(a, k):
            ap.error(f"--{k} 必填")
    return main_run(a)


if __name__ == "__main__":
    sys.exit(main())
