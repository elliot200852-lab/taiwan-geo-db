#!/usr/bin/env python3
"""派工單機械檢查（geo-pipeline-diet-spec §3-2 實作順序 5；取代 prep-common「殘留自檢」整節＋主對話 grep -c／wc -c）。

存在的理由：fill_brief 填完的派工單，過去靠 prep 每支 5–12 步 grep、主對話約 3 步逐項查。這裡一次跑完，
每條檢查註明依據（LESSONS L71①–⑤、L33、計畫 §9 第 3 條、prep-common 殘留自檢行、spec §3-2），
失敗列「檔名:行號＋命中行」，結果寫 lint.md、stdout 只給摘要。

    .venv/bin/python3 scripts/brief_lint.py --batch <work>/batch.yaml                # 檢查 <work>/briefs/ 全部（要求 4＋3×區數份到齊）
    .venv/bin/python3 scripts/brief_lint.py --batch <work>/batch.yaml --briefs <檔…> --out <lint.md>   # 只檢查給的檔（階段 2 批級單、階段 6 單區三份單）
    .venv/bin/python3 scripts/brief_lint.py --batch <work>/batch.yaml --scope batch|district:<slug>|all|given
    .venv/bin/python3 scripts/brief_lint.py --selftest

判定三級：
  FAIL    可機械判定的錯（殘留槽、超體積、上一批檔名前綴、別縣市字串、轄區列寫錯…）→ exit 1
  REVIEW  命中但「是否為允許的五種之一」要人／模型判（L71① 前批專屬物、結構詞…）→ 列出命中行、不影響 exit
  SKIP    條件不具備、這項沒跑（例：batch.yaml 沒設別縣市字串）→ 有 SKIP 且無 FAIL 時 exit 3
退出碼：0＝無 FAIL（REVIEW 另列）｜1＝有 FAIL｜2＝輸入缺漏／參數錯（不寫檔）｜3＝無 FAIL 但有項目 SKIP
不等人輸入、不連網。

batch.yaml 讀 fill_brief.py 檔頭那份欄位；另可選 `lint:` 區塊（都有預設）：
  lint:
    other_county: [taichung, 臺中, tc-b]      別縣市字串（計畫 §9 第 3 條；沒設＝該項 SKIP）
    old_caliber: ["7 區", "名單內", …]          舊口徑字串（預設見 DEFAULT_OLD；L71②）
    size_kb: {common: 55, writer: 30, check: 28}   體積上限
    kb: 1000                                    1KB 幾 bytes；預設 1000（填 1024 較寬鬆）
    extra_forbidden: [字串…]                    本批另外不准出現的字串（命中行只准〔歷史出處〕）
"""
import argparse
import re
import sys

sys.dont_write_bytecode = True   # 不在 scripts/__pycache__ 留 fill_brief 的 pyc
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fill_brief as fb  # noqa: E402  (只借 Batch 與 scan_slots；不改它)

DEFAULT_OLD = ["7 區", "名單內", "不在名單", "三說", "三區", "按 addresses 篩"]
SIZE_KB = {"common": 55, "writer": 30, "check": 28}
HIST = re.compile(r"〔歷史出處〕|〔批 ?\d+ ?出處〕|〔[一-鿿]{2,4}批 ?\d+[^〕\n]{0,30}〕")   # 末項＝教訓實例標籤〔桃園批 5 龜山查核中 2〕（別縣市批的出處，不算別縣市字串）
ALLOW_PATH = re.compile(r"結構範本")
COLLIDE = re.compile(r"撞名|同名")
OLD_NOTE = re.compile(r"舊口徑[，,]?已作廢")
SEE = re.compile(r"另見|已上線|鄰頁|後頁|對照|見〈")
SRC = {
    "slot": "prep-common 殘留自檢首行；主對話 grep -c '【填'",
    "tpl3": "範本標記行（<!--TEMPLATE-ONLY-->）已刪",
    "size": "prep-common 殘留自檢首行 wc -c（共同段 ≤55KB、區段 ≤30KB、查核 ≤28KB）",
    "prevprefix": "LESSONS L71①、prep-common 取用規則④（不點名上一批的派工單檔案）",
    "county": "LESSONS L71③、計畫 §9 第 3 條",
    "old": "LESSONS L71②、prep-common 殘留自檢（舊口徑）",
    "rows": "LESSONS L71④、prep-common 殘留自檢（轄區列寫法）",
    "prevnames": "LESSONS L71①（前批各區 slug、中文名；命中只准五種）",
    "struct": "LESSONS L71①（單區批不得有「兩區」「同批平行頁」「互驗」；兩區批不得有「單區」）",
    "own": "spec §3-2（fill_brief 輸出的 slug／id／區名要在本區單裡）",
    "files": "spec §6-2 階段 2／6（批級 4 份＋每區 3 份都要有）",
    "consist": "LESSONS L71⑤（三份派工單 slug／id、轄區寫法一致）",
    "count": "LESSONS L33（件數句要含行政區欄與查詢月份）",
}


