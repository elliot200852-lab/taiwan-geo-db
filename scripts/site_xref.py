#!/usr/bin/env python3
"""站內交叉比對包——給一個區，產出「站內其他頁怎麼寫到本區」的對照表。

存在的理由：prep、寫作、查核、fresh 各自手動 `grep -rn '<區名>' content/ …`、自寫 nb.py 找鄰頁四至句、
逐頁撞名 `grep -rc`、逐個「另見」目標開檔核對——同一串查詢每支 agent 做一遍。這支一次做完，
agent 讀小輸出檔，只做判斷（同名異物、口徑是否一致、要不要另見）。**腳本只蒐集與比對，不下判斷。**

    .venv/bin/python3 scripts/site_xref.py --county taoyuan --slug guishan --name 龜山區 \\
        --aliases 龜山,龜崙 --terms 龜崙嶺,壽山巖 --homonyms 宜蘭龜山島,左營龜山,新店龜山 \\
        --out <輸出夾> [--page content/taoyuan/guishan.md]
    .venv/bin/python3 scripts/site_xref.py --selftest

輸出夾：xref.md（≤60 行摘要＋逐句明細）、xref.tsv（同內容，一列一命中，機器讀）。stdout 只印摘要與路徑。

掃描範圍：content/**/*.md（含 frontmatter）、scripts/hero-prompts.yaml、scripts/search-golden.json、
site/data/search-index.json、site/data/pages-index.json、scripts/source-titles.yaml。
搜尋鍵＝區名、別名、--terms、slug（對 hero-prompts／golden／pages-index 的同拼音 key）。
規則：
  * 本區自己的頁（content/<county>/<slug>.md）不算「他頁」，另行標示。
  * 句子逐字，超過 300 字就在命中處前後各取約 150 字、標 [截]。
  * 句中本區字串「全部」落在同名詞（--homonyms 的詞，或其核心，如龜山島）內 → 標 HOMONYM，
    只列在撞名表，不算提及本區；同句另有獨立的本區字串則仍算提及。判斷是不是真的同名異物留給 agent。
  * 「另見」解析只認特定位置的〈X〉：緊接「另見／見」或後接「頁已寫過／頁寫」；其餘〈…〉（來源頁名、案名）
    只彙整成名單，不當缺頁。頁名對頁：同縣市優先；跨市同名標 AMBIGUOUS。

exit code：0＝OK｜2＝輸入缺漏／參數錯（不寫輸出）｜3＝PARTIAL（輸出已寫，但有掃描來源缺檔或 --page 不存在）
不等人輸入；缺檔直接 ERROR。
"""
import argparse
import datetime
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from townname import strip_district_suffix  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAXS = 300
SENT_SPLIT = re.compile(r"(?<=[。！？；])")
HEAD_RE = re.compile(r"^(#{1,6})[ \t]+(.*?)\s*$")
BND_RE = re.compile(r"[鄰接界]")
NAME_RE = re.compile(r"〈([^〉]+)〉")


class InputError(Exception):
    pass


def rd(p):
    return Path(p).read_text(encoding="utf-8", newline="")


def clip(s, hit_at=0):
    """句子逐字；超過 MAXS 在命中處前後各取約 150 字，標 [截]。"""
    s = s.strip()
    if len(s) <= MAXS:
        return s
    a = max(0, hit_at - 150)
    b = min(len(s), a + MAXS)
    return ("…" if a else "") + s[a:b] + ("…" if b < len(s) else "") + " [截]"


def frontmatter(text):
    if not text.startswith("---"):
        return {}, 0
    ls = text.split("\n")
    for i in range(1, min(len(ls), 4000)):
        if ls[i].rstrip("\r") == "---":
            fm = "\n".join(ls[1:i])
            d = {}
            for k in ("id", "name", "county", "type"):
                m = re.search(rf"^{k}:\s*(.+?)\s*$", fm, re.M)
                if m:
                    d[k] = m.group(1).strip().strip("\"'")
            return d, i + 1
    return {}, 0


class Site:
    """content/**/*.md 的逐行索引（行號、所屬標題、frontmatter 欄位）與頁名登記。"""

    def __init__(self, root):
        self.root = root
        self.pages = []   # dict(path, rel, dir, id, name, county, type, lines, fm_end)
        cdir = root / "content"
        for p in sorted(cdir.rglob("*.md")):
            t = rd(p)
            fm, fe = frontmatter(t)
            rel = str(p.relative_to(root))
            self.pages.append(dict(path=p, rel=rel, dir=p.parent.name, stem=p.stem, id=fm.get("id", p.stem),
                                   name=fm.get("name", ""), county=fm.get("county", ""), type=fm.get("type", ""),
                                   lines=t.split("\n"), fm_end=fe))

    def by_rel(self, rel):
        return next((x for x in self.pages if x["rel"] == rel), None)

    def contexts(self, pg):
        """逐行回傳 (行號, 文字, 所屬標題或 frontmatter:key)。"""
        ctx, fence, key = None, False, None
        for i, l in enumerate(pg["lines"], 1):
            l = l.rstrip("\r")
            if i <= pg["fm_end"]:
                m = re.match(r"^([A-Za-z_]\w*):", l)
                if m:
                    key = m.group(1)
                yield i, l, f"frontmatter:{key}"
                continue
            if l.lstrip().startswith("```"):
                fence = not fence
            if not fence:
                m = HEAD_RE.match(l)
                if m:
                    ctx = m.group(2)
            yield i, l, ctx or "（檔首）"

    def scope(self, pg, county, slug):
        if pg["dir"] == county and pg["stem"] == county:
            return "母本"
        if pg["dir"] == county:
            return "同縣市"
        if pg["dir"] == "themes":
            return "主題"
        return "他縣市"


