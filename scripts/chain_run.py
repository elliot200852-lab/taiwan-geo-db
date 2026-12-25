#!/usr/bin/env python3
"""上線機械鏈（geo-pipeline-diet-spec §3-2 實作順序 8、§6-2 階段 11、§6-4b）——取代 chain-common 派工單那一整支 Sonnet。

由 run_batch.py 當函式庫呼叫（`run_chain()`）；本檔自己只有 `--selftest`。不等人輸入、沒有任何「停下來問」的分支：
每一步失敗只有三種結局——該區 NEEDS_REVIEW（其他區續跑）、整批錯誤（所有本批區 NEEDS_REVIEW）、fatal（額度／支出上限，交 run_batch 結束整批）。

做的事（照 chain-common 步驟序；每區 1–4，之後本批一起 5–8，最後回填）：
  1 hero prompt  讀 <work>/chain/<slug>-hero-prompt.txt（模型窄呼叫寫的一行），驗排除詞後 append 到 scripts/hero-prompts.yaml（key＝頁面 id、已存在就不重複）
  2 hero 生圖    gen_hero_images.py --only <id>（腳本預設 low、本檔不帶 --quality、不 --force）；圖在才算過；刪母本 `hero: false` 一行
  3 fetch 圖     fetch_images.py --only <id>；site/img/<id>/NN.webp 張數＝母本 images 數
  4 Drive 子夾   upload_images_to_drive.py <id> hero --dry-run：根夾 ID 要等於腳本內 DRIVE_ROOT、要新建的夾只能是 <id>；
                 通過才真傳；再用 gws 回查 name＝<id>、trashed＝false、parents 含根夾。**絕不新建根層夾**（腳本以 folder ID 錨定在根夾下）
  5 來源標題     fetch_source_titles.py（全掃、會重寫舊條目）→ 只把「本批各區 sources 的 URL」併回進跑之前的原文；其餘一律不動
  6 build        build.py；site/pages/<id>.html 都在；市級頁轄區列計數＝「<累計完成數> / <總區數>」
  7 搜尋 golden  test-search.js；只因新頁進榜而失敗才 refresh-search-golden.js --new <全部本批 id>，檢查過才 --write；拒絕＝整批錯誤
  8 towns_status --json 每區 done；`--check-images --json`（自己那幾區的 images_bad／done 才算該區失敗）；總計行分子分母要對
  9/10 回填      HANDOFF 進度行、城市計畫「批 N 上線回填」：**append-only、有標記區塊、由台帳 facts 產生、可重生**
              （階段 13 依最後 GO 清單 restore 共用檔後再呼叫 mode="redo"：跳過 hero 生圖／fetch／Drive，其餘重做）

runner 介面（run_batch.py 提供；測試時換成假的）：runner(tag, argv, cwd, timeout_s) -> (rc, 輸出文字)。tag 用來讓假模式替身。
hero 生圖輸出含 429／403／額度／billing 字樣＝回傳 fatal（R5：與模型呼叫同處置，整批停）。
"""
import json
import re
import sys
from pathlib import Path

import yaml

FATAL_RE = re.compile(r"429|403|rate.?limit|usage.?limit|quota|billing|insufficient|credit balance|支出上限|額度", re.I)
REQUIRED_EXCLUDES = ("no people", "no text", "no logos")
# L83：母本正文寫到族群時，hero prompt 要多帶這三個排除詞（不用單字「族」，免得誤中「家族」）
# 詞表分兩段：通稱與北部平埔（桃園批起）｜各縣可能寫到的族名（南投起補：布農、賽德克、邵族、鄒族、太魯閣族…）。
# 會與姓氏、地名、機關撞字的一律帶「族」才收：邵族、鄒族、太魯閣族（≠太魯閣國家公園）、西拉雅族（≠西拉雅國家風景區）、
# 噶瑪蘭族（≠噶瑪蘭廳）、排灣族、魯凱族、賽夏族、達悟族、阿美族、卑南族（≠卑南鄉）、洪雅族、大武壠族；其餘族名字面獨特才不帶。
ETHNIC_RE = re.compile(
    r"平埔族|原住民|凱達格蘭|泰雅|霄裡社|族群"
    r"|布農|賽德克|邵族|鄒族|太魯閣族|賽夏族|排灣族|魯凱族|阿美族|卑南族|達悟族|西拉雅族|噶瑪蘭族|洪雅族|大武壠族"
    r"|撒奇萊雅|拉阿魯哇|卡那卡那富|巴宰|巴布薩|噶哈巫|道卡斯")
ETHNIC_EXCLUDES = ("no tribal", "no totems", "no ethnic costumes")
HERO_RELAXED = "hero 生圖不重生、不帶 --quality"
SHARED_FILES = ["scripts/hero-prompts.yaml", "scripts/source-titles.yaml", "scripts/search-golden.json",
                "site/img/manifest.json", "site/data/pages-index.json", "site/data/search-index.json",
                "site/data/themes-index.json", "site/sitemap.xml"]


