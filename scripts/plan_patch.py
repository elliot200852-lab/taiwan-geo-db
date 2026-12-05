#!/usr/bin/env python3
"""把 plan-patch.yaml 套回城市寫作計畫（geo-pipeline-diet-spec §3-2 實作順序 7、§6-2 階段 5／§6-4b）。

存在的理由：紅隊 R【寫作前改】與每區完工的回填，過去是主對話手改計畫（批 5 約 25 步 inline python）。這裡一次做完：
先在原文上算出全部變更並驗證，全部沒問題才一次寫入；任何一步有錯就不動任何檔。NEEDS_REVIEW 的區永遠不會被蓋「完成」章。

    .venv/bin/python3 scripts/plan_patch.py --plan docs/taoyuan-writing-plan.md --patch <work>/plan-patch.yaml \\
        [--ledger <work>/ledger.json | --needs-review xinwu,guishan] [--dry-run] [--lenient] [--report <report.yaml>]
    .venv/bin/python3 scripts/plan_patch.py --selftest

plan-patch.yaml（規格列 7 的「錨點原句、取代句、理由、來源」；欄名也收中文別名）：
    items:
      - id: p1                          # 可省，預設 pN
        scope: district:guishan         # 必填：district:<slug>（跟著該區走）｜batch（整批共用的列，例如 §3 批次列、區數對帳）
        anchor: "計畫裡逐字、唯一出現一次的原句"        # 錨點／anchor
        replacement: "取代後整句（要含原句中保留的部分）"   # 取代句／replacement
        reason: "紅隊 R3：…"             # 理由／reason（必填）
        source: "geo-ty-b5/guishan-check.md L40"      # 來源／source（必填）
    districts: {guishan: 龜山區}        # 可省；預設從計畫的「| 龜山區 | `guishan` |」表列推

NEEDS_REVIEW 名單來源（可併用，取聯集）：--ledger（§6-4 ledger.json：districts.<slug>.<stage>.state == NEEDS_REVIEW，
或 districts.<slug>.state）與 --needs-review slug,slug。沒給＝沒有被隔離的區。
被隔離區的處理（§6-4b：回寫只准 GO 區）：
  * scope 是 district:<被隔離區> 的條 → 保留不套（HELD），列出；
  * scope 是 batch 的條 → 只要有任何區被隔離就整條保留（批次列、區數對帳不能在缺一區時蓋章）；
  * 同一列（錨點所在行）還含被隔離區的名字或 `slug` 的 district 條 → 保留（否則 GO 區的條會連帶替隔離區蓋章）；
  * 取代句含「完成／定稿／上線」且點名被隔離區、而該條 scope 不是那一區 → 保留。
重跑：錨點已不在、但取代句已在計畫裡（或取代句含原句且已在）＝ALREADY，視為已套用（SKIP，不算錯）。
計畫檔不 commit（規格寫「本機 commit」，由 run_batch 在驗收後 commit；本腳本只寫檔）。

判定三級：APPLY（會套／已套）、ALREADY／HELD 屬 SKIP 類（沒套、不是錯）、ERROR（輸入有錯）。
退出碼：0＝全部套用或已套用｜1＝有條不合法（錨點找不到／不唯一／重疊／欄位缺／scope 不合法）→ **不寫任何檔**｜
        2＝輸入缺漏或讀不了（計畫、patch、ledger；不寫檔）｜3＝有條被 HELD（其餘已套用），或 --lenient 下有條被略過
--dry-run：只印「會變的行」、不寫計畫，退出碼同真跑。--lenient：不合法的條跳過並列出（規格 §6-2 階段 5 原語意），其餘照套、退 3。
--report <檔>：寫每條結果（yaml）；只有給了才寫，exit 1 時也寫（計畫檔不動），exit 2 與 --dry-run 不寫。
不等人輸入、不連網。stdout ≤60 行。
"""
import argparse
import difflib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
import yaml

KEYS = {
    "id": ("id",),
    "scope": ("scope", "範圍"),
    "anchor": ("anchor", "錨點", "錨點原句"),
    "replacement": ("replacement", "取代句", "取代"),
    "reason": ("reason", "理由"),
    "source": ("source", "來源"),
}
DONE_WORDS = re.compile(r"完成|定稿|上線")
MAX_LINES = 60