def default_aliases(name, county_name=""):
    """預設別名＝區名去掉區／鄉／鎮／市；簡稱等於縣市名簡稱的不收（南投市→「南投」＝南投縣，會讓全站每句「南投」都算提到本區）。"""
    stem = strip_district_suffix(name)
    if len(stem) < 2 or stem == name or (county_name and stem == re.sub(r"[市縣]$", "", county_name)):
        return []
    return [stem]


def split_csv(s):
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def homonym_cores(homs, aliases):
    """同名詞 → 判 HOMONYM 用的字串集：詞本身，以及去掉前綴後比別名更長的核心（宜蘭龜山島→龜山島）。"""
    out = set()
    for h in homs:
        out.add(h)
        for al in aliases:
            i = h.find(al)
            if i > 0:
                core = h[i:]
                if len(core) > len(al):
                    out.add(core)
            elif i == 0 and len(h) > len(al):
                out.add(h)
    return sorted(out, key=len, reverse=True)


def resolve(site, target, county):
    """〈X〉對頁：回傳 (狀態, 候選 list)。同縣市優先；跨市同名 AMBIGUOUS；找不到再試「名稱包含」。"""
    exact = [p for p in site.pages if p["name"] == target]
    if not exact:
        part = [p for p in site.pages if p["name"] and (target in p["name"])]
        if part:
            return "PARTIAL", part
        return "MISSING", []
    if len(exact) == 1:
        return "FOUND", exact
    same = [p for p in exact if p["dir"] == county]
    if len(same) == 1:
        return "FOUND（同縣市優先；另有同名：" + "、".join(p["rel"] for p in exact if p is not same[0]) + "）", same
    return "AMBIGUOUS", exact


def probes_of(sentence, target):
    """從指標所在句取查驗用的詞：「」內字串、4 位數年份、含小數或百分比的數字、其他〈Y〉。"""
    pr = []
    for m in re.finditer(r"「([^」]{2,30})」", sentence):
        pr.append(m.group(1))
    for m in re.finditer(r"〈([^〉]+)〉", sentence):
        if m.group(1) != target:
            pr.append(m.group(1))
    for m in re.finditer(r"\d{4}(?:-\d{2}(?:-\d{2})?)?|\d+(?:\.\d+)?%|\d{1,3}(?:,\d{3})+", sentence):
        pr.append(m.group(0))
    seen, out = set(), []
    for x in pr:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out[:8]


def pointers(pg):
    """頁內的〈X〉：回傳 [(行, 所屬標題, 句, X, kind)]；kind＝另見／見／頁已寫過／其他。"""
    out = []
    for i, l, ctx in SITE_CTX(pg):
        if ctx.startswith("frontmatter:") and not NAME_RE.search(l):
            continue
        for sent in SENT_SPLIT.split(l):
            if "〈" not in sent:
                continue
            kinds = {}
            for m in re.finditer(r"(另見|見)(?:本站)?((?:〈[^〉]+〉[、，,和及與]?)+)", sent):
                k = "另見" if m.group(1) == "另見" else "見"
                for mm in NAME_RE.finditer(m.group(2)):
                    kinds[(m.start(2) + mm.start(), mm.group(1))] = k
            for m in NAME_RE.finditer(sent):
                key = (m.start(), m.group(1))
                if not any(kk[1] == m.group(1) and abs(kk[0] - m.start()) < 80 for kk in kinds):
                    after = sent[m.end():m.end() + 8]
                    if re.match(r"頁(?:已)?(?:寫過|寫到|寫)", after):
                        kinds[key] = "頁已寫過"
            for m in NAME_RE.finditer(sent):
                k = next((v for (pos, nm), v in kinds.items() if nm == m.group(1) and abs(pos - m.start()) < 80), "其他")
                out.append((i, ctx, sent.strip(), m.group(1), k))
    return out


_SITE = {}


def SITE_CTX(pg):
    return _SITE["site"].contexts(pg)


# ───────────────────────── 主流程 ─────────────────────────