class StepFail(Exception):
    pass


class FatalStop(Exception):
    pass


def frontmatter(md: Path):
    t = md.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", t, re.S)
    if not m:
        raise StepFail(f"{md.name} 沒有可解析的 frontmatter")
    return yaml.safe_load(m.group(1)) or {}


def json_from(text, opener):
    """從「指令的 stdout＋stderr 串接文字」取出第一個能完整解碼的 JSON（opener＝"[" 或 "{"）；JSON 後面的尾巴一律忽略。
    為什麼不用 json.loads(text[text.index(opener):])：runner 把 stderr 接在 stdout 後面，真的 gws 會在 stderr 印
    「Using keyring backend: keyring」、真的 towns_status --check-images 會在 stderr 印「逐張連線驗圖（N 張）…」，
    整段 json.loads 會 Extra data（2026-12-05 用真輸出驗到；假模式替身沒有那一行所以自測看不到）。
    先試每行行首的 opener，再試其餘位置。找不到回 ValueError。"""
    dec = json.JSONDecoder()
    starts = [m.start(1) for m in re.finditer(r"(?m)^[ \t]*(" + re.escape(opener) + ")", text)]
    seen = set(starts)
    i = text.find(opener)
    while i >= 0:
        if i not in seen:
            starts.append(i)
        i = text.find(opener, i + 1)
    for i in starts:
        try:
            return dec.raw_decode(text, i)[0]
        except json.JSONDecodeError:
            continue
    raise ValueError(f"輸出裡找不到可解碼的 JSON（{opener}…）：{text[-120:]!r}")


def towns_units(text):
    """towns_status.py <縣市> [--check-images] --json 的輸出 → {unit id: unit dict}。"""
    return {u["id"]: u for c in json_from(text, "[") for u in c.get("units", [])}


def parse_upload_root(out):
    """upload_images_to_drive.py 第一行「Drive 根夾 <ID>｜本機待處理 N 夾」→ ID（沒有回 None）。"""
    m = re.search(r"Drive 根夾\s*(\S+?)[｜|]", out)
    return m.group(1) if m else None


def parse_upload_dry_new(out):
    """dry-run 輸出「[<夾名>] （dry-run）會建新夾，上傳 N 檔」→ 要新建的夾名清單。"""
    return re.findall(r"\[([^\]]+)\] （dry-run）會建新夾", out)


def parse_upload_new_fid(out, did):
    """真上傳輸出「  · <夾名>  <folderId>  → <權限說明>」→ 該夾的 folderId（夾已存在時沒有這行，回 None）。"""
    m = re.search(rf"·\s*{re.escape(did)}\s+(\S+)\s+→", out)
    return m.group(1) if m else None


def backfill_markers(cc, n):
    return f"<!-- run_batch:{cc}-b{n}:start -->", f"<!-- run_batch:{cc}-b{n}:end -->"


def _replace_block(text, start, end, block, where="end", section_re=None):
    """移除舊的標記區塊後插入新區塊（block 已含標記）。where=end：檔尾；section_re：插在該 `## ` 節的最末。"""
    text = re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\n?", "", text, flags=re.S)
    if section_re:
        m = re.search(section_re, text, re.M)
        if not m:
            raise StepFail(f"找不到節 {section_re}")
        nxt = re.search(r"^## ", text[m.end():], re.M)
        pos = m.end() + nxt.start() if nxt else len(text)
        head, tail = text[:pos].rstrip("\n"), text[pos:]
        return head + "\n\n" + block + "\n\n" + tail.lstrip("\n") if tail else head + "\n\n" + block + "\n"
    return text.rstrip("\n") + "\n\n" + block + "\n"


