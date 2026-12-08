#!/usr/bin/env python3
"""事實機械閘——臺南批起的收稿必經（tainan-writing-plan §3-P-1 第 4 點、§3-P-2）。

它把正文與 stats 裡「每一個年份、帶單位的數量詞、機構名」抽出來編號，要求寫作端
逐條回答「對應 `sources:` 第幾條＋該來源裡的一段逐字引文」，然後（--fetch）把來源
抓下來比對引文真的在不在。它保證的是「指得到、引得出」；「指得對」（數字有沒有套錯
範圍、機關有沒有掛錯）仍是查核端的事——別把它當成事實查核的替身。

⚠ 它的盲區（2026-09-02 紅隊實跑）：沒有數字、沒有機構後綴的幻覺（憑空生成的河名、
人名）一條都抓不到；中文數字（「二萬人」「乾隆五十三年」）抓不到——所以派工單要求
數字一律阿拉伯數字（模板 §C）。這些交給 §3-P-1 第三條硬限制與查核端。

    .venv/bin/python3 scripts/fact_gate.py content/tainan/madou.md                      # 抽取，印對照表骨架
    .venv/bin/python3 scripts/fact_gate.py content/tainan/madou.md --map madou-factmap.txt          # 驗格式＋範圍
    .venv/bin/python3 scripts/fact_gate.py content/tainan/madou.md --map madou-factmap.txt --fetch  # 再把來源抓下來比對引文
    .venv/bin/python3 scripts/fact_gate.py ... --fetch --max-age-days 3   # 快取超過 N 天就重抓（預設 7；舊快取沒時間戳＝視為過期）
    .venv/bin/python3 scripts/fact_gate.py --selftest

對照表格式（一行一條，寫作 agent 填；`#` 開頭＝註解）：
    <項目#>  <sources 編號（可逗號多條）>  <該來源裡 ≥8 字的逐字引文>
    12  3  水堀頭遺址位於麻豆區南勢里
    14  待查證      ← 只有該項目前後 20 字內正文真的寫了「待查證」才收
    15  互指        ← 只有該項目前後 20 字內正文真的有〈○○〉頁指向才收
驗證＝每個項目都有答、編號在範圍內、引文 ≥8 字；--fetch 時引文要在來源正文裡找得到
（HTML 去標籤、NFKC、去空白後子字串比對）。抓不到的來源（逾時／xls／pdf／kmweb 空回應）標「?」交查核端，
不算失敗；引文明確不在來源裡＝✗。
快取：`.source-cache/<md5>.txt`＋`.meta`（抓取時間）；超過 --max-age-days（預設 7）重抓，重抓失敗才退回舊快取並標「快取 YYYY-MM-DD（重抓失敗）」。
抓回的位元組依 HTTP charset→meta→utf-8→cp950 解碼，快取一律存 UTF-8（Big5 舊站不再亂碼）。過＝exit 0；不過＝列出缺漏，exit 1。
"""
import codecs
import hashlib
import html
import json
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import yaml

# 事實佐證快取（--fetch 抓下來的來源全文）。以腳本自身位置推導，不寫死 home 路徑
# ——2026-09-13 Deep Review D4：舊路徑 ~/MyWork/_workspace/geo-tn-b2/.source-cache
# 雖名為 b2，實際上臺南批 2–6 共用；來源網站下架就無法重建，搬進 repo 自己的樹並 gitignore。
SOURCE_CACHE = Path(__file__).resolve().parent.parent / ".source-cache"