class LintError(Exception):
    pass


def role_of(name, cc, N):
    m = re.fullmatch(rf"{re.escape(cc)}-b{N}-(.+)\.md", name)
    if not m:
        return None, None
    rest = m.group(1)
    if rest in ("prep-common", "accept-common", "chain-common", "final-acceptance"):
        return "batch", None
    for pre, role in (("common-", "common"), ("check-", "check")):
        if rest.startswith(pre):
            return role, rest[len(pre):]
    return "writer", rest


class Res:
    def __init__(self):
        self.rows = []   # (id, level, title, source, [hits])

    def add(self, cid, level, title, hits=None):
        self.rows.append((cid, level, title, SRC[cid.split(".")[0]], hits or []))


def numbered(text):
    return list(enumerate(text.split("\n"), 1))


def hit(fn, n, ln):
    return f"{fn}:{n}｜{ln.strip()[:110]}"


def lint(B, files, cfg_lint, kb=1000, scope="all"):
    """files＝[Path]；回傳 (Res, 檔數)。"""
    R = Res()
    cc, N = B.cc, B.N
    texts = {}
    roles = {}
    for p in files:
        texts[p.name] = p.read_text(encoding="utf-8")
        roles[p.name] = role_of(p.name, cc, N)
    nd = len(B.slugs)
    # --- files：應有檔
    batch_set = [f"{cc}-b{N}-{t}.md" for t in ("prep-common", "accept-common", "chain-common", "final-acceptance")]

    def dset(s):
        return [f"{cc}-b{N}-common-{s}.md", f"{cc}-b{N}-{s}.md", f"{cc}-b{N}-check-{s}.md"]
    if scope == "batch":
        exp = batch_set
    elif scope.startswith("district:"):
        exp = dset(scope.split(":", 1)[1])
    elif scope == "given":
        exp = list(texts)
    else:
        exp = batch_set + [f for s in B.slugs for f in dset(s)]
    missing = [e for e in exp if e not in texts]
    extra = [n for n, r in roles.items() if r[0] is None]
    R.add("files", "FAIL" if missing or extra else "PASS", f"範圍「{scope}」應有 {len(exp)} 份派工單，缺 {len(missing)}、多出無法歸類 {len(extra)}",
          [f"缺：{m}" for m in missing] + [f"無法歸類（檔名不合 {cc}-b{N}-…）：{e}" for e in extra])
    allowed_done = bool(B.done)

    hits = {k: [] for k in ("slot", "tpl3", "size", "prevprefix", "county", "old", "rows", "prevnames", "struct", "own", "consist", "count")}
    review = {k: [] for k in hits}
    sizes = {**SIZE_KB, **(cfg_lint.get("size_kb") or {})}
    other = [str(x) for x in (cfg_lint.get("other_county") or [])]
    old = [str(x) for x in (cfg_lint.get("old_caliber") or DEFAULT_OLD)]
    extra_forb = [str(x) for x in (cfg_lint.get("extra_forbidden") or [])]
    prev = [(b, ss) for b, ss in B.done if b == N - 1]
    prev_names = [B.name(s) for _, ss in prev for s in ss]
    prev_slugs = [s for _, ss in prev for s in ss]
    nxt_total = B.done_after + (len(B.pending[0][1]) if B.pending else 0)
    for fn, txt in texts.items():
        role, slug = roles[fn]
        if role is None:
            continue
        lines = numbered(txt)
        # slot / 範本 3 行
        for n, ln in lines:
            if ln.strip() == fb.TEMPLATE_MARK or ln.startswith("這是範本："):   # 舊範本第 3 行也認
                hits["tpl3"].append(hit(fn, n, ln))
        res_n = txt.count("【填")
        if res_n:
            hits["slot"] += [hit(fn, n, ln) for n, ln in lines if "【填" in ln][:5] + ([f"{fn}｜共 {res_n} 處（只列前 5 行）"] if res_n > 5 else [])
        # 體積
        if role in sizes:
            sz = len(txt.encode("utf-8"))
            if sz > sizes[role] * kb:
                hits["size"].append(f"{fn}｜{sz:,} bytes ＞ {sizes[role]}KB（{sizes[role] * kb:,}）")
        for n, ln in lines:
            ok_hist = bool(HIST.search(ln))
            # 上一批檔名前綴
            for m in re.finditer(rf"(?<![A-Za-z]){re.escape(cc)}-b(\d+)(?!\d)", ln):
                if int(m.group(1)) != N and not ok_hist and not ALLOW_PATH.search(ln):
                    (hits if int(m.group(1)) == N - 1 else review)["prevprefix"].append(hit(fn, n, ln))
                    break
            # 別縣市
            for s in other + extra_forb:
                if s.lower() in ln.lower() and not ok_hist and not ALLOW_PATH.search(ln) and not (COLLIDE.search(ln) and s in other):
                    hits["county"].append(hit(fn, n, ln) + f"  〔{s}〕")
                    break
            # 舊口徑
            for s in old:
                if re.fullmatch(r"\d+ ?區", s) and int(re.sub(r"\D", "", s)) in (B.done_before, B.done_after):
                    continue   # 「7 區」若正是本批的已上線區數就是正確寫法，不是舊口徑
                if s in ln and not ok_hist and not OLD_NOTE.search(ln):
                    review["old"].append(hit(fn, n, ln) + f"  〔{s}〕")
                    break
            # 前批各區 slug／名（五種允許之一要人判）
            if not ok_hist and not ALLOW_PATH.search(ln) and not SEE.search(ln):
                for s in prev_names + prev_slugs:
                    pat = re.escape(s) if not s.isascii() else rf"(?<![A-Za-z]){re.escape(s)}(?![A-Za-z])"
                    if re.search(pat, ln):
                        review["prevnames"].append(hit(fn, n, ln) + f"  〔{s}〕")
                        break
            # 結構詞
            if not ok_hist:
                both = "單區批" in ln and "兩區批" in ln     # 範本常駐的「單區批…；兩區批…」兩選項句，不算
                if nd == 1 and not both and re.search(r"兩區|兩頁|同批平行|互驗|平行頁", ln):
                    review["struct"].append(hit(fn, n, ln))
                if nd > 1 and not both and re.search(r"本批唯一一區|本批只有一區", ln):
                    review["struct"].append(hit(fn, n, ln))
            # 轄區列「N / M」三種寫法
            for m in re.finditer(rf"(?<![\d.])(\d+) *[/／] *{B.total}(?!\d)", ln):
                v = int(m.group(1))
                if v == B.done_after:
                    continue
                if v == B.done_before and re.search(r"上一批之後已上線|上一批結束|上一批", ln):
                    continue
                if ok_hist:
                    continue
                # 只有「上一批累計」「下一批累計」兩個已知錯值算 FAIL；其他數（如日期 12/13）交人判
                (hits if v in (B.done_before, nxt_total) else review)["rows"].append(hit(fn, n, ln) + f"  〔{m.group(0)}；本批應為 {B.done_after}〕")
                break
            # L33 件數句
            if "件數句" in ln and not ok_hist and "行政區" not in ln:
                review["count"].append(hit(fn, n, ln))
        # 本區 slug／id／區名（區單）
        if role in ("common", "writer", "check") and slug:
            if slug not in B.slugs:
                hits["own"].append(f"{fn}｜slug「{slug}」不在 batch.yaml districts {B.slugs}")
            else:
                need = [(f"`{slug}`", f"slug `{slug}`"), (B.pid(slug), f"id {B.pid(slug)}"), (B.name(slug), f"區名 {B.name(slug)}")]
                for needle, label in need:
                    if needle.strip("`") not in txt:
                        hits["own"].append(f"{fn}｜找不到 {label}")
    # 三份區單轄區寫法一致（L71⑤）：各檔「N / M」「N／M」「N/M」出現集合需相同
    shapes = {}
    for fn, txt in texts.items():
        role, slug = roles[fn]
        if role in ("common", "writer", "check"):
            s = set()
            for m in re.finditer(rf"(?<![\d.])({B.done_after}) *([/／]) *{B.total}(?!\d)", txt):
                s.add((m.group(2), " " in m.group(0)))
            shapes.setdefault(slug, {})[fn] = s
    for slug, d in shapes.items():
        uni = set().union(*d.values())
        for fn, s in d.items():
            if uni and not s:
                hits["consist"].append(f"{fn}｜本區其他單有轄區列「{B.done_after} / {B.total}」寫法，這份沒有")
    # 是否有下一批累計

    def emit(cid, title, level_if_hit="FAIL", skip=None):
        h = list(dict.fromkeys(hits[cid]))
        if skip:
            R.add(cid, "SKIP", skip)
        elif h:
            R.add(cid, level_if_hit, title, h)
        else:
            R.add(cid, "PASS", title)

    emit("slot", "殘留「【填」＝0（每份）")
    emit("tpl3", "範本標記行（<!--TEMPLATE-ONLY-->）已刪")
    emit("size", f"體積：共同段 ≤{sizes['common']}KB、區段 ≤{sizes['writer']}KB、查核 ≤{sizes['check']}KB（KB={kb} bytes）")
    emit("prevprefix", f"不點名上一批檔名前綴（{cc}-b{N - 1}；〔歷史出處〕與結構範本路徑行除外）")
    if review["prevprefix"]:
        R.add("prevprefix.2", "REVIEW", f"他批檔名前綴（非上一批）命中，判是否為允許行", review["prevprefix"])
    emit("county", "別縣市字串只准〔歷史出處〕／結構範本路徑行／撞名段落", skip=None if (other or extra_forb) else "batch.yaml lint.other_county 未設，別縣市字串項沒跑")
    emit("rows", f"轄區列寫法：累計＝{B.done_after}／{B.total}；不得出現上一批累計 {B.done_before} 或下一批累計 {nxt_total}")
    if review["rows"]:
        R.add("rows.2", "REVIEW", f"「N／{B.total}」出現其他數字（可能是日期或別的比值），判是否為轄區列", review["rows"])
    emit("consist", "同一區三份單的轄區寫法一致")
    emit("own", "區單含本區 slug、id、區名")
    for cid, title in (("prevnames", f"前批（批 {N - 1}）各區 slug／中文名命中（只准五種，REVIEW 人判）"),
                       ("struct", f"結構詞（{'單區批不該有兩區／平行／互驗' if nd == 1 else '兩區批不該有「本批唯一一區」'}）命中，REVIEW 人判"),
                       ("old", "舊口徑字串只准〔歷史出處〕實例行與「舊口徑，已作廢」說明行（一般詞如「三說」「名單內」也會命中，REVIEW 人判）"),
                       ("count", "件數句含「行政區」（L33）")):
        if not allowed_done and cid == "prevnames":
            R.add(cid, "SKIP", "本批之前沒有已上線批，前批名項沒跑")
        elif review[cid]:
            R.add(cid, "REVIEW", title, review[cid])
        else:
            R.add(cid, "PASS", title)
    return R