def write_backfill(tree: Path, cfg, go, facts, log):
    """HANDOFF 進度行＋城市計畫回填區塊；go＝最後 GO 的區 slug 清單（空＝只移除舊區塊）。"""
    cc, n, county = cfg["city_code"], cfg["batch"], cfg["county"]
    start, end = backfill_markers(cc, n)
    names = "、".join(cfg["names"][s] for s in go)
    total_done = cfg["expected_done_before"] + len(go)

    def fact_line(s):
        f = facts.get(s, {})
        return (f"{cfg['names'][s]}：字數 {f.get('chars', '?')}／教學 {f.get('teach', '?')}／圖 {f.get('images', '?')}／源 {f.get('sources', '?')}"
                f"／fact_gate {f.get('fact_gate', '?')}／查核 {f.get('check', '?')}／fresh {f.get('accept', '?')}／最後驗收 {f.get('final', '?')}")
    hand = tree / "docs" / "HANDOFF-towns-expansion.md"
    plan = tree / "docs" / f"{county}-writing-plan.md"
    if go:
        hb = (f"{start}\n- {cfg['date']}：**批 {n} {names} commit＝{total_done}/{cfg['total']}**（run_batch 機械產生；"
              f"上線後轄區列計數、頁＋hero 同一 commit）。" + "；".join(fact_line(s) for s in go) +
              f"。派工單＝`{cfg['work_rel']}/briefs/`（本批工作夾）。額度：見該夾 SUMMARY.md。\n{end}")
        pb = (f"{start}\n### 批 {n} 上線回填（run_batch 機械產生，append-only，內容全由台帳 facts 產生）\n" +
              "\n".join(f"- {fact_line(s)}" for s in go) + f"\n- 累計完成 {total_done}／{cfg['total']}。\n{end}")
    else:
        hb = pb = ""
    for path, block, sec in ((hand, hb, rf"^## 0-{cc.upper()}\."), (plan, pb, None)):
        if not path.exists():
            raise StepFail(f"回填目標不存在：{path}")
        text = path.read_text(encoding="utf-8")
        if block:
            new = _replace_block(text, start, end, block, section_re=sec)
        else:
            new = re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\n?", "", text, flags=re.S)
        if new != text:
            path.write_text(new, encoding="utf-8")
    log(f"backfill：HANDOFF／計畫已{'寫入' if go else '移除'}標記區塊（GO＝{go}）")