UNIT = r"(?:平方公里|km²|公頃|公里|公尺|公噸|公斤|甲|人|戶|元|歲|里|鄰|家|間|座|株|棵|ha|％|%)"
NUM = r"\d[\d,\.]*\s*(?:萬|億)?\s*"
YEAR4 = r"(?:1[0-9]{3}|20[0-9]{2})"
RE_YEAR = re.compile(
    rf"(?<![\d.]){YEAR4}(?:\s*[–\-—~]\s*{YEAR4})?(?=\s*年)"          # 1932 年、1920–1930 年
    rf"|(?<=[（(]){YEAR4}(?=[）)])"                                    # 林百貨（1932）
    rf"|(?<![\d.]){YEAR4}[.\-/]\d{{1,2}}(?:[.\-/]\d{{1,2}})?(?!\d)"    # 2016-02-18、1947.3.13
    rf"|民國\s*\d{{1,3}}\s*年"
    rf"|(?<![\d.]){YEAR4}(?=\s*年代)"
)
RE_QTY = re.compile(NUM + UNIT)
RE_ORG_Q = re.compile(r"「([^「」]{2,30}?(?:局|處|署|部|會|廳|所|館|院|社|公司|中心|協會|組合|學校|大學|工作站|管理處|分處|園區|基金會))」")
RE_ORG_U = re.compile(r"(?<![「\w])([一-鿿]{3,20}?(?:市政府|縣政府|農業局|文化局|水利局|文化資產局|農田水利署|管理處|分處|研究所|水利會|事務所|文化部|經濟部|內政部|監察院|立法院|總督府))")
PREFIX = re.compile(r"^(?:約|近|逾|超過|不到|達|共|計)\s*")


def norm(s: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))


def split(md: Path):
    text = md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        sys.exit(f"{md}: 沒有 frontmatter")
    fm = yaml.safe_load(m.group(1)) or {}
    body_start = text[: m.end()].count("\n") + 1
    return fm, text[m.end():], body_start


def extract(fm, body: str, body_start: int):
    items, seen = [], set()

    def add(kind, key, line_no, line, start, end):
        key = PREFIX.sub("", key).strip()
        sig = (kind, norm(key), line_no)
        if sig in seen:
            return
        seen.add(sig)
        ctx = line[max(0, start - 20): end + 20].replace("|", "｜")
        near = line[max(0, start - 20): end + 20]
        items.append({"n": len(items) + 1, "kind": kind, "key": key, "line": line_no, "ctx": ctx, "near": near})

    stats = fm.get("stats") or {}
    for k in ("population", "area_km2", "density"):
        v = str(stats.get(k, ""))
        if v:
            add("stats", f"{k}: {v}", 0, v, 0, len(v))

    for i, line in enumerate(body.splitlines(), start=body_start):
        if line.startswith("#"):
            continue
        for kind, rx in (("年份", RE_YEAR), ("數量", RE_QTY), ("機構", RE_ORG_Q), ("機構", RE_ORG_U)):
            for mm in rx.finditer(line):
                key = mm.group(1) if mm.groups() and mm.group(1) else mm.group(0)
                add(kind, key, i, line, mm.start(), mm.end())
    return items


def print_table(items, n_sources):
    print(f"# 事實機械閘抽取表（sources 共 {n_sources} 條）——複製到 <slug>-factmap.txt 填第二、三欄")
    print("# 格式：<項目#>  <sources 編號（可逗號多條）>  <該來源裡 ≥8 字逐字引文>   或  <項目#> 待查證 / 互指")
    for it in items:
        where = "stats" if it["line"] == 0 else f"L{it['line']}"
        print(f"{it['n']:>3}  [{it['kind']}] {where} {it['key']}    ｜…{it['ctx']}…")
    print(f"# 共 {len(items)} 條")


_cache = {}
_stale = {}          # url -> 'YYYY-MM-DD'：這次重抓失敗、退回舊快取的來源（輸出要標出來）
_why = {}            # url -> 抓不到的特別原因（目前只有 kmweb 空回應）
MAX_AGE_DAYS = 7     # 快取超過幾天就重抓（--max-age-days N 覆寫）
KMWEB_RE = re.compile(r"kmweb|redirect_files\.php", re.I)
_BIG5_NAMES = {"big5", "big-5", "x-big5", "big5-hkscs", "big5hkscs", "cp950", "ms950", "windows-950"}


def _codec(name: str) -> str | None:
    """HTTP／meta 宣告的字元集名 → Python codec 名；不認得回 None。Big5 系一律用 cp950（含倚天／補字，是 big5 的超集）。"""
    n = (name or "").strip().strip("\"'").lower()
    if not n:
        return None
    if n in _BIG5_NAMES:
        return "cp950"
    try:
        return codecs.lookup(n).name
    except LookupError:
        return None