def render(R, nfiles, batch_name):
    lv = {"FAIL": 0, "REVIEW": 0, "SKIP": 0, "PASS": 0}
    for _, l, *_ in R.rows:
        lv[l] += 1
    L = [f"# brief_lint — {batch_name}（{nfiles} 份）", "",
         f"FAIL {lv['FAIL']}｜REVIEW {lv['REVIEW']}｜SKIP {lv['SKIP']}｜PASS {lv['PASS']}", ""]
    for cid, level, title, src, hs in R.rows:
        L.append(f"## [{level}] {cid} {title}")
        L.append(f"依據：{src}")
        for h in hs:
            L.append(f"- {h}")
        L.append("")
    return "\n".join(L), lv


def gather(args, work):
    paths = []
    srcs = args.briefs or [str(Path(work) / "briefs")]
    for s in srcs:
        p = Path(s)
        if p.is_dir():
            paths += sorted(p.glob("*.md"))
        elif p.is_file():
            paths.append(p)
        else:
            raise LintError(f"派工單路徑不在：{p}")
    if not paths:
        raise LintError("沒有任何派工單（*.md）")
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(description="派工單機械檢查；細節見檔頭說明")
    ap.add_argument("--batch", help="batch.yaml")
    ap.add_argument("--briefs", nargs="*", help="派工單夾或檔；預設 <work>/briefs")
    ap.add_argument("--out", help="lint.md 路徑；預設 <work>/lint.md")
    ap.add_argument("--scope", default=None, help="all＝本批全套（預設：給資料夾或沒給時）｜batch＝批級 4 份｜district:<slug>＝該區 3 份｜given＝只算給的檔（預設：--briefs 給的是檔時）")
    ap.add_argument("--sources", help="sources.yaml（預設依 batch.yaml）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root", default=str(fb.ROOT), help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.batch:
        print("ERROR 需要 --batch（或 --selftest）")
        return 2
    bp = Path(a.batch)
    if not bp.is_file():
        print(f"ERROR batch.yaml 不在：{bp}")
        return 2
    work = bp.resolve().parent
    try:
        B = fb.Batch(bp, a.sources, a.root)
        cfg_lint = B.cfg.get("lint") or {}
        if not isinstance(cfg_lint, dict):
            raise ValueError("batch.yaml lint 不是 mapping")
        kb = int(cfg_lint.get("kb") or 1000)
        files = gather(a, work)
        given = bool(a.briefs) and all(Path(x).is_file() for x in a.briefs)
        scope = a.scope or ("given" if given else "all")
        if not (scope in ("all", "batch", "given") or re.fullmatch(r"district:[\w-]+", scope)):
            raise LintError(f"--scope 只認 all｜batch｜district:<slug>｜given：{scope}")
        if scope.startswith("district:") and scope.split(":", 1)[1] not in B.slugs:
            raise LintError(f"--scope {scope}：slug 不在本批 districts {B.slugs}")
    except (ValueError, FileNotFoundError, LintError, yaml.YAMLError) as e:
        print(f"ERROR {e}")
        return 2
    R = lint(B, files, cfg_lint, kb, scope)
    out = Path(a.out) if a.out else work / "lint.md"
    text, lv = render(R, len(files), f"{B.cc} 批 {B.N}")
    fb.write_atomic(out, text)
    lines = [f"brief_lint：{len(files)} 份｜FAIL {lv['FAIL']}｜REVIEW {lv['REVIEW']}｜SKIP {lv['SKIP']}｜PASS {lv['PASS']}"]
    for cid, level, title, src, hs in R.rows:
        lines.append(f"  [{level}] {cid} {title[:60]}" + (f"（{len(hs)} 處）" if hs else ""))
        if level == "FAIL":
            for h in hs[:3]:
                lines.append(f"      {h[:150]}")
    lines.append(f"LINT={out}")
    code = 1 if lv["FAIL"] else 3 if lv["SKIP"] else 0
    lines.append("STATUS: " + {0: "OK", 1: "FAIL", 3: "PARTIAL（有項目 SKIP）"}[code])
    if len(lines) > 60:
        lines = lines[:58] + ["…（超過 60 行，其餘見 lint.md）"] + lines[-2:]
    print("\n".join(lines))
    return code


# ---------------------------------------------------------------- selftest

def selftest():
    import io
    import contextlib
    fails = []

    def check(c, m):
        if not c:
            fails.append(m)

    def quiet(argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            r = main(argv)
        return r, buf.getvalue()

    GOOD = "# 示範 批 2 派工單・{name}\nslug `{slug}`、id `demo-{slug}`。轄區列顯示「3 / 4」，towns_status 總計「3／4」，HANDOFF「3/4」。\n"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "src.yaml").write_text(fb._SRC, encoding="utf-8")
        by = fb._BATCH.replace("SRC", str(tmp / "src.yaml")) + "lint:\n  other_county: [taichung, 臺中, tc-b]\n"
        (tmp / "batch.yaml").write_text(by, encoding="utf-8")
        d = tmp / "briefs"
        d.mkdir()
        names = {"bb": "乙區", "cc": "丙區"}

        def build():
            for t in ("prep-common", "accept-common", "chain-common", "final-acceptance"):
                (d / f"dm-b2-{t}.md").write_text("# 批級\n本批累計 3 / 4。\n", encoding="utf-8")
            for s, nm in names.items():
                for f in (f"dm-b2-common-{s}.md", f"dm-b2-{s}.md", f"dm-b2-check-{s}.md"):
                    (d / f).write_text(GOOD.format(name=nm, slug=s), encoding="utf-8")
        build()
        base = ["--batch", str(tmp / "batch.yaml")]
        code, o = quiet(base)
        check(code == 0, f"乾淨單應 exit 0，得 {code}\n{o}")
        check((tmp / "lint.md").exists(), "沒寫 lint.md")
        check(len([x for x in o.split("\n")]) <= 60, "stdout 超過 60 行")

        # 壞單：每種錯各埋一處
        def put(fn, add, repl=None):
            p = d / fn
            t = p.read_text(encoding="utf-8")
            p.write_text((repl(t) if repl else t) + add, encoding="utf-8")
        put("dm-b2-bb.md", fb.TEMPLATE_MARK + "\n")                              # tpl3
        put("dm-b2-check-bb.md", "尚有【填：未填的槽】\n")                          # slot
        put("dm-b2-common-bb.md", "x" * 56_000 + "\n")                                  # size
        put("dm-b2-cc.md", "沿用 dm-b1-xx 的結論。\n")                                # 上一批前綴 → FAIL
        put("dm-b2-check-cc.md", "接 dm-b3 …\n")                                  # 非上一批前綴 → REVIEW
        put("dm-b2-common-cc.md", "參照 geo-dm-b1/… 與 tc-b14 的寫法。\n")           # 別縣市 tc-b
        put("dm-b2-prep-common.md", "轄區列顯示 4 / 4。\n")                           # rows 錯誤值（下一批累計）
        put("dm-b2-chain-common.md", "三說並陳，按 addresses 篩。\n")                  # 舊口徑
        put("dm-b2-accept-common.md", "本批唯一一區，別忘了。\n")                  # struct（兩區批出現單區批）
        (d / "dm-b2-final-acceptance.md").unlink()                                      # 缺檔
        (d / "dm-b2-common-cc.md").write_text(GOOD.format(name=names["cc"], slug="cc") + "參照 geo-dm-b1/… 與 tc-b14 的寫法。\n", encoding="utf-8")
        (d / "dm-b2-check-cc.md").write_text("# 無區名的標題\n沒有 slug\n接 dm-b3 …\n", encoding="utf-8")   # own＋REVIEW 前綴
        code, o = quiet(base)
        t = (tmp / "lint.md").read_text(encoding="utf-8")
        check(code == 1, f"壞單應 exit 1，得 {code}")
        for cid, tag in (("slot", "dm-b2-check-bb.md:"), ("tpl3", "dm-b2-bb.md:"), ("size", "dm-b2-common-bb.md｜"),
                         ("prevprefix", "dm-b2-cc.md:"), ("county", "dm-b2-common-cc.md:"), ("rows", "dm-b2-prep-common.md:"),
                         ("files", "缺：dm-b2-final-acceptance.md"), ("own", "dm-b2-check-cc.md")):
            sec = re.search(rf"## \[(\w+)\] {cid}[ .].*?(?=\n## |\Z)", t, re.S)
            check(bool(sec) and sec.group(1) == "FAIL" and tag in sec.group(0), f"{cid} 沒抓到（{tag}）") 
        check("[REVIEW] old" in t and "dm-b2-chain-common.md:" in t, "舊口徑 REVIEW 沒列")
        # 教訓實例標籤〔桃園批 5 龜山查核中 2〕＝別縣市批的歷史出處（南投批 lint.other_county 含 桃園 時不可誤判）
        check(bool(HIST.search("禁則欄例外。〔桃園批 5 龜山查核中 2〕")) and bool(HIST.search("〔批 3 出處〕"))
              and not HIST.search("桃園批 5 的寫法照抄") and not HIST.search("〔桃園〕"), "HIST 教訓實例標籤")
        check(re.search(r"\[REVIEW\] struct", t) is not None and "dm-b2-accept-common.md:3" in t, "結構詞 REVIEW 沒列行號")
        check(re.search(r"\[REVIEW\] prevprefix\.2", t) is not None, "非上一批前綴 REVIEW 沒列")
        # 〔歷史出處〕行與結構範本路徑行不算命中
        put("dm-b2-chain-common.md", "〔歷史出處〕某批 tc-b14 事故，三說\n結構範本 ~/geo-tc-b14/renumber.py\n")
        quiet(base)
        t2 = (tmp / "lint.md").read_text(encoding="utf-8")
        check("dm-b2-chain-common.md:4" not in t2 and "dm-b2-chain-common.md:5" not in t2, "〔歷史出處〕／結構範本行不該命中")
        # 範圍：只給檔（批級四份、乾淨）→ 0；--scope district:cc 缺 common 之外…
        for p in d.glob("*.md"):
            p.unlink()
        build()
        bf = sorted(str(x) for x in d.glob("dm-b2-*-common.md")) + [str(d / "dm-b2-final-acceptance.md")]
        code, o = quiet(base + ["--briefs"] + bf + ["--out", str(tmp / "ls.md")])
        check(code == 0, f"只給批級四份應 exit 0，得 {code}\n{o}")
        code, o = quiet(base + ["--scope", "district:bb", "--briefs"] + [str(d / f"dm-b2-{x}.md") for x in ("common-bb", "bb", "check-bb")] + ["--out", str(tmp / "ls.md")])
        check(code == 0, f"單區三份應 exit 0，得 {code}\n{o}")
        code, o = quiet(base + ["--scope", "district:bb", "--briefs", str(d), "--out", str(tmp / "ls.md")])   # 夾裡有整批；district 範圍只要求 bb 三份在
        check(code == 0, f"district 範圍給夾應 exit 0，得 {code}")
        code, o = quiet(base + ["--scope", "nope"])
        check(code == 2, f"未知 scope 應 exit 2，得 {code}")
        (d / "dm-b2-bb.md").unlink()
        code, o = quiet(base + ["--scope", "district:bb", "--briefs", str(d), "--out", str(tmp / "ls.md")])
        check(code == 1 and "缺：dm-b2-bb.md" in (tmp / "ls.md").read_text(encoding="utf-8"), "單區範圍缺檔應 FAIL")
        build()
        # 輸入缺漏
        for argv, why in (([], "沒給 --batch"), (["--batch", str(tmp / "no.yaml")], "batch.yaml 不在"),
                          (base + ["--briefs", str(tmp / "nodir")], "briefs 不在"), (base + ["--briefs", str(tmp / "emptyd")], "空夾")):
            (tmp / "emptyd").mkdir(exist_ok=True)
            c, _ = quiet(argv)
            check(c == 2, f"{why} 應 exit 2，得 {c}")
        # SKIP：沒設別縣市 → exit 3
        d2 = tmp / "d2"
        d2.mkdir()
        for p in d.glob("*.md"):
            p.unlink()
        build()
        (tmp / "batch2.yaml").write_text(fb._BATCH.replace("SRC", str(tmp / "src.yaml")), encoding="utf-8")
        c, o = quiet(["--batch", str(tmp / "batch2.yaml"), "--briefs", str(d), "--out", str(tmp / "l2.md")])
        check(c == 3 and "SKIP" in o, f"沒設別縣市應 exit 3，得 {c}")
    for f in fails:
        print("SELFTEST FAIL:", f)
    print(f"selftest: {'FAIL ' + str(len(fails)) + ' 項' if fails else 'OK'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