class Chain:
    def __init__(self, cfg, runner, log, redo=False):
        self.cfg, self.run, self.log, self.redo = cfg, runner, log, redo
        self.tree, self.work, self.py = Path(cfg["tree"]), Path(cfg["work"]), cfg["py"]
        self.res = {"ok": True, "batch_error": None, "fatal": None, "review": [],
                    "districts": {d["slug"]: {"ok": True, "error": None, "steps": {}} for d in cfg["districts"]}}
        (self.work / "chain").mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ helpers
    def sh(self, tag, argv, timeout=1800):
        rc, out = self.run(tag, argv, self.tree, timeout)
        return rc, out

    def fail(self, d, step, msg):
        r = self.res["districts"][d["slug"]]
        r["ok"], r["error"] = False, f"{step}：{msg}"
        r["steps"][step] = "FAIL"
        self.log(f"chain {d['slug']} {step} FAIL：{msg}")

    def ok(self, d, step, note="OK"):
        self.res["districts"][d["slug"]]["steps"][step] = note

    def live(self):
        return [d for d in self.cfg["districts"] if self.res["districts"][d["slug"]]["ok"]]

    # ------------------------------------------------------------------ 每區步驟
    def check_ethnic_excludes(self, d, prompt):
        """L83 機械閘：母本正文出現族群詞，prompt 要含 ETHNIC_EXCLUDES，缺就 StepFail。"""
        md = self.tree / "content" / self.cfg["county"] / f"{d['slug']}.md"
        if not md.exists():
            return
        raw = md.read_text(encoding="utf-8")
        parts = raw.split("---", 2)
        body = parts[2] if raw.startswith("---") and len(parts) == 3 else raw
        hits = sorted(set(ETHNIC_RE.findall(body)))
        low = " ".join(str(prompt).split()).lower()
        miss = [x for x in ETHNIC_EXCLUDES if x not in low]
        if hits and miss:
            raise StepFail(f"hero prompt 缺族群排除詞 {miss}（母本正文出現 {hits}；L83）")

    def step_hero_prompt(self, d):
        did = d["id"]
        hp = self.tree / "scripts" / "hero-prompts.yaml"
        text = hp.read_text(encoding="utf-8")
        if re.search(rf"^{re.escape(did)}:", text, re.M):
            return "已存在（沿用）"
        pf = self.work / "chain" / f"{d['slug']}-hero-prompt.txt"
        if not pf.exists():
            raise StepFail(f"缺 hero prompt 檔 {pf}")
        body = " ".join(pf.read_text(encoding="utf-8").split())
        low = body.lower()
        miss = [x for x in REQUIRED_EXCLUDES if x not in low]
        if miss or len(body) < 40:
            raise StepFail(f"hero prompt 不合格（缺排除詞 {miss}，長度 {len(body)}）")
        self.check_ethnic_excludes(d, body)
        line = f"{did}: {json.dumps(body, ensure_ascii=False)}\n"
        new = text if text.endswith("\n") else text + "\n"
        new += line
        try:
            yaml.safe_load(new)
        except yaml.YAMLError as e:
            raise StepFail(f"hero-prompts.yaml 加行後 YAML 不合法：{e}")
        hp.write_text(new, encoding="utf-8")
        return "已加一行"

    def step_hero_gen(self, d):
        did = d["id"]
        img = self.tree / "site" / "img" / "hero" / f"{did}.webp"
        if not img.exists():
            rc, out = self.sh("hero_gen", [self.py, "scripts/gen_hero_images.py", "--only", did], 1800)
            if rc != 0 and FATAL_RE.search(out):
                raise FatalStop(f"gen_hero_images 疑似額度／支出上限：{out[-300:]}")
            if rc != 0 or not img.exists():
                raise StepFail(f"gen_hero_images rc={rc}，{img} {'存在' if img.exists() else '不存在'}；尾段：{out[-200:]}")
        md = self.tree / "content" / self.cfg["county"] / f"{d['slug']}.md"
        t = md.read_text(encoding="utf-8")
        head, sep, rest = t.partition("\n---\n")
        new_head = re.sub(r"^hero:\s*false\s*\n?", "", head + "\n", flags=re.M).rstrip("\n")
        if new_head != head:
            md.write_text(new_head + sep + rest, encoding="utf-8")
        return "圖在（未目視：交最後驗收與 David）"

    def step_fetch(self, d):
        did, md = d["id"], self.tree / "content" / self.cfg["county"] / f"{d['slug']}.md"
        want = len(frontmatter(md).get("images") or [])
        rc, out = self.sh("fetch_images", [self.py, "scripts/fetch_images.py", "--only", did], 1800)
        have = len(list((self.tree / "site" / "img" / did).glob("[0-9][0-9].webp")))
        if rc != 0 or have != want or want == 0:
            raise StepFail(f"fetch_images rc={rc}，webp {have} 張／母本 images {want} 張")
        return f"{have} 張"

    def step_drive(self, d):
        did = d["id"]
        script = (self.tree / "scripts" / "upload_images_to_drive.py").read_text(encoding="utf-8")
        m = re.search(r'DRIVE_ROOT\s*=\s*["\']([^"\']+)["\']', script)
        if not m:
            raise StepFail("upload 腳本裡找不到 DRIVE_ROOT")
        root = m.group(1)
        base = [self.py, "scripts/upload_images_to_drive.py", did, "hero"]
        rc, out = self.sh("upload_dry", base + ["--dry-run"], 900)
        if rc != 0:
            raise StepFail(f"upload --dry-run rc={rc}：{out[-200:]}")
        printed_root = parse_upload_root(out)
        if printed_root != root:
            raise StepFail(f"根夾 ID 與腳本 DRIVE_ROOT 不符（印出 {printed_root or '無'}、DRIVE_ROOT {root}）→ 不新建，該區 NEEDS_REVIEW")
        newf = parse_upload_dry_new(out)
        if [x for x in newf if x != did]:
            raise StepFail(f"dry-run 要求建的夾不只 <{did}>：{newf}")
        rc, out = self.sh("upload", base, 3600)
        if rc != 0:
            raise StepFail(f"upload rc={rc}：{out[-300:]}")
        fid = parse_upload_new_fid(out, did)
        if not fid:   # 夾已存在（重跑）：以根夾＋夾名查
            q = f"name = '{did}' and '{root}' in parents and trashed = false"
            rc2, o2 = self.sh("gws_list", ["/opt/homebrew/bin/gws", "drive", "files", "list", "--params",
                                           json.dumps({"q": q, "fields": "files(id,name)"})], 120)
            try:
                fs = json_from(o2, "{").get("files", [])
            except (ValueError, json.JSONDecodeError):
                fs = []
            if rc2 != 0 or len(fs) != 1:
                raise StepFail(f"查不到根夾底下的 <{did}> 子夾（rc={rc2}、{len(fs)} 個）")
            fid = fs[0]["id"]
        rc, o3 = self.sh("gws_get", ["/opt/homebrew/bin/gws", "drive", "files", "get", "--params",
                                     json.dumps({"fileId": fid, "fields": "id,name,trashed,parents"})], 120)
        try:
            info = json_from(o3, "{")
        except (ValueError, json.JSONDecodeError):
            raise StepFail(f"gws 回查輸出讀不了（rc={rc}）：{o3[-150:]}")
        if info.get("name") != did or info.get("trashed") or root not in (info.get("parents") or []):
            raise StepFail(f"gws 回查不符：{info}")
        return f"夾 {did}＝{fid}（回查 name／trashed／parents OK）"

    # ------------------------------------------------------------------ 批級步驟
    def step_source_titles(self, ids_urls):
        st = self.tree / "scripts" / "source-titles.yaml"
        before = st.read_text(encoding="utf-8")
        cache = self.work / "chain" / "source-titles-full.yaml"
        if not cache.exists():
            rc, out = self.sh("source_titles", [self.py, "scripts/fetch_source_titles.py"], 3600)
            after_run = st.read_text(encoding="utf-8")
            st.write_text(before, encoding="utf-8")       # 先還原：只併本批 URL
            if rc != 0:
                raise StepFail(f"fetch_source_titles rc={rc}：{out[-200:]}")
            cache.write_text(after_run, encoding="utf-8")
        after = yaml.safe_load(cache.read_text(encoding="utf-8")) or {}
        bmap = yaml.safe_load(before) or {}
        text, miss, added = before.rstrip("\n").split("\n"), [], 0
        idx = max((i for i, ln in enumerate(text) if ln and not ln.startswith("#") and ":" in ln), default=len(text) - 1)
        for url in sorted(ids_urls):
            title = after.get(url)
            if not title:
                miss.append(url)
                continue
            if bmap.get(url) == title:
                continue
            line = f"{json.dumps(url, ensure_ascii=False)}: {json.dumps(str(title), ensure_ascii=False)}"
            hit = [i for i, ln in enumerate(text) if ln.startswith((f"{url}: ", f'"{url}": '))]  # 整條 URL 相符，只比開頭會蓋掉 …/AncientRoad1 這種較長的網址
            if hit:
                text[hit[0]] = line
            else:
                text.insert(idx + 1, line)
                idx += 1
            added += 1
        new = "\n".join(text) + "\n"
        try:
            yaml.safe_load(new)
        except yaml.YAMLError as e:
            raise StepFail(f"source-titles.yaml 併入後 YAML 不合法：{e}")
        st.write_text(new, encoding="utf-8")
        hosts = {}
        for url in ids_urls:
            t = after.get(url)
            if t:
                hosts.setdefault((re.sub(r"^https?://", "", url).split("/")[0], t), []).append(url)
        same = [f"{h}：{len(u)} 條標題同為「{t}」" for (h, t), u in hosts.items() if len(u) >= 3]
        if miss:
            self.res["review"].append(f"來源標題抓不到 {len(miss)} 條（需手填，不擋）：" + "；".join(miss[:5]) + (" …" if len(miss) > 5 else ""))
        for s in same:
            self.res["review"].append("來源標題疑似全站一樣（需手填，不擋）：" + s)
        return f"併入 {added} 條，抓不到 {len(miss)} 條"

    def step_build(self, ids):
        rc, out = self.sh("build", [self.py, "scripts/build.py"], 900)
        if rc != 0:
            raise StepFail(f"build.py rc={rc}：{out[-300:]}")
        for did in ids:
            if not (self.tree / "site" / "pages" / f"{did}.html").exists():
                raise StepFail(f"build 後缺 site/pages/{did}.html")
        cp = self.tree / "site" / "pages" / f"{self.cfg['city_page_id']}.html"
        done = self.cfg['expected_done_before'] + len(ids)
        want = f"{done} / {self.cfg['total']}"
        # build.py 滿格時只印「N」不印「N / N」（render_town_nav）；收官批要認這個寫法（桃園批 7 撞到）
        mark = f'tn-count">{done}</span>' if done == self.cfg['total'] else want
        if not cp.exists() or mark not in cp.read_text(encoding="utf-8"):
            raise StepFail(f"市級頁 {cp.name} 轄區列計數不是「{want}」")

    def step_golden(self, ids):
        rc, out = self.sh("golden", ["node", "scripts/test-search.js"], 600)
        if rc == 0:
            return "golden 原本就過（未寫入）"
        args = ["node", "scripts/refresh-search-golden.js", "--new"] + ids
        rc, out = self.sh("golden_check", args, 600)
        if rc != 0:
            raise StepFail(f"golden 拒絕（排序邏輯變了，不寫入）：{out[-300:]}")
        rc, out = self.sh("golden_write", args + ["--write"], 600)
        rc2, out2 = self.sh("golden", ["node", "scripts/test-search.js"], 600)
        if rc != 0 or rc2 != 0:
            raise StepFail(f"golden --write 後仍不過：{out[-150:]} / {out2[-150:]}")
        return "golden 因新頁進榜已更新（--new 全列、檢查過才寫）"

    def step_status(self, ids):
        rc, out = self.sh("towns_status_json", [self.py, "scripts/towns_status.py", self.cfg["county"], "--json"], 300)
        try:
            units = towns_units(out)
        except (ValueError, json.JSONDecodeError, KeyError, TypeError):
            raise StepFail(f"towns_status --json 讀不了（rc={rc}）")
        bad = {}
        for d in self.live():
            u = units.get(d["id"])
            if not u or not u.get("done"):
                bad[d["slug"]] = f"towns_status 未完成：{(u or {}).get('blocked_at', '無此頁')}"
        done_n = sum(1 for u in units.values() if u.get("done"))
        # --check-images 沒有 sys.exit、整張輸出裡 ✗ 行印的是區名不是 id，所以改吃 --json：unit 的 done／images_bad 才是可靠訊號
        rc, out = self.sh("check_images", [self.py, "scripts/towns_status.py", self.cfg["county"], "--check-images", "--json"], 3600)
        try:
            cunits = towns_units(out)
        except (ValueError, json.JSONDecodeError, KeyError, TypeError):
            raise StepFail(f"towns_status --check-images --json 讀不了（rc={rc}）：{out[-150:]}")
        for d in self.live():
            u = cunits.get(d["id"])
            if not u or u.get("images_bad") or not u.get("done"):
                why = "；".join((u or {}).get("images_bad") or [str((u or {}).get("blocked_at") or "無此頁")])
                bad.setdefault(d["slug"], f"check-images：{why[:120]}")
        unv = [f"{k} {x}" for k, u in cunits.items() for x in (u.get("images_unverified") or [])]
        if unv:                                              # 站方限流、等過冷卻仍沒驗到：不是壞圖、不擋；記下來給人看（本批的圖前一步 fetch 已實際下載過）
            self.res["review"].append(f"驗圖時被 Wikimedia 限流、{len(unv)} 張沒驗到（不擋）：" + "；".join(unv[:5]) + (" …" if len(unv) > 5 else ""))
        done_n = sum(1 for u in cunits.values() if u.get("done"))
        want = (self.cfg["expected_done_before"] + len(ids), self.cfg["total"])
        if bad:
            return bad, None
        if done_n != want[0]:
            raise StepFail(f"towns_status 完成數 {done_n} 不是 {want[0]}／{want[1]}")
        return {}, f"總計 {want[0]}／{want[1]}"

    # ------------------------------------------------------------------ 主流程
    def go(self):
        try:
            self._go()
        except FatalStop as e:
            self.res["fatal"] = str(e)
        except StepFail as e:
            self.res["batch_error"] = str(e)
        if self.res["batch_error"]:
            for d in self.cfg["districts"]:
                r = self.res["districts"][d["slug"]]
                r["ok"], r["error"] = False, r["error"] or f"整批機械鏈錯誤：{self.res['batch_error']}"
        self.res["ok"] = bool(self.live()) and not self.res["batch_error"] and not self.res["fatal"]
        return self.res

    def _go(self):
        for d in self.cfg["districts"]:
            for step, fn, skip_redo in (("hero_prompt", self.step_hero_prompt, False), ("hero_gen", self.step_hero_gen, True),
                                        ("fetch", self.step_fetch, False), ("drive", self.step_drive, True)):
                if not self.res["districts"][d["slug"]]["ok"]:
                    break
                if self.redo and skip_redo:
                    if step == "hero_gen":
                        self.ok(d, step, "redo 略過")
                    else:
                        self.ok(d, step, "redo 略過")
                    continue
                try:
                    self.ok(d, step, fn(d))
                    self.log(f"chain {d['slug']} {step} OK")
                except StepFail as e:
                    self.fail(d, step, str(e))
        live = self.live()
        if not live:
            return
        urls = set()
        for d in live:
            urls.update(u for u in (frontmatter(self.tree / "content" / self.cfg["county"] / f"{d['slug']}.md").get("sources") or []) if isinstance(u, str))
        self.res["batch_steps"] = {}
        try:
            self.res["batch_steps"]["source_titles"] = self.step_source_titles(urls)
        except StepFail as e:
            self.res["batch_error"] = f"source_titles：{e}"
            return
        ids = [d["id"] for d in live]
        for name, fn in (("build", self.step_build), ("golden", self.step_golden)):
            try:
                self.res["batch_steps"][name] = fn(ids) or "OK"
            except StepFail as e:
                self.res["batch_error"] = f"{name}：{e}"
                return
        try:
            bad, note = self.step_status(ids)
        except StepFail as e:
            self.res["batch_error"] = f"towns_status：{e}"
            return
        for d in live:
            if d["slug"] in bad:
                self.fail(d, "towns_status", bad[d["slug"]])
        self.res["batch_steps"]["towns_status"] = note or "有區未過"