def decode_body(raw: bytes, content_type: str = "") -> str:
    """位元組 → UTF-8 字串。順序：HTTP Content-Type charset → HTML <meta charset>／http-equiv → utf-8 嚴格 → cp950／big5hkscs 嚴格 → utf-8 ignore。
    每一步都用嚴格解碼，解不過就往下一步（宣告錯的頁面照樣救得回來）。
    一個例外：宣告非 utf-8、但整份位元組 utf-8 嚴格解得過且含非 ASCII → 採 utf-8（宣告 big5 的 utf-8 頁面，cp950 會「解得過」卻是亂碼）。
    快取一律存這裡解出來的文字，所以磁碟上永遠是 UTF-8。"""
    declared = []
    m = re.search(r"charset\s*=\s*([\w\-]+)", content_type or "", re.I)
    if m:
        declared.append(m.group(1))
    head = raw[:4096].decode("ascii", "ignore")
    for mm in re.finditer(r"<meta[^>]+charset\s*=\s*[\"']?\s*([\w\-]+)", head, re.I):
        declared.append(mm.group(1))
    try:
        u8 = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        u8 = None
    for name in declared:
        c = _codec(name)
        if not c:
            continue
        if c == "utf-8":
            if u8 is not None:
                return u8
            continue
        if u8 is not None and not u8.isascii():
            return u8
        try:
            return raw.decode(c)
        except UnicodeDecodeError:
            continue
    if u8 is not None:
        return u8
    for c in ("cp950", "big5hkscs"):
        try:
            return raw.decode(c)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", "ignore")


def _remote(url: str):
    """真的去抓。回 (正文 or None, http 狀態碼 or 0)。None＝抓不到（逾時／二進位／空殼）；原因另記在 _why。"""
    try:
        r = subprocess.run(["curl", "-sL", "--compressed", "-m", "20", "-A", "Mozilla/5.0 (fact_gate)",
                            "-w", "\n%{content_type}|%{http_code}", url],
                           capture_output=True, timeout=25)
    except Exception:
        return None, 0
    body, _, trailer = r.stdout.rpartition(b"\n")
    ctype, _, code = trailer.decode("ascii", "ignore").partition("|")
    code = int(code) if code.strip().isdigit() else 0
    if r.returncode != 0:
        return None, code
    # 無副檔名的 PDF（例：林業署 MagazineFile/7120）副檔名規則擋不到，拿位元組當正文會判 ✗ → 嗅探檔頭標「?」。
    # 抓取一律帶 --compressed：*.tycg.gov.tw 等站不帶會卡死或回壓縮位元組（2026-12 桃園批 4 工具欠帳）。
    if body.lstrip()[:5] == b"%PDF-":
        return None, code
    # Big5 舊站（宜蘭縣觀光網鯖魚節頁、TREIF CSV、CWA 043 報告）：依 charset 宣告→meta→utf-8→cp950 解碼（見 decode_body）。
    raw = decode_body(body, ctype)
    if not raw.strip() and KMWEB_RE.search(url):
        _why[url] = "kmweb 空回應"       # 農業部 kmweb 常回空（redirect_files.php 重抓仍空）：無法覆核，不判 ✗
        return None, code
    if not raw or "<html" not in raw.lower() and len(raw) < 200:
        if KMWEB_RE.search(url):
            _why[url] = "kmweb 空回應"
        return None, code
    # 二進位檔偽裝成網址（副檔名不在結尾，例：戶政司 awFastDownload/…xls/…/）→ 不比對。
    # 2026-09-28 臺中批紅隊 H2：抓回 32 萬字 Big5 亂碼被當正文，引文比不到就判 ✗。
    if "\x00" in raw[:4096] or raw[:8] in ("PK\x03\x04", "\ufffd\ufffd\ufffd\ufffd"):
        return None, code
    txt = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = norm(html.unescape(txt))   # 先解 entity（含 &#x8CC7; 大寫十六進位——關廟批實測漏掉會整頁亂碼）
    # SPA 空殼（Angular／Vue 未渲染的 {{…}} 模板、正文極短）→ 當作抓不到，交人工開。
    # 同一紅隊 H2：臺中人口平台 TCCReport01.html 回 438 字殼，舊邏輯判「引文不在來源」＝✗。
    if "{{" in txt and len(txt) < 3000:
        return None, code
    return txt, code