def run(a, root):
    county, slug = a.county, a.slug
    cdir = root / "content"
    if not cdir.is_dir():
        raise InputError(f"找不到 {cdir}")
    site = Site(root)
    _SITE["site"] = site
    if not site.pages:
        raise InputError(f"{cdir} 底下沒有 .md")
    # 頁面 id 例外（南投市 slug nantou-city → id nantou-nantou，同 hualien-city／taoyuan-district）：
    # --id 優先，其次本區母本 frontmatter 的 id，最後才退回 <縣市>-<slug>。
    _own = site.by_rel(f"content/{county}/{slug}.md")
    pid = getattr(a, "id", None) or (_own and _own.get("id") if _own and _own.get("id") != _own.get("stem") else None) or f"{county}-{slug}"
    name = a.name
    if not name:
        pg = site.by_rel(f"content/{county}/{slug}.md")
        if pg and pg["name"]:
            name = pg["name"]
        else:
            pi = root / "site" / "data" / "pages-index.json"
            if pi.is_file():
                for r in json.loads(rd(pi)).get("pages", []):
                    if r.get("id") == pid:
                        name = r.get("name")
    if not name:
        raise InputError("沒有 --name，也從 content／pages-index 推不出區名——請補 --name 龜山區")
    aliases = split_csv(a.aliases)
    if not aliases:
        _mp = site.by_rel(f"content/{county}/{county}.md")
        aliases = default_aliases(name, (_mp or {}).get("name") or "")
    extra = split_csv(a.terms)
    homs = split_csv(a.homonyms)
    keys = [name] + [x for x in aliases if x != name] + [x for x in extra if x not in aliases and x != name]
    key_rx = re.compile("|".join(re.escape(k) for k in sorted(set(keys), key=len, reverse=True)))
    slug_rx = re.compile(re.escape(slug), re.I)
    hom_strs = homonym_cores(homs, aliases)
    hom_rx = re.compile("|".join(re.escape(h) for h in hom_strs)) if hom_strs else None
    self_rel = f"content/{county}/{slug}.md"
    page_rel = a.page if a.page else (self_rel if (root / self_rel).is_file() else None)
    partial = []

    # ── 1. content 逐句命中 ──
    mp0 = site.by_rel(f"content/{county}/{county}.md")
    cnames = []
    if mp0 and mp0["name"]:
        cnames = [mp0["name"]] + ([re.sub(r"[市縣]$", "", mp0["name"])] if re.sub(r"[市縣]$", "", mp0["name"]) != mp0["name"] else [])
    mentions, homonym_rows = [], []
    line_counts = {t: Counter() for t in keys + hom_strs + [slug]}   # 詞 → {目錄: 命中行數}
    hit_lines_other = []   # 撞名表要逐行列的：他縣市命中、HOMONYM、slug
    self_hits = 0
    for pg in site.pages:
        is_self = pg["rel"] == self_rel
        sc = site.scope(pg, county, slug)
        for i, l, ctx in site.contexts(pg):
            has_key = key_rx.search(l)
            has_slug = slug_rx.search(l)
            has_hom = hom_rx.search(l) if hom_rx else None
            if not (has_key or has_slug or has_hom):
                continue
            for t in keys + hom_strs:
                if t in l:
                    line_counts[t][pg["dir"]] += 1
            if has_slug:
                line_counts[slug][pg["dir"]] += 1
            if is_self:
                if has_key:
                    self_hits += 1
                continue
            for sent in SENT_SPLIT.split(l):
                if not sent.strip():
                    continue
                hs = hom_rx.search(sent) if hom_rx else None
                # 把同名詞蓋掉後，本區字串還在＝句子另有真提及（如「林口區南接龜山區，也與龜山島無關」），仍算提及
                mk = key_rx.search(hom_rx.sub(lambda m_: "\0" * len(m_.group(0)), sent) if hs else sent)
                if hs and not mk:
                    homonym_rows.append(("HOMONYM", pg["rel"], i, ctx, hs.group(0), sc, clip(sent, hs.start())))
                    continue
                if mk:
                    term = mk.group(0)
                    if term == name:
                        # 他縣市頁的全名命中，句內若沒有本市名（桃園市／桃園）→ 疑為較長詞或同名異物（六龜山區），交 agent 判
                        if sc == "他縣市" and cnames and not any(c in sent for c in cnames):
                            grade = f"待判(他縣市全名，句內無{cnames[0]})"
                        else:
                            grade = "全名"
                    elif sc == "他縣市" and not (cnames and any(c in sent for c in cnames)):
                        grade = "待判(他縣市僅別名，句內無本市名，疑同名異物)"
                    else:
                        grade = "別名／詞"
                    row = ["mention", pg["rel"], i, ctx, term, sc, clip(sent, mk.start()), grade]
                    mentions.append(row)
                    if sc == "他縣市":
                        hit_lines_other.append(("他縣市", pg["rel"], i, ctx, mk.group(0), sc, clip(sent, mk.start())))
                elif has_slug and slug_rx.search(sent):
                    hit_lines_other.append(("slug", pg["rel"], i, ctx, slug, sc, clip(sent, slug_rx.search(sent).start())))
    neighbor_pending = [r for r in mentions if r[7].startswith("待判") and re.search(r"[鄰接界]", r[6])]
    neighbor = [r for r in mentions if not r[7].startswith("待判") and BND_RE.search(r[6]) and r[5] in ("同縣市", "他縣市", "母本")
                and re.search(r"(?:" + "|".join(re.escape(k) for k in [name] + aliases) + r")", r[6])
                and re.search(r"[鄰接界]", r[6])]
    neighbor.sort(key=lambda r: ({"同縣市": 0, "母本": 1, "他縣市": 2}.get(r[5], 3), r[1], r[2]))
    master = [r for r in mentions if r[5] == "母本"]
    # 母本 towns: 條
    mp = site.by_rel(f"content/{county}/{county}.md")
    towns_hit = []
    if mp:
        in_towns = False
        for i, l in enumerate(mp["lines"], 1):
            if l.startswith("towns:"):
                in_towns = True
                continue
            if in_towns:
                if re.match(r"^\s+-\s", l):
                    if pid in l or slug in l:
                        towns_hit.append((i, l.rstrip("\r")))
                else:
                    in_towns = False
    else:
        partial.append(f"找不到市級母本 content/{county}/{county}.md")

    # 撞名鄰字統計（不需 --homonyms 也能看出 龜山島／左營龜山 這類）
    ctxc = Counter()
    for pg in site.pages:
        for i, l, ctx in site.contexts(pg):
            for al in aliases:
                for m in re.finditer(re.escape(al), l):
                    b = l[max(0, m.start() - 2):m.start()]
                    f = l[m.end():m.end() + 1]
                    if f and f not in "區鄉鎮市，。、；：）」』〉 ":
                        ctxc[al + f] += 1
                    if b and b[-1] not in "，。、；：（「『〈 \t-*#>":
                        ctxc[b[-1] + al] += 1
    near = [(k, v) for k, v in ctxc.most_common(14)]

    # ── 2. 其他資料檔 ──
    side = {}
    def scan_lines(rel):
        p = root / rel
        if not p.is_file():
            partial.append(f"缺掃描來源 {rel}")
            return None
        return rd(p).split("\n")
    L = scan_lines("scripts/hero-prompts.yaml")
    rows = []
    for i, l in enumerate(L or [], 1):
        if key_rx.search(l) or slug_rx.search(l):
            k = l.split(":", 1)[0] if re.match(r"^[\w-]+:", l) else ""
            rows.append((i, k, clip(l, (key_rx.search(l) or slug_rx.search(l)).start())))
    side["hero-prompts.yaml"] = rows
    L = scan_lines("scripts/source-titles.yaml")
    rows = []
    for i, l in enumerate(L or [], 1):
        if key_rx.search(l) or slug_rx.search(l):
            rows.append((i, "", clip(l, (key_rx.search(l) or slug_rx.search(l)).start())))
    side["source-titles.yaml"] = rows
    rows = []
    gp = root / "scripts" / "search-golden.json"
    if gp.is_file():
        for kw, ids in json.loads(rd(gp)).items():
            hit_kw = key_rx.search(kw) or slug_rx.search(kw)
            hit_ids = [x for x in ids if slug_rx.search(x)]
            if hit_kw or hit_ids:
                rows.append((0, kw, f"{kw} → {ids}" + ("" if hit_kw else f"（id 含 {slug}：{hit_ids}）")))
    else:
        partial.append("缺掃描來源 scripts/search-golden.json")
    side["search-golden.json"] = rows
    rows = []
    pp = root / "site" / "data" / "pages-index.json"
    if pp.is_file():
        for r in json.loads(rd(pp)).get("pages", []):
            s = f"{r.get('id')}｜{r.get('name')}｜{r.get('county')}"
            if key_rx.search(s) or slug_rx.search(s):
                rows.append((0, r.get("id"), s))
    else:
        partial.append("缺掃描來源 site/data/pages-index.json")
    side["pages-index.json"] = rows
    rows = []
    sp = root / "site" / "data" / "search-index.json"
    if sp.is_file():
        for rec in json.loads(rd(sp)).get("records", []):
            body = rec.get("body", "") or ""
            blob = " ".join([rec.get("title", "") or "", " ".join(rec.get("kw", []) or [])])
            n = len(key_rx.findall(body))
            nk = len(key_rx.findall(blob))
            ns = len(slug_rx.findall(rec.get("id", "") or ""))
            if (n or nk or ns) and rec.get("id") != pid:
                m = key_rx.search(body)
                snip = clip(body[max(0, m.start() - 60):m.start() + 120], 60) if m else ""
                rows.append((n, rec.get("id"), f"內文 {n} 次；title/kw {nk} 次；{snip}"))
    else:
        partial.append("缺掃描來源 site/data/search-index.json")
    side["search-index.json"] = rows

    # ── 3. 另見反查 ──
    ptr_rows, name_rows = [], []
    pageinfo = None
    if page_rel:
        pg = site.by_rel(page_rel) if not Path(page_rel).is_absolute() else None
        if pg is None:
            p2 = (root / page_rel)
            if p2.is_file():
                t = rd(p2)
                fm, fe = frontmatter(t)
                pg = dict(path=p2, rel=page_rel, dir=p2.parent.name, stem=p2.stem, id=fm.get("id", p2.stem),
                          name=fm.get("name", ""), county=fm.get("county", ""), type=fm.get("type", ""),
                          lines=t.split("\n"), fm_end=fe)
        if pg is None:
            partial.append(f"--page 不存在：{page_rel}（略過另見反查）")
        else:
            pageinfo = pg
            allp = pointers(pg)
            agg = defaultdict(lambda: [0, set(), None])
            for i, ctx, sent, x, kind in allp:
                st, cands = resolve(site, x, county)
                ag = agg[x]
                ag[0] += 1
                ag[1].add(kind)
                ag[2] = (st, cands)
                if kind == "其他":
                    continue
                pr = probes_of(sent, x)
                res = []
                tgt = cands[0] if cands else None
                for pbe in pr:
                    if tgt:
                        hl = [j for j, ln in enumerate(tgt["lines"], 1) if pbe in ln]
                        res.append(f"{pbe}→{len(hl)} 處" + (f"（行 {','.join(map(str, hl[:5]))}）" if hl else "（未命中）"))
                    else:
                        res.append(f"{pbe}→（無目標頁）")
                nm = (sum(1 for ln in tgt["lines"] if key_rx.search(ln)) if tgt else None)
                html = None
                if tgt:
                    html = (root / "site" / "pages" / f"{tgt['id']}.html").is_file()
                ptr_rows.append(dict(line=i, ctx=ctx, kind=kind, target=x, status=st,
                                     md="；".join(c["rel"] for c in cands) or "—",
                                     html="—" if html is None else ("有" if html else "無"),
                                     probes="；".join(res) or "（本句沒有可查驗的引號／年份／數字）",
                                     name_in_target=nm, sent=clip(sent)))
            for x, (n, kinds, rs) in sorted(agg.items(), key=lambda kv: -kv[1][0]):
                st, cands = rs
                name_rows.append((x, n, "／".join(sorted(kinds)), st, "；".join(c["rel"] for c in cands[:3]) or "—"))

    # ── 輸出 ──
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    cnt = Counter(r[5] for r in mentions)
    files = Counter(r[1] for r in mentions)
    summary = []
    A = summary.append
    A(f"# 站內交叉比對・{county}/{slug}（{name}）　{now}")
    A(f"搜尋鍵：區名＝{name}｜別名＝{'、'.join(aliases) or '無'}｜--terms＝{'、'.join(extra) or '無'}｜slug＝{slug}｜同名詞＝{'、'.join(homs) or '無'}")
    A(f"排除自身頁 {self_rel}（本區字串在自身頁 {self_hits} 行）。掃 content {len(site.pages)} 檔。")
    A("")
    sure = [r for r in mentions if not r[7].startswith("待判")]
    pend = [r for r in mentions if r[7].startswith("待判")]
    gc = Counter(r[7] if not r[7].startswith("待判") else "待判" for r in mentions)
    A(f"- 他頁提及本區：確定 {len(sure)} 句、{len({r[1] for r in sure})} 頁（全名 {gc['全名']}、別名／詞 {gc['別名／詞']}；同縣市 {sum(1 for r in sure if r[5]=='同縣市')}、母本 {sum(1 for r in sure if r[5]=='母本')}、他縣市 {sum(1 for r in sure if r[5]=='他縣市')}、主題 {sum(1 for r in sure if r[5]=='主題')}）")
    A(f"- 待判 {len(pend)} 句、{len({r[1] for r in pend})} 頁（他縣市只命中別名，疑同名異物；或全名句內無本市名）；HOMONYM（本區字串全在同名詞內）{len(homonym_rows)} 句——兩者都不計入確定提及")
    A(f"- 鄰區四至句（含鄰／接／界＋本區名，確定的）：{len(neighbor)} 句（另待判 {len(neighbor_pending)} 句，列在其下）；市級母本提到本區 {len(master)} 句，towns: 條 {len(towns_hit)} 條")
    A("- 撞名表（行數；詞｜全站｜同縣市目錄｜他縣市目錄）：")
    for t in keys + hom_strs + [slug]:
        c = line_counts[t]
        tot = sum(c.values())
        own = c.get(county, 0)
        oth = tot - own
        dist = "、".join(f"{k}:{v}" for k, v in c.most_common(6) if k != county)
        A(f"  · {t}｜{tot}｜{own}｜{oth}" + (f"（{dist}）" if dist else ""))
    A("- 別名鄰字統計（看有沒有沒被點名的同名詞）：" + ("、".join(f"{k}×{v}" for k, v in near[:10]) or "無"))
    A("- 其他資料檔命中（筆）：" + "｜".join(f"{k} {len(v)}" for k, v in side.items()))
    if page_rel and pageinfo:
        ex = Counter(r["status"].split("（")[0] for r in ptr_rows)
        A(f"- 另見反查（{pageinfo['rel']}）：指標 {len(ptr_rows)} 個（另見／見／頁已寫過）；" +
          "、".join(f"{k} {v}" for k, v in ex.items()) + f"；頁內〈…〉共 {len(name_rows)} 種（其餘是來源頁名／案名，只列名單）")
    else:
        A("- 另見反查：未做（沒有 --page，且 " + self_rel + " 尚不存在）")
    for p in partial:
        A(f"- ⚠ {p}")
    A("")
    A(f"STATUS: {'PARTIAL' if partial else 'OK'}" + ("（" + "；".join(partial) + "）" if partial else ""))
    # 摘要硬限 ≤60 行（本設計恆 < 40 行；保險）
    summary = summary[:60]

    md = list(summary)
    md.append("")
    md.append("---")
    md.append("")
    md.append("## 一、他頁怎麼寫到本區（逐句；檔｜行｜所屬標題｜命中詞｜範圍｜判級；確定在前、待判在後）")
    tsv = ["kind\tfile\tline\theading\tterm\tscope\ttext\tgrade"]
    for r in sorted(mentions, key=lambda r: (r[7].startswith("待判"), r[5] != "同縣市", r[5] != "母本", r[1], r[2])):
        md.append(f"- `{r[1]}:{r[2]}`｜{r[3]}｜{r[4]}｜{r[5]}｜{r[7]}\n  {r[6]}")
        tsv.append("\t".join(["mention", r[1], str(r[2]), r[3], r[4], r[5], r[6].replace("\t", " "), r[7]]))
    md.append("")
    md.append("## 二、鄰區四至句（含鄰／接／界＋本區名，逐字）")
    for r in neighbor:
        md.append(f"- `{r[1]}:{r[2]}`｜{r[3]}\n  {r[6]}")
        tsv.append("\t".join(["neighbor", r[1], str(r[2]), r[3], r[4], r[5], r[6].replace("\t", " ")]))
    if not neighbor:
        md.append("- 無")
    md.append("")
    md.append("### 待判的四至句（他縣市只命中別名、或全名句內無本市名；多半是同名異物，不是本區鄰界）")
    for r in neighbor_pending:
        md.append(f"- `{r[1]}:{r[2]}`｜{r[3]}｜{r[7]}\n  {r[6]}")
        tsv.append("\t".join(["neighbor-pending", r[1], str(r[2]), r[3], r[4], r[5], r[6].replace("\t", " "), r[7]]))
    if not neighbor_pending:
        md.append("- 無")
    md.append("")
    md.append("## 三、撞名表（每詞在 content 各目錄的命中行數；他縣市命中、同名詞命中、slug 命中逐行列出）")
    md.append("| 詞 | 全站行數 | 各目錄 |")
    md.append("|---|---|---|")
    for t in keys + hom_strs + [slug]:
        c = line_counts[t]
        md.append(f"| {t} | {sum(c.values())} | " + "、".join(f"{k}:{v}" for k, v in c.most_common()) + " |")
    md.append("")
    md.append("鄰字統計：" + ("、".join(f"{k}×{v}" for k, v in near) or "無"))
    md.append("")
    md.append("### 同名詞命中句（HOMONYM；同句含同名詞，已從「提及」剔除）")
    for r in homonym_rows:
        md.append(f"- `{r[1]}:{r[2]}`｜{r[3]}｜{r[4]}｜{r[5]}\n  {r[6]}")
        tsv.append("\t".join(["HOMONYM", r[1], str(r[2]), r[3], r[4], r[5], r[6].replace("\t", " ")]))
    if not homonym_rows:
        md.append("- 無")
    md.append("")
    md.append("### 他縣市目錄裡含本區字串的句子、與含 slug 的行")
    for r in hit_lines_other:
        md.append(f"- [{r[0]}] `{r[1]}:{r[2]}`｜{r[4]}\n  {r[6]}")
        tsv.append("\t".join([f"other:{r[0]}", r[1], str(r[2]), r[3], r[4], r[5], r[6].replace("\t", " ")]))
    if not hit_lines_other:
        md.append("- 無")
    md.append("")
    md.append("## 四、市級母本")
    for r in master:
        md.append(f"- 句 `{r[1]}:{r[2]}`｜{r[3]}\n  {r[6]}")
    for i, l in towns_hit:
        md.append(f"- towns: 條 `content/{county}/{county}.md:{i}`　`{l.strip()}`")
        tsv.append("\t".join(["towns", f"content/{county}/{county}.md", str(i), "frontmatter:towns", slug, "母本", l.strip()]))
    if not master and not towns_hit:
        md.append("- 無")
    md.append("")
    md.append("## 五、其他資料檔命中（行號｜key｜原文）")
    for fn, rows in side.items():
        md.append(f"### {fn}（{len(rows)} 筆）")
        for n, k, tx in rows[:80]:
            md.append(f"- {fn}:{n}｜{k}｜{tx}" if n else f"- {k}｜{tx}")
            tsv.append("\t".join([f"data:{fn}", fn, str(n), str(k), "", "", tx.replace("\t", " ")]))
        if len(rows) > 80:
            md.append(f"- …另 {len(rows) - 80} 筆見 xref.tsv 不收（僅列前 80；其餘請 grep）")
    md.append("")
    md.append("## 六、「另見〈X〉」「〈X〉頁已寫過」「見〈X〉」反查")
    if pageinfo:
        md.append(f"頁：`{pageinfo['rel']}`；對頁規則：頁名完全相同、同縣市優先；MISSING＝站內沒有這個頁名；PARTIAL＝只有「名稱包含」的頁；AMBIGUOUS＝跨市同名。")
        md.append("")
        md.append("| 行 | 種類 | 目標〈X〉 | 判定 | content 檔 | site/pages html | 本區名在目標頁行數 |")
        md.append("|---|---|---|---|---|---|---|")
        for r in ptr_rows:
            md.append(f"| {r['line']} | {r['kind']} | 〈{r['target']}〉 | {r['status']} | {r['md']} | {r['html']} | {r['name_in_target']} |")
            tsv.append("\t".join(["see-also", pageinfo["rel"], str(r["line"]), r["ctx"], r["target"], r["status"],
                                   (r["kind"] + "｜" + r["md"] + "｜html:" + r["html"] + "｜" + r["probes"] + "｜" + r["sent"]).replace("\t", " ")]))
        md.append("")
        md.append("### 目標句 grep（指標所在句的引號／年份／數字，到目標頁 `grep -n`；命中數與行號）")
        for r in ptr_rows:
            md.append(f"- 行 {r['line']}〈{r['target']}〉（{r['kind']}）：{r['probes']}\n  句：{r['sent']}")
        md.append("")
        md.append("### 頁內所有〈…〉名單（含來源頁名、案名；種類＝其他者不當缺頁）")
        md.append("| 〈X〉 | 次數 | 種類 | 站內頁名判定 | 候選 |")
        md.append("|---|---|---|---|---|")
        for x, n, k, st, c in name_rows:
            md.append(f"| 〈{x}〉 | {n} | {k} | {st.split('（')[0]} | {c} |")
            tsv.append("\t".join(["name-list", pageinfo["rel"], "", "", x, st.split("（")[0], f"{n}｜{k}｜{c}"]))
    else:
        md.append("- 未做（沒有 --page，且本區頁尚不存在）。頁寫好後加 `--page content/<county>/<slug>.md` 重跑。")
    md.append("")
    md.append("## 七、同縣市已存在的頁（供對照「另見」只指已上線頁）")
    for pg in site.pages:
        if pg["dir"] == county:
            md.append(f"- {pg['name'] or pg['stem']}｜`{pg['rel']}`｜id {pg['id']}｜html {'有' if (root / 'site' / 'pages' / (pg['id'] + '.html')).is_file() else '無'}")
    return "\n".join(md) + "\n", "\n".join(tsv) + "\n", summary, partial, dict(mentions=len(mentions), neighbors=len(neighbor), homonyms=len(homonym_rows),
                                                                                  ptrs=ptr_rows, name_rows=name_rows, side=side, line_counts=line_counts)