def run_chain(cfg, runner, log, redo=False):
    return Chain(cfg, runner, log, redo).go()


# ============================================================================ selftest
def selftest():
    import shutil
    import tempfile
    ok = True

    def check(name, cond, extra=""):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name + (f"：{extra}" if extra and not cond else ""))
        ok = ok and cond
    with tempfile.TemporaryDirectory(prefix="chain_st_") as tmp:
        t = Path(tmp)
        tree, work = t / "tree", t / "work"
        (tree / "scripts").mkdir(parents=True)
        (tree / "docs").mkdir()
        (tree / "content" / "cc").mkdir(parents=True)
        (tree / "site" / "pages").mkdir(parents=True)
        (work).mkdir()
        (tree / "scripts" / "hero-prompts.yaml").write_text("a-b: \"x\"\n", encoding="utf-8")
        (tree / "scripts" / "source-titles.yaml").write_text("# h\nhttps://old.example/1: 舊\nhttps://new.example/ab: 長網址舊條目\n# 失敗清單\n", encoding="utf-8")
        (tree / "scripts" / "upload_images_to_drive.py").write_text('DRIVE_ROOT = "ROOT123"\n', encoding="utf-8")
        (tree / "docs" / "HANDOFF-towns-expansion.md").write_text("# H\n\n## 0-XX. 某批\n\n### 進度斷點\n- 舊\n\n## 0-TC. 別節\n- 別\n", encoding="utf-8")
        (tree / "docs" / "cc-writing-plan.md").write_text("# plan\n- 列\n", encoding="utf-8")
        md = tree / "content" / "cc" / "aa.md"
        md.write_text("---\nid: cc-aa\nhero: false\nimages:\n  - {url: u1}\n  - {url: u2}\nsources:\n  - https://new.example/a\n---\n\n正文\n", encoding="utf-8")
        (work / "chain").mkdir()
        (work / "chain" / "aa-hero-prompt.txt").write_text("low aerial view of hills, no people, no text or signs, no logos, soft morning " * 1 + "\n", encoding="utf-8")
        cfg = dict(tree=str(tree), work=str(work), py="py", county="cc", city_code="xx", batch=1, total=3, expected_done_before=1,
                   city_page_id="cc", date="2026-01-01", work_rel="w", names={"aa": "甲區"}, districts=[dict(slug="aa", id="cc-aa", name="甲區")])
        calls = []

        def runner_factory(fail=None):
            def runner(tag, argv, cwd, timeout):
                calls.append(tag)
                if fail == tag:
                    return 1, "boom"
                if tag == "hero_gen":
                    p = tree / "site" / "img" / "hero"
                    p.mkdir(parents=True, exist_ok=True)
                    (p / "cc-aa.webp").write_bytes(b"x")
                elif tag == "fetch_images":
                    p = tree / "site" / "img" / "cc-aa"
                    p.mkdir(parents=True, exist_ok=True)
                    for i in (1, 2):
                        (p / f"{i:02d}.webp").write_bytes(b"x")
                elif tag == "upload_dry":
                    return 0, "Drive 根夾 ROOT123｜本機待處理 2 夾\n\n[cc-aa] （dry-run）會建新夾，上傳 2 檔\n"
                elif tag == "upload":
                    return 0, "新建的子夾：\n  · cc-aa  FID9  → 無直接授權\n"
                elif tag == "gws_get":
                    return 0, json.dumps({"id": "FID9", "name": "cc-aa", "trashed": False, "parents": ["ROOT123"]})
                elif tag == "source_titles":
                    (tree / "scripts" / "source-titles.yaml").write_text("https://old.example/1: 改\nhttps://new.example/a: 新標題\nhttps://zzz.example/x: 無關\n", encoding="utf-8")
                elif tag == "build":
                    (tree / "site" / "pages" / "cc-aa.html").write_text("x", encoding="utf-8")
                    (tree / "site" / "pages" / "cc.html").write_text("轄區 2 / 3", encoding="utf-8")
                elif tag == "golden":
                    return 0, ""
                elif tag == "towns_status_json":
                    return 0, json.dumps([{"units": [{"id": "cc-aa", "done": True}, {"id": "cc-old", "done": True}]}])
                elif tag == "check_images":
                    return 0, json.dumps([{"units": [{"id": "cc-aa", "done": True, "images_bad": []}, {"id": "cc-old", "done": True, "images_bad": []}]}])
                return 0, ""
            return runner
        r = run_chain(cfg, runner_factory(), lambda s: None)
        check("chain 全成功", r["ok"] and r["districts"]["aa"]["ok"], str(r))
        st = (tree / "scripts" / "source-titles.yaml").read_text(encoding="utf-8")
        check("source-titles 只併本批 URL（舊條目不動、無關條目不進）", "新標題" in st and "舊" in st and "長網址舊條目" in st and "無關" not in st and "改" not in st, st)
        check("hero-prompts 加一行", "cc-aa:" in (tree / "scripts" / "hero-prompts.yaml").read_text(encoding="utf-8"))
        check("母本 hero: false 已刪", "hero: false" not in md.read_text(encoding="utf-8"))
        write_backfill(tree, cfg, ["aa"], {"aa": {"chars": 4800}}, lambda s: None)
        write_backfill(tree, cfg, ["aa"], {"aa": {"chars": 4800}}, lambda s: None)
        h = (tree / "docs" / "HANDOFF-towns-expansion.md").read_text(encoding="utf-8")
        check("HANDOFF 回填：一份、在 §0-XX 節內、不碰 §0-TC", h.count("run_batch:xx-b1:start") == 1 and h.index("run_batch:xx-b1:start") < h.index("## 0-TC"), h)
        write_backfill(tree, cfg, [], {}, lambda s: None)
        check("回填可移除（NEEDS_REVIEW 區不蓋章）", "run_batch" not in (tree / "docs" / "cc-writing-plan.md").read_text(encoding="utf-8"))
        # 失敗路徑
        for tag, expect in (("upload_dry", "drive"), ("fetch_images", "fetch")):
            shutil.rmtree(tree / "site" / "img", ignore_errors=True)
            r = run_chain(cfg, runner_factory(fail=tag), lambda s: None)
            check(f"{tag} 失敗 → 該區 NEEDS_REVIEW 且標在 {expect}", (not r["districts"]["aa"]["ok"]) and expect in (r["districts"]["aa"]["error"] or ""), str(r["districts"]))
        # 圖連線驗證有壞圖：看 images_bad／done，不看退出碼（towns_status --check-images 永遠回 0）
        shutil.rmtree(tree / "site" / "img", ignore_errors=True)

        def badimg_runner(tag, argv, cwd, timeout):
            if tag == "check_images":
                return 0, json.dumps([{"units": [{"id": "cc-aa", "done": False, "images_bad": ["#1: URL 不可用（404）"]}, {"id": "cc-old", "done": True, "images_bad": []}]}])
            return runner_factory()(tag, argv, cwd, timeout)
        r = run_chain(cfg, badimg_runner, lambda s: None)
        check("check-images 壞圖（rc=0 也算）→ 該區 NEEDS_REVIEW、訊息帶圖問題", not r["districts"]["aa"]["ok"] and "check-images" in (r["districts"]["aa"]["error"] or "") and "404" in (r["districts"]["aa"]["error"] or ""), str(r["districts"]))
        # 根夾不符
        shutil.rmtree(tree / "site" / "img", ignore_errors=True)
        (tree / "scripts" / "upload_images_to_drive.py").write_text('DRIVE_ROOT = "OTHER"\n', encoding="utf-8")
        r = run_chain(cfg, runner_factory(), lambda s: None)
        check("根夾 ID 不符＝不新建、該區 NEEDS_REVIEW", not r["districts"]["aa"]["ok"] and "根夾" in r["districts"]["aa"]["error"], str(r["districts"]))
        # fatal
        (tree / "scripts" / "upload_images_to_drive.py").write_text('DRIVE_ROOT = "ROOT123"\n', encoding="utf-8")
        shutil.rmtree(tree / "site" / "img", ignore_errors=True)

        def fatal_runner(tag, argv, cwd, timeout):
            return (1, "Error 429 rate limit exceeded") if tag == "hero_gen" else runner_factory()(tag, argv, cwd, timeout)
        r = run_chain(cfg, fatal_runner, lambda s: None)
        check("hero 生圖 429 → fatal", bool(r["fatal"]), str(r))
        # L83 族群排除詞閘：正文有族群詞、prompt 缺三詞 → 該區失敗；補齊或正文只有「家族」→ 過
        hpy = tree / "scripts" / "hero-prompts.yaml"
        hp_clean = "a-b: \"x\"\n"  # 還原成沒有 cc-aa 的初始檔，prompt 才會重新驗
        md_ok = md.read_text(encoding="utf-8")
        eth = ", no tribal buildings, no totems, no ethnic costumes"
        pf = work / "chain" / "aa-hero-prompt.txt"
        base_p = pf.read_text(encoding="utf-8").strip()

        def eth_run(body, prompt):
            hpy.write_text(hp_clean, encoding="utf-8")
            md.write_text(md_ok.replace("正文", body), encoding="utf-8")
            pf.write_text(prompt + "\n", encoding="utf-8")
            return run_chain(cfg, runner_factory(), lambda s: None)["districts"]["aa"]
        r1 = eth_run("清代有平埔族聚落", base_p)
        check("正文有族群詞、prompt 缺三詞 → 該區失敗", (not r1["ok"]) and "族群排除詞" in (r1["error"] or ""), str(r1))
        r2 = eth_run("清代有平埔族聚落", base_p + eth)
        check("正文有族群詞、prompt 三詞齊 → 過", r2["ok"], str(r2))
        r3 = eth_run("這個家族來自南方", base_p)
        check("正文只有「家族」（無族群詞）→ 不誤擋", r3["ok"], str(r3))
        # 南投用例（布農、賽德克、邵族、鄒族、太魯閣族）要擋；姓氏「邵」與「太魯閣國家公園」不誤擋
        for nm in ("布農", "賽德克", "邵族", "鄒族", "太魯閣族"):
            rn = eth_run(f"日月潭一帶有{nm}的部落", base_p)
            check(f"南投：正文有「{nm}」、prompt 缺三詞 → 該區失敗", (not rn["ok"]) and "族群排除詞" in (rn["error"] or ""), str(rn))
        r4 = eth_run("布農族的部落", base_p + eth)
        check("南投：正文有布農族、prompt 三詞齊 → 過", r4["ok"], str(r4))
        r5 = eth_run("邵先生說，太魯閣國家公園在東邊", base_p)
        check("姓氏「邵」與「太魯閣國家公園」不誤擋", r5["ok"], str(r5))
        r6 = eth_run("西拉雅國家風景區在南邊，噶瑪蘭廳設於清代，卑南鄉在東", base_p)
        check("機關／地名（西拉雅國家風景區、噶瑪蘭廳、卑南鄉）不誤擋", r6["ok"], str(r6))
    print("SELFTEST OK" if ok else "SELFTEST FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print(__doc__)
    sys.exit(2)