def fetch_text(url: str, cache_dir: Path, max_age_days: float = None, remote=None, now: float = None) -> str | None:
    """取來源正文。快取 `<md5>.txt`＋抓取時間 sidecar `<md5>.meta`（json）；超過 max_age_days（預設 7）或沒有 sidecar（舊快取）
    → 重抓並覆寫；重抓失敗（或回非 2xx）才退回舊快取，並把日期記進 _stale 供輸出標「快取 YYYY-MM-DD（重抓失敗）」。"""
    if url in _cache:
        return _cache[url]
    max_age = MAX_AGE_DAYS if max_age_days is None else max_age_days
    remote = remote or _remote
    now = time.time() if now is None else now
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(url.encode()).hexdigest()
    f, meta = cache_dir / (key + ".txt"), cache_dir / (key + ".meta")
    cached, fetched_at = None, None
    if f.exists():
        cached = f.read_text(encoding="utf-8")
        try:
            fetched_at = float(json.loads(meta.read_text(encoding="utf-8"))["fetched_at"])
        except Exception:
            fetched_at = None          # 舊快取沒有時間戳＝視為過期
        if fetched_at is not None and (now - fetched_at) <= max_age * 86400:
            # 舊版沒嗅探 %PDF，快取裡可能留著 PDF 位元組當正文（2026-12 桃園批 4 MagazineFile/7120）→ 當抓不到。
            _cache[url] = None if cached.lstrip().startswith("%PDF") else cached
            return _cache[url]
    if ("tcmb.culture.tw" in url or "awFastDownload" in url
            or re.search(r"\.(xls|xlsx|ods|pdf|zip)(\?|$)", url, re.I)):
        _cache[url] = None      # TCMB 禁打；二進位檔不比對
        return None
    txt, code = remote(url)
    # 非 2xx（WAF、404 錯誤頁）一律不寫快取：有舊快取就退回舊快取，沒有就當抓不到。
    if txt is not None and 200 <= code < 300:
        f.write_text(txt, encoding="utf-8")
        meta.write_text(json.dumps({"url": url, "fetched_at": now,
                                    "fetched_on": time.strftime("%Y-%m-%d", time.localtime(now))}), encoding="utf-8")
        _cache[url] = txt
        return txt
    if cached is not None and not cached.lstrip().startswith("%PDF"):
        when = fetched_at if fetched_at is not None else f.stat().st_mtime
        _stale[url] = time.strftime("%Y-%m-%d", time.localtime(when))
        _cache[url] = cached
        return cached
    _cache[url] = None
    return None