def make_parser():
    ap = argparse.ArgumentParser(description="站內交叉比對包；細節見檔頭說明")
    ap.add_argument("--county", help="縣市 id，例 taoyuan")
    ap.add_argument("--slug", help="區 slug，例 guishan")
    ap.add_argument("--name", help="區名，例 龜山區（不給就從 content／pages-index 推；推不到報錯）")
    ap.add_argument("--id", help="頁面 id（slug 與 id 尾碼不同時給，例 nantou-city→nantou-nantou；不給＝母本 frontmatter id，再不然 <縣市>-<slug>）")
    ap.add_argument("--aliases", help="別名，逗號分隔；預設＝區名去掉區／鄉／鎮／市")
    ap.add_argument("--terms", help="計畫本區行抽出的地名／詞，逗號分隔（也會逐句找）")
    ap.add_argument("--homonyms", help="同名詞，逗號分隔，例 宜蘭龜山島,左營龜山,新店龜山（沒有就空）")
    ap.add_argument("--page", help="本區頁（寫作後用）；不給則自動用 content/<county>/<slug>.md（若存在）")
    ap.add_argument("--out", help="輸出夾（寫 xref.md、xref.tsv）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    return ap


def main(argv=None):
    a = make_parser().parse_args(argv)
    if a.selftest:
        return selftest()
    try:
        for r in ("county", "slug", "out"):
            if not getattr(a, r):
                raise InputError(f"缺 --{r}")
        md, tsv, summary, partial, info = run(a, Path(a.root))
    except InputError as e:
        print(f"ERROR: {e}")
        print("STATUS: FAIL（沒有寫輸出）")
        return 2
    out = Path(os.path.expanduser(a.out))
    out.mkdir(parents=True, exist_ok=True)
    (out / "xref.md").write_text(md, encoding="utf-8", newline="")
    (out / "xref.tsv").write_text(tsv, encoding="utf-8", newline="")
    print("\n".join(summary))
    print(f"輸出：{out / 'xref.md'}（{len(md.encode())} bytes）、{out / 'xref.tsv'}（{len(tsv.encode())} bytes）")
    return 3 if partial else 0


# ───────────────────────── selftest ─────────────────────────

def _w(p, s):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf-8", newline="")


def selftest():
    import io
    import contextlib
    fails = []

    def check(c, m):
        if not c:
            fails.append(m)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "repo"
        C = root / "content"
        _w(C / "demo" / "demo.md", "---\nid: demo\nname: 示範市\ntowns:\n  - demo-guishan\n  - demo-luzhu\n---\n\n## 簡介\n示範市有龜山區與蘆竹區。\n")
        _w(C / "demo" / "guishan.md", "---\nid: demo-guishan\nname: 龜山區\n---\n\n## 四至\n龜山區北鄰林口區；另見〈蘆竹區〉〈不存在區〉。龜山區面積 72.5 平方公里，〈中區〉頁已寫過「棋盤格街道」。見〈蘆竹區〉。引〈認識本區〉記載。\n")
        _w(C / "demo" / "luzhu.md", "---\nid: demo-luzhu\nname: 蘆竹區\n---\n\n## 位置\n蘆竹區東與龜山區為鄰。\n另一句沒有關係。龜山區公所說面積 72.5 平方公里（來源〈認識本區〉）；棋盤格街道僅一句。\n")
        _w(C / "demo" / "lin.md", "---\nid: demo-lin\nname: 林口區\n---\n\n## 位置\n林口區南接龜山區，也與龜山島無關。\n")
        _w(C / "yilan" / "yilan.md", "---\nid: yilan\nname: 宜蘭縣\n---\n\n外海的龜山島是火山島。宜蘭龜山島每年開放登島。\n")
        _w(C / "tainan" / "zhong.md", "---\nid: tainan-zhong\nname: 中區\n---\n\n## 沿革\n棋盤格街道是日治市區改正的產物。六龜山區有溫泉。\n另有座龜山北接海岸山脈。\n")
        _w(C / "kaohsiung" / "zhong.md", "---\nid: kaohsiung-zhong\nname: 中區\n---\n\n本區有左營龜山社區。\n")
        _w(root / "scripts" / "hero-prompts.yaml", "demo-guishan: \"hills\"\nyilan: \"Guishan island\"\n")
        _w(root / "scripts" / "source-titles.yaml", "https://x/a: 龜山區公所\n")
        _w(root / "scripts" / "search-golden.json", json.dumps({"龜山島": ["yilan"], "龜山": ["demo-guishan"]}, ensure_ascii=False))
        _w(root / "site" / "data" / "pages-index.json", json.dumps({"pages": [{"id": "demo-guishan", "name": "龜山區", "county": "示範市"}]}, ensure_ascii=False))
        _w(root / "site" / "data" / "search-index.json", json.dumps({"records": [{"id": "demo-luzhu", "title": "蘆竹區", "kw": [], "body": "東與龜山區為鄰"}]}, ensure_ascii=False))
        _w(root / "site" / "pages" / "demo-luzhu.html", "<html></html>")
        out = Path(tmp) / "out"
        argv = ["--county", "demo", "--slug", "guishan", "--name", "龜山區", "--aliases", "龜山", "--terms", "棋盤格",
                "--homonyms", "宜蘭龜山島,左營龜山", "--out", str(out), "--root", str(root)]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(argv)
        so = buf.getvalue()
        check(code == 0, f"exit={code}\n{so}")
        check(len(so.splitlines()) <= 62, "stdout 太長")
        check((out / "xref.md").is_file() and (out / "xref.tsv").is_file(), "輸出檔缺")
        md = (out / "xref.md").read_text(encoding="utf-8")
        tsv = (out / "xref.tsv").read_text(encoding="utf-8")
        # 自身頁排除
        check("content/demo/guishan.md:" not in "".join(l for l in tsv.splitlines() if l.startswith("mention")), "自身頁被當他頁")
        # 他頁提及：luzhu、lin、demo.md 母本
        m = [l.split("\t") for l in tsv.splitlines() if l.startswith("mention")]
        files = {r[1] for r in m}
        check({"content/demo/luzhu.md", "content/demo/lin.md", "content/demo/demo.md"} <= files, f"提及頁 {files}")
        # 逐字：蘆竹句
        check(any(r[6] == "蘆竹區東與龜山區為鄰。" for r in m), "逐字句沒收到")
        check(default_aliases("南投市", "南投縣") == [] and default_aliases("埔里鎮", "南投縣") == ["埔里"]
              and default_aliases("桃園區", "桃園市") == [] and default_aliases("龜山區", "桃園市") == ["龜山"], "預設別名不收等於縣市簡稱的")
        # HOMONYM：龜山島句不計提及，進 HOMONYM
        check(not any("龜山島" in r[6] and r[1].endswith("yilan.md") for r in m), "龜山島句被算成提及")
        h = [l.split("\t") for l in tsv.splitlines() if l.startswith("HOMONYM")]
        check(any(r[1].endswith("yilan.md") for r in h) and any(r[1].endswith("zhong.md") for r in h), f"HOMONYM {h}")
        # 鄰區四至
        nb = [l for l in tsv.splitlines() if l.startswith("neighbor\t")]
        check(any("東與龜山區為鄰" in l for l in nb) and any("南接龜山區" in l for l in nb), "四至句")
        # 待判分級：六龜山區（前接漢字）、他縣市只命中別名的四至句不得進確定提及／確定四至
        gr = {r[6]: r[7] for r in m}
        check(gr.get("六龜山區有溫泉。", "").startswith("待判"), f"六龜山區應待判 {gr}")
        check(gr.get("另有座龜山北接海岸山脈。", "").startswith("待判"), "他縣市別名句應待判")
        check(gr.get("蘆竹區東與龜山區為鄰。") == "全名", "同縣市全名應為確定")
        check(not any("海岸山脈" in l or "六龜山區" in l for l in nb), "待判句混進確定四至")
        check(any(l.startswith("neighbor-pending") and "海岸山脈" in l for l in tsv.splitlines()), "待判四至句沒列出")
        # 母本 towns
        check(any(l.startswith("towns") for l in tsv.splitlines()), "towns: 條")
        # 另見反查
        sa = {l.split("\t")[4]: l.split("\t")[5] for l in tsv.splitlines() if l.startswith("see-also")}
        check(sa.get("蘆竹區", "").startswith("FOUND"), f"蘆竹區 {sa}")
        check(sa.get("不存在區") == "MISSING", f"不存在區 {sa}")
        check(sa.get("中區") == "AMBIGUOUS", f"中區 {sa}")
        check("認識本區" not in sa and "本所沿革" not in sa, "來源頁名被當另見目標")
        check("認識本區" not in sa, "〈認識本區〉不該當另見目標")
        check("「棋盤格街道」→" in md or "棋盤格街道→" in md, "目標句 grep 缺（〈中區〉頁已寫過「棋盤格街道」應列出查驗）")
        check(re.search(r"蘆竹區.*有", md) is not None, "html 存在判定")
        # 缺 --name 且推不出
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            c2 = main(["--county", "demo", "--slug", "nope", "--out", str(out), "--root", str(root)])
        check(c2 == 2 and "ERROR" in buf.getvalue(), "缺 name 要 exit 2")
        # 缺 content
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            c3 = main(["--county", "demo", "--slug", "x", "--name", "某區", "--out", str(out), "--root", str(Path(tmp) / "none")])
        check(c3 == 2, "缺 content 要 exit 2")
        # 缺資料檔 → PARTIAL (3)
        (root / "scripts" / "source-titles.yaml").unlink()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            c4 = main(argv)
        check(c4 == 3 and "PARTIAL" in buf.getvalue(), f"缺資料檔 exit={c4}")
    for f in fails:
        print("SELFTEST FAIL:", f)
    print(f"selftest: {'FAIL ' + str(len(fails)) + ' 項' if fails else 'OK'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