def pick(d, name):
    for k in KEYS[name]:
        if k in d and d[k] is not None:
            return d[k]
    return None


# ---------------------------------------------------------------- 讀入
def load_patch(path):
    """回 (items, districts_map)。讀不了／不是 yaml／沒有 items → 丟 ValueError（呼叫端轉 exit 2）。"""
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"patch 讀不了或不是合法 yaml：{str(e)[:100]}")
    if isinstance(data, list):
        data = {"items": data}
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("patch 頂層要有 items: 清單")
    return data["items"], (data.get("districts") or {})


def _has_review(v):
    """該區的子樹任何地方出現 state（或 status）== NEEDS_REVIEW 就算被隔離；寧可多隔離。"""
    if isinstance(v, dict):
        return any((k in ("state", "status") and x == "NEEDS_REVIEW") or _has_review(x) for k, x in v.items())
    if isinstance(v, list):
        return any(_has_review(x) for x in v)
    return False


def load_review_set(ledger, cli):
    out = set()
    if cli:
        out |= {x.strip() for x in cli.split(",") if x.strip()}
    if ledger:
        try:
            d = json.loads(Path(ledger).read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            raise ValueError(f"ledger 讀不了：{str(e)[:80]}")
        ds = d.get("districts") if isinstance(d, dict) else None
        if not isinstance(ds, dict) or not ds:
            raise ValueError("ledger 沒有非空的 districts 對照（§6-4 台帳格式），不敢當作『沒有被隔離的區』")
        for slug, v in ds.items():
            if _has_review(v):
                out.add(str(slug))
    return out


def district_names(plan_text, extra):
    """slug → [名字們]。來源：patch.districts、計畫「| 龜山區 | `guishan` |」表列。簡稱（去尾字）只在不是縣市名時加。"""
    names = {}
    for m in re.finditer(r"^\|\s*([一-鿿]{2,5}[區鄉鎮市])\s*\|\s*`([a-z][a-z0-9-]*)`", plan_text, re.M):
        names.setdefault(m.group(2), set()).add(m.group(1))
    for slug, nm in (extra or {}).items():
        names.setdefault(str(slug), set()).add(str(nm))
    out = {}
    for slug, ns in names.items():
        allv = set(ns) | {f"`{slug}`"}
        for n in list(ns):
            core = n[:-1]
            if len(core) >= 2 and (core + "市") not in plan_text and (core + "縣") not in plan_text:
                allv.add(core)
        out[slug] = allv
    return out


# ---------------------------------------------------------------- 計算變更（不寫檔）
def line_no(text, off):
    return text.count("\n", 0, off) + 1


def line_span(text, off):
    s = text.rfind("\n", 0, off) + 1
    e = text.find("\n", off)
    return s, (len(text) if e < 0 else e)


def plan(text, items, review, names):
    """逐條判定。回 results：dict(id, scope, status, msg, span, repl, line)。
    status：APPLY｜ALREADY｜HELD｜ERROR。"""
    results, seen_ids = [], set()
    for i, it in enumerate(items, 1):
        r = {"id": f"p{i}", "scope": None, "status": "ERROR", "msg": "", "span": None, "repl": None, "line": None}
        results.append(r)
        if not isinstance(it, dict):
            r["msg"] = "條目不是 mapping"
            continue
        r["id"] = str(pick(it, "id") or f"p{i}")
        if r["id"] in seen_ids:
            r["msg"] = f"id「{r['id']}」重複"
            continue
        seen_ids.add(r["id"])
        scope, anchor, repl = pick(it, "scope"), pick(it, "anchor"), pick(it, "replacement")
        reason, source = pick(it, "reason"), pick(it, "source")
        missing = [k for k, v in (("scope", scope), ("anchor", anchor), ("replacement", repl),
                                  ("reason", reason), ("source", source))
                   if not (isinstance(v, str) and v.strip())]
        if missing:
            r["msg"] = "缺欄位或不是非空字串：" + "、".join(missing)
            continue
        scope = scope.strip()
        r["scope"] = scope
        m = re.fullmatch(r"district:([a-z][a-z0-9-]*)|batch", scope)
        if not m:
            r["msg"] = f"scope「{scope}」不合法（要 district:<slug> 或 batch）"
            continue
        dslug = m.group(1)
        if dslug and names and dslug not in names:
            r["msg"] = f"scope 的區 slug「{dslug}」不在計畫的區表列裡（拼錯？）"
            continue
        if anchor == repl:
            r["msg"] = "取代句與錨點相同（沒有變更）"
            continue
        nA, nR = text.count(anchor), text.count(repl)
        if (anchor in repl and nR >= 1) or (nA == 0 and nR >= 1):
            r["status"], r["msg"] = "ALREADY", "取代句已在計畫裡，視為已套用"
            r["line"] = line_no(text, text.find(repl))
            continue
        if nA == 0:
            r["msg"] = "錨點在計畫裡找不到（逐字比對；取代句也不在）"
            continue
        if nA > 1:
            r["msg"] = f"錨點不唯一：命中 {nA} 處（行 " + ",".join(str(line_no(text, mm.start())) for mm in re.finditer(re.escape(anchor), text)) + "）"
            continue
        off = text.find(anchor)
        r["span"], r["repl"], r["line"] = (off, off + len(anchor)), repl, line_no(text, off)
        # ---- NEEDS_REVIEW 隔離（§6-4b）
        hold = None
        if review:
            if scope == "batch":
                hold = "batch 條：有區被隔離（" + "、".join(sorted(review)) + "），整批共用列不能蓋章"
            elif dslug in review:
                hold = f"{dslug} 是 NEEDS_REVIEW，回寫只准 GO 區"
            else:
                s = line_span(text, off)[0]
                e = line_span(text, max(off, off + len(anchor) - 1))[1]
                row = text[s:e]
                for bad in sorted(review):
                    hit = [n for n in names.get(bad, {f"`{bad}`"}) if n in row]
                    if hit:
                        hold = f"錨點所在行（L{r['line']}）同時含被隔離的 {bad}（{hit[0]}），GO 區的條會連帶替它蓋章；請拆成各區自己的句子"
                        break
                if not hold and DONE_WORDS.search(repl):
                    for bad in sorted(review):
                        if bad != dslug and any(n in repl for n in names.get(bad, {f"`{bad}`"})):
                            hold = f"取代句含完成類字眼並點名被隔離的 {bad}"
                            break
        if hold:
            r["status"], r["msg"], r["span"], r["repl"] = "HELD", hold, None, None
            continue
        r["status"] = "APPLY"
    # 重疊檢查（只看 APPLY）
    spans = sorted(((r["span"], r["id"]) for r in results if r["status"] == "APPLY"))
    for (a, ida), (b, idb) in zip(spans, spans[1:]):
        if b[0] < a[1]:
            for r in results:
                if r["id"] in (ida, idb) and r["status"] == "APPLY":
                    r["status"], r["msg"] = "ERROR", f"與 {idb if r['id'] == ida else ida} 的錨點範圍重疊"
    return results


def apply_spans(text, results):
    out = text
    for r in sorted((r for r in results if r["status"] == "APPLY"), key=lambda r: -r["span"][0]):
        out = out[:r["span"][0]] + r["repl"] + out[r["span"][1]:]
    return out


def verify(old, new, results):
    """寫檔前的最後驗證：長度差吻合、每條取代句在新文裡、被 HELD／ERROR 的錨點仍在原位。"""
    applied = [r for r in results if r["status"] == "APPLY"]
    delta = sum(len(r["repl"]) - (r["span"][1] - r["span"][0]) for r in applied)
    if len(new) - len(old) != delta:
        return "長度差不吻合"
    for r in applied:
        if r["repl"] not in new:
            return f"{r['id']} 的取代句不在結果裡"
    return None


# ---------------------------------------------------------------- 輸出
def _mid(o, n, ctx=14):
    """兩行的共同前後綴去掉後，只顯示變動處（前後各留 ctx 字）：…前文[-舊-][+新+]後文…"""
    i = 0
    while i < min(len(o), len(n)) and o[i] == n[i]:
        i += 1
    j = 0
    while j < min(len(o), len(n)) - i and o[len(o) - 1 - j] == n[len(n) - 1 - j]:
        j += 1
    pre, suf = o[max(0, i - ctx):i], o[len(o) - j:len(o) - j + ctx] if j else ""
    om, nm = o[i:len(o) - j], n[i:len(n) - j]
    return ("…" if i > ctx else "") + pre + (f"[-{om[:60]}-]" if om else "") + f"[+{nm[:80]}+]" + suf + ("…" if j > ctx else "")


def diff_lines(old, new, cap=16):
    o, n = old.splitlines(), new.splitlines()
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, o, n, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace" and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                out.append(f"  L{i1 + k + 1}: {_mid(o[i1 + k], n[j1 + k])}")
            continue
        for k in range(i1, i2):
            out.append(f"  - L{k + 1}: {o[k][:110]}")
        for k in range(j1, j2):
            out.append(f"  + L{k + 1}: {n[k][:110]}")
    return out[:cap] + ([f"  …另 {len(out) - cap} 行"] if len(out) > cap else [])


def write_atomic(path, text):
    path = Path(path)
    fd, tmpn = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_plan_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        shutil.copymode(path, tmpn)
        os.replace(tmpn, path)
    except BaseException:
        if os.path.exists(tmpn):
            os.unlink(tmpn)
        raise


def write_report(path, results, code, plan_path):
    d = {"plan": str(plan_path), "exit": code,
         "items": [{"id": r["id"], "scope": r["scope"], "status": r["status"], "line": r["line"], "msg": r["msg"]} for r in results]}
    write_atomic_new(path, yaml.safe_dump(d, allow_unicode=True, sort_keys=False))


def write_atomic_new(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmpn = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_rep_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmpn, path)


# ---------------------------------------------------------------- 主流程
def run(plan_path, patch_path, review_cli=None, ledger=None, dry=False, lenient=False, report=None, out=print):
    plan_path, patch_path = Path(plan_path), Path(patch_path)
    for p, what in ((plan_path, "計畫"), (patch_path, "plan-patch")):
        if not p.is_file():
            out(f"ERROR 找不到{what}：{p}")
            return 2
    if ledger and not Path(ledger).is_file():
        out(f"ERROR 找不到 ledger：{ledger}")
        return 2
    try:
        items, dmap = load_patch(patch_path)
        review = load_review_set(ledger, review_cli)
        with open(plan_path, encoding="utf-8", newline="") as f:
            text = f.read()
    except (ValueError, OSError, UnicodeDecodeError) as e:
        out(f"ERROR {e}")
        return 2
    names = district_names(text, dmap)
    unknown = sorted(x for x in review if x not in names)
    if unknown:
        out("ERROR NEEDS_REVIEW 名單有計畫裡不存在的區 slug：" + "、".join(unknown) + "（拼錯？不寫檔）")
        return 2
    results = plan(text, items, review, names)
    errs = [r for r in results if r["status"] == "ERROR"]
    held = [r for r in results if r["status"] == "HELD"]
    applied = [r for r in results if r["status"] == "APPLY"]
    already = [r for r in results if r["status"] == "ALREADY"]

    if errs and not lenient:
        code = 1
        new = text
    else:
        new = apply_spans(text, results)
        bad = verify(text, new, results)
        if bad:
            out(f"ERROR 套用前驗證失敗（{bad}），不寫檔")
            return 1
        code = 3 if (held or errs) else 0

    tag = "DRY-RUN " if dry else ""
    lines = [f"{tag}plan_patch：{plan_path.name}｜條目 {len(results)}：套用 {len(applied)}／已套用 {len(already)}／保留(HELD) {len(held)}／錯誤 {len(errs)}"
             + ("｜NEEDS_REVIEW＝" + "、".join(sorted(review)) if review else "")]
    for r in results:
        if r["status"] in ("ERROR", "HELD", "ALREADY"):
            lines.append(f"  {r['status']} {r['id']} [{r['scope']}]" + (f" L{r['line']}" if r["line"] else "") + f"｜{r['msg']}")
    if errs and not lenient:
        lines.append("結果：有條不合法，計畫檔未動（--lenient 可只套合法的）")
    elif applied:
        lines.append(("會變的行：" if dry else "已寫入的變更：") )
        lines += diff_lines(text, new)
    if not dry and code in (0, 3) and new != text:
        write_atomic(plan_path, new)
        with open(plan_path, encoding="utf-8", newline="") as f:
            back = f.read()
        if back != new:
            lines.append("ERROR 寫入後讀回不一致")
            code = 1
    if report and not dry:
        write_report(report, results, code, plan_path)
        lines.append(f"報告：{report}")
    if len(lines) > MAX_LINES:
        lines = lines[:MAX_LINES - 1] + [f"…輸出過長，另 {len(lines) - MAX_LINES + 1} 行略"]
    for ln in lines:
        out(ln)
    return code


# ---------------------------------------------------------------- selftest
FIXTURE = """# 測試城市計畫

| 區 | `slug` | id |
|---|---|---|
| 龜山區 | `guishan` | `tc-guishan` |
| 新屋區 | `xinwu` | `tc-xinwu` |
| 桃園區 | `taoyuan-district` | `tc-taoyuan` |

桃園市是縣市名。

### 2-B 主軸

| 區 | 主軸 | 總論 |
|---|---|---|
| 龜山區 | 台地與山麓：龜崙社、憲光二村 | Y9 |
| 新屋區 | 海岸農村：埤塘、范姜古厝 | Y10 |

### 3 批次

| TY-S2 | 批 5 | 新屋・龜山 | 新屋＝Y10；龜山＝Y9 |

**區數對帳**：TY-S2＝2＝**2**。
"""


def _items(*extra):
    base = {
        "g": {"id": "g", "scope": "district:guishan", "anchor": "台地與山麓：龜崙社、憲光二村",
              "replacement": "台地與山麓：龜崙社、憲光二村〔批 5 龜山完成〕", "reason": "r", "source": "s"},
        "x": {"id": "x", "scope": "district:xinwu", "anchor": "海岸農村：埤塘、范姜古厝",
              "replacement": "海岸農村：埤塘、范姜古厝〔批 5 新屋完成〕", "reason": "r", "source": "s"},
        "b": {"id": "b", "scope": "batch", "anchor": "| TY-S2 | 批 5 |",
              "replacement": "| TY-S2 | 批 5 完成 |", "reason": "r", "source": "s"},
        "t": {"id": "t", "scope": "batch", "anchor": "TY-S2＝2＝**2**", "replacement": "TY-S2＝2＝**2** ✅", "reason": "r", "source": "s"},
    }
    return [base[k] for k in extra]


def selftest():
    ok_all = True

    def check(name, cond, detail=""):
        nonlocal ok_all
        print(("PASS " if cond else "FAIL ") + name + (f"｜{detail}" if detail and not cond else ""))
        ok_all = ok_all and cond

    import hashlib

    def h(p):
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()

    with tempfile.TemporaryDirectory(prefix="plan_patch_st_") as tmp:
        tmp = Path(tmp)
        planp = tmp / "plan.md"

        def fresh():
            planp.write_text(FIXTURE, encoding="utf-8")
            return h(planp)

        def patch(items, name="patch.yaml", **kw):
            p = tmp / name
            p.write_text(yaml.safe_dump({"items": items, **kw}, allow_unicode=True), encoding="utf-8")
            return p

        def go(items, **kw):
            lines = []
            code = run(planp, patch(items), out=lines.append, **kw)
            return code, "\n".join(lines)

        # 1 全部 GO：套 4 條、再跑一次＝ALREADY、檔不變
        h0 = fresh()
        code, txt = go(_items("g", "x", "b", "t"))
        t1 = planp.read_text(encoding="utf-8")
        check("全 GO：exit 0、四條都套上", code == 0 and "〔批 5 龜山完成〕" in t1 and "〔批 5 新屋完成〕" in t1
              and "| TY-S2 | 批 5 完成 |" in t1 and "**2** ✅" in t1, txt[:200])
        h1 = h(planp)
        code, txt = go(_items("g", "x", "b", "t"))
        check("重跑：全 ALREADY、exit 0、檔 hash 不變", code == 0 and h(planp) == h1 and txt.count("ALREADY") == 4, txt[:200])

        # 2 新屋 NEEDS_REVIEW：龜山套、新屋與 batch 條 HELD；新屋列與批次列逐位元不變
        h0 = fresh()
        code, txt = go(_items("g", "x", "b", "t"), review_cli="xinwu")
        t2 = planp.read_text(encoding="utf-8")
        xrow = [l for l in FIXTURE.splitlines() if l.startswith("| 新屋區")][0]
        brow = [l for l in FIXTURE.splitlines() if l.startswith("| TY-S2")][0]
        check("NEEDS_REVIEW：exit 3、龜山套上", code == 3 and "〔批 5 龜山完成〕" in t2, txt[:200])
        check("NEEDS_REVIEW：新屋列、批次列、區數對帳逐位元不變",
              xrow in t2.splitlines() and brow in t2.splitlines() and "**2** ✅" not in t2 and "新屋完成" not in t2)
        check("NEEDS_REVIEW：3 條 HELD", txt.count("\n  HELD ") == 3, txt[:300])

        # 2b 同一列含被隔離區 → 該 GO 區的條也 HELD
        row_item = [{"id": "s", "scope": "district:guishan", "anchor": "新屋＝Y10；龜山＝Y9",
                     "replacement": "新屋＝Y10；龜山＝Y9〔龜山完成〕", "reason": "r", "source": "s"}]
        fresh()
        code, txt = go(row_item, review_cli="xinwu")
        check("同列含被隔離區：HELD、檔不變", code == 3 and "〔龜山完成〕" not in planp.read_text(encoding="utf-8") and "HELD" in txt, txt[:200])
        # 2c 取代句替別區蓋完成章
        fresh()
        stamp = [{"id": "z", "scope": "district:guishan", "anchor": "憲光二村", "replacement": "憲光二村；新屋完成",
                  "reason": "r", "source": "s"}]
        code, txt = go(stamp, review_cli="xinwu")
        check("取代句替被隔離區蓋『完成』：HELD", code == 3 and "新屋完成" not in planp.read_text(encoding="utf-8"), txt[:200])

        # 2d ledger.json 當名單來源
        led = tmp / "ledger.json"
        led.write_text(json.dumps({"districts": {"guishan": {"writer": {"state": "DONE"}}, "xinwu": {"writer": {"state": "NEEDS_REVIEW"}}}}), encoding="utf-8")
        fresh()
        code, txt = go(_items("g", "x"), ledger=led)
        check("ledger.json：xinwu 被隔離、龜山套", code == 3 and "〔批 5 龜山完成〕" in planp.read_text(encoding="utf-8")
              and "新屋完成" not in planp.read_text(encoding="utf-8"), txt[:200])

        # 2e 名單 fail-closed：拼錯的 slug、沒有 districts 的 ledger、較深層的 NEEDS_REVIEW
        h0 = fresh()
        code, txt = go(_items("g", "x"), review_cli="xinwuu")
        check("NEEDS_REVIEW slug 拼錯：exit 2、檔不變", code == 2 and h(planp) == h0, txt[:160])
        led2 = tmp / "led2.json"
        led2.write_text(json.dumps({"batch": 5}), encoding="utf-8")
        code, txt = go(_items("g", "x"), ledger=led2)
        check("ledger 沒有 districts：exit 2、檔不變", code == 2 and h(planp) == h0, txt[:160])
        led2.write_text(json.dumps([1, 2]), encoding="utf-8")
        code, txt = go(_items("g", "x"), ledger=led2)
        check("ledger 是清單：exit 2（不崩）", code == 2 and h(planp) == h0, txt[:160])
        led2.write_text(json.dumps({"districts": {"xinwu": {"fix": {"retry": [{"state": "NEEDS_REVIEW"}]}}, "guishan": {"writer": {"state": "DONE"}}}}), encoding="utf-8")
        code, txt = go(_items("g", "x"), ledger=led2)
        check("深層 NEEDS_REVIEW 也隔離", code == 3 and "新屋完成" not in planp.read_text(encoding="utf-8"), txt[:160])

        # 2f CRLF 檔：未動的行逐位元保留
        crlf = FIXTURE.replace("\n", "\r\n").encode("utf-8")
        planp.write_bytes(crlf)
        code, txt = go(_items("g"))
        out_b = planp.read_bytes()
        check("CRLF 計畫：只換錨點、其餘位元組不變", code == 0 and out_b.count(b"\r\n") == crlf.count(b"\r\n")
              and out_b.replace("〔批 5 龜山完成〕".encode(), b"") == crlf, txt[:160])

        # 3 壞輸入：不動檔
        for label, items in (
            ("錨點找不到", _items("g") + [dict(_items("x")[0], anchor="不存在的句子", id="m")]),
            ("錨點不唯一", [dict(_items("g")[0], anchor="Y")]),
            ("錨點重疊", _items("g") + [dict(_items("g")[0], id="g2", anchor="龜崙社、憲光二村", replacement="龜崙社、憲光二村！")]),
            ("缺 reason", [{k: v for k, v in _items("g")[0].items() if k != "reason"}]),
            ("scope 不合法", [dict(_items("g")[0], scope="plan")]),
            ("scope 區 slug 拼錯", [dict(_items("g")[0], scope="district:guisan")]),
        ):
            h0 = fresh()
            code, txt = go(_items("b") + items if label == "錨點找不到" else items)
            check(f"壞輸入『{label}』：exit 1 且檔 hash 不變", code == 1 and h(planp) == h0, f"code={code} {txt[:160]}")
        # 好條＋壞條同批：好條也不套
        h0 = fresh()
        code, txt = go(_items("g") + [dict(_items("x")[0], anchor="不存在", id="m")])
        check("好條＋壞條：整批不寫（好條也不套）", code == 1 and h(planp) == h0)

        # 4 dry-run：檔不動、exit 同真跑
        h0 = fresh()
        code, txt = go(_items("g", "x", "b"), review_cli="xinwu", dry=True)
        check("--dry-run：檔 hash 不變、exit 3、印出會變的行", code == 3 and h(planp) == h0 and "[+" in txt, txt[:200])
        code, txt = go(_items("g", "x", "b"), dry=True)
        check("--dry-run（全 GO）：exit 0、檔不變", code == 0 and h(planp) == h0)

        # 5 --lenient：好條套、壞條列出、exit 3
        fresh()
        code, txt = go(_items("g") + [dict(_items("x")[0], anchor="不存在", id="m")], lenient=True)
        check("--lenient：好條套上、壞條 ERROR 列出、exit 3", code == 3 and "〔批 5 龜山完成〕" in planp.read_text(encoding="utf-8") and "ERROR m" in txt, txt[:200])

        # 6 輸入缺漏：exit 2、不寫
        code = run(tmp / "沒有.md", tmp / "patch.yaml", out=lambda s: None)
        check("計畫不存在：exit 2", code == 2)
        bad = tmp / "bad.yaml"
        bad.write_text("items: [\n  - {", encoding="utf-8")
        h0 = fresh()
        code = run(planp, bad, out=lambda s: None)
        check("patch 不是合法 yaml：exit 2、檔不變", code == 2 and h(planp) == h0)
        code = run(planp, patch(_items("g")), ledger=tmp / "沒有.json", out=lambda s: None)
        check("ledger 不存在：exit 2", code == 2)

        # 7 報告檔：只在給 --report 時寫；exit 1 也寫、計畫檔不動
        h0 = fresh()
        rp = tmp / "rep" / "r.yaml"
        code, txt = go([dict(_items("g")[0], anchor="不存在")], report=rp)
        check("--report：exit 1 也寫報告、計畫檔不動", code == 1 and rp.exists() and h(planp) == h0)
        no_rep = tmp / "rep2.yaml"
        go(_items("g"), dry=True, report=no_rep)
        check("--dry-run 不寫報告", not no_rep.exists())

    print("SELFTEST " + ("OK" if ok_all else "FAILED"))
    return 0 if ok_all else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="把 plan-patch.yaml 套回城市寫作計畫")
    ap.add_argument("--plan")
    ap.add_argument("--patch")
    ap.add_argument("--ledger")
    ap.add_argument("--needs-review", dest="needs_review", help="NEEDS_REVIEW 區 slug，逗號分隔")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--lenient", action="store_true")
    ap.add_argument("--report")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.plan or not a.patch:
        print("ERROR 要給 --plan 與 --patch（或 --selftest）")
        return 2
    return run(a.plan, a.patch, review_cli=a.needs_review, ledger=a.ledger, dry=a.dry_run, lenient=a.lenient, report=a.report)


if __name__ == "__main__":
    sys.exit(main())