def verify(items, sources, map_path: Path, do_fetch: bool, cache_dir: Path):
    answers = {}
    for raw in map_path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        parts = raw.split(None, 2)
        if len(parts) < 2 or not parts[0].isdigit():
            print(f"✗ 對照表格式錯：{raw!r}")
            return 1
        answers[int(parts[0])] = (parts[1].strip(), parts[2].strip() if len(parts) > 2 else "")

    n_sources = len(sources)
    fails, unverifiable, hits, n_stale = [], 0, 0, 0
    for it in items:
        tag = f"#{it['n']} [{it['kind']}] L{it['line']} {it['key']}"
        a = answers.get(it["n"])
        if a is None:
            fails.append(f"缺答  {tag}")
            continue
        ans, quote = a
        if ans.startswith("待查證"):
            if "待查證" not in it["near"]:
                fails.append(f"答「待查證」但該項目前後 20 字內正文沒有「待查證」  {tag}")
            continue
        if ans.startswith("互指"):
            if "〈" not in it["near"]:
                fails.append(f"答「互指」但該項目前後 20 字內正文沒有〈○○〉頁指向  {tag}")
            continue
        try:
            idx = [int(x) for x in re.split(r"[,，、]+", ans) if x]
        except ValueError:
            fails.append(f"答案不是編號  {tag} → {ans!r}")
            continue
        bad = [x for x in idx if not (1 <= x <= n_sources)]
        if not idx or bad:
            fails.append(f"sources 編號超出 1–{n_sources}  {tag} → {ans!r}")
            continue
        q = norm(re.sub(r"[「」『』，。、；：！？（）()\[\]\"'…—–\-]", "", quote))
        if len(q) < 8:
            fails.append(f"引文不足 8 字（去標點）  {tag} → {quote!r}")
            continue
        if not do_fetch:
            continue
        found, fetched_any = False, False
        for x in idx:
            txt = fetch_text(sources[x - 1], cache_dir)
            if txt is None:
                continue
            fetched_any = True
            if norm(quote) in txt or q in re.sub(r"[「」『』，。、；：！？（）()\[\]\"'…—–\-]", "", txt):
                found = True
                break
        stale = sorted({_stale[sources[x - 1]] for x in idx if sources[x - 1] in _stale})
        stale_note = "".join(f"（快取 {d}（重抓失敗））" for d in stale)
        if found:
            hits += 1
            if stale:
                n_stale += 1
                print(f"~  命中但用舊快取{stale_note}  {tag} → sources {idx}")
        elif not fetched_any:
            unverifiable += 1
            reasons = {_why.get(sources[x - 1]) for x in idx}
            if reasons == {"kmweb 空回應"}:
                print(f"?  無法覆核（kmweb 空回應），交查核端人工開  {tag} → sources {idx}")
            else:
                print(f"?  無法取得來源（逾時／二進位／TCMB），交查核端人工開  {tag} → sources {idx}")
        else:
            fails.append(f"引文不在來源正文裡  {tag} → sources {idx} 引文 {quote[:30]!r}{stale_note}")

    extra = sorted(set(answers) - {it["n"] for it in items})
    if extra:
        print(f"⚠ 對照表多出不存在的項目#：{extra}（正文改過後要重抽）")
    if fails:
        print(f"✗ 機械閘未過：{len(fails)}/{len(items)} 條對不上")
        for f in fails:
            print("  " + f)
        return 1
    tail = f"；--fetch 引文命中 {hits}、無法取得 {unverifiable}" + (f"（其中 {n_stale} 條命中靠過期舊快取，重抓失敗）" if n_stale else "") if do_fetch else "（未 --fetch，引文尚未比對來源）"
    print(f"✓ 機械閘通過：{len(items)} 條全部指得到（sources {n_sources} 條）{tail}")
    return 0


def selftest() -> int:
    import tempfile
    fails = []

    def check(label, got, want):
        if got != want:
            fails.append(f"{label}: got {got!r} want {want!r}")

    # 解碼：Big5 CSV（無 charset、octet-stream）、HTTP 宣告、meta 宣告、宣告錯、BOM
    zh = "中央氣象局第043號地震報告，震央位於南投縣集集鎮"
    b5 = zh.encode("cp950")
    check("Big5 無宣告（CSV）", decode_body(b5, "application/octet-stream"), zh)
    check("Big5 HTTP charset", decode_body(b5, "text/html; charset=big5"), zh)
    check("Big5 meta charset", decode_body(b"<html><head><meta charset=\"big5\"></head>" + b5, "text/html"), "<html><head><meta charset=\"big5\"></head>" + zh)
    check("Big5 http-equiv", decode_body(b"<META HTTP-EQUIV=\"Content-Type\" CONTENT=\"text/html; charset=Big5\">" + b5, ""), "<META HTTP-EQUIV=\"Content-Type\" CONTENT=\"text/html; charset=Big5\">" + zh)
    check("宣告 utf-8 實為 Big5 → 救回", decode_body(b5, "text/html; charset=utf-8"), zh)
    check("宣告 big5 實為 utf-8 → 採 utf-8", decode_body(zh.encode("utf-8"), "text/html; charset=big5"), zh)
    check("utf-8 BOM", decode_body(b"\xef\xbb\xbf" + zh.encode("utf-8"), ""), zh)
    check("未知 charset 名不炸", decode_body(zh.encode("utf-8"), "text/html; charset=nonsense"), zh)

    # 快取過期：用注入的 remote 與 now，不連網
    tmp = Path(tempfile.mkdtemp(prefix="fact_gate_selftest_"))
    try:
        DAY = 86400
        url = "https://example.test/a.html"
        key = hashlib.md5(url.encode()).hexdigest()
        calls = []

        def ok_remote(u):
            calls.append(u)
            return "新版正文" * 5, 200

        def fail_remote(u):
            calls.append(u)
            return None, 0

        def reset():
            _cache.clear()
            _stale.clear()
            calls.clear()

        t0 = 1_800_000_000.0
        # 舊快取沒有 sidecar → 視為過期 → 重抓並寫入時間戳
        (tmp / (key + ".txt")).write_text("舊亂碼", encoding="utf-8")
        reset()
        check("無時間戳→重抓", fetch_text(url, tmp, 7, ok_remote, t0), "新版正文" * 5)
        check("無時間戳→有呼叫 remote", len(calls), 1)
        check("重抓後寫了 sidecar", (tmp / (key + ".meta")).exists(), True)
        # 7 天內 → 不重抓
        reset()
        check("7 天內用快取", fetch_text(url, tmp, 7, ok_remote, t0 + 6 * DAY), "新版正文" * 5)
        check("7 天內不呼叫 remote", len(calls), 0)
        # 超過 7 天 → 重抓
        reset()
        fetch_text(url, tmp, 7, ok_remote, t0 + 8 * DAY)
        check("超過 7 天重抓", len(calls), 1)
        # --max-age-days 可調：30 天內不重抓；0 天一律重抓
        reset()
        fetch_text(url, tmp, 30, ok_remote, t0 + 20 * DAY)
        check("max-age 30 不重抓", len(calls), 0)
        # 超過期限且重抓失敗 → 退回舊快取並標日期
        reset()
        txt = fetch_text(url, tmp, 7, fail_remote, t0 + 40 * DAY)
        check("重抓失敗退回舊快取", txt, "新版正文" * 5)
        check("重抓失敗標快取日期", _stale.get(url), time.strftime("%Y-%m-%d", time.localtime(t0 + 8 * DAY)))
        # 重抓回非 2xx（WAF／404 頁）也不准蓋掉好快取
        reset()
        txt = fetch_text(url, tmp, 7, lambda u: ("Access Denied 頁面" * 5, 403), t0 + 40 * DAY)
        check("非 2xx 不蓋掉舊快取", txt, "新版正文" * 5)
        # 完全沒快取、抓不到 → None
        reset()
        check("無快取且抓不到", fetch_text("https://example.test/none", tmp, 7, fail_remote, t0), None)
    finally:
        shutil_rmtree(tmp)

    # kmweb 空回應：_remote 對 kmweb 空內容記原因（不連網，直接驗 regex 與 decode）
    check("kmweb 網域辨識", bool(KMWEB_RE.search("https://kmweb.moa.gov.tw/x")), True)
    check("redirect_files 辨識", bool(KMWEB_RE.search("https://example.gov.tw/redirect_files.php?id=1")), True)
    check("一般站不算 kmweb", bool(KMWEB_RE.search("https://www.boch.gov.tw/a")), False)
    _why.clear()
    src = "https://kmweb.moa.gov.tw/redirect_files.php?id=1"
    items = [{"n": 1, "kind": "數量", "key": "5 人", "line": 3, "ctx": "x", "near": "x"}]
    mp = Path(tempfile.mkdtemp(prefix="fact_gate_selftest_")) / "m.txt"
    try:
        mp.write_text("1 1 這是一段至少八個字的引文內容\n", encoding="utf-8")
        _cache[src] = None
        _why[src] = "kmweb 空回應"
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = verify(items, [src], mp, True, mp.parent)
        check("kmweb 空回應不判 ✗（exit 0）", rc, 0)
        check("kmweb 標「無法覆核（kmweb 空回應）」", "無法覆核（kmweb 空回應）" in buf.getvalue(), True)
    finally:
        shutil_rmtree(mp.parent)
        _cache.clear()
        _why.clear()

    if fails:
        print("SELFTEST FAIL")
        for f in fails:
            print(" -", f)
        return 1
    print("SELFTEST OK")
    return 0


def shutil_rmtree(p):
    import shutil
    shutil.rmtree(p, ignore_errors=True)


def main():
    global MAX_AGE_DAYS
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if "--max-age-days" in sys.argv:
        MAX_AGE_DAYS = float(sys.argv[sys.argv.index("--max-age-days") + 1])
    md = Path(sys.argv[1])
    fm, body, body_start = split(md)
    sources = [str(s) for s in (fm.get("sources") or [])]
    items = extract(fm, body, body_start)
    if "--map" in sys.argv:
        sys.exit(verify(items, sources, Path(sys.argv[sys.argv.index("--map") + 1]),
                        "--fetch" in sys.argv, SOURCE_CACHE))
    print_table(items, len(sources))


if __name__ == "__main__":
    main()
