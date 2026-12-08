#!/usr/bin/env python3
"""「認識台灣」批次產線整條封包驅動腳本（geo-pipeline-diet-spec §6、實作順序 9）。

存在的理由：批次產線過去由 Claude Code 主對話臨場一支一支派 subagent（每支 150–650 步，佔派工花費一半以上）。
這支把階段順序、台帳、閘、重試、隔離、commit、push、總結全收進腳本；模型只在「需要判斷」的窄階段以
`claude -p` 無頭呼叫（新 session、現有訂閱登入）。**腳本裡沒有任何「停下來等人」的分支**：每一種失敗只有
重試一次、該區 NEEDS_REVIEW（隔離、其他區續跑）、或整批收尾結束三種結局。

    .venv/bin/python3 scripts/run_batch.py --batch <work>/batch.yaml                  # 正式跑（續跑＝同一條指令再跑）
    nohup caffeinate -i .venv/bin/python3 scripts/run_batch.py --batch <work>/batch.yaml > <work>/run.out 2>&1 &
    .venv/bin/python3 scripts/run_batch.py --batch <work>/batch.yaml --dry-run        # 只印階段計畫與每階段的 claude -p 指令
    .venv/bin/python3 scripts/run_batch.py --batch <work>/batch.yaml --fake-model <夾> # 假模型：不呼叫 claude、不 commit／push、build 在暫存樹
    .venv/bin/python3 scripts/run_batch.py --make-fixture <夾>                        # 用 repo 現有頁產生一套假回應夾（測試用）
    .venv/bin/python3 scripts/run_batch.py --batch <batch.yaml> --retry-nr           # 人決定才加：NEEDS_REVIEW 區從卡住的階段重設為 PENDING、quarantine 的檔搬回原位（搬不回＝報錯不動；已 commit 或整批作廢的批拒絕）後再跑
    .venv/bin/python3 scripts/run_batch.py --find-next                               # 找下一批：掃 _workspace/geo-*-b*/batch.yaml，印路徑／批號／區名；已完成的批依 pending_batches 寫下一批；沒有＝退出碼 50
    .venv/bin/python3 scripts/run_batch.py --batch <work>/batch.yaml --wait           # 只讀：阻塞到該批 run.lock 消失（牆鐘上限 --wait-cap-s，預設 12 小時），印 SUMMARY 開頭與退出碼；逾時＝退出碼 60（批次仍在跑，不是失敗）
    .venv/bin/python3 scripts/run_batch.py --selftest

batch.yaml＝fill_brief.py 檔頭定義的欄位（county、city_code、city_name、city_full、total_districts、batch、date、districts、
done_batches、pending_batches、page_ids…），本腳本另讀這些選用欄位：
  city_page_id: taoyuan          市級頁頁面 id（預設＝縣市 id）；機械鏈用它核對轄區列計數
  xref:                          site_xref 用的各區別名／詞／同名詞（沒給＝別名預設由區名去尾）
    guishan: {aliases: "龜山,龜崙", terms: "龜崙嶺,壽山巖", homonyms: "宜蘭龜山島,左營龜山,新店龜山"}
  run:                           覆寫預設上限（預設值見 DEFAULTS；步數＝規格 §6-1 的實測×約 3 倍、牆鐘 120／寫作 180 分鐘）
    max_turns: {redteam: 150, write: 260}
    timeout_min: {write: 180}
    autocompact: {opus: 300000, sonnet: 200000}
    models: {write: opus}        階段→型號別名
    hold_push: true              本機 commit 後停手等放行（也可用命令列 --hold-push，任一個就生效）：不 push、不 CI／驗圖、不教訓、不收官、不接力，
                                 end_state＝HOLD_PUSH、退出碼 70、樹乾淨；SUMMARY 開頭「已本機 commit <sha>，等放行」並列 git show --stat。
                                 放行＝拿掉 hold_push（和 --hold-push）後同一條指令再跑：從 push 接著做，不重做 commit 之前的階段；
                                 hold 期間多了別人的 commit → 放行被擋（preflight 的未推 commit 檢查只認本批自己的）。
  selftest_scripts: [...]        開跑前跑 --selftest 的腳本（預設七支零件＋chain_run）

模型階段（M）：紅隊、填槽、寫作、查核、修正裁決、fresh 驗收、hero 地形詞、最後驗收、教訓、填批級單槽。
每次呼叫＝`claude -p "<窄 prompt>" --model <alias> --max-turns N --autocompact T --output-format json --session-id <新 UUID>
--permission-mode dontAsk --permission-prompts none --setting-sources project --allowedTools <工具1> <工具2> … --add-dir <工作夾>
--no-session-persistence`，env 帶 LINE_CHAT_CHANNEL=geo-batch、並**移除** ANTHROPIC_API_KEY／ANTHROPIC_AUTH_TOKEN（只用訂閱登入；
不用 --bare、不碰金鑰）。成敗以「輸出檔＋程式閘」為準，不看退出碼；撞 --max-turns 或逾時＝先看閘，過了就 DONE，不過新 session 重跑一次，
再不過該區 NEEDS_REVIEW。唯一的提前結束＝用量上限／rate limit／登入失效／帳單錯誤：
台帳寫 fatal、不再開任何新呼叫、等在途呼叫自然結束、寫 SUMMARY.md、exit 20。不重試、不換帳號。

退出碼：0＝全部區上線｜10＝部分區 NEEDS_REVIEW（其餘已完成）｜20＝fatal 提前結束（用量上限等）｜30＝已 commit 但收尾有問題
        （DIRTY_AFTER_COMMIT／PUSH_FAILED／CI 或 verify 不綠）｜40＝全部區 NEEDS_REVIEW 或整批作廢（SCRIPTS_TAMPERED／BASE_MOVED／COMMIT_FAILED／SHARED_MISMATCH，未 commit）｜
        1＝preflight／lock／環境錯（修好環境後同一條指令重跑，不是終態）｜2＝參數錯｜50＝--find-next 專用（沒有待跑的批）｜
        70＝hold_push（已本機 commit、尚未 push，等放行；不是失敗）｜130＝收到 SIGTERM／SIGINT（在途子行程組已終止、樹已收起來，同一條指令續跑）｜60＝--wait 專用（等到上限、批次仍在跑）。
終態（PUSH_FAILED／CI_RED／VERIFY_RED／DIRTY_AFTER_COMMIT／SCRIPTS_TAMPERED／BASE_MOVED／COMMIT_FAILED／SHARED_MISMATCH）不會被同一條指令自動重跑
（HOLD_PUSH 不是終態：它是「等放行」，同一條指令拿掉 hold_push 後再跑就接著 push）；任何結局離開時，樹要嘛已 commit、要嘛還原成 HEAD
（可續跑的結局把本批在製品收進 <工作夾>/stash、下次開跑先放回；其餘收進 <工作夾>/discarded/<run>）。模型階段結束後腳本用 git status 檢查越界寫檔（只准寫該階段的輸出檔），
並比對 scripts/、docs/batch-templates/ 的雜湊；動過閘門腳本或範本＝整批作廢。範本需要的 NFKC 比對與 xls／xlsx 轉文字用 scripts/geo_peek.py。

工作夾（batch.yaml 所在夾）：ledger.json（原子寫）、events.jsonl（每階段 start／done／skip 事件，帶 run-id，證明續跑沒重做）、
calls.jsonl（每次模型呼叫兩行：開始 phase=start、結束 phase=end，同 call_id；被 kill 的呼叫只有 start）、PROGRESS.md、SUMMARY.md、run.lock、logs/、briefs/ slots/ fill/ packs/ collect/ xref/ redteam/ gate/
chain/ quarantine/ base/（開批時共用檔的原樣備份；階段 13 依 GO 清單 restore 後重產）。

已知限制（二輪驗收低2／低6，不修、記在這）與一則設計註記（高1）：
  · 模型階段的越界檢查看的是 git status／封存比對，只管 repo 樹內的寫入；工具白名單裡的 curl、`sed -n` 若被模型用來寫 repo 以外的路徑（如 ~/ 底下）腳本看不到，
    只靠 PREAMBLE 的規則句與「白名單沒有 -i／重導向以外的寫入工具」擋。
  · FATAL_RE（判用量上限／登入類）寧可誤判成「停」也不放過：模型輸出裡剛好出現類似字樣時，會整批 fatal 停下（exit 20），額度／登入沒問題就用同一條指令續跑。
  · 鏈後越界（階段 13 之後的產物被動到）的處理＝把越界檔還原成 HEAD／base 再重產，不用「動作前快照」還原（快照會把別區合法的新寫入一起蓋掉）。

真實模式的 repo＝本檔所在的 taiwan-geo-db；假模型模式的 repo＝<工作夾>/tree（開批時由 repo 複製，不含 .git、圖片子夾、.venv）。
"""
import argparse
import atexit
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import chain_run  # noqa: E402
from townname import strip_district_suffix  # noqa: E402

PY_REPO = ROOT / ".venv" / "bin" / "python3"
CLAUDE_BIN = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
PENDING, RUNNING, DONE, NR, SKIPPED = "PENDING", "RUNNING", "DONE", "NEEDS_REVIEW", "SKIPPED"
EXIT_OK, EXIT_PARTIAL, EXIT_FATAL, EXIT_AFTER, EXIT_ALLNR, EXIT_ENV, EXIT_ARGS = 0, 10, 20, 30, 40, 1, 2
EXIT_HOLD = 70          # hold_push：已本機 commit、停在 push 之前等放行（不是失敗、不是終態；拿掉 hold_push 後同一條指令再跑就從 push 接著做）
HOLD_STATE = "HOLD_PUSH"
EXIT_INT = 130          # 收到 SIGTERM／SIGINT：在途模型呼叫已終止、樹已收起來，同一條指令可續跑
# 收尾有問題（已 commit 但 push／CI／驗圖／commit 後樹不乾淨）＝30；整批作廢（腳本被動過、共用檔基準被別的 commit 改、commit 失敗）＝40
AFTER_STATES = ("DIRTY_AFTER_COMMIT", "PUSH_FAILED", "CI_RED", "VERIFY_RED")
ABORT_STATES = ("SCRIPTS_TAMPERED", "BASE_MOVED", "COMMIT_FAILED", "SHARED_MISMATCH")

# Commons 影像候選的 429 處置（geo_collect 負責「等」：跨行程鎖＋間隔＋Retry-After 冷卻；這裡負責「何時補」。全文見 docs/BATCH-RUNBOOK.md〈Commons 429〉）
COMMONS_FIRST_PASS_WAIT = (60, 120)   # collect 首跑傳給 geo_collect 的（單次, 累計）等待秒數：只等短的；長 Retry-After（常見 600）就放棄記 PARTIAL，
                                      # 好讓同區其他項與紅隊、slots 先走，Commons 留到寫作前補（此時冷卻多半已過）。geo_collect 預設是 900／1800
COMMONS_BACKFILL_WAIT = (900, 1800)   # 補抓的（單次, 累計）等待上限＝geo_collect 的 COMMONS_WAIT_SINGLE_S／TOTAL_S（單次 ≤15 分：站方 Retry-After 實測約 600；累計 ≤30 分：再久就不是限流而是被封，等下去沒意義）；明傳而不靠預設，兩邊改了才不會悄悄走樣
COMMONS_BACKFILL_MAX = 2              # 每區自動補抓的累計次數上限（記在台帳 commons_backfill.attempts；同一次執行每區只補一次）
COMMONS_BACKFILL_DEADLINE_S = 600     # 補抓時給 geo_collect 的 --deadline（Commons 牆鐘上限＝這個＋累計等待 1800）
COMMONS_BACKFILL_TIMEOUT_S = 3000     # 補抓一次的外層逾時：600＋1800 的等待＋餘裕（須 > DEADLINE＋累計等待）

# 步數＝規格 §6-1（實測最大請求數×約 3 倍）；牆鐘＝寫作 180、其餘 120 分鐘（批 5 實測耗時×3，最低 60）
DEFAULTS = {
    "max_turns": {"brief_batch": 80, "redteam": 150, "slots": 80, "slotsbatch": 80, "write": 260, "fix": 80, "check": 150,
                  "accept": 150, "hero": 60, "final": 150, "lessons": 60},
    "timeout_min": {"write": 180},
    "timeout_default_min": 120,
    "autocompact": {"opus": 300000, "sonnet": 200000},
    "models": {"brief_batch": "sonnet", "redteam": "sonnet", "slots": "sonnet", "slotsbatch": "sonnet", "write": "opus",
               "fix": "opus", "check": "sonnet", "accept": "sonnet", "hero": "sonnet", "final": "opus", "lessons": "sonnet"},
}
BASE_TOOLS = "Read,Grep,Glob,Write,Edit"
TCMB = str(Path.home() / "MyWork/david-workspace/teacheros/setup/scripts/tcmb-search.py")
# 範本要求模型自己跑的指令（逐階段清查見工作紀錄）：curl／python（geo 腳本全在 .venv）／grep 等唯讀工具＋收稿閘 check-duplicate-titles＋
# PDF 讀法 pdftotext＋tcmb 本機索引＋WebSearch／WebFetch；git／trash／gws 寫入／build／node 一律不給（歸腳本）。
# python 只開模型階段正當要跑的零件；build／upload／fetch_images／gen_hero（會寫 site/、上傳 Drive）與 `-c` 不給，歸 chain_run。
# sed 只給 -n（唯讀印行）：`sed -i` 改檔不給。注意 Claude 的 Bash 權限規則是前綴比對、擋不住 `sed -n ... -i` 這類串接，
# 真正的擋是腳本端的越界檢查（boundary：每個模型階段後 git status 比對，越界檔還原、階段當沒過閘）；白名單只管「正常路徑能跑」。
GEO_PY = ["spec_pack", "geo_collect", "site_xref", "page_gate", "fact_gate", "towns_status", "brief_lint", "fill_brief", "geo_peek"]
SHELL_TOOLS = (BASE_TOOLS + ",Bash(curl *)," + ",".join(f"Bash(.venv/bin/python3 scripts/{n}.py *)" for n in GEO_PY) + "," + ",".join(f"Bash(.venv/bin/python3 -I scripts/{n}.py *)" for n in GEO_PY) + ",Bash(ls *),Bash(wc *),Bash(grep *),Bash(sed -n *),Bash(head *),Bash(tail *),Bash(cat *),Bash(diff *),"
               "Bash(sort *),Bash(pdftotext *),Bash(bash scripts/check-duplicate-titles.sh*),"
               f"Bash(python3 {TCMB} *),Bash(python3 ~/MyWork/david-workspace/teacheros/setup/scripts/tcmb-search.py *),WebSearch,WebFetch")
# 最後驗收：看主對話修正（git diff／log，唯讀）與回查 Drive 新夾（gws files get，唯讀）
FINAL_TOOLS = SHELL_TOOLS + ",Bash(git diff *),Bash(git log *),Bash(/opt/homebrew/bin/gws drive files get *),Bash(gws drive files get *)"
SLOT_TOOLS = BASE_TOOLS + ",Bash(wc *),Bash(grep *)"   # 填槽要自己量派工單位元組（brief_lint 有體積上限）；批 6 觀音沒有 wc 可用、盲改三次都超 770 bytes
STAGE_TOOLS = {"brief_batch": SLOT_TOOLS, "slots": SLOT_TOOLS, "slotsbatch": SLOT_TOOLS, "hero": BASE_TOOLS, "redteam": SHELL_TOOLS,
               "write": SHELL_TOOLS, "fix": SHELL_TOOLS, "check": SHELL_TOOLS, "accept": SHELL_TOOLS, "final": FINAL_TOOLS,
               "lessons": BASE_TOOLS + ",Bash(wc *),Bash(grep *)"}
SELFTEST_SCRIPTS = ["geo_collect", "spec_pack", "site_xref", "fill_brief", "brief_lint", "page_gate", "plan_patch", "chain_run", "geo_peek"]
FATAL_RE = re.compile(r"usage limit|rate.?limit|limit reached|hit your .{0,20}limit|not logged in|/login|credit balance|billing|"
                      r"insufficient|authentication|invalid (x-)?api.?key|unauthori[sz]ed|spend(ing)? limit|exceeded your|quota|\b(401|403|429)\b", re.I)
VERDICT_RE = re.compile(r"^\s*VERDICT\s+(\S+?)\s*[:：]\s*(NO-GO|GO)\b", re.M)
COUNTS_RE = re.compile(r"COUNTS\s*[:：]\s*高\s*=\s*(\d+)\s*中\s*=\s*(\d+)\s*低\s*=\s*(\d+)")


class Fatal(Exception):
    pass


class Interrupted(BaseException):
    """收到 SIGTERM／SIGINT：BaseException，各處 `except Exception` 不會把它誤當成「該區失敗」。"""


class BatchAbort(Exception):
    """整批作廢（閘門腳本／範本被動過、共用檔基準被別的 commit 改過）：每區 NEEDS_REVIEW、不 commit、樹還原。"""
    def __init__(self, state, why):
        super().__init__(why)
        self.state, self.why = state, why


def plan_batch_rows(text):
    """計畫書 §3 分批表：{批號: {區名…}}。列長相 `| TY-S1 | 批 1 | **桃園・大溪** | …`（續列首格空白）；區名去掉 `**`、括號備註、結尾的區鎮鄉市字（strip_district_suffix）。
    同一批號出現多次只認第一次（§3 在最前面）。"""
    rows = {}
    for ln in text.splitlines():
        m = re.match(r"^\|[^|]*\|\s*批\s*(\d+)\s*\|\s*([^|]+?)\s*\|", ln)
        if not m:
            continue
        raw = re.sub(r"[（(][^）)]*[）)]", "", m.group(2).replace("**", ""))
        names = {strip_district_suffix(x) for x in re.split(r"[・·、，,/／]", raw) if x.strip()}
        if names:
            rows.setdefault(int(m.group(1)), names)
    return rows


def check_plan_grouping(text, groups, name_fn):
    """groups＝{批號: [slug…]}（done_batches＋本批＋pending）；對計畫書 §3。回 (問題清單, 表是否解析得出來)。計畫裡沒有的批號略過。"""
    rows = plan_batch_rows(text)
    if not rows:
        return [], False
    problems = []
    for b, slugs in sorted(groups.items()):
        if b not in rows:
            continue
        got = {strip_district_suffix(name_fn(s)) for s in slugs}
        if got != rows[b]:
            problems.append(f"批 {b}：batch.yaml＝{sorted(got)}，計畫 §3＝{sorted(rows[b])}")
    return problems, True


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def atomic_write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def sha1(path: Path):
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()[:12]
    except OSError:
        return None


# ============================================================================ 子行程
class Res:
    def __init__(self, rc, out, err, timed_out):
        self.rc, self.out, self.err, self.timed_out = rc, out, err, timed_out


_LIVE = {}                    # 在途子行程組：pgid -> 起始時間字串（寫進 run.lock，重開時清孤兒前拿來核對）
_LIVE_LOCK = threading.RLock()   # RLock：信號 handler 在主執行緒跑，若主執行緒剛好握著這把鎖，不能自己卡死自己
_STOP = threading.Event()     # 收到終止訊號：之後不再開任何子行程、各處子行程呼叫一律丟 Interrupted
_LIVE_HOOK = [None]           # 在途清單變動時呼叫（Batch 用來把行程組寫進 run.lock）


def _lstart(pid):
    try:
        r = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=10)
        return " ".join(r.stdout.split())
    except Exception:
        return ""


def lock_owner_state(first_line):
    """run.lock 第一行「<pid> <時間> [ls=<持鎖行程的起始時間，空白換成底線>]」→ (pid, 狀態)。
    狀態 alive＝行程還在、而且（鎖裡有記起始時間時）起始時間相符；dead＝行程不在，或 pid 已被別的行程重用（起始時間不符，二輪驗收低5）；
    unknown＝連問都不能問（PermissionError）。讀不出 pid → (None, 'dead')。鎖裡沒記起始時間（舊格式）就只比 pid。"""
    parts = (first_line or "").split()
    try:
        pid = int(parts[0])
    except (ValueError, IndexError):
        return None, "dead"
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return pid, "dead"
    except PermissionError:
        return pid, "unknown"
    rec = next((x[3:].replace("_", " ") for x in parts[1:] if x.startswith("ls=")), "")
    if rec:
        now_ls = _lstart(pid)
        if now_ls and now_ls != rec:
            return pid, "dead"
    return pid, "alive"


def kill_live():
    """對本行程自己登記的在途子行程組送 SIGKILL（只殺自己開的組，不以名稱／樣式挑行程）。回殺掉的組數。"""
    with _LIVE_LOCK:
        gs = list(_LIVE)
    n = 0
    for g in gs:
        try:
            os.killpg(g, signal.SIGKILL)
            n += 1
        except (ProcessLookupError, PermissionError):
            pass
    return n


def kill_group(pg, expect_lstart=None):
    """殺行程組 pg。給 expect_lstart（登記時的起始時間字串）時：
    組長還活著 → 起始時間要相符才殺（防 pgid 被不相干的行程重用）；
    組長已死 → 只要這個組還有成員就殺（組裡還有人時，作業系統不會把這個 pid 再配給別的行程當新組，所以剩下的成員一定是原本那組的孩子；
    二輪驗收低4：組長被 SIGKILL、孩子還活著的情況舊版直接不清）。組已空 → 沒東西可殺。回是否送出。"""
    if expect_lstart is not None:
        ls = _lstart(pg)
        if ls and ls != expect_lstart:
            return False
    try:
        os.killpg(int(pg), signal.SIGKILL)
        return True
    except (ProcessLookupError, PermissionError, ValueError):
        return False


def live_snapshot():
    with _LIVE_LOCK:
        return dict(_LIVE)


def _live_change(pgid, add):
    with _LIVE_LOCK:
        if add:
            _LIVE[pgid] = _lstart(pgid)
        else:
            _LIVE.pop(pgid, None)
    h = _LIVE_HOOK[0]
    if h:
        try:
            h()
        except Exception:
            pass


def run_proc(argv, cwd, timeout, env=None):
    """所有子行程走這裡：stdin=DEVNULL、必有逾時、獨立 session、逾時整組 killpg（claude 的子行程會握著 pipe）。
    在途的行程組登記在 _LIVE（寫進 run.lock）；收到 SIGTERM／SIGINT 時 handler 對它們 killpg，且之後不再開新行程、
    已開的呼叫一結束就丟 Interrupted（被終止的呼叫不算「失敗」，不重試、不 NEEDS_REVIEW）。"""
    if _STOP.is_set():
        raise Interrupted()
    e = dict(os.environ if env is None else env)
    e["GIT_TERMINAL_PROMPT"] = "0"
    e["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + e.get("PATH", "")
    p = subprocess.Popen(argv, cwd=str(cwd), env=e, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, errors="replace", start_new_session=True)
    _live_change(p.pid, True)
    try:
        try:
            out, err = p.communicate(timeout=timeout)
            res = Res(p.returncode, out, err, False)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                out, err = p.communicate(timeout=15)
            except subprocess.TimeoutExpired:
                out = err = ""
            res = Res(p.returncode if p.returncode is not None else -9, out or "", err or "", True)
    finally:
        _live_change(p.pid, False)
    if _STOP.is_set():
        raise Interrupted()
    return res


# ============================================================================ 台帳
class Ledger:
    def __init__(self, path: Path, batch, county):
        self.path, self.lock = path, threading.RLock()
        if path.exists():
            self.d = json.loads(path.read_text(encoding="utf-8"))
        else:
            self.d = {"batch": batch, "county": county, "started": now(), "fatal": None, "districts": {}, "batch_stages": {},
                      "review": [], "notes": [], "runs": []}
        for sec in [self.d["batch_stages"]] + list(self.d["districts"].values()):
            for v in sec.values():
                if isinstance(v, dict) and v.get("state") == RUNNING:
                    v["state"] = PENDING

    def save(self):
        with self.lock:
            atomic_write(self.path, json.dumps(self.d, ensure_ascii=False, indent=1))

    def dist(self, slug):
        with self.lock:
            return self.d["districts"].setdefault(slug, {"state": "ACTIVE"})

    def stage(self, slug, name):
        with self.lock:
            sec = self.dist(slug) if slug else self.d["batch_stages"]
            return sec.setdefault(name, {"state": PENDING, "attempts": 0, "session_ids": [], "num_turns": 0, "cost_usd": 0.0,
                                         "outputs": [], "gate_result": None, "error": None})

    def update(self, slug, name, **kw):
        with self.lock:
            st = self.stage(slug, name)
            st.update(kw)
            self.save()
            return st

    def note(self, text):
        with self.lock:
            self.d["notes"].append(f"{now()} {text}")
            self.save()

    def review(self, text):
        with self.lock:
            if text not in self.d["review"]:
                self.d["review"].append(text)
            self.save()


# 真腳本會印在 stderr 的固定行（假模式替身要照印，runner 把 stderr 串在 stdout 後面，解析要能容忍）：
GWS_STDERR = "Using keyring backend: keyring\n"                  # gws（取樣 2026-12-05，samples gws_get.err）
CHECK_IMAGES_STDERR = "逐張連線驗圖（{n} 張）…\n"                 # towns_status.py:332（--check-images 時）


# ---- 外部指令輸出的解析（正式模式與契約自測共用同一份；真輸出樣本見 selftest「C」情境）-------------
def parse_collect_outdir(text):
    """geo_collect.py 的 stdout 第 2 行「OUTDIR: <路徑>」（冒號＋空白；其檔頭說明舊寫 OUTDIR=，兩種都收）→ 路徑，沒有回 None。"""
    m = re.search(r"(?m)^OUTDIR[=:]\s*(\S+)", text)
    return m.group(1) if m else None


def parse_collect_commons(text):
    """geo_collect 摘要的「## 5 Commons [OK|PARTIAL|FAIL|SKIP]」→ 狀態字串，沒有回 None。補抓（--into）的輸出也印這一行（有改善＝新結果，沒改善＝原夾的有效狀態）。"""
    m = re.search(r"(?m)^## 5 Commons \[(\w+)\]", text)
    return m.group(1) if m else None


def parse_commons_usable(text):
    """同一行的「可用 N」→ int，沒有回 None。"""
    m = re.search(r"(?m)^## 5 Commons \[\w+\].*?可用 (\d+)", text)
    return int(m.group(1)) if m else None


def parse_push_result(out):
    """push-and-watch.sh 結尾「RESULT=<success|failed|run_not_found|auth_failed|timeout|push_failed> run=… repo=…」→ 最後一個 RESULT 值，沒有回 None。"""
    m = re.findall(r"RESULT=(\w+)", out)
    return m[-1] if m else None


def gate_skip_rules(gate_text):
    """page_gate 的 gate.md 規則總表（`| G15 | 依據 | 檢查 | FAIL | REVIEW | SKIP |`）→ SKIP 欄 >0 的規則 id 集合。"""
    skipped = set()
    for ln in gate_text.splitlines():
        m = re.match(r"\|\s*(G\d+)\s*\|.*\|\s*(\d+)\s*\|\s*$", ln)
        if m and int(m.group(2)) > 0:
            skipped.add(m.group(1))
    return skipped


def gate_facts(gate_text):
    """page_gate 的 gate.md 摘要行 → {chars, teach, fact_gate}（沒抓到的給 "?"）。"""
    f = {}
    m = re.search(r"body_chars=(\d+)", gate_text)
    f["chars"] = m.group(1) if m else "?"
    m = re.search(r"＝([\d.]+)%", gate_text)
    f["teach"] = (m.group(1) + "%") if m else "?"
    m = re.search(r"fact_gate：(.{0,60})", gate_text)
    f["fact_gate"] = re.split(r"[（(]", m.group(1))[0].replace("機械閘通過：", "").strip() if m else "?"
    return f


# ============================================================================ 驅動
class Batch:
    def __init__(self, args):
        self.args = args
        self.bpath = Path(args.batch).resolve()
        self.W = self.bpath.parent
        self.fake = bool(args.fake_model)
        self.fake_dir = Path(args.fake_model).resolve() if self.fake else None
        self.cfgraw = yaml.safe_load(self.bpath.read_text(encoding="utf-8")) or {}
        self.run_cfg = self.cfgraw.get("run") or {}
        self.tree = (self.W / "tree") if self.fake else ROOT
        self.py = str(PY_REPO if PY_REPO.exists() else sys.executable)
        self.run_id = uuid.uuid4().hex[:8]
        self.lock_ = threading.RLock()
        self.bf_done = set()          # 本次執行已補抓過 Commons 的區（每區每次執行最多補一次）
        self._hook_n = {}
        self.tree_mu = threading.RLock()  # 樹狀態（git status／還原／封存）一次一個
        self.inflight = {}                # 在途的模型呼叫（歸屬用）
        self.fatal = None
        self.stop_after = None
        self.plan_lock = threading.RLock()
        self.abort = None                 # BatchAbort：整批作廢旗標（其他區的呼叫看到就停）
        self.plan_bytes = None            # 計畫書「程式自己改完」的位元組；模型階段後比對，被模型動過就還原（plan_lock 內讀寫）
        self.tree_ok = False              # 樹確實是這批該動的那個 git repo（preflight 驗過）；沒驗過不准還原／收樹
        self.tree_owned = False           # preflight 全過＝開批時樹是乾淨的，之後的改動才算「本批的」，離場才整理
        self._lk_mu = threading.Lock()
        # 假模式預設只替身「模型與外部服務」；beh.real_git＝在暫存樹內建真 git，跑和正式模式同一條 commit／狀態／還原路徑（測試用）
        self.real_git = bool(self.fake and self.beh().get("real_git"))
        self.git = (not self.fake) or self.real_git

    def ovr(self, key, default=None):
        """測試用覆寫（push 腳本、verify 基底、preflight 腳本…）只在假模型模式或 RB_ALLOW_OVERRIDES=1 時生效。
        正式模式一律用預設：模型對工作夾有寫入權，不能讓 batch.yaml 改掉 push／驗證的指令。"""
        if self.fake or os.environ.get("RB_ALLOW_OVERRIDES") == "1":
            v = (self.run_cfg.get("overrides") or {}).get(key)
            if v:
                return v
        return default

    # ---- 設定 --------------------------------------------------------------
    def load_fb(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("fill_brief_tree", self.tree / "scripts" / "fill_brief.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["fill_brief_tree"] = mod
        spec.loader.exec_module(mod)
        self.B = mod.Batch(self.bpath)
        self.county, self.cc, self.n = self.B.county, self.B.cc, self.B.batch if hasattr(self.B, "batch") else int(self.cfgraw["batch"])
        self.slugs = list(self.B.slugs)
        self.city_page_id = str(self.cfgraw.get("city_page_id") or self.county)

    def mcfg(self, key):
        r = self.run_cfg
        model = (r.get("models") or {}).get(key) or DEFAULTS["models"][key]
        turns = (r.get("max_turns") or {}).get(key) or DEFAULTS["max_turns"][key]
        tmo = (r.get("timeout_min") or {}).get(key) or DEFAULTS["timeout_min"].get(key) or DEFAULTS["timeout_default_min"]
        ac = ((r.get("autocompact") or {}).get(model)) or DEFAULTS["autocompact"].get(model, 200000)
        timeout_s = float(self.args.fake_timeout_s) if (self.fake and self.args.fake_timeout_s) else tmo * 60
        return dict(model=model, turns=int(turns), autocompact=int(ac), timeout_s=timeout_s, tools=STAGE_TOOLS[key])

    # ---- 記錄 --------------------------------------------------------------
    def log(self, msg):
        print(f"[{datetime.datetime.now():%H:%M:%S}] {msg}", flush=True)
        with self.lock_:
            with open(self.W / "run.log", "a", encoding="utf-8") as f:
                f.write(f"{now()} [{self.run_id}] {msg}\n")

    def event(self, slug, stage, ev, **kw):
        row = {"t": now(), "run": self.run_id, "slug": slug, "stage": stage, "event": ev, **kw}
        with self.lock_:
            with open(self.W / "events.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def calls_row(self, row):
        with self.lock_:
            with open(self.W / "calls.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # ---- 外部指令（假模式替身）---------------------------------------------
    def sh(self, tag, argv, cwd=None, timeout=1800, slug=None):
        cwd = cwd or self.tree
        if self.fake:
            stub = self.ext_stub(tag, argv)
            if stub is not None:
                return stub
        r = run_proc(argv, cwd, timeout)
        text = (r.out or "") + (r.err or "")
        if r.timed_out:
            text += f"\n[逾時 {timeout}s 被終止]"
        d = self.W / "logs"
        d.mkdir(exist_ok=True)
        with open(d / f"{slug or 'batch'}-{tag}.log", "a", encoding="utf-8") as f:
            f.write(f"=== {now()} {' '.join(map(str, argv))[:300]}\nrc={r.rc}\n{text[-20000:]}\n")
        return (r.rc if not r.timed_out else 124), text

    def beh(self):
        p = self.fake_dir / "behavior.yaml"
        return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.exists() else {}

    def ext_stub(self, tag, argv):
        """假模式：會連網／花錢／動 Drive 的外部步驟換成替身；其餘（build、golden、各零件腳本）在暫存樹真跑。"""
        ids = [a for a in argv if isinstance(a, str) and a.startswith(f"{self.county}-")]
        did = ids[0] if ids else None
        for rule in self.beh().get("ext_fail", []) or []:
            t, _, k = str(rule).partition(":")
            if t == tag and (k == "" or k == did):
                return 1, f"[fake] 注入失敗 {rule}"
        t = self.tree
        if tag == "collect":
            slug = argv[argv.index("--slug") + 1]
            stage = argv[argv.index("--stage") + 1]
            out = Path(argv[argv.index("--out") + 1]) / slug / f"{stage}-fake"
            out.mkdir(parents=True, exist_ok=True)
            (out / "SUMMARY.md").write_text("# fake collect\nSTATUS: OK fake\n", encoding="utf-8")
            # 契約：首跑要帶 Commons 短等待上限（沒帶＝s_collect 悄悄退回舊行為，這裡就讓 collect 失敗）
            if "--commons-wait-single" not in argv or "--commons-wait-total" not in argv:
                return 2, "[fake] ERROR collect 沒帶 --commons-wait-single／--commons-wait-total"
            cs = (self.beh().get("commons_first") or {}).get(slug, "OK")
            (out / "run.json").write_text(json.dumps({"statuses": {"commons": cs}}), encoding="utf-8")
            # 照 geo_collect 真實 stdout：第 1 行「# geo_collect <區名>（<縣>/<slug>）stage=… 耗時 …」、第 2 行「OUTDIR: <路徑>」（冒號）、
            # 「## 5 Commons [狀態]　候選…、可用…」（2026-12-05 真跑的字樣）、最後一行 STATUS
            return (0 if cs == "OK" else 10), (f"# geo_collect {slug}（{self.county}/{slug}）stage={stage}　fake　耗時 0s\nOUTDIR: {out}\n## 1 BOCH [OK]　fake\n"
                                              f"## 5 Commons [{cs}]　候選 30、可用 27（縮圖 GET 200＋有作者授權＋未被他頁用＋寬≥800）、API 7 次、失敗 0（commons.tsv）\n"
                                              f"STATUS: {'OK' if cs == 'OK' else 'PARTIAL'} fake\n")
        if tag == "collect_commons":
            slug = argv[argv.index("--slug") + 1]
            into = argv[argv.index("--into") + 1] if "--into" in argv else ""
            if "--only" not in argv or argv[argv.index("--only") + 1] != "commons,contact" or not into or not Path(into).is_dir():
                return 2, "[fake] ERROR 補抓要 --only commons,contact --into <既有夾>"
            with open(self.W / "stub-calls.log", "a", encoding="utf-8") as f:
                f.write(f"collect_commons {slug} page={int((self.tree / 'content' / self.county / f'{slug}.md').exists())}\n")
            cs = (self.beh().get("commons_backfill") or {}).get(slug, "OK")
            return {"OK": 0, "PARTIAL": 10}.get(cs, 20), (f"# geo_collect {slug}（{self.county}/{slug}）--into 補抓 Commons　fake\nOUTDIR: {into}\n"
                                                        f"## 5 Commons [{cs}]　候選 30、可用 {27 if cs == 'OK' else 11}（縮圖 GET 200＋有作者授權＋未被他頁用＋寬≥800）、API 7 次、失敗 0（commons.tsv）\n"
                                                        f"STATUS: {'OK' if cs == 'OK' else cs}\n")
        if tag == "hero_gen":
            p = t / "site" / "img" / "hero"
            p.mkdir(parents=True, exist_ok=True)
            (p / f"{did}.webp").write_bytes(b"fake-webp")
            return 0, "fake hero"
        if tag == "fetch_images":
            md = t / "content" / self.county / f"{did[len(self.county) + 1:]}.md"
            n = len(chain_run.frontmatter(md).get("images") or [])
            p = t / "site" / "img" / did
            p.mkdir(parents=True, exist_ok=True)
            for i in range(n):                              # 真的 fetch_images 從 00 起編號（頁面引用 00.webp…）
                (p / f"{i:02d}.webp").write_bytes(b"fake-webp")
            return 0, f"fake fetch {n}"
        root = re.search(r'DRIVE_ROOT\s*=\s*["\']([^"\']+)["\']', (t / "scripts" / "upload_images_to_drive.py").read_text(encoding="utf-8")).group(1)
        if tag == "upload_dry":
            return 0, f"Drive 根夾 {root}｜本機待處理 2 夾\n\n[{did}] （dry-run）會建新夾，上傳 7 檔\n"
        if tag == "upload":
            return 0, f"新建的子夾：\n  · {did}  FAKEFID-{did}  → 無直接授權（應為繼承自根夾）\n"
        if tag == "gws_get":
            fid = json.loads(argv[argv.index("--params") + 1])["fileId"]
            return 0, json.dumps({"id": fid, "name": fid.replace("FAKEFID-", ""), "trashed": False, "parents": [root]}, indent=2) + "\n" + GWS_STDERR   # 真 gws：stdout 純 JSON、stderr 印 keyring 行，runner 串接成 stdout＋stderr
        if tag == "gws_list":
            q = json.loads(argv[argv.index("--params") + 1])["q"]
            nm = re.search(r"name = '([^']+)'", q).group(1)
            return 0, json.dumps({"files": [{"id": f"FAKEFID-{nm}", "name": nm}]}, indent=2) + "\n" + GWS_STDERR
        if tag == "source_titles":
            return 0, "fake: 不連網"
        if tag == "check_images":
            inj = self.beh().get("check_images_out") if self.led.stage(None, "commit")["state"] == DONE else None   # 測試用（只在 commit 之後，即 push 後的驗證那一次）：指定 towns_status --check-images --json 的輸出（驗證 run_batch 自己解析、不靠 rc）
            if inj:
                return 0, (inj if isinstance(inj, str) else json.dumps(inj, ensure_ascii=False, indent=2)) + "\n" + CHECK_IMAGES_STDERR.format(n=0)
            # 不連網：跑真的 towns_status（不帶 --check-images），再補上真 --check-images 在 stderr 印的那一行（runner 串接在 stdout 後面）
            rc, out = self.sh_real("check_images", [a for a in argv if a != "--check-images"])
            try:
                n = sum(int(u.get("images") or 0) for u in chain_run.towns_units(out).values())
            except Exception:
                n = 0
            return rc, out + CHECK_IMAGES_STDERR.format(n=n)
        if tag in ("push", "verify_live", "git_fetch", "preflight_sh") and not self.real_git:
            return 0, f"[fake] {tag} 略過"
        if (tag == "push" and not self.ovr("push_script")) or (tag == "preflight_sh" and not self.ovr("preflight_script")):
            return 0, f"[fake] {tag} 略過（沒給替身腳本，絕不跑真的）"
        return None

    def sh_real(self, tag, argv):
        r = run_proc(argv, self.tree, 900)
        return r.rc, (r.out or "") + (r.err or "")

    # ---- 模型呼叫 ----------------------------------------------------------
    PREAMBLE = ("你是「認識台灣」批次產線的窄任務 worker，由 run_batch.py 無頭呼叫，沒有人會回答你的問題。規則：不問問題、不停下來等人；"
                "不 commit、不 push、不 git add、不派 subagent、不刪檔（暫存只准 trash 自己建的）；只寫本任務列出的輸出檔；"
                "Bash 只放行白名單裡的單一指令：一次一條、用絕對路徑，不要 cd、不要用 ; 或 && 串接、不要 for／awk／echo／python3 -c／heredoc（整條會被拒絕、白耗一步）；"
                "被拒絕就改用 Read／Grep／Edit／Write，不要換寫法重試；"
                "cwd＝{tree}，Python 一律 .venv/bin/python3；讀不到或做不到的就在輸出檔裡寫明，不編造；"
                "撞步數或時間上限前先把已完成的部分寫進輸出檔（但驗收類任務的 `VERDICT <slug>: GO|NO-GO` 行只在全部驗完之後一次寫；中途草稿、未驗完時一律不寫 VERDICT 行，寧可沒有）。{notes}\n\n")

    def claude_argv(self, prompt, c, sid):
        base = [sys.executable, str(HERE), "--_fake_claude", "-p"] if self.fake else [CLAUDE_BIN, "-p"]
        return base + [prompt, "--model", c["model"], "--max-turns", str(c["turns"]), "--autocompact", str(c["autocompact"]),
                       "--output-format", "json", "--session-id", sid, "--permission-mode", "dontAsk", "--permission-prompts", "none",
                       "--setting-sources", "project", "--allowedTools"] + c["tools"].split(",") + ["--add-dir", str(self.W), "--no-session-persistence"]

    def model_env(self, slug, skey, attempt, extra=None):
        e = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
        e["LINE_CHAT_CHANNEL"] = "geo-batch"
        e.setdefault("BASH_DEFAULT_TIMEOUT_MS", "900000")    # 模型自己跑 geo_collect 實測 80–330 秒（BOCH 慢的時候），Bash 預設 120 秒會被切斷、模型重跑反而多打一輪
        e.setdefault("BASH_MAX_TIMEOUT_MS", "1200000")
        if self.fake:
            e.update(RB_FAKE_DIR=str(self.fake_dir), RB_SLUG=slug or "_batch", RB_STAGE=skey, RB_ATTEMPT=str(attempt), RB_TREE=str(self.tree),
                     RB_WORK=str(self.W), RB_SLUGS=",".join(self.slugs), RB_COUNTY=self.county, RB_TODOS=",".join((extra or {}).get("todos", [])), RB_BRIEFS=",".join((extra or {}).get("briefs", [])),
                     RB_TIMEOUT=str(self.mcfg(skey.split("_")[0] if skey.split("_")[0] in DEFAULTS["models"] else "fix")["timeout_s"]))
        return e

    @staticmethod
    def classify(res: Res):
        data, text = None, (res.out or "").strip()
        for cand in (text, text[text.rfind("\n{"):].strip() if "\n{" in text else ""):
            try:
                data = json.loads(cand)
                break
            except (ValueError, json.JSONDecodeError):
                continue
        info = {"data": data, "rc": res.rc}
        if res.timed_out:
            return "timeout", info
        if not isinstance(data, dict):
            blob = (res.out or "")[-2000:] + (res.err or "")[-2000:]
            return ("fatal" if res.rc not in (0, None) and FATAL_RE.search(blob) else "error"), info
        err = bool(data.get("is_error")) or res.rc not in (0, None)
        if data.get("subtype") == "error_max_turns" or data.get("terminal_reason") == "max_turns":
            return "max_turns", info
        if not err:
            return "ok", info
        blob = " ".join(str(x) for x in [data.get("result", ""), data.get("errors", ""), (res.err or "")[-1500:]])
        if data.get("api_error_status") in (401, 403, 429) or FATAL_RE.search(blob):
            return "fatal", info
        return "error", info

    def call_model(self, slug, skey, mkey, prompt, attempt, extra=None):
        with self.lock_:
            if self.fatal:
                raise Fatal(self.fatal)
            if self.abort:
                raise self.abort
        c = self.mcfg(mkey)
        sid = str(uuid.uuid4())
        argv = self.claude_argv(self.PREAMBLE.format(tree=self.tree, notes=self.selftest_note()) + prompt, c, sid)
        t0 = time.time()
        # 呼叫一開始就先記一行（phase=start）；結束時另記完整的一行（phase=end，同 call_id）。呼叫中途被 kill 也留得下「有這通呼叫」（二輪驗收低1）
        self.calls_row({"t": now(), "run": self.run_id, "phase": "start", "call_id": sid, "slug": slug, "district": slug, "stage": skey, "attempt": attempt,
                        "model": c["model"], "max_turns": c["turns"], "session_id": sid})
        res = run_proc(argv, self.tree, c["timeout_s"], env=self.model_env(slug, skey, attempt, extra))
        kind, info = self.classify(res)
        d = info["data"] if isinstance(info["data"], dict) else {}
        u = d.get("usage") or {}
        row = {"t": now(), "run": self.run_id, "phase": "end", "call_id": sid, "slug": slug, "district": slug, "stage": skey, "attempt": attempt, "model": c["model"], "max_turns": c["turns"],
               "session_id": d.get("session_id", sid), "num_turns": d.get("num_turns"), "total_cost_usd": d.get("total_cost_usd"),
               "input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens"),
               "cache_creation_input_tokens": u.get("cache_creation_input_tokens"), "cache_read_input_tokens": u.get("cache_read_input_tokens"),
               "duration_ms": d.get("duration_ms"),
               "subtype": d.get("subtype"), "is_error": d.get("is_error"), "kind": kind, "denials": len(d.get("permission_denials") or []),
               "secs": round(time.time() - t0), "rc": res.rc}
        if kind == "error" and not d:
            ef = self.W / "logs" / f"error-{skey}-{slug or 'batch'}-{int(time.time())}.txt"
            ef.parent.mkdir(exist_ok=True)
            ef.write_text(f"rc={res.rc}\n--- stdout\n{res.out}\n--- stderr\n{res.err}\n", encoding="utf-8")
            row["raw"] = str(ef)
        if kind == "fatal":
            raw = self.W / "logs" / f"fatal-{skey}-{slug or 'batch'}-{int(time.time())}.txt"
            raw.parent.mkdir(exist_ok=True)
            raw.write_text(f"rc={res.rc}\n--- stdout\n{res.out}\n--- stderr\n{res.err}\n", encoding="utf-8")
            row["raw"] = str(raw)
            reason = f"{skey}{'/' + slug if slug else ''}：模型呼叫回報用量上限／rate limit／登入或帳單錯誤（原文存 {raw}）"
            with self.lock_:
                self.fatal = self.fatal or reason
            self.calls_row(row)
            raise Fatal(reason)
        return kind, d, row, sid

    def selftest_note(self):
        bad = self.led.d.get("selftest_failed") or []
        if not bad:
            return ""
        return f"（注意：腳本 {','.join(bad)} 的 selftest 沒過，本批不要信它的輸出，改手查原始資料，並在輸出檔註明。）"

    def fake_hold(self, slug, sname, att):
        """測試用（只假模式）：呼叫前先等某個同步檔出現（有上限 150 秒，逾時寫 sync/TIMEOUT），用來釘死兩區並行呼叫的先後。"""
        h = (self.beh().get("hold") or {}).get(f"{slug}.{sname}")
        if not h or (h.get("attempt") and int(h["attempt"]) != att):
            return
        sd = self.W / "sync"
        sd.mkdir(exist_ok=True)
        for _ in range(1500):
            if (sd / h["wait"]).exists():
                return
            time.sleep(0.1)
        with open(sd / "TIMEOUT", "a") as fh:
            fh.write(f"hold {slug}.{sname} {h['wait']}\n")

    def fake_hook(self, name):
        """測試用（只假模式）：在指定時點往樹裡寫一段字，模擬「漏網的污染」（不經模型呼叫、邊界檢查看不到）。spec＝[{path, text, append, times}]，times＝前 N 次呼叫該時點才寫。"""
        if not self.fake:
            return
        n = self._hook_n[name] = self._hook_n.get(name, 0) + 1
        for h in (self.beh().get("hooks") or {}).get(name) or []:
            if n > int(h.get("times", 1)):
                continue
            fp = self.tree / h["path"]
            fp.parent.mkdir(parents=True, exist_ok=True)
            with open(fp, "a" if h.get("append", True) else "w", encoding="utf-8") as fh:
                fh.write(h.get("text", "hook\n"))

    def model_loop(self, slug, sname, mkey, prompt_fn, gate_fn, rounds=2, prep=None, extra=None, need_ok=False):
        """prep（程式）→ 最多 rounds 次新 session 呼叫，每次後跑程式閘；過＝回 (True,…)。
        need_ok：驗收類階段——呼叫必須正常結束（kind＝ok）閘才算數；撞 max_turns／逾時時檔裡可能已有草稿的 VERDICT 行，不採信（二輪驗收中2）。"""
        if prep:
            prep()
        st = self.led.stage(slug, sname)
        prev, ok, detail, outs = None, False, "", []
        for i in range(rounds):
            prompt = prompt_fn(i, prev)
            if self.fake:
                self.fake_hold(slug, sname, i + 1)
            snap = self.snapshot() if (self.tree_ok and self.post_chain() and sname not in self.PARALLEL_STAGES) else {}
            tok = self.call_begin()
            try:
                kind, d, row, sid = self.call_model(slug, sname, mkey, prompt, i + 1, extra)
                try:                                          # 先還原越界寫入、再比腳本雜湊、才跑程式閘（閘看的是還原後的樣子）
                    viol, amb = self.boundary(sname, slug, snap, self.call_overlap(tok))
                    self.check_scripts()
                except BatchAbort:
                    self.calls_row(dict(row, gate_ok=False, boundary="abort"))
                    raise
            finally:
                self.call_end(tok)
            ok, detail, outs = gate_fn()
            if need_ok and kind != "ok":
                ok, detail, outs = False, f"本次呼叫沒有正常結束（{kind}）：檔裡就算已有草稿的 VERDICT 行也不採信，重驗；驗收要全部驗完才一次寫 VERDICT 行", []
            if viol:
                ok, detail, outs = False, f"越界寫入（已還原／移進 quarantine）：{viol[:5]}；本階段只准寫列出的輸出檔，不要動 repo 其他檔", []
                row["boundary"] = viol[:10]
            elif amb:
                row["boundary_ambiguous"] = amb[:10]
            row.update(gate_ok=ok, outputs_ok=bool(outs))
            self.calls_row(row)
            with self.led.lock:
                st["attempts"] += 1
                st["session_ids"].append(sid)
                st["num_turns"] += int(d.get("num_turns") or 0)
                st["cost_usd"] = round(st["cost_usd"] + float(d.get("total_cost_usd") or 0), 4)
                st["outputs"] = outs
                st["gate_result"] = detail
                if d.get("permission_denials"):
                    st["permission_denials"] = d["permission_denials"][:5]
                self.led.save()
            self.log(f"  {slug or 'batch'}/{sname} #{i + 1} {kind} turns={d.get('num_turns')} gate={'PASS' if ok else 'FAIL'}")
            if ok:
                return True, detail, outs
            prev = detail
        return False, detail, outs

    # ---- 階段外殼 ----------------------------------------------------------
    def stage(self, slug, name, fn):
        """回 True＝DONE（含先前已 DONE 而跳過）；False＝NEEDS_REVIEW。Fatal 會往外丟。"""
        st = self.led.stage(slug, name)
        if st["state"] == DONE:
            self.event(slug, name, "skip")
            return True
        if st["state"] == NR:
            return False
        if self.fatal:
            raise Fatal(self.fatal)
        if self.abort:
            raise self.abort
        self.led.update(slug, name, state=RUNNING, started=now(), error=None)
        self.event(slug, name, "start")
        try:
            ok, info = fn()
        except Fatal:
            self.led.update(slug, name, state=PENDING, error="整批 fatal 時停在此階段（續跑會重做）")
            raise
        except BatchAbort as e:
            with self.lock_:
                self.abort = self.abort or e
            self.led.update(slug, name, state=PENDING, error=f"整批作廢 {e.state}")
            raise
        except Interrupted:
            self.led.update(slug, name, state=PENDING, error="被終止（SIGTERM／SIGINT；續跑會重做）")
            raise
        except Exception as e:  # 程式錯誤：該區 NEEDS_REVIEW，不拖垮整批
            ok, info = False, f"程式例外 {type(e).__name__}: {e}"
            self.log(f"  !! {slug or 'batch'}/{name} 例外：{info}")
        self.led.update(slug, name, state=DONE if ok else NR, ended=now(), error=None if ok else str(info)[:600])
        self.event(slug, name, "done" if ok else "needs_review")
        self.log(f"{slug or 'batch':<9}{name:<12}{'DONE' if ok else 'NEEDS_REVIEW  ' + str(info)[:90]}")
        self.write_progress()
        if not ok and slug:
            self.mark_nr(slug, name, str(info))
        return ok

    def mark_nr(self, slug, stage, why):
        with self.led.lock:
            d = self.led.dist(slug)
            if d["state"] != NR:
                d["state"] = NR
                d["nr_stage"], d["nr_reason"] = stage, why[:600]
            self.led.save()
        self.quarantine(slug)

    def active(self):
        return [s for s in self.slugs if self.led.dist(s)["state"] != NR]

    def pid(self, slug):
        return self.B.pid(slug)

    # ---- 隔離（§6-4b）-----------------------------------------------------
    def quarantine(self, slug):
        with self.tree_mu:                                       # 與並行階段的越界檢查互斥（搬到一半不准被封存比對看到）
            return self._quarantine(slug)

    def quarantine_cands(self, slug):
        """隔離會動的檔：[(原位, quarantine 裡的位置)]。隔離與 --retry-nr 的搬回共用這一份，兩邊才不會對不上。"""
        q = self.W / "quarantine" / slug
        pid = self.pid(slug)
        out = []
        for p in (self.tree / "content" / self.county / f"{slug}.md", self.W / f"{slug}-factmap.txt", self.tree / "site" / "img" / pid,
                  self.tree / "site" / "img" / "hero" / f"{pid}.webp", self.tree / "site" / "pages" / f"{pid}.html"):
            base = self.tree if str(p).startswith(str(self.tree)) else self.W
            out.append((p, q / p.relative_to(base)))
        return out

    def _quarantine(self, slug):
        d = self.led.dist(slug)
        if d.get("quarantined"):
            return
        q = self.W / "quarantine" / slug
        pid = self.pid(slug)
        moved = []
        for k in self.own_files(slug):                           # 封存也丟掉：隔離後的檔不准被封存比對「還原」回樹裡
            (self.W / "seal" / f"{k}-{slug}").unlink(missing_ok=True)
        for p, dst in self.quarantine_cands(slug):
            if p.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                if p.is_dir():
                    shutil.copytree(p, dst, dirs_exist_ok=True)
                    shutil.rmtree(p)
                else:
                    shutil.copy2(p, dst)
                    if self.git and self.tracked(p):
                        run_proc(["git", "checkout", "--", str(p)], self.tree, 60)
                    else:
                        p.unlink()
                moved.append(str(dst))
        with self.led.lock:
            d["quarantined"] = moved
            self.led.save()
        self.log(f"  隔離 {slug}：移出 {len(moved)} 項 → {q}")

    def tracked(self, p):
        r = run_proc(["git", "ls-files", "--error-unmatch", str(p)], self.tree, 30)
        return r.rc == 0

    RETRY_BATCH_STAGES = ("chain",)   # 批級階段裡可以用 --retry-nr 重做的：機械鏈的整批錯誤（批 6：驗圖時站方 429 一張舊區的圖 → 兩區已寫好、驗收過的頁一起被擱下）

    def retry_nr(self):
        """--retry-nr（由人決定才加；對話不自行重跑）：把 NEEDS_REVIEW 的區從「卡住的那個階段」重設為 PENDING，quarantine 裡該區的檔搬回原位。
        兩段式：先全部檢查（任何一區不能安全重設、或任何一個檔搬不回＝整個報錯、什麼都不動），都過了才動。回 (ok, 訊息)。"""
        led = self.led.d
        nrs = [x for x in self.slugs if self.led.dist(x)["state"] == NR]
        if not nrs:
            return False, "沒有 NEEDS_REVIEW 的區，--retry-nr 沒有東西可重設"
        if led.get("end_state") in AFTER_STATES + ABORT_STATES or self.led.stage(None, "commit")["state"] == DONE:
            return False, f"本批收尾狀態 {led.get('end_state') or '已 commit'}：已 commit 或整批作廢，不適用 --retry-nr（先讀 SUMMARY.md、人工處理）"
        plan, problems = [], []
        for sl in nrs:
            d = self.led.dist(sl)
            ns = d.get("nr_stage")
            batch_level = ns in self.RETRY_BATCH_STAGES and self.led.stage(None, ns)["state"] == NR
            if not batch_level and not (ns and isinstance(d.get(ns), dict) and d[ns].get("state") == NR):
                problems.append(f"{sl}：卡住的階段 {ns!r} 不是這區自己的階段紀錄（整批作廢或批級階段），不能自動重設，需人工")
                continue
            moves = []
            qroot = self.W / "quarantine" / sl
            for p, dst in self.quarantine_cands(sl):
                if not dst.exists():
                    continue
                if p.exists():
                    if p.is_dir():
                        if any(p.iterdir()):
                            problems.append(f"{sl}：原位 {p} 已有內容，搬不回（quarantine 副本在 {dst}）")
                            continue
                    elif dst.is_file() and p.read_bytes() == dst.read_bytes():
                        pass
                    elif self.git and self.tracked(p) and run_proc(["git", "diff", "--quiet", "HEAD", "--", str(p)], self.tree, 30).rc == 0:
                        pass                                       # 已追蹤、與 HEAD 相同（隔離時 checkout 還原的）→ 可以用隔離前的版本蓋回去
                    else:
                        problems.append(f"{sl}：原位 {p} 已存在且內容不同，搬不回（quarantine 副本在 {dst}）")
                        continue
                moves.append((dst, p))
            known = {str(dst) for _, dst in self.quarantine_cands(sl)}
            stray = [str(x) for x in (d.get("quarantined") or []) if str(x) not in known]
            if stray:
                problems.append(f"{sl}：台帳記的隔離檔 {stray[:3]} 不在已知位置，搬不回")
                continue
            lost = [x for x in (d.get("quarantined") or []) if not Path(x).exists()]
            if lost:
                problems.append(f"{sl}：台帳記的隔離檔已不在 {lost[:3]}，搬不回")
                continue
            plan.append((sl, ns, moves, qroot))
        if problems:
            return False, "--retry-nr 不執行（什麼都沒動）：" + "；".join(problems)
        for sl, ns, moves, qroot in plan:
            for dst, p in moves:
                p.parent.mkdir(parents=True, exist_ok=True)
                if p.is_dir():
                    p.rmdir()
                shutil.move(str(dst), str(p))
            for dp, _dn, _fn in sorted(os.walk(qroot), reverse=True):      # 搬完留下的空夾順手收掉（有東西的夾 rmdir 會失敗、略過）
                try:
                    Path(dp).rmdir()
                except OSError:
                    pass
            with self.led.lock:
                d = self.led.dist(sl)
                d.setdefault("retry_nr", []).append({"t": now(), "stage": ns, "reason": str(d.get("nr_reason") or "")[:200]})
                d["state"] = "ACTIVE"
                for k in ("nr_stage", "nr_reason", "quarantined"):
                    d.pop(k, None)
                self.led.save()
            if ns in self.RETRY_BATCH_STAGES and not isinstance(self.led.dist(sl).get(ns), dict):
                self.led.update(None, ns, state=PENDING, attempts=0, error=None, session_ids=[])     # 批級階段（機械鏈）整批錯誤：重設批級那一格，各區自己的階段都還是 DONE
            else:
                self.led.update(sl, ns, state=PENDING, attempts=0, error=None, session_ids=[])
            self.event(sl, ns, "retry_nr")
            self.log(f"  --retry-nr：{sl} 從 {ns} 重設為 PENDING（搬回 {len(moves)} 項）")
        self.led.note("--retry-nr：" + "、".join(f"{sl}@{ns}" for sl, ns, _, _ in plan))
        return True, "；".join(f"{sl}@{ns}" for sl, ns, _, _ in plan)

    # ---- 樹狀態：快照、越界還原、腳本被動檢查、離場整理 ------------------------------------
    # 設計：模型對工作夾有寫入權、對 repo 的工具白名單擋不住 `sed -n … ; …` 這類串接，所以「模型只准寫本階段的輸出檔」
    # 由腳本端驗：每次呼叫前後各取一次「樹跟 HEAD 不同的檔」快照，多出來／變了的檔（允許清單外）當場還原。
    # 所有還原動作都只在 tree_ok（確認是這批的 git repo）之後才做。
    PARALLEL_STAGES = ("redteam", "slots", "slots_bare", "slots_lint", "write", "check", "fix")
    TAMPER_DIRS = ("scripts/", "docs/batch-templates/")

    def plan_rel(self):
        return f"docs/{self.county}-writing-plan.md"

    def head(self):
        if not self.git:
            return None
        rc, out = self.sh("git_head", ["git", "rev-parse", "HEAD"], timeout=30)
        return out.strip().splitlines()[-1] if rc == 0 and out.strip() else None

    def in_head(self, rel):
        """這個檔在 HEAD 有沒有（假模式非 git：在不在 tree-base）。"""
        if self.git:
            rc, _ = self.sh("git_ls", ["git", "cat-file", "-e", f"HEAD:{rel}"], timeout=30)
            return rc == 0
        return (self.W / "tree-base" / rel).exists()

    def restore_to_head(self, rel):
        assert self.tree_ok, "樹沒驗過，不准還原"
        p = self.tree / rel
        if self.in_head(rel):
            if self.git:
                self.sh("git_checkout", ["git", "checkout", "HEAD", "--", rel], timeout=60)
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(self.W / "tree-base" / rel, p)
        elif p.exists():
            p.unlink()

    def changed_files(self):
        """樹裡跟 HEAD（假模式非 git：跟 tree-base）不同的相對路徑：已改、已刪、未追蹤都算；被 .gitignore／exclude 擋掉的不算。"""
        if not self.git:
            rc, out = self.sh_real("diff", ["diff", "-rq", "--exclude=img", "--exclude=__pycache__", str(self.W / "tree-base"), str(self.tree)])
            res = []
            for ln in out.splitlines():
                m = re.match(r"Files (\S+) and (\S+) differ", ln)
                if m:
                    res.append(str(Path(m.group(2)).relative_to(self.tree)))
                m = re.match(r"Only in (\S+?): (.+)", ln)
                if m:
                    for root in (self.tree, self.W / "tree-base"):
                        try:
                            res.append(str((Path(m.group(1)) / m.group(2)).relative_to(root)))
                            break
                        except ValueError:
                            continue
            return sorted(set(res))
        rc, out = self.sh("git_status", ["git", "-c", "core.quotepath=off", "status", "--porcelain", "-uall"], timeout=60)
        return sorted(ln[3:].strip().strip('"') for ln in out.splitlines() if ln.strip())

    def sigof(self, rel):
        return sha1(self.tree / rel)

    def snapshot(self):
        """{相對路徑: 簽章}：目前樹跟 HEAD 不同的檔。只用來「偵測」鏈後串行階段裡機械鏈產物有沒有被模型動過，不當還原內容
        （二輪驗收高1：拿呼叫前快照當還原目標，並行時會把別區的越界寫入『復活』）。"""
        return {rel: self.sigof(rel) for rel in self.changed_files()}

    def post_chain(self):
        """機械鏈做完、還沒 commit：共用檔與 base_files 的「跟 HEAD 不同」是腳本產物，不是越界。"""
        # 非 git 假模式的 commit 是假的（樹一直跟 base 不同），所以那裡 commit 之後仍算「鏈後」
        return self.led.stage(None, "chain")["state"] == DONE and (self.led.stage(None, "commit")["state"] != DONE or not self.git)

    def chain_products(self):
        return set(self.base_files()) | set(chain_run.SHARED_FILES) | {f"site/pages/{self.pid(x)}.html" for x in self.slugs}

    # ---- 呼叫登記與歸屬：只有「本次呼叫期間沒有別的呼叫在途」才判得出是誰越界 ----------------------
    def call_begin(self):
        with self.tree_mu:
            tok = object()
            ent = {"overlap": bool(self.inflight)}
            for o in self.inflight.values():
                o["overlap"] = True
            self.inflight[tok] = ent
            return tok

    def call_overlap(self, tok):
        with self.tree_mu:
            return bool(self.inflight.get(tok, {}).get("overlap"))

    def call_end(self, tok):
        with self.tree_mu:
            self.inflight.pop(tok, None)

    # ---- 母本／factmap 封存：該區寫作類階段結束時存內容；其他階段（含別區的呼叫）動到它＝越界 ---------------
    def own_files(self, slug):
        return {"md": self.tree / "content" / self.county / f"{slug}.md", "fm": self.W / f"{slug}-factmap.txt"}

    def seal_one(self, slug):
        for k, p in self.own_files(slug).items():
            dst = self.W / "seal" / f"{k}-{slug}"
            if p.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst)
            else:
                dst.unlink(missing_ok=True)

    def seal_all(self):
        for s_ in self.slugs:
            self.seal_one(s_)

    def sealed_diff(self, slug):
        out = []
        if self.led.dist(slug).get("quarantined"):             # 已隔離的區：它的檔已搬走，不能再「還原」把它復活
            return out
        for k, p in self.own_files(slug).items():
            sd = self.W / "seal" / f"{k}-{slug}"
            if (p.exists() != sd.exists()) or (p.exists() and p.read_bytes() != sd.read_bytes()):
                out.append((k, p))
        return out

    def unseal(self, slug, k, p):
        sd = self.W / "seal" / f"{k}-{slug}"
        if p.exists():                                       # 不刪：先留一份到 quarantine
            dst = self.W / "quarantine" / "_boundary" / self.run_id / f"{slug}-{p.name}"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
        if sd.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sd, p)
            return "還原成該區上次合法寫入的封存內容"
        p.unlink(missing_ok=True)
        return "封存時不存在，已移除（副本在 quarantine）"

    def guard_plan(self):
        """計畫書只准程式（plan_patch／回填）改；跟程式記的位元組不同＝被模型動過，還原。回是否有還原。"""
        with self.plan_lock:
            pp = self.tree / self.plan_rel()
            if self.plan_bytes is None or not pp.exists():
                return False
            if pp.read_bytes() != self.plan_bytes:
                pp.write_bytes(self.plan_bytes)
                return True
            return False

    def plan_sync(self):
        with self.plan_lock:
            pp = self.tree / self.plan_rel()
            self.plan_bytes = pp.read_bytes() if pp.exists() else None

    def revert(self, rel):
        """越界檔只回到「確定可信」的樣子：HEAD（已追蹤）／quarantine（新檔）；鏈後的機械鏈產物回開批基準 W/base 並標記 commit 前重產。
        不用「呼叫前快照」的內容（並行時那份可能含別區的越界寫入）。"""
        p = self.tree / rel
        if self.post_chain() and rel in self.chain_products():
            src = self.W / "base" / rel
            if src.exists():
                shutil.copy2(src, p)
            elif p.exists():
                p.unlink()
            with self.led.lock:
                self.led.d["need_rechain"] = True
                self.led.save()
            return "還原成開批基準，commit 前重產"
        if self.in_head(rel):
            self.restore_to_head(rel)
            return "還原成 HEAD"
        if p.exists():                                       # 新檔：搬進 quarantine，不刪
            dst = self.W / "quarantine" / "_boundary" / self.run_id / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dst))
            return f"搬進 {dst}"
        return "已不在"

    def boundary(self, sname, slug, snap, overlap=False):
        """模型呼叫後的越界檢查（無狀態）。允許寫：write／fix* 階段的本區母本與 factmap；lessons 階段的 LESSONS 與計畫書；其餘一律不准動。
        違規＝樹跟 HEAD 不同且不在允許清單（不看呼叫前快照，所以別區的越界寫入不會被『復活』）；一律還原成 HEAD／搬 quarantine。
        歸屬：本次呼叫期間沒有別的呼叫在途（overlap＝False）才記在這一區（扣重試）；並行重疊判斷不了是誰，只還原並留事件、不扣任何一區的重試。
        母本／factmap 靠封存比對（別區的呼叫在別區沒呼叫在途時動到它，才判得出）。碰到 scripts/ 或 docs/batch-templates/＝整批作廢（丟 BatchAbort）。
        回 (記在這一區的清單, 判斷不了的清單)。"""
        if not self.tree_ok:
            return [], []
        with self.tree_mu:
            own_write = sname in ("write", "fix") or sname.startswith(("fixA_", "fixF_"))
            allowed = set()
            if sname == "lessons":
                allowed |= {"docs/LESSONS-towns.md", self.plan_rel()}
            md_rels = {f"content/{self.county}/{x}.md" for x in self.slugs}
            post = self.post_chain() and sname not in self.PARALLEL_STAGES
            prods = self.chain_products()
            cur = self.changed_files()
            curset = set(cur)
            viol = []
            for rel in cur:
                if rel in allowed or rel == self.plan_rel() or rel in md_rels:
                    continue
                if post and rel in prods and snap.get(rel) == self.sigof(rel):
                    continue
                viol.append(rel)
            if post:
                viol += [rel for rel in snap if rel in prods and rel not in curset and rel != self.plan_rel()]
            viol = sorted(set(viol))
            notes = [f"{rel}（{self.revert(rel)}）" for rel in viol]
            seal_notes = []
            targets = []
            if slug and not own_write:
                targets.append(slug)
            if not overlap:
                targets += [x for x in self.slugs if x != slug]
            for x in targets:
                for k, p in self.sealed_diff(x):
                    seal_notes.append(f"{p.name}（{self.unseal(x, k, p)}）")
            if slug and own_write:
                self.seal_one(slug)
            plan_note = []
            if sname != "lessons" and self.guard_plan():
                plan_note = [f"{self.plan_rel()}（計畫書被模型改動，已還原成程式記的樣子）"]
            allnotes = notes + seal_notes + plan_note
            if allnotes:
                who = f"{slug or 'batch'}/{sname}"
                self.log(f"  !! {who} 越界寫入：{allnotes[:6]}")
                if overlap:
                    self.led.review(f"{who} 並行呼叫期間有越界寫入已還原，無法判定是哪一區（不扣任何一區的重試）：{allnotes[:4]}")
                else:
                    self.led.review(f"{slug or '批級'}／{sname} 越界寫入已還原：{allnotes[:4]}")
            hit = [r for r in viol if r.startswith(self.TAMPER_DIRS)]
            if hit:
                self.check_scripts()
                raise BatchAbort("SCRIPTS_TAMPERED", f"模型動了閘門腳本／範本 {hit[:4]}（{slug or '批級'}／{sname}）：已還原，整批 NEEDS_REVIEW、不 commit")
            return ([], allnotes) if overlap else (allnotes, [])

    def script_sigs(self, root=None):
        root = root or self.tree
        sigs = {}
        for pat in ("scripts/*.py", "scripts/*.sh", "docs/batch-templates/*"):
            for p in sorted(root.glob(pat)):
                if p.is_file():
                    sigs[str(p.relative_to(root))] = sha1(p)
        return sigs

    def check_scripts(self):
        """閘門腳本（scripts/*.py|sh）與範本（docs/batch-templates/*）跟開批時的雜湊不同＝被動過：從 W/base-scripts 還原、整批作廢。
        每個模型階段後（閘之前）與 commit 前各比一次。"""
        want = self.led.d.get("script_hashes") or {}
        if not want or not self.tree_ok:
            return
        got = self.script_sigs()
        bad = sorted(k for k in set(want) | set(got) if want.get(k) != got.get(k))
        if not bad:
            return
        for k in bad:
            src, dst = self.W / "base-scripts" / k, self.tree / k
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            elif dst.exists():
                dst.unlink()
        raise BatchAbort("SCRIPTS_TAMPERED", f"閘門腳本／範本跟開批時不同 {bad[:5]}：已從 {self.W}/base-scripts 還原，整批 NEEDS_REVIEW、不 commit")

    def check_base_moved(self):
        """共用檔基準（開批時存的 HANDOFF、計畫書、索引等）在開批後被別的 commit 改過：不准拿舊基準蓋回去。"""
        h0 = self.led.d.get("head0")
        if not self.git or not h0:
            return
        rc, out = self.sh("git_diff", ["git", "diff", "--name-only", h0, "HEAD", "--"] + self.base_files(), timeout=60)
        moved = [ln for ln in out.split() if ln.strip()]
        if rc != 0 or moved:
            raise BatchAbort("BASE_MOVED", f"開批後別的 commit 動過共用檔 {moved[:5] or '（比對失敗）'}：不拿開批基準覆蓋，整批 NEEDS_REVIEW（人工合併）")

    def exclude_gen(self):
        return [f"content/{self.county}/{s}.md" for s in self.slugs] + [f"site/pages/{self.pid(s)}.html" for s in self.slugs]

    def set_exclude(self, on):
        """--make-exclude 的區塊：用成對的開頭／結尾標記，移除時只刪「本程式寫的行」（標記行與產生的路徑行），其餘行（含區塊後面別人加的）一律不動。"""
        if not self.git:
            return
        ex = self.tree / ".git" / "info" / "exclude"
        if not on and not ex.exists():
            return
        mark = f"# run_batch:{self.cc}-b{self.n}"
        gen = self.exclude_gen()
        drop = {mark, mark + ":start", mark + ":end", *gen}
        old = ex.read_text(encoding="utf-8") if ex.exists() else ""
        kept = [ln for ln in old.splitlines() if ln.strip() not in drop]
        if on:
            kept += [mark + ":start"] + gen + [mark + ":end"]
        new = "\n".join(kept) + ("\n" if kept else "")
        if new != old:
            ex.parent.mkdir(parents=True, exist_ok=True)
            ex.write_text(new, encoding="utf-8")

    def owned_paths(self):
        s = set(self.base_files()) | set(chain_run.SHARED_FILES) | {"docs/LESSONS-towns.md"}
        for sl in self.slugs:
            s |= {f"content/{self.county}/{sl}.md", f"site/pages/{self.pid(sl)}.html"}
        return s

    def park(self, kind):
        """離場整理：把「本批的」未 commit 改動收進工作夾、樹還原成 HEAD。kind＝stash（可續跑的結局：下次開跑先放回）或 discard（作廢的結局）。
        非本批檔案的改動（別的 session 的）不碰，只記一筆。回收起來的檔。"""
        assert self.tree_ok
        self.set_exclude(False)
        own = self.owned_paths()
        ch = self.changed_files()
        mine = [r for r in ch if r in own]
        foreign = [r for r in ch if r not in own]
        if foreign:
            self.led.review(f"離場時樹上有非本批檔案的改動（不碰）：{foreign[:5]}")
        if not mine:
            return []
        if kind == "stash":
            d = self.W / "stash"
            if d.exists():
                d.rename(self.W / f"stash-old-{self.run_id}")
        else:
            d = self.W / "discarded" / self.run_id
        files, deleted = {}, []
        for rel in mine:
            p = self.tree / rel
            if p.is_file():
                dst = d / "files" / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst)
                files[rel] = sha1(p)
            else:
                deleted.append(rel)
        atomic_write(d / "manifest.json", json.dumps({"head": self.head(), "run": self.run_id, "kind": kind, "files": files, "deleted": deleted},
                                                      ensure_ascii=False, indent=1))
        for rel in mine:
            self.restore_to_head(rel)
        self.log(f"離場整理（{kind}）：{len(mine)} 個本批檔案收進 {d}，樹還原成 HEAD")
        return mine

    def unstash(self):
        """上次可續跑的結局收起來的檔放回樹（開批 preflight 通過、樹乾淨之後）。HEAD 期間若動過這些檔＝別的 commit 改過，不覆蓋。"""
        d = self.W / "stash"
        mf = d / "manifest.json"
        if not mf.exists():
            return 0
        m = json.loads(mf.read_text(encoding="utf-8"))
        names = list(m["files"]) + list(m["deleted"])
        if self.git and m.get("head"):
            rc, out = self.sh("git_diff", ["git", "diff", "--name-only", m["head"], "HEAD", "--"] + names, timeout=60)
            moved = [x for x in out.split() if x.strip()]
            if rc != 0 or moved:
                raise BatchAbort("BASE_MOVED", f"續跑要放回的檔在收起來之後被別的 commit 改過 {moved[:5] or '（比對失敗）'}；收起來的檔留在 {d}，請人工合併")
        for rel in m["files"]:
            dst = self.tree / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(d / "files" / rel, dst)
        for rel in m["deleted"]:
            (self.tree / rel).unlink(missing_ok=True)
        d.rename(self.W / f"stash-applied-{self.run_id}")
        self.log(f"續跑：放回上次收起來的 {len(names)} 個本批檔案")
        return len(names)

    def finalize(self):
        """任何結局離場時，工作樹都要乾淨（或已 commit）：可續跑的結局（用量上限 20／被終止 130）→ stash；其餘（0／10／30／40）→ 殘留 discard。
        preflight 沒過（樹不是本批開的、可能是別人的改動）不碰。"""
        if not (self.tree_owned and self.tree_ok):
            return
        es = self.led.d.get("end_state")
        committed = self.led.stage(None, "commit")["state"] == DONE      # 已 commit：之後的階段續跑時整段重做，樹上的殘改沒有保留價值
        resumable = (es in ("INTERRUPTED", "PROGRAM_ERROR") or bool(self.led.d.get("fatal"))) and not committed
        try:
            self.park("stash" if resumable else "discard")
        except Interrupted:
            self.log("離場整理被再次終止，樹可能還留著本批的檔；下次開跑 preflight 會擋下")
        except Exception as e:
            self.log(f"!! 離場整理失敗：{type(e).__name__}: {e}")
            self.led.review(f"離場整理失敗（樹可能不乾淨）：{type(e).__name__}: {e}")

    # ---- 程式閘 ------------------------------------------------------------
    def page_gate(self, slug, out=None):
        out = out or (self.W / "gate" / f"{slug}.md")
        out.parent.mkdir(exist_ok=True)
        argv = [self.py, "scripts/page_gate.py", "--county", self.county, "--slug", slug, "--work", str(self.W), "--out", str(out)]
        if self.fake:
            argv.append("--no-fetch")
        rc, text = self.sh("page_gate", argv, timeout=3600, slug=slug)
        if rc == 0:
            return True, str(out)
        if rc == 3 and out.exists():
            skipped = gate_skip_rules(out.read_text(encoding="utf-8"))
            if skipped <= {"G15"}:
                return True, str(out)
            return False, f"{out}（SKIP 含 G15 以外的規則：{sorted(skipped)}）"
        return False, f"{out}（rc={rc}）{text[-200:]}"

    def facts(self, slug):
        f = {}
        g = self.W / "gate" / f"{slug}.md"
        if g.exists():
            t = g.read_text(encoding="utf-8")
            f.update(gate_facts(t))
        c = self.W / f"{slug}-check.md"
        if c.exists():
            m = COUNTS_RE.search(c.read_text(encoding="utf-8"))
            f["check"] = f"高{m.group(1)}中{m.group(2)}低{m.group(3)}" if m else "?"
        for k, fn in (("accept", "accept"), ("final", "final-acceptance")):
            v = self.led.dist(slug).get("verdict_" + k)
            f[k] = v or "?"
        try:
            rc, out = self.sh_real("ts", [self.py, "scripts/towns_status.py", self.county, "--json"])
            u = chain_run.towns_units(out).get(self.pid(slug))
            if u:
                f["images"], f["sources"] = u.get("images", "?"), u.get("sources", "?")
        except Exception:
            pass
        return f

    # ==================================================================== 階段
    def write_progress(self):
        L = [f"# PROGRESS（run_batch 自動產生；{now()}）\n", f"批 {self.n} {self.county}；fatal：{self.led.d.get('fatal') or '無'}\n",
             "| 區 | 狀態 | 階段 |", "|---|---|---|"]
        for s in self.slugs:
            d = self.led.dist(s)
            stg = "、".join(f"{k}:{v['state'][:4]}" for k, v in d.items() if isinstance(v, dict) and "state" in v)
            L.append(f"| {s} | {d['state']} | {stg} |")
        L.append("\n批級：" + "、".join(f"{k}:{v['state']}" for k, v in self.led.d["batch_stages"].items()))
        atomic_write(self.W / "PROGRESS.md", "\n".join(L) + "\n")

    def prep_tree(self):
        """假模式：開批時由 repo 複製暫存樹；真實模式什麼都不做。"""
        if not self.fake or (self.W / "tree").exists():
            return
        ign = shutil.ignore_patterns(".git", ".venv", "__pycache__", ".source-cache", ".drive-cache", "node_modules", "_workspace")

        def ignore(d, names):
            out = set(ign(d, names))
            if Path(d) == ROOT / "site" / "img":
                out |= {n for n in names if (Path(d) / n).is_dir()}
            return out
        shutil.copytree(ROOT, self.W / "tree", ignore=ignore)
        load_fb = None
        t = self.W / "tree"
        raw = self.cfgraw
        county = raw["county"]
        for s in raw["districts"]:
            pid = (raw.get("page_ids") or {}).get(s, f"{county}-{s}")
            for p in (t / "content" / county / f"{s}.md", t / "site" / "pages" / f"{pid}.html"):
                if p.exists():
                    p.unlink()
            hp = t / "scripts" / "hero-prompts.yaml"
            hp.write_text("".join(ln for ln in hp.read_text(encoding="utf-8").splitlines(True) if not ln.startswith(pid + ":")), encoding="utf-8")
        shutil.copytree(t, self.W / "tree-base", ignore=shutil.ignore_patterns("img"))
        if self.real_git and not (t / ".git").exists():       # 測試用：暫存樹內建真 git，走和正式模式同一條 commit／狀態／還原路徑
            for argv in (["git", "init", "-q", "-b", "main"], ["git", "config", "user.name", "rb-fake"], ["git", "config", "user.email", "rb-fake@example.invalid"],
                         ["git", "config", "commit.gpgsign", "false"], ["git", "config", "core.hooksPath", "/dev/null"], ["git", "add", "-A"],
                         ["git", "commit", "-q", "-m", "fake base"]):
                r = run_proc(argv, t, 300)
                if r.rc != 0:
                    raise Fatal(f"假模式 git 初始化失敗：{argv[:3]} {r.err[-200:]}")
            origin = self.W / "fake-origin.git"                # 測試用：本機 bare origin 替身（preflight 的 fetch／未推／落後檢查打這個，絕不碰真 origin）
            for argv in (["git", "init", "-q", "--bare", str(origin)], ["git", "remote", "add", "origin", str(origin)], ["git", "push", "-q", "origin", "main"],
                         ["git", "fetch", "-q", "origin"]):
                r = run_proc(argv, t, 120)
                if r.rc != 0:
                    raise Fatal(f"假模式 origin 替身建立失敗：{argv[:3]} {r.err[-200:]}")
            gs = self.beh().get("git_setup") or {}              # 測試用：{ahead: n 個未推 commit, behind: n 個 origin 獨有 commit, branch: 切到別的分支}
            for _ in range(int(gs.get("ahead") or 0)):
                run_proc(["git", "commit", "-q", "--allow-empty", "-m", "unpushed fake"], t, 60)
            for _ in range(int(gs.get("behind") or 0)):
                c = run_proc(["git", "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "origin only fake"], t, 60)
                run_proc(["git", "push", "-q", "origin", f"{c.out.strip().splitlines()[-1]}:refs/heads/main"], t, 60)
            if gs.get("branch"):
                run_proc(["git", "checkout", "-q", "-b", str(gs["branch"])], t, 60)
            seed = self.beh().get("exclude_seed")             # 測試用：預先放一段 .git/info/exclude（驗證移除區塊時不誤刪別人的行）
            if seed:
                (t / ".git" / "info").mkdir(parents=True, exist_ok=True)
                (t / ".git" / "info" / "exclude").write_text(seed, encoding="utf-8")
        del load_fb

    SHARED_BASE = ["scripts/hero-prompts.yaml", "scripts/source-titles.yaml", "scripts/search-golden.json", "site/img/manifest.json",
                   "site/data/pages-index.json", "site/data/search-index.json", "site/data/themes-index.json", "site/sitemap.xml"]

    def base_files(self):
        return self.SHARED_BASE + [f"docs/{self.county}-writing-plan.md", "docs/HANDOFF-towns-expansion.md",
                                   f"site/pages/{self.city_page_id}.html"]

    def git_sync_problems(self, own_ok=()):
        """二輪驗收中4：push-and-watch 會把「目前分支所有未推 commit」一起推上公開 origin，所以開工與續跑前都要確認三件事：
        目前分支＝main；git fetch 後 origin/main..main 沒有別人的未推 commit（own_ok＝本批自己的 commit sha，續跑時才允許）；main..origin/main 為 0（沒落後）。
        fetch 只更新遠端追蹤 ref，不寫 origin。回問題清單（空＝通過）。"""
        out = []
        rc, br = self.sh("git_branch", ["git", "rev-parse", "--abbrev-ref", "HEAD"], timeout=30)
        cur = (br.strip().splitlines() or [""])[-1]
        if rc != 0 or cur != "main":
            out.append(f"目前分支是 {cur or '（讀不到）'}、不是 main（push-and-watch 會把這個分支所有未推 commit 一起推上公開 origin）")
        rc, o = self.sh("git_fetch", ["git", "fetch", "--quiet", "origin"], timeout=180)
        if rc != 0:
            out.append(f"git fetch origin 失敗（無法確認有沒有未推或落後）：{o[-120:]}")
            return out
        sha = re.compile(r"^[0-9a-f]{40}$", re.M)
        rc, ahead = self.sh("git_ahead", ["git", "rev-list", "origin/main..main"], timeout=60)
        mine = {x for x in own_ok if x}
        extra = [c for c in sha.findall(ahead) if c not in mine]
        if rc != 0:
            out.append("讀不出 origin/main..main")
        elif extra:
            out.append(f"origin/main..main 有 {len(extra)} 個不是本批的未推 commit（{[c[:8] for c in extra[:3]]}）：先處理掉才開工，否則 push 會一起推上公開站")
        rc, behind = self.sh("git_behind", ["git", "rev-list", "main..origin/main"], timeout=60)
        if rc != 0:
            out.append("讀不出 main..origin/main")
        elif sha.findall(behind):
            out.append(f"落後 origin/main {len(sha.findall(behind))} 個 commit：先 pull／處理再開工")
        return out

    def own_commits(self):
        return [self.led.d.get("head1"), self.led.d.get("head2")]

    def verify_tree(self):
        """還原／收樹的安全閘：樹必須就是這批該動的獨立 git 工作樹（toplevel 等於 tree）；假模式的暫存樹不能是 repo 本身。通過才設 tree_ok。"""
        if self.git:
            rc, out = self.sh("git_top", ["git", "rev-parse", "--show-toplevel"], timeout=30)
            top = os.path.realpath(out.strip().splitlines()[-1]) if rc == 0 and out.strip() else ""
            if top != os.path.realpath(self.tree) or (self.fake and os.path.realpath(self.tree) == os.path.realpath(ROOT)):
                return False, f"樹 {self.tree} 不是這批該動的獨立 git 工作樹（toplevel={top!r}）：不開跑、不動任何檔"
        elif not (self.fake and os.path.realpath(self.tree) != os.path.realpath(ROOT)):
            return False, "假模式的暫存樹不能是 repo 本身"
        self.tree_ok = True
        return True, "ok"

    def s_preflight(self):
        """每次開跑（含續跑）都重跑，結果不記成終態（修好環境後同一條指令就能過）。成功才有副作用：存基準、記腳本雜湊、放回上次收起來的檔。"""
        problems = []
        ok, why = self.verify_tree()
        if not ok:
            return False, why
        pf = self.ovr("preflight_script", None if self.fake else str(Path.home() / "MyWork/_scripts/dispatch-preflight.sh"))
        if pf:
            rc, out = self.sh("preflight_sh", ["bash", pf, str(self.tree)], timeout=300)
            if rc != 0:
                problems.append(f"dispatch-preflight rc={rc}：{out[-200:]}")
        if self.git:
            problems += self.git_sync_problems(self.own_commits() if self.led.stage(None, "commit")["state"] == DONE else ())
            dirty = self.changed_files()
            if any(not r.get("ended") for r in self.led.d["runs"][:-1]):      # 上次沒收樹就中斷（SIGKILL、斷電）：本批在製品算自己的，別人的改動才擋
                dirty = [x for x in dirty if x not in self.owned_paths()]
            if dirty:
                problems.append(f"git 不乾淨（{len(dirty)} 項；先 commit 或整理）：{dirty[:3]}")
        rc, out = self.sh("towns_status", [self.py, "scripts/towns_status.py", self.county, "--json"], timeout=300)
        try:
            done = sum(1 for u in chain_run.towns_units(out).values() if u.get("done"))
        except Exception:
            done = None
        if done != self.B.done_before:
            problems.append(f"towns_status 完成數 {done} ≠ 本批之前已上線區數 {self.B.done_before}（batch.yaml done_batches 或 repo 狀態不符）")
        groups = {int(x["batch"]): list(x.get("districts") or []) for x in (self.cfgraw.get("done_batches") or [])}
        groups[int(self.n)] = list(self.slugs)
        groups.update({int(x["batch"]): list(x.get("districts") or []) for x in (self.cfgraw.get("pending_batches") or [])})
        plan = self.tree / self.plan_rel()
        try:
            pg, parsed = check_plan_grouping(plan.read_text(encoding="utf-8"), groups, self.B.name) if plan.exists() else ([], False)
        except Exception as e:
            pg, parsed = [f"比對時出錯 {type(e).__name__}: {e}"], True
        if not parsed:
            self.led.note("preflight：計畫書 §3 分批表解析不出來，略過「分批對得上計畫」檢查")
        problems += [f"done_batches／分批對不上計畫書 §3：{x}" for x in pg]
        if problems:
            return False, "；".join(problems)
        if not self.led.d.get("base_taken"):                  # 共用檔基準只在第一次開跑存（續跑時樹上有本批在製品，不能再存）
            for rel in self.base_files():
                src = self.tree / rel
                if src.exists():
                    dst = self.W / "base" / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
            self.led.d["head0"] = self.head()
            self.led.d["base_taken"] = True
        sigs = self.script_sigs()
        shutil.rmtree(self.W / "base-scripts", ignore_errors=True)
        for k in sigs:
            (self.W / "base-scripts" / k).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.tree / k, self.W / "base-scripts" / k)
        self.led.d["script_hashes"] = sigs
        self.led.save()
        if self.args.make_exclude:
            self.set_exclude(True)
        self.unstash()
        self.seal_all()
        self.plan_sync()
        self.tree_owned = True
        return True, "preflight OK"

    def run_preflight(self):
        """不走 stage()：不記終態、不跳過，每次都重跑。"""
        self.event(None, "preflight", "start")
        try:
            ok, info = self.s_preflight()
        except (BatchAbort, Interrupted):
            raise
        except Exception as e:
            ok, info = False, f"程式例外 {type(e).__name__}: {e}"
        self.led.update(None, "preflight", state=DONE if ok else NR, ended=now(), error=None if ok else str(info)[:600])
        self.event(None, "preflight", "done" if ok else "needs_review")
        self.log(f"{'batch':<9}{'preflight':<12}{'DONE' if ok else 'NEEDS_REVIEW  ' + str(info)[:200]}")
        return ok, info

    def s_selftest(self):
        failed = []
        for name in (self.cfgraw.get("selftest_scripts") if self.cfgraw.get("selftest_scripts") is not None else SELFTEST_SCRIPTS):
            if name == "chain_run" or name == "run_batch":
                argv = [self.py, f"scripts/{name}.py", "--selftest"]
            else:
                argv = [self.py, f"scripts/{name}.py", "--selftest"]
            rc, out = self.sh("selftest", argv, timeout=900)
            if rc != 0:
                failed.append(name)
                (self.W / "selftest.md").open("a", encoding="utf-8").write(f"## {name} FAIL rc={rc}\n{out[-1500:]}\n")
        self.led.d["selftest_failed"] = failed
        self.led.save()
        atomic_write(self.W / "selftest.md", (self.W / "selftest.md").read_text(encoding="utf-8") if (self.W / "selftest.md").exists() else "")
        if failed:
            self.led.review(f"selftest 失敗的零件腳本：{failed}（本批範本走附錄 Z 手查；不停）")
        return True, f"selftest 失敗 {failed}" if failed else "OK"

    # ---- brief 填槽通用 ----------------------------------------------------
    def fill(self, template, slug=None):
        # run_batch 自己擁有派工單：續跑／--retry-nr 重填時，就地補過【填】的舊單要能覆寫，否則 fill_brief 拒寫（exit 4）卡住階段。
        argv = [self.py, "scripts/fill_brief.py", "--batch", str(self.bpath), "--template", template, "--force"]
        if slug:
            argv += ["--slug", slug]
        return self.sh("fill_brief", argv, timeout=300, slug=slug)

    def lint(self, scope, files, out):
        argv = [self.py, "scripts/brief_lint.py", "--batch", str(self.bpath), "--scope", scope, "--briefs"] + [str(f) for f in files] + ["--out", str(out)]
        return self.sh("brief_lint", argv, timeout=300)

    def brief_path(self, template, slug=None):
        names = {"prep-common": f"{self.cc}-b{self.n}-prep-common.md", "accept-common": f"{self.cc}-b{self.n}-accept-common.md",
                 "final-acceptance": f"{self.cc}-b{self.n}-final-acceptance.md", "district-common": f"{self.cc}-b{self.n}-common-{slug}.md",
                 "district-writer": f"{self.cc}-b{self.n}-{slug}.md", "district-check": f"{self.cc}-b{self.n}-check-{slug}.md"}
        return self.W / "briefs" / names[template]

    def todos(self, templates, slug=None):
        out = []
        for t in templates:
            p = self.W / "fill" / (f"{t}-{slug}.todo.yaml" if slug else f"{t}.todo.yaml")
            if p.exists():
                out.append(str(p))
        return out

    def residue(self, briefs):
        """派工單裡殘留的「【填」行（含 fill_brief 不處理的裸【填】儲存格）。"""
        out = []
        for b in briefs:
            if Path(b).exists():
                out += [f"{Path(b).name}:{i}｜{ln.strip()[:100]}" for i, ln in enumerate(Path(b).read_text(encoding="utf-8").splitlines(), 1) if "【填" in ln]
        return out

    def slot_stage(self, slug, sname, mkey, templates, scope, task):
        """fill_brief（機械）→ 有未填槽才叫模型寫 slots yaml → 重跑 fill_brief 到 rc 0
        → 若還有裸【填】（fill_brief 不處理、brief_lint 會擋）再叫模型就地改派工單 → brief_lint 無 FAIL。
        注意 fill_brief 每次重跑都會從範本重寫派工單，所以裸【填】的就地修改是最後一步、之後不再重填。"""
        briefs = [self.brief_path(t, slug) for t in templates]
        lint_out = self.W / "gate" / f"lint-{slug or sname}.md"
        lint_out.parent.mkdir(exist_ok=True)

        def run_fill():
            if slug:
                return self.fill("district", slug)
            rcs = [self.fill(t) for t in templates]
            return (max(r[0] for r in rcs), "\n".join(r[1][-300:] for r in rcs))

        lint_rc = [None]

        def lint_gate():
            rc, out = self.lint(scope, briefs, lint_out)
            lint_rc[0] = rc
            if rc not in (0, 3):
                return False, f"brief_lint FAIL（{lint_out}）：{out[-300:]}", []
            return True, f"lint {lint_out}", [str(b) for b in briefs]

        def yaml_gate():
            rc, out = run_fill()
            if rc != 0:
                return False, f"fill_brief rc={rc}（未填槽或槽名對不上；todo＝{self.todos(templates, slug)}）：{out[-400:]}", []
            return True, "fill_brief rc=0", [str(b) for b in briefs]

        rc, out = run_fill()
        if rc not in (0, 3):
            return False, f"fill_brief rc={rc}：{out[-300:]}"
        if rc == 3:
            todos = self.todos(templates, slug)

            def prompt(i, prev):
                p = (f"任務：{task}\n待填槽骨架（把 null 換成字串，鍵不可改）：\n" + "\n".join(f"- {t}" for t in todos) +
                     f"\n輸出：把補完的 yaml 存到 {self.W}/slots/<骨架檔名去掉 .todo>.yaml（例：fill/district-common-{slug or 'x'}.todo.yaml → slots/district-common-{slug or 'x'}.yaml）。"
                     "值全是自己查證或讀檔得到的內容；槽值不得含「【填」。空字串＝刪槽，\"<<DELETE_LINE>>\"＝整行刪（範本寫「沒有就刪此列／此行」處）。"
                     f"\n讀這些輸入：{self.slot_inputs(slug)}" + self.budget_text(templates, slug))
                if prev:
                    p += f"\n\n上一輪沒過：{prev}\n請只修有問題的槽，重寫對應 slots yaml。"
                return p
            ok, d, o = self.model_loop(slug, sname, mkey, prompt, yaml_gate, extra={"todos": todos})
            if not ok:
                return False, d
        res = self.residue(briefs)
        if res:
            def prompt2(i, prev):
                p = (f"任務：{task}\n派工單 {', '.join(str(b) for b in briefs)} 裡還有 fill_brief 無法處理的裸「【填】」儲存格（表格欄或條目；不是「【填：…】」槽）。"
                     "用 Edit 就地改這些檔，把每個「【填】」換成實際內容（依據讀檔所得；沒有就寫「無」並說明，不留「【填」二字）。殘留如下：\n" + "\n".join(res[:60]) +
                     f"\n讀這些輸入：{self.slot_inputs(slug)}" + self.budget_text(templates, slug) +
                     "\n每格一句、能短就短（來源只給出處與關鍵字）；改完用 `wc -c <派工單絕對路徑>` 量一次，超過上限就把自己填的再壓短。")
                return p + (f"\n\n上一輪沒過：{prev}" if prev else "")

            def residue_gate():
                r = self.residue(briefs)
                if r:
                    return False, f"派工單仍有 {len(r)} 處「【填」：{r[0]}", []
                return lint_gate()
            ok, d, o = self.model_loop(slug, sname + "_bare", mkey, prompt2, residue_gate, extra={"briefs": [str(b) for b in briefs]})
            self.led.update(slug, sname + "_bare", state=DONE if ok else NR)
            if ok or lint_rc[0] != 1 or self.residue(briefs):
                return ok, d
            return self.lint_refill(slug, sname, mkey, templates, briefs, task, lint_gate, lint_out)
        ok, d, o = lint_gate()
        if ok or lint_rc[0] != 1:     # rc 1＝lint 有 FAIL；其他（工具壞掉）不叫模型
            return ok, d
        return self.lint_refill(slug, sname, mkey, templates, briefs, task, lint_gate, lint_out)

    def lint_refill(self, slug, sname, mkey, templates, briefs, task, lint_gate, lint_out):
        """brief_lint 沒過（含體積超限）→ 把 lint 輸出餵回模型就地修一輪（只一輪）；還不過才回 False（呼叫端標 NEEDS_REVIEW）。"""
        def prompt(i, prev):
            txt = Path(lint_out).read_text(encoding="utf-8") if Path(lint_out).exists() else ""
            fails = [ln for ln in txt.splitlines() if ln.strip()][:80]
            return (f"任務：{task}\n派工單 {', '.join(str(b) for b in briefs)} 沒過 brief_lint。lint 輸出如下（FAIL 項必修；REVIEW 項只在確實是殘留時修）：\n" +
                    "\n".join(fails)[:6000] + self.budget_text(templates, slug) +
                    "\n用 Edit 就地改這些派工單，只動你填的內容（縮短過長的槽值、改掉命中行）；範本本身的驗證、品質、禁止類規則句一條都不准刪；"
                    "超過體積就把你自己填的內容壓短，不得刪範本規則。" + self.over_text(templates, slug) +
                    "改完用 `wc -c <派工單絕對路徑>` 自己量，低於上限才結束（lint 閘會再量一次）。")
        ok, d, o = self.model_loop(slug, sname + "_lint", mkey, prompt, lint_gate, rounds=2, extra={"briefs": [str(b) for b in briefs]})
        self.led.update(slug, sname + "_lint", state=DONE if ok else NR)
        return ok, d

    ROLE_OF = {"district-common": "common", "district-writer": "writer", "district-check": "check"}

    def size_limits(self):
        """brief_lint 的體積上限（位元組）。與 brief_lint 同源（SIZE_KB＋batch.yaml lint.size_kb／kb）。"""
        base = {"common": 55, "writer": 30, "check": 28}
        try:
            sys.path.insert(0, str(HERE.parent))
            import brief_lint as bl
            base = dict(bl.SIZE_KB)
        except Exception:
            pass
        cfg = (yaml.safe_load(self.bpath.read_text(encoding="utf-8")) or {}).get("lint") or {}
        base.update(cfg.get("size_kb") or {})
        kb = int(cfg.get("kb") or 1000)
        return {k: int(v) * kb for k, v in base.items()}

    def over_text(self, templates, slug):
        """超過體積上限的派工單：講明現在幾 bytes、至少要減多少（多留 500 餘裕；中文一字 3 bytes）。沒有超的回空字串。"""
        lim, rows = self.size_limits(), []
        for t in templates:
            role, p = self.ROLE_OF.get(t), self.brief_path(t, slug)
            if role and p.exists() and len(p.read_bytes()) > lim[role]:
                n = len(p.read_bytes())
                rows.append(f"{p} 現在 {n:,} bytes、上限 {lim[role]:,}：至少減 {n - lim[role] + 500:,} bytes（約 {(n - lim[role] + 500) // 3 + 1:,} 個中文字）")
        return ("體積超限：" + "；".join(rows) + "。") if rows else ""

    def budget_text(self, templates, slug):
        """填槽 prompt 的體積預算：每份派工單的上限、機械槽填完後已用、剩餘。只列有上限的區單。"""
        lim, rows = self.size_limits(), []
        for t in templates:
            role = self.ROLE_OF.get(t)
            p = self.brief_path(t, slug)
            if role and p.exists():
                used = len(p.read_bytes())
                rows.append(f"- {p.name}：上限 {lim[role]:,}；目前已用 {used:,}（機械槽填完、含未填槽的標籤字）；剩 {lim[role] - used:,}")
        if not rows:
            return ""
        return ("\n體積預算（位元組；超過 brief_lint 會擋）：\n" + "\n".join(rows) +
                "\n該份派工單所有判斷槽的值合計不得超過「剩」；一槽寫一兩句，引文與來源只給出處與關鍵字，不抄全文；"
                "不得為了壓體積而省掉查證或驗證要求。")

    def slot_inputs(self, slug):
        if not slug:
            return f"{self.W}/briefs/、城市計畫 docs/{self.county}-writing-plan.md、docs/HANDOFF-towns-expansion.md、{self.W}/redteam/"
        return (f"{self.W}/packs/slots-{slug}.md（讀本）、{self.W}/redteam/{slug}.md（紅隊報告）、{self.led.stage(slug, 'collect').get('outputs')}（collect）、"
                f"{self.W}/xref/{slug}/xref.md")

    # ---- 階段 2：批級單 ----------------------------------------------------
    def s_brief_batch(self):
        return self.slot_stage(None, "brief_batch", "brief_batch", ["prep-common"], "given",
                               "填批級派工單 prep-common 的判斷槽（只寫 slots yaml，不改範本、不寫別的檔）。依據城市計畫與 HANDOFF，不編造。")

    # ---- 階段 3：collect＋xref＋packs（程式）-------------------------------
    def s_collect(self, slug):
        name = self.B.name(slug)
        out = self.W / "collect"
        rc, text = self.sh("collect", [self.py, "scripts/geo_collect.py", "--county", self.county, "--slug", slug, "--name", name,
                                      "--stage", "prep", "--out", str(out),
                                      "--commons-wait-single", str(COMMONS_FIRST_PASS_WAIT[0]), "--commons-wait-total", str(COMMONS_FIRST_PASS_WAIT[1])],
                           timeout=3000, slug=slug)
        outdir = parse_collect_outdir(text)   # geo_collect 實印「OUTDIR: <路徑>」（批 6 首跑兩區因只認 = 而 NR）
        if rc not in (0, 10) or not outdir:
            return False, f"geo_collect rc={rc}（0=OK、10=PARTIAL 才算）：{text[-200:]}"
        rc2, t2, xd = self.xref(slug)
        if rc2 not in (0, 3):
            return False, f"site_xref rc={rc2}：{t2[-200:]}"
        self.led.update(slug, "collect", outputs=[outdir, str(xd)], gate_result=f"geo_collect rc={rc}、site_xref rc={rc2}", commons=parse_collect_commons(text))
        return True, "ok"

    def commons_status(self, slug):
        """這區 prep 的 Commons 狀態：台帳 collect.commons；舊台帳沒有就讀 prep 夾的 run.json；都沒有回 None（當不明、不補）。"""
        st = self.led.stage(slug, "collect")
        if st.get("commons"):
            return st["commons"]
        try:
            rj = json.loads((Path(st["outputs"][0]) / "run.json").read_text(encoding="utf-8"))
            return (rj.get("statuses") or {}).get("commons")
        except Exception:
            return None

    def commons_backfill(self, slug):
        """寫作前（用到 Commons 候選的第一個階段：寫手讀 commons.tsv／contact-*.jpg 挑圖）：這區的 Commons 還是 FAIL／PARTIAL 就自動補抓一次——
        geo_collect --only commons,contact --into <prep 夾>：沿用已抓到的縮圖、只補缺的，遵守 429 冷卻（單次≤900、累計≤1800 秒）、有改善才換進 prep 夾。
        次數有上限（COMMONS_BACKFILL_MAX，記在台帳）。補不到：不繞道、不換來源，在台帳 review 記「影像候選不足」（會進 SUMMARY「需要 David 看」），
        寫作照一般規則走。這一步任何結果都不擋寫作、不讓階段失敗。"""
        try:
            outs = self.led.stage(slug, "collect").get("outputs") or []
            cs = self.commons_status(slug)
            if not outs or cs in (None, "OK", "SKIP") or slug in self.bf_done:
                return
            self.bf_done.add(slug)
            bf = self.led.dist(slug).setdefault("commons_backfill", {"attempts": 0})
            if bf["attempts"] >= COMMONS_BACKFILL_MAX:
                self.led.review(f"【影像候選不足】{slug}：Commons 補抓已達上限 {COMMONS_BACKFILL_MAX} 次、目前仍是 {cs}（{outs[0]}/commons.tsv 為準）；不繞道、不換來源，圖不夠的由人決定")
                return
            bf["attempts"] += 1
            self.led.save()
            argv = [self.py, "scripts/geo_collect.py", "--county", self.county, "--slug", slug, "--name", self.B.name(slug), "--stage", "prep",
                    "--only", "commons,contact", "--into", outs[0], "--deadline", str(COMMONS_BACKFILL_DEADLINE_S),
                    "--commons-wait-single", str(COMMONS_BACKFILL_WAIT[0]), "--commons-wait-total", str(COMMONS_BACKFILL_WAIT[1])]
            self.log(f"  commons 補抓 {slug}（{cs}→？，第 {bf['attempts']}/{COMMONS_BACKFILL_MAX} 次）")
            rc, text = self.sh("collect_commons", argv, timeout=COMMONS_BACKFILL_TIMEOUT_S, slug=slug)
            new = parse_collect_commons(text) or "FAIL"
            n = parse_commons_usable(text)
            bf["last"] = {"t": now(), "rc": rc, "from": cs, "status": new, "usable": n}
            self.event(slug, "write", "commons_backfill", status=new, rc=rc, attempt=bf["attempts"])
            if new == "OK":
                self.led.update(slug, "collect", commons="OK")
                with self.led.lock:
                    self.led.d["review"] = [r for r in self.led.d.get("review", []) if not r.startswith(f"【影像候選不足】{slug}：")]
                self.led.note(f"{slug}：Commons 補抓成功（{cs}→OK，可用 {n} 張）")
            else:
                self.led.update(slug, "collect", commons=new)
                self.led.review(f"【影像候選不足】{slug}：Commons 補抓 {bf['attempts']}/{COMMONS_BACKFILL_MAX} 次後仍是 {new}（可用 {n if n is not None else '?'} 張；"
                                f"{outs[0]}/SUMMARY.md 第 5 號行、commons.tsv 為準）；不繞道、不換來源，寫作照一般規則處理，圖不夠的由人決定。"
                                f"之後要再補：geo_collect.py --only commons,contact --into {outs[0]}（見 BATCH-RUNBOOK〈Commons 429〉）")
            self.led.save()
        except Exception as e:                                   # 補抓是加分項：它自己出事不能拖垮寫作
            self.led.note(f"{slug}：Commons 補抓例外（已略過）{type(e).__name__}: {e}")

    def xref(self, slug):
        """站內交叉比對包（site_xref）。紅隊前跑一次（頁還沒寫）；查核、驗收、最後驗收前各重跑（頁已寫好，撞名與他頁互指要看當下的頁）。"""
        x = self.cfgraw.get("xref", {}).get(slug, {})
        xd = self.W / "xref" / slug
        argv = [self.py, "scripts/site_xref.py", "--county", self.county, "--slug", slug, "--name", self.B.name(slug), "--out", str(xd)]
        for k in ("aliases", "terms", "homonyms"):
            if x.get(k):
                argv += [f"--{k}", str(x[k])]
        rc2, t2 = self.sh("site_xref", argv, timeout=600, slug=slug)
        return rc2, t2, xd

    def refresh_xref(self, slugs):
        for sl in slugs:
            rc, t, _ = self.xref(sl)
            if rc not in (0, 3):                       # 工具壞掉不擋流程：舊包留著，模型走手動備援，並在台帳記一筆
                self.led.note(f"{sl}：站內交叉比對包重跑失敗 rc={rc}（沿用紅隊前的舊包）：{t[-120:]}")

    def pack(self, stage, slug, rel=None):
        out = self.W / "packs" / f"{stage}-{slug}.md"
        argv = [self.py, "scripts/spec_pack.py", "--stage", stage, "--county", self.county, "--slug", slug, "--name", self.B.name(slug),
                "--batch", str(self.n), "--briefs", str(self.W / "briefs"), "--city-code", self.cc, "--out", str(out)]
        rc, text = self.sh("spec_pack", argv, timeout=600, slug=slug)
        if rc not in (0, 3):
            raise RuntimeError(f"spec_pack {stage} rc={rc}：{text[-200:]}")
        return out

    def collect_dir(self, slug):
        o = self.led.stage(slug, "collect").get("outputs") or ["?"]
        return o[0]

    def collect_hint(self, slug, stage):
        """給模型階段（writer／check／fresh／final）自己跑的 geo_collect 指令。這幾關不重抓 Commons 候選（--skip commons,contact）：
        候選清單不是要獨立覆核的事實，每關每區重抓一輪（約 34 次請求）正是批 6 首跑撞 429 的主因之一；候選以 prep 夾為準，
        頁面實際用到的圖仍由各關照範本自己打 Commons API 對授權。"""
        return (f".venv/bin/python3 scripts/geo_collect.py --county {self.county} --slug {slug} --name {self.B.name(slug)} --stage {stage} "
                f"--out {self.W}/collect --skip commons,contact"
                f"（各關自己跑一次、不讀前一關的快取；對 BOCH 明細抽 ≥3 筆、人口抽 1 列，自己用 curl 開原始檔對原文。"
                f"--skip commons,contact＝這一關不重抓圖片候選，照打不要拿掉：圖片候選與拼版以 prep 夾 {self.collect_dir(slug)} 的 commons.tsv、contact-*.jpg 為準"
                f"（run_batch 在寫作前已補齊）；頁面實際用到的圖，授權與 200 仍照派工單自己對）")

    # ---- 階段 4：紅隊 ------------------------------------------------------
    def s_redteam(self, slug):
        rep = self.W / "redteam" / f"{slug}.md"
        pp = self.W / "redteam" / f"plan-patch-{slug}.yaml"

        def gate():
            if not rep.exists() or rep.stat().st_size < 80:
                return False, f"紅隊報告缺或太短：{rep}", []
            t = rep.read_text(encoding="utf-8")
            if "R 清單" not in t and "R清單" not in t:
                return False, "報告缺「R 清單」節", []
            rl = [ln for ln in t.splitlines() if re.match(r"\s*[-*]?\s*R\d+", ln)]
            bad = [ln for ln in rl if not re.search(r"【(寫作前改|上線時回填|不處理)】", ln)]
            if bad:
                return False, f"R 清單有 {len(bad)} 條沒標籤（【寫作前改】／【上線時回填】／【不處理】）：{bad[0][:80]}", []
            if not pp.exists():
                return False, f"缺 {pp}（沒有要改的也要寫 `items: []`）", []
            try:
                d = yaml.safe_load(pp.read_text(encoding="utf-8")) or {}
                if not isinstance(d.get("items"), list):
                    raise ValueError("缺 items 清單")
            except Exception as e:
                return False, f"plan-patch yaml 不合法：{e}", []
            return True, "報告與 plan-patch 合格", [str(rep), str(pp)]

        def prompt(i, prev):
            p = (f"任務：「{self.B.name(slug)}」寫作前紅隊。讀本＝{self.W}/packs/redteam-{slug}.md；一手資料 collect＝{self.collect_dir(slug)}；站內交叉比對 {self.W}/xref/{slug}/xref.md；"
                 f"批級單 {self.brief_path('prep-common')}。判讀計畫對本區的主張是否有一手證據、哪些要改。\n"
                 f"輸出1：{rep}。必備：## §1 結論；## R 清單（每條一行，行首 `R<n>`，並標 【寫作前改】或【上線時回填】或【不處理】，附來源）。\n"
                 f"輸出2：{pp}，格式 `items:` 清單，每條 id/scope（district:{slug} 或 batch）/anchor（計畫裡逐字唯一的原句）/replacement/reason/source；"
                 "只列【寫作前改】的條；沒有就寫 `items: []`。")
            return p + (f"\n\n上一輪沒過閘：{prev}\n已產出的檔照原樣保留、只補缺處。" if prev else "")
        ok, d, o = self.model_loop(slug, "redteam", "redteam", prompt, gate, prep=lambda: self.pack("redteam", slug))
        return ok, d

    # ---- 階段 5：計畫回改 --------------------------------------------------
    def s_patch(self, slug):
        plan = self.tree / "docs" / f"{self.county}-writing-plan.md"
        pp = self.W / "redteam" / f"plan-patch-{slug}.yaml"
        with self.plan_lock:
            argv = [self.py, "scripts/plan_patch.py", "--plan", str(plan), "--patch", str(pp), "--ledger", str(self.W / "ledger.json"),
                    "--lenient", "--report", str(self.W / "redteam" / f"patch-report-{slug}.yaml")]
            rc, out = self.sh("plan_patch", argv, timeout=300, slug=slug)
            self.plan_sync()
        if rc not in (0, 3):
            return False, f"plan_patch rc={rc}：{out[-300:]}"
        if rc == 3:
            self.led.review(f"plan-patch（{slug}）有條目未套用（HELD／略過）：見 {self.W}/redteam/patch-report-{slug}.yaml")
        return True, f"plan_patch rc={rc}"

    # ---- 階段 6：填槽（三份區單）-------------------------------------------
    def s_slots(self, slug):
        def prep():
            self.pack("slots", slug)
        prep()
        return self.slot_stage(slug, "slots", "slots", ["district-common", "district-writer", "district-check"], f"district:{slug}",
                               f"填「{self.B.name(slug)}」三份區派工單（district-common／writer／check）的判斷槽；口徑以紅隊報告＞計畫、§4-B 定稿＞計畫表格列。")

    # ---- 階段 7：寫作 ------------------------------------------------------
    def s_write(self, slug):
        self.commons_backfill(slug)            # 寫手要讀 prep 的 commons.tsv／contact-*.jpg 挑圖：先把 Commons 補齊（或記下不足）
        page = self.tree / "content" / self.county / f"{slug}.md"
        fm, rep = self.W / f"{slug}-factmap.txt", self.W / f"{slug}-writer-report.md"
        gate_out = self.W / "gate" / f"{slug}.md"

        def gate():
            miss = [str(p) for p in (page, fm, rep) if not p.exists()]
            if miss:
                return False, f"缺輸出檔：{miss}", []
            ok, d = self.page_gate(slug, gate_out)
            return ok, d, [str(page), str(fm), str(rep)] if ok else []

        def prompt(i, prev):
            if i == 0:
                return (f"任務：寫「{self.B.name(slug)}」頁。先完整讀 {self.W}/packs/writer-{slug}.md（讀本）與三份區單 {self.brief_path('district-common', slug)}、"
                        f"{self.brief_path('district-writer', slug)}。一手資料：{self.collect_hint(slug, 'writer')}（先前 prep 的 {self.collect_dir(slug)} 只當參考）。\n"
                        f"輸出：{page}（母本）、{fm}（fact_gate 對照表）、{rep}（寫作回報，含規則衝突清單與自擬處）。\n"
                        f"完成前自己跑 .venv/bin/python3 scripts/page_gate.py --county {self.county} --slug {slug} --work {self.W} --out {self.W}/gate/{slug}-self.md，FAIL 的修到過。")
            return (f"任務：修正「{self.B.name(slug)}」頁（第 {i} 輪修正）。收稿閘結果：{prev}（先讀它）。現有輸出：{[str(p) for p in (page, fm, rep) if p.exists()]}；"
                    f"缺的檔先補。只改閘列出的問題，改完重跑 page_gate 到 FAIL＝0，並重抽重填 factmap 編號。讀本 {self.W}/packs/writer-{slug}.md。")
        ok, d, o = self.model_loop(slug, "write", "write", prompt, gate, rounds=2, prep=lambda: self.pack("writer", slug))
        return ok, d

    # ---- 階段 8：查核 ------------------------------------------------------
    def s_check(self, slug):
        rep = self.W / f"{slug}-check.md"

        def gate():
            if not rep.exists():
                return False, f"缺 {rep}", []
            if not COUNTS_RE.search(rep.read_text(encoding="utf-8")):
                return False, "報告缺可解析的計數行（`COUNTS: 高=<n> 中=<n> 低=<n>`）", []
            return True, "報告合格", [str(rep)]

        def prompt(i, prev):
            p = (f"任務：查核「{self.B.name(slug)}」頁（只查、不改頁）。讀本 {self.W}/packs/check-{slug}.md、查核單 {self.brief_path('district-check', slug)}、"
                 f"頁 {self.tree}/content/{self.county}/{slug}.md、factmap {self.W}/{slug}-factmap.txt、寫作回報 {self.W}/{slug}-writer-report.md；收稿閘 {self.W}/gate/{slug}.md。"
                 f"一手資料：{self.collect_hint(slug, 'check')}。\n輸出：{rep}，逐條列問題（高／中／低）與修法；**報告裡必須有一行** `COUNTS: 高=<n> 中=<n> 低=<n>`。")
            return p + (f"\n\n上一輪沒過：{prev}；已寫的內容保留，補缺。" if prev else "")
        def prep():
            self.refresh_xref([slug])
            self.pack("check", slug)
        ok, d, o = self.model_loop(slug, "check", "check", prompt, gate, prep=prep)
        return ok, d

    # ---- 階段 9：修正裁決 --------------------------------------------------
    def s_fix(self, slug, key="fix", reason_file=None, nogo_note=None):
        rep, fixes = self.W / f"{slug}-check.md", self.W / (f"{slug}-fixes.md" if key == "fix" else f"{slug}-fixes-{key}.md")
        if key == "fix":
            m = COUNTS_RE.search(rep.read_text(encoding="utf-8")) if rep.exists() else None
            if m and sum(int(x) for x in m.groups()) == 0:
                fixes.write_text(f"# {slug} fixes\n查核高中低皆 0，無需修正（run_batch 自動記）。\n", encoding="utf-8")
                return True, "查核 0 問題，略過模型"

        def gate():
            if not fixes.exists():
                return False, f"缺 {fixes}", []
            ok, d = self.page_gate(slug)
            return ok, d, [str(fixes)] if ok else []

        def prompt(i, prev):
            src = f"查核報告 {rep}" if key == "fix" else f"驗收報告 {reason_file}（只修 {slug} 的 NO-GO 條，定點修）"
            p = (f"任務：「{self.B.name(slug)}」{'修正裁決' if key == 'fix' else '驗收 NO-GO 定點修'}。{src}；頁 {self.tree}/content/{self.county}/{slug}.md；factmap {self.W}/{slug}-factmap.txt。"
                 f"照高／中／低逐條裁決（規則衝突時：§4-B 定稿＞計畫表格列；紅隊報告＞計畫；裁不了的寫進 fixes 的「裁不了」節），改頁，重抽重填 factmap，"
                 f"記到 {fixes}（改了哪幾行、為什麼、裁不了的規則衝突），並跑 .venv/bin/python3 scripts/page_gate.py --county {self.county} --slug {slug} --work {self.W} --out {self.W}/gate/{slug}.md 到 FAIL＝0。")
            return p + (f"\n\n上一輪沒過：{prev}" if prev else "")
        ok, d, o = self.model_loop(slug, key, "fix", prompt, gate)
        return ok, d

    # ---- 階段 10／12：驗收迴圈 ---------------------------------------------
    def verdicts(self, f: Path, slugs):
        if not f.exists():
            return None
        v = {m.group(1): m.group(2) for m in VERDICT_RE.finditer(f.read_text(encoding="utf-8"))}
        return v if all(s in v for s in slugs) else None

    def verify_loop(self, kind):
        mkey, base = ("accept", "accept") if kind == "accept" else ("final", "final")
        fname = (lambda r: "accept" if r == 0 else f"accept-r{r}") if kind == "accept" else (lambda r: "final-acceptance" if r == 0 else f"final-acceptance-r{r}")
        for r in range(3):
            act = self.active()
            if not act:
                return
            key = f"{base}_r{r}"
            rep = self.W / f"{fname(r)}.md"
            todo = act if r == 0 else [s for s in act if self.led.dist(s).get("nogo_" + kind)]

            def fn(todo=todo, rep=rep, r=r):
                def gate():
                    v = self.verdicts(rep, todo)
                    if v is None:
                        return False, f"{rep} 缺或沒有每區的 `VERDICT <slug>: GO|NO-GO` 行（需涵蓋 {todo}）", []
                    if kind == "final" and r == 0 and not re.search(r"^#+\s*C\b", rep.read_text(encoding="utf-8"), re.M):
                        return False, f"{rep} 缺 `## C` 節（給下一批的教訓）", []
                    return True, f"verdicts {v}", [str(rep)]

                def prompt(i, prev):
                    first = r == 0
                    if kind == "accept":
                        p = (f"任務：fresh 驗收（本批一次驗 {todo}）。先讀 {self.brief_path('accept-common')} 與各區讀本 {', '.join(f'{self.W}/packs/fresh-{sl}.md' for sl in todo)}（站內交叉比對 {self.W}/xref/<slug>/xref.md 已用當下頁面重跑）；每區頁、factmap、查核報告 {self.W}/<slug>-check.md、"
                             f"修正記錄 {self.W}/<slug>-fixes*.md；一手資料每區自己跑一次 geo_collect --stage fresh：\n" +
                             "\n".join(f"  {sl}：{self.collect_hint(sl, 'fresh')}" for sl in todo))
                        if not first:
                            p += f"\n這是第 {r} 輪定點複驗：只驗 {todo} 上一輪 NO-GO 的條目（見 {self.W}/{fname(r - 1)}.md 與各區 fixes-fixA_r{r}.md）。"
                    else:
                        p = (f"任務：整批最後驗收（{todo}）。先讀 {self.brief_path('final-acceptance')} 與讀本 {self.W}/packs/final-{todo[0]}.md（批級）、各區 {', '.join(f'{self.W}/packs/fresh-{sl}.md' for sl in todo)}（標「fresh」的 LESSONS）；"
                             f"站內交叉比對 {self.W}/xref/<slug>/xref.md 已用當下頁面重跑；一手資料每區自己跑一次 geo_collect --stage final：\n" +
                             "\n".join(f"  {sl}：{self.collect_hint(sl, 'final')}" for sl in todo) + "\n"
                             f"本批尚未 commit 的 diff＝{self.W}/final/diff.txt、各區頁、hero 圖（site/img/hero/<id>.webp 要用 Read 目視：形狀、人物、文字、錯地景）、fixes 與驗收記錄。")
                        if not first:
                            p += f"\n這是第 {r} 輪定點複驗：只驗 {todo} 上一輪 NO-GO 的條目（見 {self.W}/{fname(r - 1)}.md）。"
                        else:
                            p += "\n報告必須有 `## C` 節：給下一批的教訓（同型／新型／屬於某區口徑／他頁待修）。"
                    p += (f"\n輸出：{rep}。**每區一行** `VERDICT <slug>: GO` 或 `VERDICT <slug>: NO-GO`（slug＝{','.join(todo)}），NO-GO 的逐條列檔:行號與修法；判定只認這些行。")
                    return p + (f"\n\n上一輪沒過：{prev}" if prev else "")

                def prep():
                    self.refresh_xref(todo)
                    if kind == "final":
                        self.write_diff()
                        self.pack("final", todo[0])
                    for sl in todo:                     # 每區一份 fresh 讀本（最後驗收也要逐條跑標「fresh」的 LESSONS）
                        self.pack("fresh", sl)
                ok, d, o = self.model_loop(None, key, mkey, prompt, gate, prep=prep, need_ok=True)
                return ok, d
            if not self.stage(None, key, fn):
                for s in todo:
                    self.mark_nr(s, key, f"{kind} 階段模型呼叫兩次都沒產出合格報告")
                return
            v = self.verdicts(rep, todo) or {}
            for s in todo:
                self.led.dist(s)["verdict_" + ("accept" if kind == "accept" else "final")] = v.get(s, "?") + f"（r{r}）"
                self.led.dist(s)["nogo_" + kind] = v.get(s) != "GO"
            self.led.save()
            nogo = [s for s in todo if v.get(s) != "GO"]
            if not nogo:
                return
            if r == 2:
                for s in nogo:
                    self.mark_nr(s, key, f"{kind} 兩輪定點修後仍 NO-GO")
                return
            for s in nogo:
                k2 = f"fix{kind[0].upper()}_r{r + 1}"
                self.stage(s, k2, lambda s=s, k2=k2: self.s_fix(s, k2, reason_file=str(rep)))
            if kind == "final":
                self.led.review("最後驗收 NO-GO 後有定點修：階段 13 會依 GO 清單重產共用檔")

    def write_diff(self):
        d = self.W / "final"
        d.mkdir(exist_ok=True)
        if not self.git:
            rc, out = self.sh_real("diff", ["diff", "-rq", "--exclude=img", "--exclude=__pycache__", str(self.W / "tree-base"), str(self.tree)])
        else:
            rc, out = self.sh("git_diff", ["git", "diff", "--stat"], timeout=120)
            rc2, out2 = self.sh("git_untracked", ["git", "ls-files", "--others", "--exclude-standard"], timeout=120)
            out += "\n--- 未追蹤（本批新檔）\n" + out2
        atomic_write(d / "diff.txt", out[:200000])

    # ---- 階段 11：機械鏈 ---------------------------------------------------
    def chain_cfg(self, districts):
        return dict(tree=str(self.tree), work=str(self.W), py=self.py, county=self.county, city_code=self.cc, batch=self.n,
                    total=self.B.total, expected_done_before=self.B.done_before, city_page_id=self.city_page_id, date=self.B.date,
                    work_rel=str(self.W).replace(str(Path.home()), "~"), names={s: self.B.name(s) for s in self.slugs},
                    districts=[dict(slug=s, id=self.pid(s), name=self.B.name(s)) for s in districts])

    def runner_for_chain(self):
        return lambda tag, argv, cwd, timeout: self.sh(tag, list(argv), cwd=cwd, timeout=timeout)

    def s_hero(self, slug):
        out = self.W / "chain" / f"{slug}-hero-prompt.txt"

        def gate():
            if not out.exists():
                return False, f"缺 {out}", []
            body = " ".join(out.read_text(encoding="utf-8").split()).lower()
            miss = [x for x in chain_run.REQUIRED_EXCLUDES if x not in body]
            if miss or len(body) < 40:
                return False, f"hero prompt 缺排除詞 {miss} 或太短", []
            return True, "ok", [str(out)]

        def prompt(i, prev):
            return (f"任務：只寫「{self.B.name(slug)}」hero 圖的英文生圖 prompt 一行（低空鳥瞰、`seen from a low aerial angle on a clear soft morning`，語法照 scripts/hero-prompts.yaml 最近幾行）。"
                    f"只准畫母本 {self.tree}/content/{self.county}/{slug}.md〈自然地理〉〈人文地理〉與 images 圖說有寫到的地景；台地兩組詞只在母本寫到台地時才加；"
                    f"區單 {self.brief_path('district-writer', slug)} 的地形詞／排除詞優先。排除清單至少含 `no people, no text or signs, no logos`；不要寫精確數量（3 以上不可靠）。"
                    f"輸出：{out}（單行純文字，不含 key）。" + (f"\n上一輪沒過：{prev}" if prev else ""))
        ok, d, o = self.model_loop(slug, "hero", "hero", prompt, gate)
        return ok, d

    def chain_once(self, act, redo):
        res = chain_run.run_chain(self.chain_cfg(act), self.runner_for_chain(), self.log, redo=redo)
        for r in res["review"]:
            self.led.review(r)
        if res["fatal"]:
            with self.lock_:
                self.fatal = self.fatal or f"chain：{res['fatal']}"
            raise Fatal(self.fatal)
        return res

    @staticmethod
    def own_bad(res, act):
        """本區自己的步驟失敗（chain_run 在批級錯誤時會把每區 error 都標成「整批機械鏈錯誤…」，那種不算本區的錯）。"""
        return [s for s in act if not res["districts"][s]["ok"] and not str(res["districts"][s]["error"]).startswith("整批機械鏈錯誤")]

    def md_hashes(self, slugs):
        return {sl: sha1(self.tree / "content" / self.county / f"{sl}.md") for sl in slugs if (self.tree / "content" / self.county / f"{sl}.md").exists()}

    def record_chain(self, act):
        """機械鏈跑完當下的 GO 清單與各區母本雜湊：之後 GO 清單變、或母本內容變（最後驗收修正迴圈 fixF_r*），commit 前就要重產共用檔與頁面。"""
        self.led.d["chain_ids"] = list(act)
        self.led.d["chain_md"] = self.md_hashes(act)
        self.led.d["need_rechain"] = False
        self.seal_all()                                         # 機械鏈會改母本 frontmatter（hero 圖）：封存跟著更新
        self.record_trusted()
        self.led.save()

    def apply_patches(self, act):
        """把 GO 區的 plan-patch 套到計畫書（只套 act 裡的區）。回之後計畫書位元組由 plan_sync 記下。"""
        plan = self.tree / "docs" / f"{self.county}-writing-plan.md"
        with self.plan_lock:
            for s in act:
                pp = self.W / "redteam" / f"plan-patch-{s}.yaml"
                if pp.exists():
                    self.sh("plan_patch", [self.py, "scripts/plan_patch.py", "--plan", str(plan), "--patch", str(pp), "--ledger",
                                           str(self.W / "ledger.json"), "--lenient"], timeout=300, slug=s)
            self.plan_sync()

    def reset_plan(self, act):
        """高3：計畫書回到開批原樣、再只套「最後 GO 的區」的修補。寫作階段失敗（NEEDS_REVIEW）的區，它的修補不准留在 commit 的計畫書裡。"""
        self.check_base_moved()
        src = self.W / "base" / self.plan_rel()
        with self.plan_lock:
            if src.exists():
                shutil.copy2(src, self.tree / self.plan_rel())
            self.apply_patches(act)

    # ---- 二輪驗收高1：共用檔的「來源必須是腳本步驟」 -------------------------------------------
    def shared_rels(self):
        return sorted((set(self.base_files()) | set(chain_run.SHARED_FILES)) - {self.plan_rel()})

    def record_trusted(self):
        """腳本步驟（機械鏈）剛寫完當下，共用檔／HANDOFF／市級頁的簽章。commit 前閘拿它對現況：不一樣＝中間有人（模型、別的行程）動過。"""
        self.led.d["trusted"] = {rel: self.sigof(rel) for rel in self.shared_rels()}

    def ensure_base_shared(self):
        """第一次 chain_once 前：共用檔（不含計畫書；計畫書由 plan_bytes 守）一律等於開批基準 W/base；不等就還原並留事件。
        chain_run 是原地讀改這些檔，起點被污染（越界寫入、別的行程）就會連污染一起 commit 推上公開 repo。"""
        diff = []
        for rel in self.shared_rels():
            src = self.W / "base" / rel
            if src.exists() and self.sigof(rel) != sha1(src):
                diff.append(rel)
        if not diff:
            return
        self.check_base_moved()
        for rel in diff:
            dst = self.tree / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.W / "base" / rel, dst)
        self.led.review(f"機械鏈前共用檔與開批基準不同，已還原成基準：{diff[:6]}")
        self.log(f"  !! 機械鏈前共用檔與開批基準不同，已還原成基準：{diff[:6]}")

    @staticmethod
    def _norm_block(text, start, end):
        t = re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\n?", "", text, flags=re.S)
        return re.sub(r"\n{2,}", "\n\n", t).strip()

    def shared_mismatch(self):
        """commit 前閘的比對：①共用檔簽章＝機械鏈記的；②HANDOFF 在 run_batch 標記區塊以外要等於開批基準；③計畫書在標記區塊以外要等於「基準＋plan_patch」那一版。"""
        bad = []
        for rel, sig in (self.led.d.get("trusted") or {}).items():
            if self.sigof(rel) != sig:
                bad.append(rel)
        start, end = chain_run.backfill_markers(self.cc, self.n)
        hand = "docs/HANDOFF-towns-expansion.md"
        src = self.W / "base" / hand
        if (self.tree / hand).exists() and src.exists():
            if self._norm_block((self.tree / hand).read_text(encoding="utf-8"), start, end) != self._norm_block(src.read_text(encoding="utf-8"), start, end) and hand not in bad:
                bad.append(hand)
        pp = self.tree / self.plan_rel()
        want = self.led.d.get("plan_pre_sig")
        if pp.exists() and want and hashlib.sha1(self._norm_block(pp.read_text(encoding="utf-8"), start, end).encode()).hexdigest()[:12] != want and self.plan_rel() not in bad:
            bad.append(self.plan_rel())
        return bad

    def record_plan_state(self):
        """reset_plan（基準＋GO 區的 plan_patch）剛做完、回填標記區塊還沒寫之前：記下計畫書（標記區塊以外）的簽章。"""
        start, end = chain_run.backfill_markers(self.cc, self.n)
        pp = self.tree / self.plan_rel()
        if pp.exists():
            self.led.d["plan_pre_sig"] = hashlib.sha1(self._norm_block(pp.read_text(encoding="utf-8"), start, end).encode()).hexdigest()[:12]

    def commit_gate(self, go, cfgd, facts):
        """commit 前機械閘（高1-3）：每個共用檔的內容必須是腳本步驟產生的、HANDOFF／計畫書只准在 run_batch 自己的標記區塊（與 plan_patch 列）有差異。
        不符＝還原成 base 後重產；重產後仍不符＝整批作廢（SHARED_MISMATCH）、不 commit。"""
        for attempt in (1, 2):
            bad = self.shared_mismatch()
            if not bad:
                return
            self.led.review(f"commit 前閘：{bad[:5]} 的內容不是腳本步驟產生的（或在標記區塊外有差異）" + ("→ 還原成 base 後重產" if attempt == 1 else "→ 重產後仍不符"))
            self.log(f"  !! commit 前閘：{bad[:5]} 不符（第 {attempt} 次）")
            if attempt == 2:
                raise BatchAbort("SHARED_MISMATCH", f"重產後共用檔仍不符 {bad[:5]}：整批 NEEDS_REVIEW、不 commit（人工查來源）")
            res = self.rechain(go)
            if res["batch_error"] or self.own_bad(res, go):
                raise BatchAbort("SHARED_MISMATCH", f"commit 前閘重產失敗：{res['batch_error'] or self.own_bad(res, go)}")
            self.reset_plan(go)
            self.record_plan_state()
            chain_run.write_backfill(self.tree, cfgd, go, facts, self.log)
            self.record_trusted()
            self.fake_hook("pre_gate")

    def rechain(self, act):
        """GO 清單縮小或母本內容變了：共用檔回到開批原樣、plan-patch 只套 GO 區、依 GO 清單重跑機械鏈（逐區步驟冪等，只有批級步驟實際重做）。"""
        self.restore_base()
        self.apply_patches(act)
        res = self.chain_once(act, True)
        self.record_chain(act)
        return res

    RECHAIN_CAP = 3

    def whole_batch_nr(self, stage, why):
        for s in self.active():
            self.mark_nr(s, stage, f"整批機械鏈錯誤：{why}")
        return False, str(why)

    def s_chain(self):
        act = self.active()
        self.fake_hook("pre_chain")
        self.ensure_base_shared()                                # 二輪驗收高1-2：起點不乾淨就先還原，不讓 chain_run 在污染上原地改
        res = self.chain_once(act, False)
        self.record_chain(act)
        allbad, rounds = [], 0
        bad = self.own_bad(res, act)
        if res["batch_error"] and not bad:                       # 中1：任何整批錯誤（build、golden、towns_status…）＝整批 NR、不 commit
            return self.whole_batch_nr("chain", res["batch_error"])
        # 有區自己失敗時，同輪的整批錯誤常是它的連帶結果（例如 build 把失敗區的頁也算進轄區數）：不在這裡判，隔離後依剩下的區重產，
        # 重產之後還有整批錯誤才是真的（下面迴圈內 whole_batch_nr）；整批錯誤不會因為「有區失敗」被略過、照樣 commit。
        while bad and rounds < self.RECHAIN_CAP:
            for s_ in bad:
                self.mark_nr(s_, "chain", res["districts"][s_]["error"] or str(res["batch_error"]))
            allbad += bad
            act = self.active()
            if not act:
                return False, "全部區機械鏈失敗"
            self.log(f"  chain：{bad} 失敗並隔離；依剩下的區重產共用檔與批級步驟")
            res = self.rechain(act)                              # GO 清單一變就再重產一次（有上限），共用索引／sitemap／hero-prompts 不留 NR 區條目
            rounds += 1
            if res["batch_error"]:
                return self.whole_batch_nr("chain", res["batch_error"])
            bad = self.own_bad(res, act)
        for s_ in bad:                                           # 到上限仍有區失敗：標 NR，s_commit 看到 GO 清單與機械鏈時不同會再重產
            self.mark_nr(s_, "chain", res["districts"][s_]["error"] or "chain 重產次數到上限")
        allbad += bad
        self.led.d["chain_result"] = {k: v for k, v in res.items() if k != "review"}
        return bool(self.active()), "chain 完成" + (f"；NEEDS_REVIEW：{allbad}" if allbad else "")

    # ---- 階段 13：commit ---------------------------------------------------
    def restore_base(self):
        """共用檔回到開批原樣。開批後別的 commit 動過這些檔（別的 session 中途 commit）＝不蓋回去，整批 NEEDS_REVIEW（BASE_MOVED）。"""
        self.check_base_moved()
        for rel in self.base_files():
            src = self.W / "base" / rel
            if src.exists():
                shutil.copy2(src, self.tree / rel)

    def s_commit(self):
        self.check_scripts()                                     # 閘門腳本／範本被動過＝還原、整批作廢、不 commit
        go = self.active()
        facts = {s: self.facts(s) for s in go}
        cfgd = self.chain_cfg(go)
        rounds = 0
        for _ in range(self.RECHAIN_CAP + 1):                    # 有上限的迴圈（腳本不准有無限迴圈）：最後一圈不是 break 就是 return
            stale = (sorted(go) != sorted(self.led.d.get("chain_ids") or []) or self.md_hashes(go) != (self.led.d.get("chain_md") or {})
                     or self.led.d.get("need_rechain"))
            if not stale:
                break
            if rounds >= self.RECHAIN_CAP:
                return False, f"重產 {rounds} 次 GO 清單仍在變，停手（整批 NEEDS_REVIEW）"
            self.log("  GO 清單、母本內容或共用檔與機械鏈時不同（最後驗收有區 NO-GO 隔離／定點修正／越界還原）：依現況重產頁面與共用檔")
            res = self.rechain(go)
            rounds += 1
            if res["batch_error"]:                               # 中1：整批錯誤不論有沒有區自己失敗，都整批 NR、不 commit
                return self.whole_batch_nr("rechain", res["batch_error"])
            for s_ in self.own_bad(res, go):
                self.mark_nr(s_, "rechain", res["districts"][s_]["error"] or str(res["batch_error"]))
            go = self.active()                                   # GO 清單變了：下一輪 stale 為真，再重產一次（有上限）
            if not go:
                return False, "重產後無 GO 區"
            facts = {s_: facts.get(s_) or self.facts(s_) for s_ in go}
            cfgd = self.chain_cfg(go)
        self.reset_plan(go)
        self.record_plan_state()
        chain_run.write_backfill(self.tree, cfgd, go, facts, self.log)
        self.record_trusted()
        self.fake_hook("pre_gate")
        self.commit_gate(go, cfgd, facts)
        files = []
        for s in go:
            files += [f"content/{self.county}/{s}.md", f"site/pages/{self.pid(s)}.html"]
        files += [p for p in chain_run.SHARED_FILES + [f"docs/{self.county}-writing-plan.md", "docs/HANDOFF-towns-expansion.md",
                                                       f"site/pages/{self.city_page_id}.html"] if (self.tree / p).exists()]
        self.set_exclude(False)                                  # 先移除 exclude 再算清單，否則新頁看不到
        changed = self.changed_files()
        to_add = sorted(set(files) & set(changed))
        unexpected = sorted(set(changed) - set(files))
        self.led.d["commit_files"] = to_add
        self.led.d["commit_go"] = go
        self.led.save()
        lines = "\n".join(f"  {p}" for p in to_add)
        self.log(f"將 commit 的檔案清單（{len(to_add)} 個；GO 區＝{go}）：\n{lines}")
        atomic_write(self.W / "commit-list.txt", "\n".join(to_add) + "\n")
        msg = self.commit_message(go, facts)
        atomic_write(self.W / "commit-message.txt", msg)
        if not self.git:
            self.log("  [fake] git add／commit 只印不做")
            dirty = sorted(set(unexpected))
        else:
            rc, out = self.sh("git_add", ["git", "add", "--"] + to_add, timeout=120)
            if rc == 0:
                rc, out = self.sh("git_commit", ["git", "commit", "-m", msg, "--"] + to_add, timeout=300)
            if rc != 0:
                self.sh("git_reset", ["git", "reset", "-q", "--"] + to_add, timeout=60)
                raise BatchAbort("COMMIT_FAILED", f"git add／commit rc={rc}：{out[-300:]}（未 commit，已取消暫存）")
            self.led.d["head1"] = self.head()
            dirty = self.changed_files()
        self.led.d["dirty_after_commit"] = dirty
        self.led.save()
        if dirty:
            self.led.d["end_state"] = "DIRTY_AFTER_COMMIT"
            self.led.review(f"DIRTY_AFTER_COMMIT：commit 後 git status 不乾淨（{len(dirty)} 項，如 {dirty[:3]}）→ 不 push、結束")
        return True, f"commit {len(to_add)} 檔" + (f"；DIRTY {len(dirty)}" if dirty else "")

    def commit_message(self, go, facts):
        names = "、".join(self.B.name(s) for s in go)
        done = self.B.done_before + len(go)
        L = [f"{self.B.city_name}批 {self.n}：{names}上線（{done}/{self.B.total}）", "", "由 scripts/run_batch.py 組出；每區：字數／教學％／圖／源／fact_gate／查核／fresh／最後驗收："]
        for s in go:
            f = facts.get(s, {})
            L.append(f"- {self.B.name(s)}：{f.get('chars', '?')} 字／{f.get('teach', '?')}／圖 {f.get('images', '?')}／源 {f.get('sources', '?')}／"
                     f"fact_gate {f.get('fact_gate', '?')}／查核 {f.get('check', '?')}／fresh {f.get('accept', '?')}／最後驗收 {f.get('final', '?')}")
        L += ["", "計畫與 HANDOFF 回填由台帳產生（標記區塊 run_batch:%s-b%s）；NEEDS_REVIEW 區不在本 commit。" % (self.cc, self.n)]
        return "\n".join(L) + "\n"

    # ---- 階段 14：push＋CI＋verify -----------------------------------------
    PUSH_SCRIPT = str(Path.home() / "MyWork/_scripts/push-and-watch.sh")

    def run_push(self, allow_no_run=False):
        """push-and-watch.sh <repo路徑>：有 unpushed commit 就 push、等 CI；退出碼 0 綠／1 CI 失敗／2 參數或 push 失敗／3 找不到 run／4 gh 認證失敗／5 逾時，
        最後一行 RESULT=…。回 (結局代碼 ok|push|ci, 說明)。allow_no_run：只改 docs 的收官 commit 可能沒觸發 CI（exit 3），不算失敗。"""
        script = self.ovr("push_script", self.PUSH_SCRIPT)
        rc, out = self.sh("push", ["bash", script, str(self.tree)], timeout=6600)
        res = parse_push_result(out)
        if rc == 0 and res in (None, "success"):
            return "ok", "push、CI 綠"
        if allow_no_run and (rc == 3 or res == "run_not_found"):
            return "ok", "push 完成（無對應 CI run）"
        if res in ("push_failed", "auth_failed") or rc in (2, 4, 126, 127):
            return "push", f"push-and-watch rc={rc} RESULT={res}：{out[-200:]}"
        return "ci", f"push-and-watch rc={rc} RESULT={res}：{out[-200:]}"

    def batch_refs(self, go):
        """本批頁面（GO 區的區頁）實際引用的圖，相對 site/ 的路徑。全站舊圖漂移（非本批）不算本批的事。"""
        import verify_live_images as vli
        refs = set()
        for s in go:
            hp = self.tree / "site" / "pages" / f"{self.pid(s)}.html"
            if hp.exists():
                refs |= {m.group(1) for m in vli.IMG_SRC_SUB.finditer(hp.read_text(encoding="utf-8"))}
        return sorted(refs)

    def verify_live(self, go):
        """只驗本批頁面引用的圖在 live 站（200、webp、大小與本機相符）；壞的最多重驗 3 輪（Pages 部署有延遲）。回壞圖清單。"""
        import verify_live_images as vli
        if self.fake and not self.ovr("verify_base"):
            return []                                      # 假模式沒給替身站台：絕不去碰真的公開站（G 情境都會給 verify_base）
        base = str(self.ovr("verify_base", vli.DEFAULT_BASE)).rstrip("/")
        refs = self.batch_refs(go)
        if not refs:
            return ["本批頁面收不到任何 img 引用（先確認 build 有產出）"]
        sizes = {r: ((self.tree / "site" / r).stat().st_size if (self.tree / "site" / r).exists() else None) for r in refs}
        wait = float(self.ovr("verify_retry_s", 20))
        todo, bad = list(refs), []
        for rnd in range(3):
            bad = []
            with ThreadPoolExecutor(max_workers=8) as ex:
                for rel, err in ex.map(lambda r: vli.check(base, r, sizes[r]), todo):
                    if err:
                        bad.append((rel, err))
            if not bad:
                return []
            todo = [r for r, _ in bad]
            if rnd < 2:
                time.sleep(wait)
        return [f"{r}: {e}" for r, e in sorted(bad)]

    def images_bad(self, go):
        """towns_status --check-images --json（rc 永遠 0，所以解析輸出）：本批 GO 區 unit 有 images_bad 或沒 done 就算壞。"""
        rc, out = self.sh("check_images", [self.py, "scripts/towns_status.py", self.county, "--check-images", "--json"], timeout=3600)
        try:
            units = chain_run.towns_units(out)
        except (ValueError, json.JSONDecodeError, KeyError, TypeError):
            return [f"towns_status --check-images --json 讀不了（rc={rc}）：{out[-150:]}"]
        bad = []
        for s in go:
            u = units.get(self.pid(s))
            if not u or u.get("images_bad") or not u.get("done"):
                bad.append(f"{s}：" + "；".join((u or {}).get("images_bad") or [str((u or {}).get("blocked_at") or "無此頁")])[:150])
        return bad

    def s_push(self):
        if not self.git:
            self.log("  [fake] push-and-watch／verify_live_images／check-images 只印不做")
            return True, "fake：略過"
        kind, why = self.run_push()
        if kind != "ok":
            self.led.d["end_state"] = "PUSH_FAILED" if kind == "push" else "CI_RED"
            self.led.review(f"{self.led.d['end_state']}：{why}（不強推、不開下一批；已 commit 的內容留在本機 HEAD）")
            return False, self.led.d["end_state"]
        go = self.led.d.get("commit_go") or []
        bad = self.verify_live(go)
        if not bad:
            bad = self.images_bad(go)
        if bad:
            self.led.d["end_state"] = "VERIFY_RED"
            self.led.review(f"VERIFY_RED：本批頁面的圖驗不過（全站其他舊圖不在本檢查範圍）：{bad[:5]}")
            return False, "VERIFY_RED"
        return True, "push、CI、本批圖驗證皆綠"

    # ---- 階段 15：教訓 -----------------------------------------------------
    def s_lessons(self):
        lessons = self.tree / "docs" / "LESSONS-towns.md"
        fa = self.W / "final-acceptance.md"
        prop = self.W / "template-proposals.md"

        def gate():
            if not prop.exists():
                return False, f"缺 {prop}", []
            if lessons.stat().st_size > 50000:
                return False, f"LESSONS {lessons.stat().st_size} bytes > 50000，要合併同類條目到上限內", []
            rc, out = self.sh("spec_pack", [self.py, "scripts/spec_pack.py", "--reconcile"], timeout=300)
            if rc != 0:
                return False, f"spec_pack --reconcile rc={rc}（索引表與條目不一致）：{out[-300:]}", []
            return True, "LESSONS ≤50KB、索引與條目一致", [str(prop)]

        def prompt(i, prev):
            p = (f"任務：把最後驗收報告 {fa} 的 C 節併進 docs/LESSONS-towns.md（同型＝在原條補「再犯：{self.B.city_name}批 {self.n}」並把「例：」換成最新一個；新型＝加新號並標關卡；"
                 f"某區事實口徑進城市計畫 §4-B、他頁待修進 §4-C）。LESSONS 上限 50KB；每條「例：」只留最新一個；不准附「批 N 之後補的 X 條」整段。讀本 {self.W}/packs/lessons-{(self.led.d.get('commit_go') or self.slugs)[0]}.md。"
                 f"能變成腳本／閘／範本修改的教訓，**不要**自己改腳本或範本，只寫進 {prop}（逐條：教訓、建議改哪個檔、怎麼改）。")
            return p + (f"\n\n上一輪沒過：{prev}" if prev else "")
        ok, d, o = self.model_loop(None, "lessons", "lessons", prompt, gate, prep=lambda: self.pack("lessons", (self.led.d.get("commit_go") or self.slugs)[0]))
        return ok, d

    # ---- 階段 16：收尾 -----------------------------------------------------
    def lessons_paths(self):
        return [p for p in ("docs/LESSONS-towns.md", f"docs/{self.county}-writing-plan.md") if (self.tree / p).exists()]

    def s_wrap(self, pushed_ok):
        """教訓階段只在「本批已 commit＋push＋驗證都過」後才跑（pushed_ok）。教訓改的檔：階段 DONE 就 commit＋push；沒過閘就還原成 HEAD。
        不論哪條路，離開 s_wrap 時樹上不留教訓階段的殘改。"""
        trash = []
        for p in list((self.W / "collect").glob("*/*/boch-raw")) + list(self.W.glob("**/*.xls")) + list(self.W.glob("**/*.xlsx")):
            trash.append(p)
        if not self.git:
            self.log(f"  [fake] 清理快取只印不做：{len(trash)} 項")
        elif trash:
            self.sh("trash", ["/usr/bin/trash"] + [str(p) for p in trash], timeout=120)
        if not (pushed_ok and self.git):
            return True, "ok"
        paths = self.lessons_paths()
        if self.led.stage(None, "lessons")["state"] != DONE:
            for rel in paths:
                self.restore_to_head(rel)
            return True, "教訓階段沒過，檔案已還原成 HEAD"
        rc, out = self.sh("git_status", ["git", "status", "--porcelain", "--"] + paths, timeout=60)
        if out.strip():
            rc, o = self.sh("git_add", ["git", "add", "--"] + paths, timeout=60)
            if rc == 0:
                rc, o = self.sh("git_commit", ["git", "commit", "-m", f"{self.B.city_name}批 {self.n} 收官：LESSONS 併入與計畫回填", "--"] + paths, timeout=120)
            if rc != 0:
                self.sh("git_reset", ["git", "reset", "-q", "--"] + paths, timeout=60)
                for rel in paths:
                    self.restore_to_head(rel)
                self.led.d["end_state"] = "COMMIT_FAILED"
                self.led.review(f"收官 commit 失敗（教訓改動已還原，本批主體已上線）：{o[-150:]}")
                return True, "收官 commit 失敗"
            self.led.d["head2"] = self.head()
            self.led.save()
            kind, why = self.run_push(allow_no_run=True)
            if kind != "ok":
                self.led.d["end_state"] = "PUSH_FAILED" if kind == "push" else "CI_RED"
                self.led.review(f"收官 commit 的 push 失敗（不強推；commit 留在本機）：{why}")
        return True, "ok"

    # ==================================================================== 總結
    def write_summary(self):
        led = self.led.d
        go = [s for s in self.slugs if led["districts"].get(s, {}).get("state") != NR and led["districts"].get(s, {}).get("commit") is not False]
        committed = led.get("commit_go") or []
        nr = [s for s in self.slugs if self.led.dist(s)["state"] == NR]
        if led.get("end_state") == HOLD_STATE:
            head = f"已本機 commit {led.get('hold_sha') or '?'}，等放行；放行＝拿掉 hold_push 後同一條指令再跑"
        elif led.get("end_state") in ("INTERRUPTED", "PROGRAM_ERROR") or led.get("end_state") in ABORT_STATES:
            head = f"整批停止（{led['end_state']}）：" + ("收到終止訊號，同一條指令可續跑" if led["end_state"] == "INTERRUPTED" else "見下方『需要 David 看』")
        elif led.get("fatal"):
            head = f"整批中止：{led['fatal']}"
        elif led.get("end_state"):
            head = f"上線 {len(committed)} 區／NEEDS_REVIEW {len(nr)} 區／收尾狀態 {led['end_state']}"
        else:
            head = f"上線 {len(committed)} 區／NEEDS_REVIEW {len(nr)} 區" if committed or nr else f"整批未完成（{len(go)} 區進行中）"
        L = [f"# SUMMARY — {self.B.city_name}批 {self.n}（{now()}）\n", f"**{head}**\n"]
        if nr and self.B.pending:
            L.append(f"**{NR_HOLD_MSG.format(nr='、'.join(nr))}**（腳本不會寫下一批 batch.yaml；NR 區處理完、done_batches 補上後才接）\n")
        L += [
             "| 區 | 狀態 | 字數 | 教學 | 圖 | 源 | fact_gate | 查核 | fresh | 最後驗收 | commit | live |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for s in self.slugs:
            d = led["districts"].get(s, {})
            f = self.facts(s) if (self.tree / "content" / self.county / f"{s}.md").exists() else {}
            L.append(f"| {self.B.name(s)}({s}) | {'GO' if d.get('state') == 'ACTIVE' else d.get('state', '-')} | {f.get('chars', '-')} | {f.get('teach', '-')} | {f.get('images', '-')} | {f.get('sources', '-')} | "
                     f"{f.get('fact_gate', '-')} | {f.get('check', '-')} | {d.get('verdict_accept', '-')} | {d.get('verdict_final', '-')} | "
                     f"{'是' if s in committed else '否'} | {'待 CI' if s in committed and not self.fake else '-'} |")
        L.append("\n## NEEDS_REVIEW")
        for s in nr:
            d = led["districts"][s]
            st = d.get("nr_stage")
            ent = (d.get(st) or {}) if st else {}
            L.append(f"- **{s}**：卡在階段 `{st}`；重試/呼叫 {ent.get('attempts', '?')} 次；最後一次閘輸出：{ent.get('gate_result') or d.get('nr_reason')}；"
                     f"隔離位置：{self.W}/quarantine/{s}/（共 {len(d.get('quarantined') or [])} 項）")
        if not nr:
            L.append("- 無")
        L.append("\n## 本次要 commit 的檔案\n" + ("\n".join(f"- {p}" for p in (led.get("commit_files") or [])) or "- （尚未到 commit 階段）"))
        if led.get("end_state") == HOLD_STATE:
            L.append("\n## 已本機 commit 的檔案（git show --stat；尚未 push）\n```\n" + (led.get("hold_stat") or "（讀不到）") + "\n```\n"
                     "放行：把 batch.yaml 的 `run: {hold_push: true}` 拿掉（或不帶 --hold-push），用同一條指令再跑；會從 push 接著做（push、CI、驗圖、教訓、收官 commit）。")
        rows = []
        p = self.W / "calls.jsonl"
        if p.exists():
            rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        L.append("\n## 模型呼叫（客戶端記錄，cost 非帳單；訂閱下為 list 價估算）")
        L += self.calls_tables(rows)
        L.append("\n## 需要 David 看")
        for r in led.get("review", []):
            L.append(f"- {r}")
        L.append(f"- template 提案：{self.W}/template-proposals.md（{'存在' if (self.W / 'template-proposals.md').exists() else '未產生'}）；未套用 plan-patch：{self.W}/redteam/patch-report-*.yaml")
        fixes = [str(f) for f in self.W.glob("*-fixes*.md")]
        L.append(f"- 修正裁決「裁不了」的規則衝突：見各區 fixes：{fixes}")
        if led.get("selftest_failed"):
            L.append(f"- selftest 失敗的零件：{led['selftest_failed']}")
        L.append(f"- hero 圖：機械鏈不目視，由最後驗收 Read 圖判（見 final-acceptance.md）。")
        L.append(f"- Drive 子夾：NEEDS_REVIEW 區若已建夾則保留不刪（夾名＝頁面 id）。")
        if led.get("fatal"):
            L.append(f"\n## 停在哪\nfatal：{led['fatal']}；各階段狀態見 ledger.json／PROGRESS.md；續跑＝同一條指令再跑。")
        atomic_write(self.W / "SUMMARY.md", "\n".join(L) + "\n")

    @staticmethod
    def calls_tables(rows):
        """calls.jsonl → 分階段與整批合計（呼叫數、輪數、input／output／cache 讀寫 tokens、cost、牆鐘秒）。"""
        done_ids = {r.get("call_id") for r in rows if r.get("phase") != "start"}
        rows = [r for r in rows if r.get("phase") != "start" or r.get("call_id") not in done_ids]   # start 行只在「沒有對應結束行」（被 kill）時才算一通呼叫
        def agg(rs):
            g = lambda k: sum(int(r.get(k) or 0) for r in rs)
            return [len(rs), g("num_turns"), g("input_tokens"), g("output_tokens"), g("cache_creation_input_tokens"), g("cache_read_input_tokens"),
                    round(sum(float(r.get("total_cost_usd") or 0) for r in rs), 3), g("secs")]
        head = "| {} | 呼叫 | 輪數 | input | output | cache 建 | cache 讀 | cost USD | 秒 |\n|---|---|---|---|---|---|---|---|---|"
        out = []
        for label, keyf in (("階段", lambda r: str(r.get("stage") or "?").split("_r")[0]), ("區", lambda r: r.get("slug") or "（批級）"),
                            ("模型", lambda r: r.get("model") or "?")):
            order, grp = [], {}
            for r in rows:
                k = keyf(r)
                if k not in grp:
                    order.append(k)
                grp.setdefault(k, []).append(r)
            out.append(head.format(label))
            out += [f"| {k} | " + " | ".join(f"{v:,}" if isinstance(v, int) else str(v) for v in agg(grp[k])) + " |" for k in order]
            out.append("")
        tot = agg(rows)
        out.append(f"**整批合計**：呼叫 {tot[0]}；輪數 {tot[1]}；input {tot[2]:,}；output {tot[3]:,}；cache 建 {tot[4]:,}／讀 {tot[5]:,}；cost ${tot[6]}；牆鐘（各呼叫加總）{tot[7]:,} 秒")
        return out

    def exit_code(self):
        led = self.led.d
        es = led.get("end_state")
        if es == "PREFLIGHT_FAILED":
            return EXIT_ENV
        if es == "INTERRUPTED":
            return EXIT_INT
        if es == HOLD_STATE:
            return EXIT_HOLD
        if es == "PROGRAM_ERROR":
            return EXIT_ENV
        if es in ABORT_STATES:
            return EXIT_ALLNR
        if led.get("fatal"):
            return EXIT_FATAL
        nr = [s for s in self.slugs if self.led.dist(s)["state"] == NR]
        if es in AFTER_STATES:
            return EXIT_AFTER
        if len(nr) == len(self.slugs):
            return EXIT_ALLNR
        return EXIT_PARTIAL if nr else EXIT_OK

    # ==================================================================== 主流程
    def dry_run(self):
        self.load_fb()
        print(f"# 階段計畫（batch {self.n}，{self.county}，區＝{self.slugs}；不執行）")
        print("0 preflight(P) → 1 selftest(P) → 2 brief_batch(P+M sonnet) → 每區[3 collect(P) 4 redteam(M) 5 patch(P) 6 slots(M) 7 write(M opus,過不了閘重跑 1 次) 8 check(M) 9 fix(M opus)]（最多 2 區並行）")
        print("→ slotsbatch(M) → 10 fresh 驗收迴圈(M, NO-GO→fix→複驗≤2 輪) → hero(M)×GO 區 → 11 chain(P) → 12 最後驗收迴圈(M opus) → 13 commit(P) → 14 push/CI/verify(P) → 15 lessons(M) → 16 wrap/SUMMARY(P)")
        if self.hold_push():
            print("★ hold_push 開著：13 commit 之後停手（不 push、不 CI／驗圖、不教訓、不收官、不接力），退出碼 70；放行＝拿掉 hold_push（batch.yaml 的 run.hold_push 與 --hold-push）後同一條指令再跑")
        for k in DEFAULTS["models"]:
            c = self.mcfg(k)
            argv = self.claude_argv("<窄任務 prompt>", c, "<新 UUID>")
            print(f"- {k:<10} {' '.join(shlex_quote(a) for a in argv)}   # 牆鐘 {int(c['timeout_s'] // 60)} 分")
        return 0

    # ---- run.lock：O_EXCL 原子建立；內容＝第一行「pid 時間」＋每個在途子行程組一行「pg <pgid> <起始時間>」 ----
    def lock_text(self):
        rows = [f"{os.getpid()} {now()} ls={_lstart(os.getpid()).replace(' ', '_')}"] + [f"pg {g} {ls}" for g, ls in sorted(live_snapshot().items())]
        return "\n".join(rows) + "\n"

    def write_lock(self):
        lk = self.W / "run.lock"
        with self._lk_mu:
            try:
                if lk.exists() and lk.read_text().split()[0] == str(os.getpid()):
                    atomic_write(lk, self.lock_text())
            except (OSError, IndexError):
                pass

    def clean_stale_groups(self, text):
        """上次的主行程被硬殺（SIGKILL／斷電）後，它的 claude 子行程組可能還活著、還在改 repo：重開時先清掉（起始時間相符才殺，防 pgid 被重用）。"""
        n = 0
        for ln in text.splitlines()[1:]:
            parts = ln.split(None, 2)
            if len(parts) == 3 and parts[0] == "pg" and kill_group(parts[1], expect_lstart=parts[2]):
                n += 1
        if n:
            self.log(f"  上次殘留的 {n} 個子行程組已清掉")
        return n

    def acquire_lock(self):
        lk = self.W / "run.lock"
        for _ in range(3):
            tmp = self.W / f"run.lock.tmp-{os.getpid()}"
            tmp.write_text(self.lock_text())              # 先寫好完整內容，再用 link 一步建立：別人看到鎖檔時內容一定是完整的（O_EXCL 建空檔再寫會有空窗）
            try:
                os.link(tmp, lk)                         # 目標已存在就丟 FileExistsError＝原子「只有一個贏」
                created = True
            except FileExistsError:
                created = False
            finally:
                tmp.unlink(missing_ok=True)
            if not created:
                try:
                    text = lk.read_text()
                    pid = int(text.split()[0])
                except (OSError, ValueError, IndexError):
                    text, pid = "", None
                if pid is None and time.time() - (lk.stat().st_mtime if lk.exists() else 0) < 10:
                    return False, f"{lk} 剛建立、內容還讀不到，不開第二次"
                if pid is not None:
                    _p, ostate = lock_owner_state(text.splitlines()[0] if text.strip() else "")
                    if ostate == "alive" and pid != os.getpid():
                        return False, f"已有行程 pid={pid} 在跑（{lk}）；不等待、不開第二次"
                    if ostate == "unknown":
                        return False, f"{lk} 的行程無法確認，不開第二次"
                try:                                     # 殘留的鎖：用 rename 搶（只有一個行程搶得到），搶到的清它留下的子行程組
                    os.rename(lk, self.W / f"run.lock.stale-{os.getpid()}")
                except FileNotFoundError:
                    continue
                st = self.W / f"run.lock.stale-{os.getpid()}"
                got = st.read_text() if st.exists() else ""
                if got != text:                          # 搶到的不是剛才讀的殘鎖＝別的行程剛好換了新鎖：放回去、不開第二次
                    try:
                        os.link(st, lk)
                    except OSError:
                        pass
                    st.unlink(missing_ok=True)
                    return False, f"{lk} 被別的行程搶先換新鎖，不開第二次"
                self.clean_stale_groups(got)
                st.unlink(missing_ok=True)
                continue
            _LIVE_HOOK[0] = self.write_lock
            me = str(os.getpid())
            atexit.register(lambda: lk.exists() and lk.read_text().startswith(me) and lk.unlink())
            return True, ""
        return False, f"拿不到 {lk}（被別的行程搶先）"

    def install_signals(self):
        """SIGTERM／SIGINT：標記停止、對自己登記的在途子行程組 killpg；之後主流程在下一個外部呼叫處丟 Interrupted 收尾。"""
        def handler(signum, frame):
            _STOP.set()
            kill_live()
        try:
            signal.signal(signal.SIGTERM, handler)
            signal.signal(signal.SIGINT, handler)
        except ValueError:                               # 不在主執行緒（單元測試內呼叫）：略過
            pass

    def terminal_state(self):
        """台帳上已是終態（已 commit 且收尾有問題／整批作廢／已全部完成）：不重跑，回 (訊息, 退出碼)；否則 None。"""
        es = self.led.d.get("end_state")
        if es in AFTER_STATES + ABORT_STATES:
            return f"本批已有終態 {es}：先讀 {self.W}/SUMMARY.md；不自行重跑、不強推（人工處理後再決定）", self.exit_code()
        if self.led.stage(None, "wrap")["state"] == DONE and not self.led.d.get("fatal"):
            return f"本批已完成（wrap DONE）：{self.W}/SUMMARY.md", self.exit_code()
        return None

    def go(self):
        self.W.mkdir(parents=True, exist_ok=True)
        ok, why = self.acquire_lock()
        if not ok:
            print(f"拒絕開跑：{why}")
            return EXIT_ENV
        (self.W / "exit.code").unlink(missing_ok=True)
        self.install_signals()
        self.prep_tree()
        self.load_fb()
        self.led = Ledger(self.W / "ledger.json", self.n, self.county)
        if getattr(self.args, "retry_nr", False):
            okr, msgr = self.retry_nr()
            print(("--retry-nr：已重設 " if okr else "--retry-nr 拒絕：") + msgr)
            if not okr:
                atomic_write(self.W / "exit.code", f"{EXIT_ARGS} {now()} {self.run_id}\n")
                return EXIT_ARGS
            ok_t, _why = self.verify_tree()
            if ok_t:
                self.park("stash")       # 搬回樹上的頁先收進 stash：preflight（真的 dispatch-preflight.sh 與完成數檢查）要看到乾淨的樹，通過後 unstash 放回。批 6 就卡在這：搬回的頁讓 preflight 判「git 不乾淨」
        term = self.terminal_state()
        if term:
            print(term[0])
            atomic_write(self.W / "exit.code", f"{term[1]} {now()} {self.run_id}\n")
            return term[1]
        # 續跑：上次的 fatal（用量上限等）與「可重來」的結局標記一律清掉，否則額度恢復後續跑成功仍回 20、SUMMARY 仍寫整批中止
        self.fatal = None
        with self.led.lock:
            self.led.d["fatal"] = None
            if self.led.d.get("end_state") in ("PREFLIGHT_FAILED", "INTERRUPTED", "PROGRAM_ERROR", HOLD_STATE):   # HOLD_PUSH：放行＝同一條指令再跑，標記清掉從 push 接
                self.led.d["end_state"] = None
            self.led.d["runs"].append({"run": self.run_id, "started": now(), "fake": self.fake})
            for s in self.slugs:
                self.led.dist(s)
            self.led.save()
        self.plan_lock = threading.RLock()
        self.log(f"開跑 run={self.run_id} 批 {self.n} 區 {self.slugs} {'（假模型）' if self.fake else ''}")
        try:
            self.pipeline()
        except Fatal_preflight as e:
            self.set_end("PREFLIGHT_FAILED")
            self.log(f"PREFLIGHT 失敗，不開跑：{e}")
        except Fatal as e:
            with self.led.lock:
                self.led.d["fatal"] = str(e)
                self.led.save()
            self.log(f"FATAL 整批收尾：{e}")
        except BatchAbort as e:
            self.set_end(e.state)
            for sl in self.active():
                self.mark_nr(sl, "batch_abort", f"{e.state}：{e.why}")
            self.led.review(f"整批作廢 {e.state}：{e.why}")
            self.log(f"整批作廢 {e.state}：{e.why}")
        except Interrupted:
            self.set_end("INTERRUPTED")
            self.log("收到終止訊號：在途呼叫已終止；同一條指令可續跑")
        except Exception as e:
            import traceback
            self.set_end("PROGRAM_ERROR")
            self.led.review(f"驅動程式例外 {type(e).__name__}: {e}（已收樹；修好後同一條指令續跑）")
            self.log("!! 驅動程式例外：" + traceback.format_exc()[-800:])
        _STOP.clear()                                    # 離場整理要能跑 git（在途呼叫都已結束）
        self.finalize()
        self.write_progress()
        self.write_summary()
        code = self.exit_code()
        with self.led.lock:
            self.led.d["runs"][-1]["ended"] = now()
            self.led.d["runs"][-1]["exit"] = code
            self.led.save()
        self.log(f"結束 exit={code}；SUMMARY＝{self.W}/SUMMARY.md")
        atomic_write(self.W / "exit.code", f"{code} {now()} {self.run_id}\n")
        return code

    def set_end(self, state):
        with self.led.lock:
            self.led.d["end_state"] = state
            self.led.save()

    def pipeline(self):
        if self.led.stage(None, "commit")["state"] == DONE:      # 上次已 commit、之後才中斷：只接後半（push 起）
            ok, why = self.verify_tree()
            if not ok:
                raise Fatal_preflight(why)
            if self.git:
                mine = [x for x in self.changed_files() if x in self.owned_paths()]
                if mine:                                         # 中3：commit 後被硬殺留下的本批在製品（如收到一半的教訓）：收進 discarded/ 再繼續，不擋
                    moved = self.park("discard")
                    self.led.review(f"續跑（已 commit）：樹上有本批自己未 commit 的改動 {mine[:4]}，已收進 {self.W}/discarded/ 後繼續")
                    self.log(f"  續跑：本批自己未 commit 的 {len(mine)} 個檔收進 discarded/（{len(moved or [])} 項）")
                dirty = self.changed_files()
                if dirty:
                    raise Fatal_preflight(f"已 commit 的續跑但樹上有非本批的改動：{dirty[:3]}")
                sp = self.git_sync_problems(self.own_commits())
                if sp:
                    raise Fatal_preflight("已 commit 的續跑但 git 狀態不對：" + "；".join(sp))
            self.tree_ok = True
            self.log("  上次已 commit：從 push 階段續跑")
            return self.post_commit()
        ok, info = self.run_preflight()
        if not ok:
            raise Fatal_preflight(info)
        self.stage(None, "selftest", self.s_selftest)
        if not self.stage(None, "brief_batch", self.s_brief_batch):
            self.led.review("批級單（prep-common）沒填好：後續階段仍照範本與讀本進行")

        def district(slug):
            for name, fn in (("collect", self.s_collect), ("redteam", self.s_redteam), ("patch", self.s_patch), ("slots", self.s_slots),
                             ("write", self.s_write), ("check", self.s_check), ("fix", self.s_fix)):
                if not self.stage(slug, name, lambda fn=fn: fn(slug)):
                    return False
            return True
        with ThreadPoolExecutor(max_workers=max(1, int(self.run_cfg.get("parallel") or 2))) as pool:
            futs = [pool.submit(district, s) for s in self.slugs if self.led.dist(s)["state"] != NR]
            err = None
            for f in futs:
                try:
                    f.result()
                except Fatal as e:
                    err = err or e
            if err:
                raise err
        if not self.active():
            return
        self.stage(None, "slotsbatch", lambda: self.slot_stage(None, "slotsbatch", "slotsbatch", ["accept-common", "final-acceptance"], "given",
                                                                "填 accept-common 與 final-acceptance 兩份批級單剩下的槽（資料來自各區頁、紅隊報告、fixes、計畫）。"))
        self.verify_loop("accept")
        for s in self.active():
            self.stage(s, "hero", lambda s=s: self.s_hero(s))
        if not self.active():
            return
        self.stage(None, "chain", self.s_chain)
        if not self.active():
            return
        self.verify_loop("final")
        if not self.active():
            return
        self.stage(None, "commit", self.s_commit)
        self.post_commit()

    def post_commit(self):
        """commit 之後：push／CI／本批圖驗證 → （成功才）教訓 → 收尾。push 沒成功不跑教訓（改動不會有人 commit，只會髒了樹）。"""
        pushed = False
        if self.hold_push() and self.led.d.get("end_state") != "DIRTY_AFTER_COMMIT" and self.led.stage(None, "commit")["state"] == DONE \
                and self.led.stage(None, "push")["state"] != DONE:
            return self.hold_here()                              # hold_push：本機 commit 完就停；不 push、不 CI／verify、不教訓、不收官、不接力
        if self.led.d.get("end_state") != "DIRTY_AFTER_COMMIT" and self.led.stage(None, "commit")["state"] == DONE:
            pushed = self.stage(None, "push", self.s_push)
        if pushed:
            self.stage(None, "lessons", self.s_lessons)
        else:
            self.led.note("push 沒成功或 commit 後樹不乾淨：不跑教訓階段")
        self.stage(None, "wrap", lambda: self.s_wrap(pushed))
        if self.args.relay and pushed and not self.fake and not self.led.d.get("end_state"):
            self.relay_next()

    def hold_push(self):
        """batch.yaml 的 run.hold_push 或命令列 --hold-push，任一個為真就在本機 commit 後停手等放行。"""
        return bool(self.run_cfg.get("hold_push")) or bool(getattr(self.args, "hold_push", False))

    def hold_here(self):
        sha = (self.led.d.get("head1") or self.head() or "?")
        rc, stat = self.sh("git_show", ["git", "show", "--stat", "--format=%h %s", sha], timeout=60) if self.git else (0, "")
        with self.led.lock:
            self.led.d["end_state"] = HOLD_STATE
            self.led.d["hold_sha"] = sha[:8]
            self.led.d["hold_stat"] = (stat or "").strip()[-4000:]
            self.led.save()
        self.led.note(f"hold_push：已本機 commit {sha[:8]}，沒有 push；放行＝拿掉 hold_push（batch.yaml 的 run.hold_push 或 --hold-push）後同一條指令再跑")
        self.log(f"HOLD_PUSH：已本機 commit {sha[:8]}，等放行（不 push）")

    def relay_next(self):
        pend = self.B.pending
        if not pend:
            self.led.note("接力：已無下一批")
            return
        nr = [s for s in self.slugs if self.led.dist(s)["state"] == NR]
        if nr:
            self.led.note("接力：" + NR_HOLD_MSG.format(nr="、".join(nr)) + "（不寫下一批 batch.yaml）")
            return
        nw, _ = relay_write(self.W, self.cfgraw, self.led.d.get("commit_go") or [])
        self.led.note(f"接力：已寫 {nw}/batch.yaml；請用同一條指令開下一批（腳本不遞迴自啟，避免失控）"
                      + (f"；本批 NEEDS_REVIEW 區 {nr} 不在 done_batches，仍待人工處理" if nr else ""))


class Fatal_preflight(Fatal):
    pass


# ============================================================================ 下一批接力與找下一批
EXIT_NONE = 50          # --find-next：沒有任何待跑的批
BATCH_DIR_RE = re.compile(r"geo-[a-z]+-b\d+")


NR_HOLD_MSG = "上一批有 NR 區：{nr}，處理後才接"


def relay_write(wdir: Path, cfgraw: dict, commit_go, nr=()):
    """依 pending_batches 把下一批 batch.yaml 寫到 <wdir 的上層>/geo-<cc>-b<N>/（已存在就不動）。date 改成「寫入當天」，不沿用上一批的舊日期。
    回 (新工作夾 Path, 是否這次新寫)；沒有下一批回 (None, False)。
    nr：上一批有 NEEDS_REVIEW 區就不寫（二輪驗收中5：done_batches 只記 GO 區，NR 區處理完前接力，下一批 preflight 必擋且訊息不明）。"""
    if nr:
        return None, False
    pend = [(int(x["batch"]), list(x["districts"])) for x in (cfgraw.get("pending_batches") or [])]
    if not pend:
        return None, False
    nb, nd = pend[0]
    cc = cfgraw["city_code"]
    nw = wdir.parent / f"geo-{cc}-b{nb}"
    if (nw / "batch.yaml").exists():
        return nw, False
    new = dict(cfgraw)
    new["batch"] = nb
    new["districts"] = nd
    new["date"] = datetime.date.today().isoformat()
    new["done_batches"] = list(cfgraw.get("done_batches") or []) + [{"batch": int(cfgraw["batch"]), "districts": list(commit_go or [])}]
    new["pending_batches"] = [{"batch": b, "districts": d} for b, d in pend[1:]]
    nw.mkdir(exist_ok=True)
    atomic_write(nw / "batch.yaml", yaml.safe_dump(new, allow_unicode=True, sort_keys=False))
    return nw, True


def _pid_alive(lock: Path):
    """持鎖行程的 pid（活著且起始時間相符；無法確認也當作活著，寧可說「進行中」）；否則 None。"""
    try:
        first = lock.read_text().splitlines()[0]
    except (OSError, IndexError):
        return None
    pid, st = lock_owner_state(first)
    return pid if st in ("alive", "unknown") else None


def batch_state(wdir: Path):
    """只讀台帳判斷一批的狀態：(代碼, 說明, ledger dict)。代碼 none｜running｜fatal｜problem｜partial｜finished。"""
    lp = wdir / "ledger.json"
    if not lp.exists():
        return "none", "未開跑（沒有台帳）", {}
    try:
        led = json.loads(lp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "partial", "台帳讀不出來", {}
    pid = _pid_alive(wdir / "run.lock") if (wdir / "run.lock").exists() else None
    if pid:
        return "running", f"進行中（pid {pid}），不要重複啟動", led
    if led.get("fatal"):
        return "fatal", f"整批中止（用量上限／登入類）：{str(led['fatal'])[:80]}；額度恢復後用同一條指令續跑", led
    wrap = (led.get("batch_stages") or {}).get("wrap", {}).get("state")
    if led.get("end_state") == HOLD_STATE:
        return "hold", f"等放行：已本機 commit {led.get('hold_sha') or '?'}、尚未 push；拿掉 hold_push 後同一條指令再跑（現在不可啟動）", led
    if led.get("end_state") in AFTER_STATES + ABORT_STATES:
        return "problem", f"收尾狀態 {led['end_state']}（已 commit 或整批作廢）：先看 SUMMARY.md，不要直接續跑", led
    if wrap == DONE:
        return "finished", "已完成", led
    return "partial", "上次中途停了（kill／NEEDS_REVIEW 全區／未到收官）；同一條指令續跑", led


def find_next(root: Path = None, out=print):
    """掃 <root>/geo-<城市碼>-b<批號>/batch.yaml（嚴格 geo-[a-z]+-b\\d+），只讀台帳；
    已完成且下一批還沒寫的，依 pending_batches 寫下一批（沿用 relay_write）。印每個待處理批的 batch.yaml 絕對路徑、批號、區名。
    回 (退出碼, 清單)：有可啟動的批＝0；沒有＝EXIT_NONE。不建 Batch、不呼叫 go()。"""
    root = root or (ROOT.parent / "_workspace")

    def scan():
        ds = [d for d in root.iterdir() if d.is_dir() and BATCH_DIR_RE.fullmatch(d.name) and (d / "batch.yaml").is_file()]
        return sorted(ds, key=lambda d: (d.name.split("-")[1], int(d.name.rsplit("b", 1)[1])))

    def load(d):
        try:
            return yaml.safe_load((d / "batch.yaml").read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            out(f"（略過 {d / 'batch.yaml'}：yaml 讀不出來）")
            return None
    wrote, held = [], []
    for d in scan():                      # 已完成的批：下一批還沒寫就寫（有 NR 區的不寫）
        cfg = load(d)
        if cfg is None:
            continue
        st, why, led = batch_state(d)
        if st == "finished":
            nrs = [x for x, v in (led.get("districts") or {}).items() if v.get("state") == NR]
            if nrs:
                if cfg.get("pending_batches"):
                    held.append((d, nrs))
                continue
            nw, created = relay_write(d, cfg, led.get("commit_go") or cfg.get("districts") or [])
            if created:
                wrote.append(nw)
    found, led_of = [], {}
    for d in scan():
        cfg = load(d)
        if cfg is None:
            continue
        st, why, led = batch_state(d)
        if st == "finished":
            continue
        names = {}
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("fill_brief_find", ROOT / "scripts" / "fill_brief.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            fbB = mod.Batch(d / "batch.yaml")
            names = {x: fbB.name(x) for x in fbB.slugs}
        except Exception:
            pass
        led_of[str(d)] = led
        found.append((d / "batch.yaml", cfg, st, why, [f"{names.get(x, x)}({x})" for x in (cfg.get("districts") or [])]))
    if wrote:
        out("已依 pending_batches 寫下一批：" + "、".join(str(w / "batch.yaml") for w in wrote))
    for d, nrs in held:
        out(f"{d.name}：" + NR_HOLD_MSG.format(nr="、".join(nrs)) + "（沒有寫下一批 batch.yaml）")
    if not found:
        out(f"沒有待跑的批：掃過 {root} 下所有 geo-<城市碼>-b<批號>/batch.yaml，都已完成、且沒有可接續的下一批。")
        return EXIT_NONE, []
    runnable = [f for f in found if f[2] in ("none", "partial", "fatal")]
    for bp, cfg, st, why, dn in found:
        out(f"BATCH_YAML={bp}")
        out(f"  批 {cfg.get('batch')}｜{cfg.get('city_name', cfg.get('county'))}｜{'、'.join(dn)}｜狀態：{why}")
        if (cfg.get("run") or {}).get("hold_push") and st != "hold":
            out("  ★ 本批 run.hold_push 開著：本機 commit 後停手（退出碼 70、不 push），等 David 放行（拿掉 hold_push 後同一條指令再跑）")
        if st == "partial" and cfg.get("districts") and all((led_of.get(str(bp.parent)) or {}).get("districts", {}).get(x, {}).get("state") == NR for x in cfg["districts"]) \
                and (led_of.get(str(bp.parent)) or {}).get("batch_stages", {}).get("commit", {}).get("state") != DONE:
            out("  ★ 全區 NEEDS_REVIEW、沒有 commit：同一條指令再跑不會重試卡住的區；原因排除後由人決定，可加 --retry-nr（把卡住的區從那個階段重設為 PENDING 再跑；對話不自行重跑）")
        if st in ("none", "partial", "fatal"):
            out(f"  啟動：cd {ROOT} && nohup caffeinate -i .venv/bin/python3 scripts/run_batch.py --batch {bp} > {bp.parent}/run.out 2>&1 &")
    if len(found) > 1:
        out(f"共 {len(found)} 個待處理的批（上面全列）；可啟動 {len(runnable)} 個。多於一個時不要同時開，先問 David。")
    if not runnable:
        out("沒有可直接啟動的批（上面是進行中或收尾異常、需人工處理者）。")
        return EXIT_NONE, found
    return 0, found


def shlex_quote(a):
    import shlex
    return shlex.quote(str(a))


# ============================================================================ 假 claude 替身
SHORT = {"fail_once": ["error", "ok"], "fail_always": ["error"], "usage_limit": ["usage_limit"], "timeout_pass": ["timeout_files"],
         "timeout_fail": ["timeout"], "ok": ["ok"]}


def fake_claude_main(argv):
    env = os.environ
    fd = Path(env["RB_FAKE_DIR"])
    slug, skey, att = env["RB_SLUG"], env["RB_STAGE"], int(env["RB_ATTEMPT"])
    tree, work = Path(env["RB_TREE"]), Path(env["RB_WORK"])
    sid = argv[argv.index("--session-id") + 1] if "--session-id" in argv else "fake"
    beh = (yaml.safe_load((fd / "behavior.yaml").read_text(encoding="utf-8")) if (fd / "behavior.yaml").exists() else None) or {}
    sec = (beh.get("batch") if slug == "_batch" else (beh.get("districts") or {}).get(slug)) or {}
    modes = sec.get(skey, sec.get("*", "ok"))
    modes = SHORT.get(modes, [modes]) if isinstance(modes, str) else list(modes)
    modes = [SHORT.get(m, [m])[0] if isinstance(m, str) and m in SHORT else m for m in modes]
    mode = modes[min(att - 1, len(modes) - 1)]
    with open(work / "fake-claude.pids", "a") as pf:           # 測試用：記下每個假 claude 的 pid，檢查被終止／清掉
        pf.write(f"{os.getpid()} {slug}.{skey}\n")
    delay = (beh.get("delay") or {}).get(f"{slug}.{skey}")
    if delay:
        time.sleep(float(delay))

    def sync_steps(phase):
        """測試用：把兩個並行呼叫的先後次序釘死（touch／wait 同步檔、wait_gone 等某檔裡的字消失）。等待一律有上限（150 秒），逾時寫 sync/TIMEOUT 讓測試明確失敗、不卡住。"""
        for st in ((beh.get("sync") or {}).get(f"{slug}.{skey}") or {}).get(phase) or []:
            if st.get("attempt") and int(st["attempt"]) != att:
                continue
            sd = work / "sync"
            sd.mkdir(exist_ok=True)
            if "touch" in st:
                (sd / st["touch"]).write_text("1")
            cond, nm = None, None
            if "wait" in st:
                nm, cond = st["wait"], (lambda n=st["wait"]: (sd / n).exists())
            if "wait_gone" in st:
                g = st["wait_gone"]
                nm = f"gone:{g['path']}"
                cond = lambda g=g: (not (tree / g["path"]).exists()) or g["text"] not in (tree / g["path"]).read_text(encoding="utf-8")
            if cond:
                for _ in range(1500):
                    if cond():
                        break
                    time.sleep(0.1)
                else:
                    with open(sd / "TIMEOUT", "a") as fh:
                        fh.write(f"{slug}.{skey} {nm}\n")
    sync_steps("pre")
    variant = None
    if isinstance(mode, str) and "@" in mode:
        mode, variant = mode.split("@", 1)

    def emit(subtype="success", is_error=False, result="ok", extra=None, turns=7, code=0):
        d = {"type": "result", "subtype": subtype, "is_error": is_error, "terminal_reason": "completed", "result": result, "num_turns": turns,
             "session_id": sid, "total_cost_usd": 0.0123, "permission_denials": [], "duration_ms": 4200,
             "usage": {"input_tokens": 6, "cache_creation_input_tokens": 2000, "cache_read_input_tokens": 30000, "output_tokens": 500}}
        d.update(extra or {})
        print(json.dumps(d, ensure_ascii=False))
        sys.exit(code)

    def apply_files():
        base = skey.split("_r")[0]
        for k in (skey, base):
            for sub in (f"{slug}@{variant}" if variant else None, slug):
                if not sub:
                    continue
                d = fd / "files" / k / sub
                if d.exists():
                    for part, dst in (("tree", tree), ("work", work)):
                        for f in (d / part).rglob("*") if (d / part).exists() else []:
                            if f.is_file():
                                (dst / f.relative_to(d / part)).parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(f, dst / f.relative_to(d / part))
                    return
        for b in [x for x in env.get("RB_BRIEFS", "").split(",") if x]:   # 裸【填】：就地替換
            if Path(b).exists():
                Path(b).write_text(Path(b).read_text(encoding="utf-8").replace("【填】", "（假）").replace("（超大填值）" if skey.endswith("_lint") else "\0", ""), encoding="utf-8")   # 超大值只有 lint 回饋那輪才壓回
        for t in [x for x in env.get("RB_TODOS", "").split(",") if x and Path(x).exists()]:    # 填槽：自動把骨架填成 fixture 值
            sk = yaml.safe_load(Path(t).read_text(encoding="utf-8")) or {}
            name = Path(t).name.replace(".todo.yaml", ".yaml")
            vals = {k: ("<<DELETE_LINE>>" if k.split("#")[0] == "…" else "（假模型填值）") for k in sk}
            if mode == "big" and vals:      # 體積超限情境：第一槽塞超大值，由 lint 回饋的就地修正一輪壓回
                k0 = next(iter(vals))
                vals[k0] = "（超大填值）" * 4000
            atomic_write(work / "slots" / name, yaml.safe_dump(vals, allow_unicode=True))

    if mode == "usage_limit":
        emit("success", True, "You've hit your usage limit · resets 3pm", {"terminal_reason": "api_error", "api_error_status": 429}, 1, 1)
    if mode == "rate_limit":
        emit("success", True, "API Error: 429 rate_limit_error", {"terminal_reason": "api_error", "api_error_status": 429}, 1, 1)
    if mode == "error":
        emit("success", True, "Execution error: tool crashed", {"terminal_reason": "error"}, 12, 1)
    if mode == "error_early":
        emit("success", True, "Execution error: tool crashed", {"terminal_reason": "error"}, 1, 1)
    if mode in ("ok", "big", "timeout_files", "max_turns_files"):
        apply_files()
        for w in (beh.get("stray") or {}).get(f"{slug}.{skey}", []) or []:     # 測試用：模擬模型越界寫檔（路徑相對暫存樹）
            if w.get("attempt") and int(w["attempt"]) != att:
                continue
            fp = tree / w["path"]
            fp.parent.mkdir(parents=True, exist_ok=True)
            with open(fp, "a" if w.get("append") else "w", encoding="utf-8") as fh:
                fh.write(w.get("text", "stray\n"))
            if w.get("git_commit"):          # 模擬「別的 session 在本批進行中 commit 了同一個檔」（暫存樹是真 git 時）
                subprocess.run(["git", "add", "--", w["path"]], cwd=tree, capture_output=True)
                subprocess.run(["git", "commit", "-q", "-m", "foreign session commit", "--", w["path"]], cwd=tree, capture_output=True)
        sync_steps("post")
    if mode in ("timeout", "timeout_files"):
        time.sleep(float(env.get("RB_TIMEOUT", "5")) + 60)
    if mode in ("max_turns", "max_turns_files"):
        d = {"type": "result", "subtype": "error_max_turns", "is_error": True, "terminal_reason": "max_turns", "num_turns": 999, "session_id": sid,
             "errors": ["Reached maximum number of turns"], "permission_denials": []}
        print(json.dumps(d))
        sys.exit(1)
    emit()


# ============================================================================ 假模型夾（測試夾具）
def make_fixture(fdir: Path, county="taoyuan", slugs=("guishan", "xinwu")):
    py = str(PY_REPO if PY_REPO.exists() else sys.executable)
    fdir.mkdir(parents=True, exist_ok=True)
    plan = (ROOT / "docs" / f"{county}-writing-plan.md").read_text(encoding="utf-8").splitlines()
    for s in slugs:
        name = {"guishan": "龜山區", "xinwu": "新屋區"}.get(s, s)
        page = (ROOT / "content" / county / f"{s}.md").read_text(encoding="utf-8")
        sk = subprocess.run([py, "scripts/fact_gate.py", f"content/{county}/{s}.md"], cwd=ROOT, capture_output=True, text=True).stdout
        fm = "".join(f"{ln.split()[0]}  1  fixture-quote-{ln.split()[0]}\n" for ln in sk.splitlines() if ln.strip() and not ln.startswith("#"))
        anchors = [ln.strip() for ln in plan if name in ln and len(ln.strip()) > 20 and plan.count(ln) == 1]
        patch = {"items": [{"id": "p1", "scope": f"district:{s}", "anchor": anchors[0][:40] if anchors and sum(a.count(anchors[0][:40]) for a in plan) == 1 else "",
                            "replacement": (anchors[0][:40] + "（fixture 更正）") if anchors else "", "reason": "fixture", "source": "fixture"}]} if anchors else {"items": []}
        if patch["items"] and (not patch["items"][0]["anchor"] or sum(ln.count(patch["items"][0]["anchor"]) for ln in plan) != 1):
            patch = {"items": []}
        if not patch["items"]:                      # 假回應的計畫修補必須非空：高3 的測試靠它證明「失敗區的修補沒進 commit 清單」，空修補會讓測試空轉
            raise SystemExit(f"make_fixture：{s} 在計畫書找不到唯一錨點，產不出非空修補；請檢查 docs/{county}-writing-plan.md")

        def put(stage, part, rel, text):
            p = fdir / "files" / stage / s / part / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        put("redteam", "work", f"redteam/{s}.md", f"# 紅隊 {s}\n\n## §1 結論\n（假）\n\n## R 清單\n- R1【寫作前改】fixture 條\n- R2【不處理】fixture 條\n")
        put("redteam", "work", f"redteam/plan-patch-{s}.yaml", yaml.safe_dump(patch, allow_unicode=True))
        put("write", "tree", f"content/{county}/{s}.md", page)
        put("write", "work", f"{s}-factmap.txt", fm)
        put("write", "work", f"{s}-writer-report.md", f"# {s} writer report\n（假）\n")
        put("check", "work", f"{s}-check.md", f"# {s} 查核\n\nCOUNTS: 高=0 中=1 低=0\n- 中：fixture\n")
        put("fix", "work", f"{s}-fixes.md", f"# {s} fixes\n中 1 條：已改（假）。\n\n## 裁不了\n無\n")
        for r in (1, 2):
            put(f"fixA_r{r}", "work", f"{s}-fixes-fixA_r{r}.md", f"# {s} fixes A r{r}\n（假）\n")
            put(f"fixF_r{r}", "work", f"{s}-fixes-fixF_r{r}.md", f"# {s} fixes F r{r}\n（假）\n")
        put("hero", "work", f"chain/{s}-hero-prompt.txt", "Low aerial view of rolling hills and a river valley seen from a low aerial angle on a clear soft morning, "
                                                          "long gentle grassy slope, no people, no text or signs, no logos, no cliffs, no tribal, no totems, no ethnic costumes")   # 族群排除詞：母本正文提到原住民／平埔族時 chain 的 hero_prompt 閘（L83）要求；真頁面會變，固定帶上
    lines = "\n".join(f"VERDICT {s}: GO" for s in slugs)
    nogo = "\n".join(f"VERDICT {s}: NO-GO\n- 範例條目：content/x.md:1 fixture" if s == slugs[0] else f"VERDICT {s}: GO" for s in slugs)
    for stage, fname, body in (("accept", "accept.md", f"# fresh 驗收\n{lines}\n"), ("accept_r1", "accept-r1.md", f"# 複驗\n{lines}\n"), ("accept_r2", "accept-r2.md", f"# 複驗\n{lines}\n"),
                               ("final", "final-acceptance.md", f"# 最後驗收\n{lines}\n\n## C 給下一批的教訓\n- 無新教訓（fixture）\n"),
                               ("final_r1", "final-acceptance-r1.md", f"# 複驗\n{lines}\n"), ("final_r2", "final-acceptance-r2.md", f"# 複驗\n{lines}\n")):
        p = fdir / "files" / stage / "_batch" / "work" / fname
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    for stage, fname, body in (("accept", "accept.md", f"# fresh\n{nogo}\n"), ("final", "final-acceptance.md", f"# 最後驗收\n{nogo}\n\n## C 給下一批的教訓\n- 無新教訓（fixture）\n")):
        p = fdir / "files" / stage / "_batch@nogo" / "work" / fname
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    lp = fdir / "files" / "lessons" / "_batch" / "tree" / "docs" / "LESSONS-towns.md"
    lp.parent.mkdir(parents=True, exist_ok=True)
    lp.write_text((ROOT / "docs" / "LESSONS-towns.md").read_text(encoding="utf-8") + "\n<!--fx-->\n", encoding="utf-8")
    p = fdir / "files" / "lessons" / "_batch" / "work" / "template-proposals.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# template 提案（假）\n- 無\n", encoding="utf-8")
    if not (fdir / "behavior.yaml").exists():
        (fdir / "behavior.yaml").write_text("# 預設全成功。範例：\n# districts:\n#   guishan: {write: fail_always, check: [error, ok]}\n# batch: {accept: usage_limit}\n"
                                            "# delay: {\"guishan.redteam\": 3}\n# ext_fail: [\"upload:taoyuan-guishan\"]\n", encoding="utf-8")
    return fdir


def min_batch_yaml(work: Path, county="taoyuan", slugs=("xinwu", "guishan"), run=None):
    cfg = {"county": county, "city_code": "ty", "city_name": "桃園", "city_full": "桃園市", "total_districts": 13, "batch": 5, "date": "2026-12-04",
           "districts": list(slugs),
           "done_batches": [{"batch": 1, "districts": ["taoyuan-district", "daxi"]}, {"batch": 2, "districts": ["zhongli", "luzhu"]},
                            {"batch": 3, "districts": ["longtan", "dayuan"]}, {"batch": 4, "districts": ["fuxing"]},
                            {"batch": 6, "districts": ["pingzhen", "guanyin"]}, {"batch": 7, "districts": ["yangmei", "bade"]}],   # 6、7 批 repo 已上線：假樹是 repo 複本，done_batches 要跟著寫，否則 preflight 的完成數比對（towns_status）誤報
           "culture_bureau": "桃園市政府文化局", "page_ids": {"taoyuan-district": "taoyuan-taoyuan"}, "city_page_id": "taoyuan"}
    if run:
        cfg["run"] = run
    work.mkdir(parents=True, exist_ok=True)
    (work / "batch.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return work / "batch.yaml"


def copy_batch_yaml_pending(src: Path, dst: Path):
    """find-next 的測試要有下一批可接：把 min_batch_yaml 為對齊 repo 現況而放進 done_batches 的 6、7 批（批號 > 本批）還原成 pending_batches 再複製。"""
    cfg = yaml.safe_load(src.read_text(encoding="utf-8"))
    n = int(cfg["batch"])
    cfg["pending_batches"] = [x for x in cfg["done_batches"] if int(x["batch"]) > n]
    cfg["done_batches"] = [x for x in cfg["done_batches"] if int(x["batch"]) <= n]
    dst.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")


# ============================================================================ selftest
def selftest():
    ok = True

    def check(name, cond, extra=""):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name + (f"：{extra}" if (extra and not cond) else ""), flush=True)
        ok = ok and bool(cond)
    # 0) 區名剝尾（區鎮鄉市；剝完少於 2 字不剝）
    for nm, want in (("中壢區", "中壢"), ("集集鎮", "集集"), ("仁愛鄉", "仁愛"), ("南投市", "南投"), ("新市區", "新市"), ("北區", "北區"), ("新市", "新市")):
        check(f"S0 strip_district_suffix {nm}→{want}", strip_district_suffix(nm) == want, strip_district_suffix(nm))
    check("S0 計畫 §3 列含鎮鄉市（批號列解析）", plan_batch_rows("| NT-S1 | 批 1 | **集集鎮、竹山鎮** | x |") == {1: {"集集", "竹山"}})
    # 1) 判定表（冒煙測試 T4／T5 的實測長相＋用量上限的假想長相）
    C = Batch.classify
    mk = lambda out, rc=0, err="", to=False: Res(rc, out, err, to)
    j = lambda **k: json.dumps(k)
    check("成功", C(mk(j(subtype="success", is_error=False, result="ok", num_turns=3)))[0] == "ok")
    check("T4 撞 max_turns（無 result 欄、exit 1）", C(mk(j(subtype="error_max_turns", is_error=True, terminal_reason="max_turns", num_turns=2), 1))[0] == "max_turns")
    check("T5 未登入（subtype 仍 success 但 is_error）＝fatal", C(mk(j(subtype="success", is_error=True, terminal_reason="api_error", result="Not logged in · Please run /login"), 1))[0] == "fatal")
    check("T5 未知模型 404＝一般錯誤、不是 fatal", C(mk(j(subtype="success", is_error=True, terminal_reason="api_error", api_error_status=404, result="There's an issue with the selected model"), 1))[0] == "error")
    check("用量上限字樣＝fatal", C(mk(j(subtype="success", is_error=True, result="Claude usage limit reached. Your limit will reset at 3pm"), 1))[0] == "fatal")
    check("429＝fatal", C(mk(j(subtype="success", is_error=True, api_error_status=429, result="x"), 1))[0] == "fatal")
    check("成功階段 result 提到 429／rate limit 不算 fatal（防誤停整批）", C(mk(j(subtype="success", is_error=False, result="Wikimedia 429 rate limit, retried ok")))[0] == "ok")
    check("max_turns 文字不誤判", C(mk(j(subtype="error_max_turns", is_error=True, errors=["Reached maximum number of turns (1)"]), 1))[0] == "max_turns")
    check("逾時", C(mk("", -9, "", True))[0] == "timeout")
    check("非 JSON、rc≠0、含 login 字樣＝fatal", C(mk("", 1, "Please run /login"))[0] == "fatal")
    check("非 JSON、rc≠0、一般錯誤", C(mk("", 1, "segfault"))[0] == "error")
    # 2) argv／env
    _tmpb = Path(tempfile.mkdtemp(prefix="rb_cfg_")) / "batch.yaml"
    _tmpb.write_text("county: x\n", encoding="utf-8")

    class A:
        batch = str(_tmpb)
        fake_model = None
        fake_timeout_s = None
        make_exclude = False
        relay = False
    b = Batch(A)
    argv = b.claude_argv("PROMPT", b.mcfg("write"), "SID")
    check("argv：-p 後緊跟 prompt、含必要旗標、不含 --bare", argv[1:3] == ["-p", "PROMPT"] and "--bare" not in argv and all(f in argv for f in (
        "--model", "--max-turns", "--autocompact", "--output-format", "--session-id", "--permission-mode", "--permission-prompts", "--setting-sources", "--allowedTools")), argv)
    b.fake = False
    os.environ["ANTHROPIC_API_KEY"] = "x"
    env = b.model_env("a", "write", 1)
    check("env：LINE_CHAT_CHANNEL 有、ANTHROPIC_API_KEY 被移除", env.get("LINE_CHAT_CHANNEL") == "geo-batch" and "ANTHROPIC_API_KEY" not in env)
    del os.environ["ANTHROPIC_API_KEY"]
    check("預設上限＝規格值", b.mcfg("write")["turns"] == 260 and b.mcfg("write")["timeout_s"] == 180 * 60 and b.mcfg("check")["timeout_s"] == 120 * 60
          and b.mcfg("write")["autocompact"] == 300000 and b.mcfg("check")["autocompact"] == 200000)
    # 3) 台帳：RUNNING→PENDING、原子寫
    with tempfile.TemporaryDirectory(prefix="rb_st_") as tmp:
        tp = Path(tmp)
        led = Ledger(tp / "l.json", 5, "x")
        led.update("a", "write", state=RUNNING)
        led2 = Ledger(tp / "l.json", 5, "x")
        check("啟動時 RUNNING 重設為 PENDING", led2.stage("a", "write")["state"] == PENDING)
        # 4) 鎖：活的 pid 拒絕、死的 pid 接手
        class A2(A):
            batch = str(tp / "batch.yaml")
        (tp / "batch.yaml").write_text("county: x\n")
        b2 = Batch(A2)
        (tp / "run.lock").write_text(f"{os.getppid()} x\n")
        check("run.lock 被活的行程占用＝拒絕（不等待）", b2.acquire_lock()[0] is False)
        (tp / "run.lock").write_text("999999 x\n")
        check("run.lock 殘留死 pid＝接手", b2.acquire_lock()[0] is True)
        (tp / "run.lock").unlink(missing_ok=True)
    check("chain_run selftest", subprocess.run([sys.executable, str(HERE.parent / "chain_run.py"), "--selftest"], capture_output=True).returncode == 0)
    # 中7：工具白名單的形狀（sed 只准 -n、不給 -i；範本要跑的小工具有 -I 與非 -I 兩種寫法；唯讀階段沒有 git／trash／rm 寫入）
    check("中7 白名單：有 sed -n、沒有裸 sed *；geo_peek（含 -I）在白名單內；沒有 git add／commit／push／rm／trash",
          "Bash(sed -n *)" in SHELL_TOOLS and "Bash(sed *)" not in SHELL_TOOLS and "Bash(sed -i" not in SHELL_TOOLS
          and "Bash(.venv/bin/python3 scripts/geo_peek.py *)" in SHELL_TOOLS and "Bash(.venv/bin/python3 -I scripts/geo_peek.py *)" in SHELL_TOOLS
          and not any(x in SHELL_TOOLS for x in ("git add", "git commit", "git push", "Bash(rm", "Bash(trash")), "")
    # C) 契約自測：假模式替身的輸出，要能被「正式模式用的同一個解析函式」吃進去，而且那個函式要吃得下真腳本的真輸出。
    #    真輸出樣本取自 2026-12-05 對真腳本的實跑（collect＝geo_collect.py --stage prep 桃園 pingzhen／guanyin；其餘見各樣本旁的來源行）。
    #    教訓：替身曾印「乾淨」格式（OUTDIR=／純 JSON），真腳本多印的 stderr 行（keyring、逐張連線驗圖）把解析弄壞，而自測因為替身不印所以永遠綠。
    import types
    REAL_COLLECT_PINGZHEN = (  # geo_collect.py:main 的 print（第 1 行標頭、第 2 行 OUTDIR、末行 STATUS）；2026-12-05 實跑 rc=0、193s
        "# geo_collect 平鎮區（taoyuan/pingzhen）stage=prep　2026-12-05 21:04:21　耗時 193s\n"
        "OUTDIR: /tmp/x/collect/pingzhen/prep-20261205-2101\n"
        "腳本 sha256:e18a77348399（git 8e3f1f7）　設定 docs/taoyuan-sources.yaml\n"
        "## 1 BOCH [OK]　live 13/13、備援 0、缺 0\n"
        "## 5 Commons [OK]　候選 30、可用 27（縮圖 GET 200＋有作者授權＋未被他頁用＋寬≥800）、API 7 次、失敗 0（commons.tsv）\n"    # 2026-12-05 21:37 真跑的字樣
        "## 6 拼版 [OK]　/tmp/x/collect/pingzhen/prep-20261205-2101/contact-1.jpg\n"
        "STATUS: OK\n")
    REAL_COLLECT_GUANYIN = (  # 2026-12-05 21:05 實跑 guanyin rc=0、83s 的前 3 行與末行（中間 ## 行略）
        "# geo_collect 觀音區（taoyuan/guanyin）stage=prep　2026-12-05 21:05:44　耗時 83s\n"
        "OUTDIR: /tmp/x/collect/guanyin/prep-20261205-2104\n"
        "腳本 sha256:e18a77348399（git 8e3f1f7）　設定 docs/taoyuan-sources.yaml\n"
        "STATUS: OK\n")
    REAL_TS_STDOUT = (  # towns_status.py taoyuan --check-images --json 的 stdout（只留一個 unit；欄位照真輸出）；2026-12-05 實跑 rc=0
        '[\n  {\n    "county": "桃園市",\n    "county_id": "taoyuan",\n    "county_page": true,\n    "units": [\n      {\n        "id": "taoyuan-taoyuan",\n'
        '        "name": "桃園區",\n        "md": "content/taoyuan/taoyuan-district.md",\n        "done": true,\n        "blocked_at": null,\n        "chars": 4904,\n'
        '        "teach_chars": 1722,\n        "teach_ratio": 0.351141924959217,\n        "lede_chars": 80,\n        "ai_prose": [],\n        "images": 7,\n'
        '        "images_bad": [],\n        "sources": 18,\n        "page": true,\n        "hero": true,\n        "hero_off": false,\n        "notes": []\n      }\n    ]\n  }\n]\n')
    REAL_TS_STDERR = "逐張連線驗圖（62 張）…\n"          # towns_status.py:332，--check-images 時印在 stderr；runner 把 stderr 串在 stdout 後面
    REAL_GWS_GET = ('{\n  "id": "13_LL0Fp47qtgSu6m80ZF5yMG960LfTW4",\n  "name": "taoyuan-guishan",\n  "parents": [\n    "1JGRyJhoRQyuPCF4UMp92mhSWcXkc4fkY"\n  ],\n  "trashed": false\n}\n')
    REAL_GWS_LIST = '{\n  "files": [\n    {\n      "id": "13_LL0Fp47qtgSu6m80ZF5yMG960LfTW4",\n      "name": "taoyuan-guishan"\n    }\n  ]\n}\n'
    REAL_GWS_STDERR = "Using keyring backend: keyring\n"   # gws 每次呼叫都在 stderr 印（2026-12-05 gws drive files get／list 實測）
    REAL_UPLOAD_DRY = ("Drive 根夾 1JGRyJhoRQyuPCF4UMp92mhSWcXkc4fkY｜本機待處理 2 夾\n[hero] 本機 180｜Drive 已有 247｜要傳 0\n"
                       "[taoyuan-guishan] 本機 7｜Drive 已有 7｜要傳 0\n（dry-run）會上傳 0 檔，已存在 187 檔。沒有實際動作。\n")   # upload_images_to_drive.py <id> hero --dry-run 實跑
    REAL_UPLOAD_DRY_NEW = "\n[taoyuan-pingzhen] （dry-run）會建新夾，上傳 7 檔\n"   # upload_images_to_drive.py:128 的 f-string（夾不存在時）
    REAL_UPLOAD_NEW = "新建的子夾：\n  · taoyuan-pingzhen  1AbCdEfGhIjKlMnOpQrStUvWxYz012345  → 無直接授權（應為繼承自根夾）\n"   # :169 的 f-string
    REAL_GATE = ("- 字數：body_chars=4881（距 5,000 餘 +119）；教學特點 1743 字＝35.7%（距 35% 餘 34 字）\n- fact_gate：✓ 機械閘通過：88 條全部指得到（sources 25 條）；--fetch 引文命中 81、無法取得 7\n"
                 "| G01 | 模板 §I；towns_status.parse | frontmatter 可解析 | 0 | 0 | 0 |\n| G15 | L66 | 某規則 | 0 | 0 | 2 |\n")   # 摘要行與 G01 列取自 2026-12-05 對 content/taoyuan/guishan.md 的真 gate.md；G15 列是合成的（真跑 SKIP 全 0），只為測 SKIP>0 的分支
    cb = types.SimpleNamespace(county="taoyuan", tree=ROOT, real_git=False, beh=lambda: {},
                               led=types.SimpleNamespace(stage=lambda sl, k: {"state": PENDING}),
                               sh_real=lambda tag, argv: (0, REAL_TS_STDOUT))
    stub = lambda tag, argv: Batch.ext_stub(cb, tag, argv)
    with tempfile.TemporaryDirectory(prefix="rb_ct_") as ctmp:
        # C1 collect：舊解析只認 OUTDIR=（等號）→ 真輸出是冒號 → 舊解析拿不到路徑（這就是修之前自測會紅的那條）
        old_collect = lambda text: (re.search(r"OUTDIR=(\S+)", text) or [None, None])[1]
        check("C1 collect：真輸出（pingzhen／guanyin）新解析拿得到 OUTDIR；舊的 OUTDIR= 解析拿不到（＝修前會紅）",
              parse_collect_outdir(REAL_COLLECT_PINGZHEN) == "/tmp/x/collect/pingzhen/prep-20261205-2101" and parse_collect_outdir(REAL_COLLECT_GUANYIN).endswith("guanyin/prep-20261205-2104")
              and old_collect(REAL_COLLECT_PINGZHEN) is None and parse_collect_outdir("OUTDIR=/a/b\n") == "/a/b")
        so = stub("collect", ["x", "--slug", "guishan", "--stage", "prep", "--out", ctmp, "--commons-wait-single", str(COMMONS_FIRST_PASS_WAIT[0]), "--commons-wait-total", str(COMMONS_FIRST_PASS_WAIT[1])])
        real2 = REAL_COLLECT_PINGZHEN.splitlines()[1]
        check("C1 collect 替身：rc 0、同一個解析函式拿得到、第 2 行同真輸出的形狀（OUTDIR: 路徑）、有標頭與末行 STATUS",
              so[0] == 0 and parse_collect_outdir(so[1]) and Path(parse_collect_outdir(so[1])).is_dir() and so[1].splitlines()[1].startswith("OUTDIR: ") and real2.startswith("OUTDIR: ")
              and so[1].startswith("# geo_collect ") and so[1].rstrip().splitlines()[-1].startswith("STATUS: "), so[1][:200])
        # C2 towns_status --check-images --json：stdout JSON 後面串著 stderr 一行
        real_ts = REAL_TS_STDOUT + REAL_TS_STDERR
        try:
            json.loads(real_ts[real_ts.index("["):])
            naive_bad = False
        except ValueError:
            naive_bad = True
        check("C2 check_images：真輸出（JSON＋stderr 串接）舊的 json.loads(out[index:]) 會 Extra data；chain_run.towns_units 讀得出",
              naive_bad and chain_run.towns_units(real_ts)["taoyuan-taoyuan"]["images"] == 7 and chain_run.towns_units(REAL_TS_STDOUT)["taoyuan-taoyuan"]["done"] is True)
        so = stub("check_images", ["x", "scripts/towns_status.py", "taoyuan", "--check-images", "--json"])
        check("C2 check_images 替身：結尾帶 stderr 那一行（同真輸出的形狀）、同一個解析函式讀得出", so[0] == 0 and re.search(r"逐張連線驗圖（\d+ 張）…\n$", so[1])
              and re.fullmatch(r"逐張連線驗圖（\d+ 張）…\n", REAL_TS_STDERR) and chain_run.towns_units(so[1]).get("taoyuan-taoyuan", {}).get("images") == 7, so[1][-120:])
        # C3 gws：JSON＋stderr 一行
        try:
            json.loads((REAL_GWS_GET + REAL_GWS_STDERR)[1:])
            naive3 = False
        except ValueError:
            naive3 = True
        sg = stub("gws_get", ["gws", "drive", "files", "get", "--params", json.dumps({"fileId": "FAKEFID-x"})])
        sl_ = stub("gws_list", ["gws", "drive", "files", "list", "--params", json.dumps({"q": "name = 'taoyuan-x' and trashed = false"})])
        gj = lambda t: chain_run.json_from(t, "{")
        check("C3 gws：真輸出（JSON＋keyring 行）舊解析會 Extra data；json_from 讀得出 id／parents／files；替身同形狀（尾巴同一行）同一個函式讀得出",
              naive3 and gj(REAL_GWS_GET + REAL_GWS_STDERR)["parents"] and gj(REAL_GWS_LIST + REAL_GWS_STDERR)["files"][0]["name"] == "taoyuan-guishan"
              and sg[1].endswith(REAL_GWS_STDERR) and sl_[1].endswith(REAL_GWS_STDERR) and gj(sg[1])["parents"] and gj(sl_[1])["files"][0]["id"] == "FAKEFID-taoyuan-x", sg[1][-80:])
        # C4 upload：dry-run 與真上傳的行
        sd = stub("upload_dry", ["x", "scripts/upload_images_to_drive.py", "taoyuan-guishan", "hero", "--dry-run"])
        su = stub("upload", ["x", "scripts/upload_images_to_drive.py", "taoyuan-guishan", "hero"])
        check("C4 upload：真輸出的根夾 ID／要新建的夾／新夾 folderId 都讀得出；替身同一組函式讀得出",
              chain_run.parse_upload_root(REAL_UPLOAD_DRY) == "1JGRyJhoRQyuPCF4UMp92mhSWcXkc4fkY" and chain_run.parse_upload_dry_new(REAL_UPLOAD_DRY) == []
              and chain_run.parse_upload_dry_new(REAL_UPLOAD_DRY_NEW) == ["taoyuan-pingzhen"] and chain_run.parse_upload_new_fid(REAL_UPLOAD_NEW, "taoyuan-pingzhen") == "1AbCdEfGhIjKlMnOpQrStUvWxYz012345"
              and chain_run.parse_upload_root(sd[1]) and chain_run.parse_upload_dry_new(sd[1]) == ["taoyuan-guishan"] and chain_run.parse_upload_new_fid(su[1], "taoyuan-guishan") == "FAKEFID-taoyuan-guishan", sd[1][:120])
        # C5 push：RESULT 行——從真腳本文字抓出它所有可能印的 RESULT 值，逐一餵解析函式；腳本新增值而解析吃不到＝紅
        pw = Path.home() / "MyWork/_scripts/push-and-watch.sh"
        vals = re.findall(r'echo "RESULT=(\w+) run=', pw.read_text(encoding="utf-8")) if pw.exists() else []
        check("C5 push：push-and-watch.sh 每種 RESULT 值（success／failed／run_not_found／auth_failed／timeout／push_failed）解析函式都讀得出，且前面有雜訊行也行",
              set(vals) >= {"success", "failed", "run_not_found", "auth_failed", "timeout", "push_failed"}
              and all(parse_push_result(f"remote: ...\nRESULT={v} run=123 repo=/x\n") == v for v in set(vals)) and parse_push_result("沒有 RESULT 行") is None, str(vals))
        # C6 page_gate：規則總表與摘要行
        check("C6 page_gate：真 gate.md 的 SKIP 規則表與摘要行（字數／教學占比／fact_gate）讀得出", gate_skip_rules(REAL_GATE) == {"G15"}
              and gate_facts(REAL_GATE)["chars"] == "4881" and gate_facts(REAL_GATE)["teach"] == "35.7%" and gate_facts(REAL_GATE)["fact_gate"].startswith("✓"), str(gate_facts(REAL_GATE)))
    # C7 檔名／路徑約定：替身造的檔名要跟真腳本的輸出位置一致（從真腳本原始碼讀常數／f-string，不抄）
    import importlib.util as _iu
    def _load(nm):
        sp = _iu.spec_from_file_location("ct_" + nm, ROOT / "scripts" / f"{nm}.py")
        m = _iu.module_from_spec(sp)
        sp.loader.exec_module(m)
        return m
    ghi = _load("gen_hero_images")
    fi_src = (ROOT / "scripts" / "fetch_images.py").read_text(encoding="utf-8")
    check("C7 檔名約定：hero＝site/img/hero/<id>.webp（gen_hero_images.WEBP_OUT_DIR）；圖＝site/img/<pid>/NN.webp 從 00 起（fetch_images 的 f-string），chain 的 glob 吃得到",
          ghi.WEBP_OUT_DIR == ROOT / "site" / "img" / "hero" and 'IMG_DIR / pid / f"{idx:02d}.webp"' in fi_src and "enumerate(" in fi_src
          and re.fullmatch(r"[0-9][0-9]\.webp", "00.webp") and "[0-9][0-9].webp" in (ROOT / "scripts" / "chain_run.py").read_text(encoding="utf-8"))
    # C8 argv 旗標 canary：run_batch／chain_run 用到的旗標，真腳本還認（有 argparse 的跑 --help；沒有的在原始碼找旗標字串）
    def _help(nm):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / f"{nm}.py"), "--help"], capture_output=True, text=True, timeout=60).stdout
    flags = {"site_xref": ["--county", "--slug", "--name", "--aliases", "--terms", "--homonyms", "--page", "--out"],
             "spec_pack": ["--stage", "--county", "--slug", "--name", "--aliases", "--batch", "--briefs", "--city-code", "--out"],
             "page_gate": ["--county", "--slug", "--work", "--page", "--factmap", "--out", "--no-fetch", "--no-build", "--coverage"],
             "geo_collect": ["--out", "--stage", "--slug", "--county", "--only", "--into", "--deadline", "--commons-wait-single", "--commons-wait-total", "--skip"]}
    miss = {nm: [f for f in fl if f not in _help(nm)] for nm, fl in flags.items()}
    noarg = {"towns_status": ["--json", "--check-images"], "fetch_images": ["--only"], "upload_images_to_drive": ["--dry-run"], "fetch_source_titles": ["--all"], "gen_hero_images": ["--only"]}
    for nm, fl in noarg.items():
        src_ = (ROOT / "scripts" / f"{nm}.py").read_text(encoding="utf-8")
        miss[nm] = [f for f in fl if f'"{f}"' not in src_ and f"'{f}'" not in src_]
    REAL_INTO = ("# geo_collect 平鎮區（taoyuan/pingzhen）--into 補抓 Commons　2026-12-05 21:40:25　耗時 24s\nOUTDIR: /tmp/x/collect/pingzhen/prep-20261205-2137\n"
                 "## 5 Commons [OK]　候選 30、可用 27（縮圖 GET 200＋有作者授權＋未被他頁用＋寬≥800）、API 7 次、失敗 0（commons.tsv）　（2026-12-05 21:40:25 補抓）\n"
                 "## 6 拼版 [OK]　/tmp/x/contact-1.jpg\nSTATUS: OK\n")        # 2026-12-05 真跑 --into 的輸出
    check("C9b 真 --into 補抓輸出：狀態、可用張數、OUTDIR 都解得出（補抓成功不會被誤記成 FAIL）",
          parse_collect_commons(REAL_INTO) == "OK" and parse_commons_usable(REAL_INTO) == 27 and parse_collect_outdir(REAL_INTO) == "/tmp/x/collect/pingzhen/prep-20261205-2137")
    check("C9 collect 摘要的 Commons 行：真輸出樣本解得出狀態與可用張數；補抓（--into）的輸出同一行同一解析；沒有該行回 None",
          parse_collect_commons(REAL_COLLECT_PINGZHEN) == "OK" and parse_commons_usable(REAL_COLLECT_PINGZHEN) == 27 and parse_collect_commons(REAL_COLLECT_GUANYIN) is None
          and parse_collect_commons("## 5 Commons [PARTIAL]　候選 30、可用 11（…）、429 1 次（Retry-After 600s）、已等 0s、放棄：冷卻 601s 超過單次等待上限 60s（Retry-After 600）\n") == "PARTIAL",
          str((parse_collect_commons(REAL_COLLECT_PINGZHEN), parse_commons_usable(REAL_COLLECT_PINGZHEN))))
    check("C8 argv 旗標 canary：run_batch／chain_run 帶的旗標，真腳本（argparse --help 或原始碼）都還認", not any(miss.values()), str({k: v for k, v in miss.items() if v}))
    # 5) 整條假模型情境（驗收 2–6）
    base = Path(os.environ.get("RUN_BATCH_SELFTEST_DIR") or tempfile.mkdtemp(prefix="rb_scn_"))
    fx = make_fixture(base / "fake")

    only = [x for x in os.environ.get("RB_ST_ONLY", "").split(",") if x]       # 開發用：只跑指定的真 git 情境（逗號分隔函式名）
    # 假樹是 repo 的複本（prep_tree），所以 S2 起的情境依賴 repo 現況：min_batch_yaml 宣告的已上線區數必須等於 repo 真實完成數
    # （拿掉本批兩區之前）。repo 往前推進、這兩個數字對不上時，明確 SKIP 並寫原因，不讓 preflight 的完成數比對在 S2 裡誤報。
    try:
        _cfg = yaml.safe_load(min_batch_yaml(base / "_probe").read_text(encoding="utf-8"))
        _want = sum(len(x["districts"]) for x in _cfg["done_batches"])
        _r = run_proc([str(PY_REPO if PY_REPO.exists() else sys.executable), "scripts/towns_status.py", "taoyuan", "--json"], ROOT, 300)
        _have = sum(1 for u in chain_run.towns_units(_r.out or "").values() if u.get("done")) - len(_cfg["districts"])
    except Exception as e:
        _want, _have = -1, f"無法取得（{e!r}）"
    if _want != _have:
        print(f"SKIP S2 起的整條假模型情境：repo 的 taoyuan 已上線區數（扣掉本批兩區）＝{_have}，min_batch_yaml 的 done_batches 宣告 {_want}；"
              "假樹是 repo 複本、情境依賴 repo 現況。請讓 min_batch_yaml 的 done_batches 對上 repo 再跑", flush=True)
        only = ["__skip_repo_state__"]

    def scenario(name, beh, expect, kill_at=None):
        if only:
            return
        w = base / name
        shutil.rmtree(w, ignore_errors=True)
        min_batch_yaml(w)
        (fx / "behavior.yaml").write_text(yaml.safe_dump(beh), encoding="utf-8")
        cmd = [sys.executable, str(HERE), "--batch", str(w / "batch.yaml"), "--fake-model", str(fx), "--fake-timeout-s", "4", "--no-selftests"]
        if kill_at:
            p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            hit = False
            for _ in range(600):
                time.sleep(0.2)
                try:
                    st = json.loads((w / "ledger.json").read_text())["districts"].get(kill_at[0], {}).get(kill_at[1], {}).get("state")
                except (OSError, ValueError):
                    st = None
                if st == RUNNING:
                    hit = True
                    break
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):      # macOS：程序已先結束（殭屍）時對群組送訊號回 EPERM，不是權限問題；hit 為 False 會讓下面的 check 明確 FAIL
                if p.poll() is None:                            # 程序還活著卻送不了訊號＝真的權限問題，不吞
                    raise
            p.wait()
            check(f"{name}：在 {kill_at} RUNNING 時殺掉", hit)
        r = subprocess.run(cmd, capture_output=True, text=True)
        led = json.loads((w / "ledger.json").read_text(encoding="utf-8"))
        ev = [json.loads(x) for x in (w / "events.jsonl").read_text().splitlines()]
        calls = [c_ for c_ in (json.loads(x) for x in (w / "calls.jsonl").read_text().splitlines()) if c_.get("phase") != "start"] if (w / "calls.jsonl").exists() else []   # start 行（低1）另測
        expect(r, led, ev, calls, w)

    def all_done(led, slugs=("guishan", "xinwu")):
        return all(led["districts"][s][k]["state"] == DONE for s in slugs for k in ("collect", "redteam", "patch", "slots", "write", "check", "fix", "hero"))
    summ = lambda w: (w / "SUMMARY.md").read_text(encoding="utf-8")

    def final_text(w, rel):
        """跑完後該檔的內容：離場整理會把樹還原成 HEAD，本批的版本留在 discarded/<run>/files（假模式非 git 樹）；沒有就讀樹。"""
        c = sorted((w / "discarded").glob(f"*/files/{rel}")) if (w / "discarded").exists() else []
        p = c[-1] if c else w / "tree" / rel
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def e_ok(r, led, ev, calls, w):
        check("S2 兩區全成功：exit 0、每階段 DONE、SUMMARY、commit 清單", r.returncode == 0 and all_done(led) and (w / "SUMMARY.md").exists()
              and "將 commit 的檔案清單" in r.stdout and led["batch_stages"]["commit"]["state"] == DONE, r.stdout[-800:] + r.stderr[-500:])
        check("S2 無任何 commit／push（假模式只印）", "[fake] git add／commit 只印不做" in r.stdout and not (w / "tree" / ".git").exists())
        pl = final_text(w, "docs/taoyuan-writing-plan.md")
        check("S2 計畫回改已套用（兩區的修補都在）", pl.count("fixture 更正") >= 2, pl[-300:])
    scenario("s2_ok", {}, e_ok)

    def e_kill(r, led, ev, calls, w):
        done_before = {(e["slug"], e["stage"]) for e in ev if e["event"] == "done"}
        runs = []
        for e in ev:
            if e["run"] not in runs:
                runs.append(e["run"])
        first_done = {(e["slug"], e["stage"]) for e in ev if e["run"] == runs[0] and e["event"] == "done" and e["stage"] != "preflight"}   # preflight 每次都重檢（中1），不算「已完成可跳過」
        redo = [e for e in ev if e["run"] != runs[0] and e["event"] == "start" and (e["slug"], e["stage"]) in first_done and e["stage"] != "preflight"]
        skipped = [e for e in ev if e["run"] != runs[0] and e["event"] == "skip"]
        check("S3 殺掉後重跑：已完成階段沒重做（0 次重 start）、有 skip 事件", len(runs) == 2 and not redo and len(skipped) >= len(first_done), f"runs={runs} redo={redo[:2]}")
        check("S3 最後結果同全成功", r.returncode == 0 and all_done(led), r.stdout[-500:])
    scenario("s3_kill", {"delay": {"guishan.redteam": 3}}, e_kill, kill_at=("guishan", "redteam"))

    def e_fail(r, led, ev, calls, w):
        files = (w / "commit-list.txt").read_text() if (w / "commit-list.txt").exists() else ""
        check("S4 一區永遠失敗：該區 NEEDS_REVIEW＋隔離、另一區完成、commit 清單不含失敗區、exit 10",
              r.returncode == 10 and led["districts"]["guishan"]["state"] == NR and led["districts"]["xinwu"]["state"] == "ACTIVE"
              and "guishan" not in files and "xinwu" in files and (w / "quarantine").exists(), r.stdout[-600:])
        check("S4 失敗區的檔被移到 quarantine、樹裡沒有", not (w / "tree/content/taoyuan/guishan.md").exists() and any((w / "quarantine/guishan").rglob("*.md")))
        check("S4 失敗區 2 次呼叫、不影響另一區", led["districts"]["guishan"].get("check", {}).get("attempts") == 2 and led["districts"]["xinwu"].get("check", {}).get("state") == DONE)
        check("S4 SUMMARY 列出 NEEDS_REVIEW 原因", "guishan" in summ(w) and "NEEDS_REVIEW" in summ(w))
    scenario("s4_fail", {"districts": {"guishan": {"check": "fail_always"}}}, e_fail)

    def e_usage(r, led, ev, calls, w):
        n_calls_after = [c for c in calls if c["kind"] == "fatal"]
        stage_after = [e for e in ev if e["event"] == "start"]
        check("S5 用量上限：exit 20、ledger.fatal 有寫、SUMMARY 寫明停在哪、沒有重試",
              r.returncode == 20 and led["fatal"] and "fatal" in summ(w).lower() and "停在哪" in summ(w) and 1 <= len(n_calls_after) <= 2
              and all(c["attempt"] == 1 for c in calls if c["kind"] == "fatal"), r.stdout[-500:])
        check("S5 之後沒有新的模型呼叫（fatal 那筆就是最後一筆有效呼叫之一，且無 commit 階段）", "commit" not in led["batch_stages"] or led["batch_stages"]["commit"]["state"] != DONE)
        check("S5 停在的階段重設為 PENDING（續跑會重做）", any(v.get("state") == PENDING and "fatal" in (v.get("error") or "") for d in led["districts"].values() for v in d.values() if isinstance(v, dict)))
    scenario("s5_usage", {"districts": {"xinwu": {"redteam": "usage_limit"}, "guishan": {"redteam": "usage_limit"}}}, e_usage)

    def e_to(r, led, ev, calls, w):
        check("S6 逾時但產出過閘＝DONE（1 次呼叫）", led["districts"]["xinwu"]["check"]["state"] == DONE and led["districts"]["xinwu"]["check"]["attempts"] == 1
              and any(c["kind"] == "timeout" and c["stage"] == "check" for c in calls), r.stdout[-400:])
        check("S6 逾時且沒過閘＝重跑 1 次後 NEEDS_REVIEW", led["districts"]["guishan"]["state"] == NR and led["districts"]["guishan"]["check"]["attempts"] == 2
              and led["districts"]["guishan"]["nr_stage"] == "check")
        check("S6 exit 10（部分完成）", r.returncode == 10)
    scenario("s6_timeout", {"districts": {"xinwu": {"check": "timeout_pass"}, "guishan": {"check": "timeout_fail"}}}, e_to)

    def e_nogo(r, led, ev, calls, w):
        check("S7 fresh NO-GO：fix → 定點複驗 → GO", r.returncode == 0 and led["batch_stages"]["accept_r0"]["state"] == DONE and led["districts"]["guishan"]["fixA_r1"]["state"] == DONE
              and led["batch_stages"]["accept_r1"]["state"] == DONE, r.stdout[-600:])
    scenario("s7_nogo", {"batch": {"accept_r0": "ok@nogo"}}, e_nogo)
    def e_chain(r, led, ev, calls, w):
        lst = (w / "commit-list.txt").read_text() if (w / "commit-list.txt").exists() else ""
        idx = final_text(w, "site/data/pages-index.json")
        city = final_text(w, "site/pages/taoyuan.html")
        nd = sum(len(x["districts"]) for x in yaml.safe_load((w / "batch.yaml").read_text(encoding="utf-8"))["done_batches"]) + 1      # 已上線區數＋GO 的 xinwu（不寫死：隨 min_batch_yaml 的 done_batches）
        check("S8 機械鏈中一區失敗：該區 NEEDS_REVIEW、共用檔依 GO 區重產（索引無失敗區、市級頁「GO 區＋已上線區」/13）、commit 清單不含失敗區、exit 10",
              r.returncode == 10 and led["districts"]["guishan"]["state"] == NR and led["districts"]["xinwu"]["state"] == "ACTIVE" and "guishan" not in lst
              and "xinwu" in lst and "guishan" not in idx and f"{nd} / 13" in city, r.stdout[-500:])
    scenario("s8_chainfail", {"ext_fail": ["upload:taoyuan-guishan"]}, e_chain)

    # R：--retry-nr（collect 這種「還沒有任何產出」的階段被判 NEEDS_REVIEW 後，同一條指令再跑不會重試——批 6 首跑的情形）
    def rrun(name, beh, *extra, prep=True):
        w = base / name
        if prep:
            shutil.rmtree(w, ignore_errors=True)
            min_batch_yaml(w)
        (fx / "behavior.yaml").write_text(yaml.safe_dump(beh), encoding="utf-8")
        r = subprocess.run([sys.executable, str(HERE), "--batch", str(w / "batch.yaml"), "--fake-model", str(fx), "--fake-timeout-s", "4", "--no-selftests", *extra],
                           capture_output=True, text=True)
        return w, r, (json.loads((w / "ledger.json").read_text(encoding="utf-8")) if (w / "ledger.json").exists() else {})
    if not only or "retry_nr" in only:
        w, r, led = rrun("r1_collect", {"ext_fail": ["collect"]})
        check("R1 前提：collect 兩區都失敗＝全區 NEEDS_REVIEW、exit 40、無 commit", r.returncode == 40 and all(led["districts"][x]["state"] == NR and led["districts"][x]["nr_stage"] == "collect" for x in ("xinwu", "guishan"))
              and led["batch_stages"]["commit"]["state"] != DONE, r.stdout[-300:])
        fl = []
        fnroot = base / "r1_fnroot"
        shutil.rmtree(fnroot, ignore_errors=True)
        (fnroot / "geo-ty-b5").mkdir(parents=True)
        shutil.copy2(w / "batch.yaml", fnroot / "geo-ty-b5" / "batch.yaml")
        shutil.copy2(w / "ledger.json", fnroot / "geo-ty-b5" / "ledger.json")
        find_next(fnroot, out=fl.append)
        check("R1 --find-next 對「全區 NR、無 commit」的批印出 --retry-nr 選項（並說明由人決定）", any("--retry-nr" in x and "由人決定" in x for x in fl), "\n".join(fl)[-500:])
        w, r, led = rrun("r1_collect", {}, prep=False)
        check("R1 原因排除後不加旗標、同一條指令再跑：不會重試（仍 NR、exit 40）——這是加 --retry-nr 的理由",
              r.returncode == 40 and all(led["districts"][x]["state"] == NR for x in ("xinwu", "guishan")), r.stdout[-300:])
        w, r, led = rrun("r1_collect", {}, "--retry-nr", prep=False)
        check("R1 --retry-nr：卡住的階段重設為 PENDING 重做→兩區都跑完、exit 0、無 NR", r.returncode == 0 and all_done(led) and not any(d["state"] == NR for d in led["districts"].values())
              and all(led["districts"][x].get("retry_nr") and led["districts"][x].get("retry_nr")[0]["stage"] == "collect" for x in ("xinwu", "guishan")), r.stdout[-500:] + r.stderr[-300:])
        # R2：卡在 check（區的檔已被隔離）：搬回原位再重做
        w, r, led = rrun("r2_check", {"districts": {"guishan": {"check": "fail_always"}, "xinwu": {"check": "fail_always"}}})
        qmd = list((w / "quarantine/guishan").rglob("guishan.md"))
        check("R2 前提：guishan 卡在 check＝NR、頁已隔離進 quarantine、樹裡沒有", r.returncode == 40 and led["districts"]["guishan"]["state"] == NR and led["districts"]["guishan"]["nr_stage"] == "check"
              and qmd and not (w / "tree/content/taoyuan/guishan.md").exists(), r.stdout[-300:])
        w, r, led = rrun("r2_check", {}, "--retry-nr", prep=False)
        ev = [json.loads(x) for x in (w / "events.jsonl").read_text().splitlines()]
        check("R2 --retry-nr：兩區都從 check 重做（搬回頁、不從頭 collect）→exit 0、全 DONE",
              r.returncode == 0 and all_done(led) and any(e["slug"] == "guishan" and e["event"] == "retry_nr" and e["stage"] == "check" for e in ev)
              and not (w / "quarantine/guishan").exists() and final_text(w, "content/taoyuan/guishan.md"), r.stdout[-500:] + r.stderr[-300:])
        check("R2 重設只動卡住的階段：collect 沒有被重跑（只 start 一次）、retry_nr 記的是 check", led["districts"]["guishan"]["retry_nr"][0]["stage"] == "check"
              and sum(1 for e in ev if e["slug"] == "guishan" and e["stage"] == "collect" and e["event"] == "start") == 1)
        # R3：原位已有別的內容＝搬不回＝報錯、什麼都不動
        w, r, led = rrun("r3_blocked", {"districts": {"guishan": {"check": "fail_always"}, "xinwu": {"check": "fail_always"}}})
        blocker = w / "tree/content/taoyuan/guishan.md"
        blocker.parent.mkdir(parents=True, exist_ok=True)
        blocker.write_text("別人後來放的檔\n", encoding="utf-8")
        qfiles = sorted(str(x) for x in (w / "quarantine").rglob("*") if x.is_file())
        w, r, led = rrun("r3_blocked", {}, "--retry-nr", prep=False)
        after_q = sorted(str(x) for x in (w / "quarantine").rglob("*") if x.is_file())
        check("R3 搬不回（原位已有不同內容）：--retry-nr 報錯、exit 2、台帳仍 NR、quarantine 與原位檔都沒動",
              r.returncode == 2 and "搬不回" in r.stdout and led["districts"]["guishan"]["state"] == NR and qfiles == after_q and blocker.read_text(encoding="utf-8") == "別人後來放的檔\n"
              and not led["districts"]["guishan"].get("retry_nr"), r.stdout[-400:])
        # R5：部分區 NR、其餘已 commit（exit 10）：--retry-nr 不處理已 commit 的批（要再 commit 一次＝超出範圍），拒絕、不動任何東西
        w, r, led = rrun("r5_mixed", {"districts": {"guishan": {"check": "fail_always"}}})
        pre_state = {k: v["state"] for k, v in led["districts"].items()}
        pre_q = sorted(str(x) for x in (w / "quarantine").rglob("*") if x.is_file())
        w, r, led = rrun("r5_mixed", {}, "--retry-nr", prep=False)
        check("R5 已 commit 的批（exit 10，guishan NR、xinwu 已上線）加 --retry-nr：拒絕、exit 2、區狀態與 quarantine 都沒動",
              r.returncode == 2 and "已 commit" in r.stdout and {k: v["state"] for k, v in led["districts"].items()} == pre_state and pre_state["guishan"] == NR
              and sorted(str(x) for x in (w / "quarantine").rglob("*") if x.is_file()) == pre_q and not led["districts"]["guishan"].get("retry_nr"), r.stdout[-300:])
        # R4：沒有 NR 的批、或批級作廢：拒絕
        w, r, led = rrun("r4_none", {})
        w, r, led = rrun("r4_none", {}, "--retry-nr", prep=False)
        check("R4 沒有 NR 區（或已完成）時加 --retry-nr：拒絕、不改台帳", r.returncode == 2 and "--retry-nr 拒絕" in r.stdout, r.stdout[-300:])
    # K：Commons 補抓（首跑 PARTIAL→寫作前自動補一次；補不到記「影像候選不足」；次數有上限）
    if not only or "commons" in only:
        def kcalls(w):
            p = w / "stub-calls.log"
            return [x.rsplit(" page=", 1)[0] for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []

        def kpage(w):                                  # 補抓當下該區的頁面檔在不在樹裡（0＝還沒寫＝補抓在寫手動筆之前）
            p = w / "stub-calls.log"
            return [x.rsplit(" page=", 1)[1] for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []
        w, r, led = rrun("k1_backfill_ok", {"commons_first": {"guishan": "PARTIAL"}, "commons_backfill": {"guishan": "OK"}})
        check("K1 guishan 首跑 Commons PARTIAL→寫作前自動補抓一次、補到 OK：全批 exit 0、台帳 commons=OK、沒有「影像候選不足」、補抓當下頁面檔還不存在（＝在寫手動筆之前）；xinwu（首跑 OK）沒補",
              r.returncode == 0 and all_done(led) and kcalls(w) == ["collect_commons guishan"] and led["districts"]["guishan"]["collect"]["commons"] == "OK"
              and led["districts"]["guishan"]["commons_backfill"]["attempts"] == 1 and led["districts"]["guishan"]["commons_backfill"]["last"]["status"] == "OK"
              and not any("影像候選不足" in x for x in led["review"]) and kpage(w) == ["0"] and "commons_backfill" not in led["districts"]["xinwu"],
              r.stdout[-300:] + str((kcalls(w), kpage(w), led["review"])))
        w, r, led = rrun("k2_backfill_fail", {"commons_first": {"guishan": "PARTIAL"}, "commons_backfill": {"guishan": "PARTIAL"}})
        check("K2 補抓後仍 PARTIAL：不擋流程（exit 0、寫作照走）、只補一次、SUMMARY「需要 David 看」列出 guishan 影像候選不足（含可用張數、不繞道）",
              r.returncode == 0 and all_done(led) and kcalls(w) == ["collect_commons guishan"] and led["districts"]["guishan"]["commons_backfill"]["attempts"] == 1
              and any("影像候選不足" in x and "guishan" in x and "不繞道" in x for x in led["review"]) and any("影像候選不足" in x and "guishan" in x for x in summ(w).splitlines()),
              r.stdout[-300:] + str((kcalls(w), led["review"])))
        # K3：次數上限——台帳已記補過 COMMONS_BACKFILL_MAX 次：不再補、仍記不足
        w = base / "k3_cap"
        shutil.rmtree(w, ignore_errors=True)
        min_batch_yaml(w)
        (w / "ledger.json").write_text(json.dumps({"batch": 5, "county": "taoyuan", "started": now(), "fatal": None, "batch_stages": {}, "review": [], "notes": [], "runs": [],
                                                   "districts": {"guishan": {"state": "ACTIVE", "commons_backfill": {"attempts": COMMONS_BACKFILL_MAX}}}}), encoding="utf-8")
        w, r, led = rrun("k3_cap", {"commons_first": {"guishan": "PARTIAL"}, "commons_backfill": {"guishan": "OK"}}, prep=False)
        check("K3 已補到次數上限：不再呼叫補抓、台帳記「影像候選不足…已達上限」、流程照走", r.returncode == 0 and kcalls(w) == [] and any("影像候選不足" in x and "上限" in x for x in led["review"]),
              r.stdout[-300:] + str((kcalls(w), led["review"])))
        # K4：補抓指令本身壞掉（exit 1 注入）：不拖垮寫作、記一次、狀態仍 PARTIAL、記不足
        w, r, led = rrun("k4_backfill_crash", {"commons_first": {"guishan": "PARTIAL"}, "ext_fail": ["collect_commons"]})
        check("K4 補抓指令失敗（rc≠0、沒有狀態行）：寫作不受影響（exit 0）、記為 FAIL 與「影像候選不足」", r.returncode == 0 and all_done(led) and led["districts"]["guishan"]["commons_backfill"]["last"]["status"] == "FAIL"
              and any("影像候選不足" in x for x in led["review"]), r.stdout[-300:] + str(led["review"]))
    def e_big(r, led, ev, calls, w):
        sl = [c for c in calls if c["stage"] == "slots_lint" and c.get("district") == "guishan"]
        check("S9 slots 體積超限：lint 回饋一輪就地修正→slots DONE、不 NEEDS_REVIEW", r.returncode == 0 and led["districts"]["guishan"]["state"] != NR
              and led["districts"]["guishan"]["slots"]["state"] == DONE and len(sl) == 1, r.stdout[-500:] + str([c["stage"] for c in calls])[:300])
    scenario("s9_big", {"districts": {"guishan": {"slots": "big"}}}, e_big)

    def e_fields(r, led, ev, calls, w):
        need = ("stage", "district", "model", "num_turns", "input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "duration_ms")
        miss = [k for c in calls if c.get("kind") != "fatal" for k in need if k not in c]
        check("S10 calls.jsonl 每筆都有 stage／district／model／num_turns／各 token／耗時", calls and not miss, str(miss[:5]))
        sm = summ(w)
        check("S10 SUMMARY 有分階段／分區／分模型表與整批合計", "| 階段 |" in sm and "| 區 |" in sm and "| 模型 |" in sm and "整批合計" in sm, sm[-400:])
    scenario("s10_fields", {}, e_fields)


    # ======================================================================= 真 git 暫存樹情境（第一輪驗收 NO-GO 的回歸）
    # 暫存樹是真 git repo（behavior real_git）：commit／status／還原／exclude 走和正式模式同一條路；只替身模型、push 腳本、live 站、preflight 腳本。
    import http.server
    import io
    live_state = {}

    class LiveH(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            parts = self.path.split("?")[0].lstrip("/").split("/", 1)
            st = live_state.get(parts[0])
            rel = parts[1] if len(parts) > 1 else ""
            if st is None:
                self.send_response(404)
                self.end_headers()
                return
            st["log"].append(rel)
            f = st["tree"] / "site" / rel
            if ".." in rel or not f.is_file():
                self.send_response(404)
                self.end_headers()
                return
            body = f.read_bytes() + (b"x" if rel in st["wrong"] else b"")
            self.send_response(200)
            self.send_header("Content-Type", "image/webp")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    live_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), LiveH)
    threading.Thread(target=live_srv.serve_forever, daemon=True).start()
    live_base = f"http://127.0.0.1:{live_srv.server_address[1]}"

    def gprep(name, beh, push=(("0", "success"),), pf_ok=True, yaml_edit=None):
        w = base / name
        shutil.rmtree(w, ignore_errors=True)
        w.mkdir(parents=True)
        fxd = base / f"fx-{name}"
        shutil.rmtree(fxd, ignore_errors=True)
        shutil.copytree(fx, fxd)
        rec = w / "push-calls.txt"
        pairs = " ".join(f'"{a}:{b}"' for a, b in push)
        (w / "standin-push.sh").write_text(
            "#!/bin/bash\n"
            f'REC="{rec}"\n'
            '{ echo "ARGC=$#"; echo "ARG1=${1:-}"; if [ -n "${1:-}" ] && [ -d "$1/.git" ]; then echo "HEAD=$(git -C "$1" rev-parse HEAD)"; '
            'echo "DIRTY=$(git -C "$1" status --porcelain | wc -l | tr -d " ")"; fi; } >> "$REC"\n'
            'if [ $# -lt 1 ] || [ ! -d "$1/.git" ]; then echo "用法: push-and-watch.sh <repo路徑>" >&2; echo "RESULT=push_failed run=- repo=-"; exit 2; fi\n'
            f"PAIRS=({pairs})\n"
            'N=$(grep -c "^ARGC=" "$REC"); I=$((N-1)); [ $I -ge ${#PAIRS[@]} ] && I=$((${#PAIRS[@]}-1))\n'
            'P="${PAIRS[$I]}"; echo "RESULT=${P#*:} run=1 repo=$1"; exit "${P%%:*}"\n', encoding="utf-8")
        (w / "standin-preflight.sh").write_text(f'#!/bin/bash\n[ -f "{w}/preflight-ok" ] || {{ echo "preflight stand-in：環境未就緒"; exit 1; }}\necho "preflight stand-in ok $1"\n', encoding="utf-8")
        if pf_ok:
            (w / "preflight-ok").write_text("1")
        min_batch_yaml(w, run={"overrides": {"preflight_script": str(w / "standin-preflight.sh"), "push_script": str(w / "standin-push.sh"),
                                             "verify_base": f"{live_base}/{name}", "verify_retry_s": 0}})
        if yaml_edit:
            cfg = yaml.safe_load((w / "batch.yaml").read_text(encoding="utf-8"))
            yaml_edit(cfg)
            (w / "batch.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        set_beh(fxd, beh)
        live_state[name] = {"tree": w / "tree", "wrong": set(), "log": []}
        return w, fxd

    def serial(cfg):
        """兩區一區一區跑（run.parallel＝1）：沒有並行重疊，越界歸屬判得出來，扣重試的行為才確定。"""
        cfg.setdefault("run", {})["parallel"] = 1

    def set_beh(fxd, beh):
        beh = dict(beh)
        beh["real_git"] = True
        (fxd / "behavior.yaml").write_text(yaml.safe_dump(beh), encoding="utf-8")

    def gcmd(w, fxd, extra=()):
        return [sys.executable, str(HERE), "--batch", str(w / "batch.yaml"), "--fake-model", str(fxd), "--fake-timeout-s", "4", "--no-selftests", *extra]

    def grun(w, fxd, extra=(), timeout=900):
        env = dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
        return subprocess.run(gcmd(w, fxd, extra), capture_output=True, text=True, env=env, timeout=timeout)

    def gled(w):
        led = json.loads((w / "ledger.json").read_text(encoding="utf-8"))
        ev = [json.loads(x) for x in (w / "events.jsonl").read_text().splitlines()] if (w / "events.jsonl").exists() else []
        calls = [c_ for c_ in (json.loads(x) for x in (w / "calls.jsonl").read_text().splitlines()) if c_.get("phase") != "start"] if (w / "calls.jsonl").exists() else []   # start 行（低1）另測
        return led, ev, calls

    def gt(w, *a):
        return subprocess.run(["git", "-C", str(w / "tree"), *a], capture_output=True, text=True).stdout

    gclean = lambda w: gt(w, "status", "--porcelain", "-uall").strip() == ""
    gdirty = lambda w: gt(w, "status", "--porcelain", "-uall").strip()[:200]
    ncommits = lambda w: int(gt(w, "rev-list", "--count", "HEAD").strip() or 0)
    plan_head = lambda w, rev="HEAD": gt(w, "show", f"{rev}:docs/taoyuan-writing-plan.md")
    pushrec = lambda w: (w / "push-calls.txt").read_text() if (w / "push-calls.txt").exists() else ""
    npush = lambda w: pushrec(w).count("ARGC=")
    has_stage = lambda calls, st: any(c.get("stage") == st for c in calls)
    in_head = lambda w, rel: bool(gt(w, "ls-tree", "HEAD", "--", rel).strip())

    def repl(fxd, slug):
        return yaml.safe_load((fxd / "files" / "redteam" / slug / "work" / "redteam" / f"plan-patch-{slug}.yaml").read_text(encoding="utf-8"))["items"][0]["replacement"]

    def pid_alive(pid):
        return subprocess.run(["ps", "-p", str(pid), "-o", "pid="], capture_output=True, text=True).stdout.strip() != ""

    def pids_of(w, stage="redteam"):
        f = w / "fake-claude.pids"
        return [int(x.split()[0]) for x in f.read_text().splitlines() if x.strip() and x.split()[1].endswith("." + stage)] if f.exists() else []

    G = {}

    def scn(fn):
        G[fn.__name__] = fn
        return fn

    @scn
    def g1_ok():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g1_ok", {})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        rec = pushrec(w)
        arg = re.search(r"^ARG1=(.*)$", rec, re.M)
        head_batch = gt(w, "log", "-1", "--format=%H", "--", "content/taoyuan/xinwu.md").strip()
        ck("G1 全成功：exit 0、本批 commit＋收官 commit、樹乾淨", r.returncode == 0 and ncommits(w) == 3 and gclean(w), f"rc={r.returncode} n={ncommits(w)} dirty={gdirty(w)} {r.stdout[-400:]}")
        ck("G1 高1：push-and-watch 腳本有收到 repo 參數（ARGC=1、是這棵樹、是 git repo）；push 當下 HEAD＝本批 commit、樹乾淨",
           "ARGC=1" in rec and arg and Path(arg.group(1)).resolve() == (w / "tree").resolve() and f"HEAD={head_batch}" in rec and "DIRTY=0" in rec, rec)
        ck("G1 收官 commit 也 push（共 2 次，且都帶 repo 參數）", npush(w) == 2 and "ARGC=0" not in rec, rec)
        li = [i for i, e in enumerate(ev) if e["stage"] == "lessons" and e["event"] == "start"]
        pi = [i for i, e in enumerate(ev) if e["stage"] == "push" and e["event"] == "done"]
        ck("G1 高2：lessons 在 push 成功之後才開始", li and pi and min(li) > min(pi), f"{li} {pi}")
        reqs = live_state["g1_ok"]["log"]
        okre = re.compile(r"^img/(taoyuan-(xinwu|guishan)/[^/]+|hero/taoyuan-(xinwu|guishan)\.webp)$")
        ck("G1 高2：verify 只驗本批頁面引用的圖（有請求、且全是本批 xinwu／guishan 的圖）", reqs and all(okre.match(x) for x in reqs), str(reqs[:6]))
        pl = plan_head(w, head_batch)
        ck("G1 兩區的計畫修補都在本批 commit", repl(fxd, "xinwu") in pl and repl(fxd, "guishan") in pl)
        ck("G1 lessons 階段的改動已 commit（HEAD 的 LESSONS 有 fixture 標記）", "<!--fx-->" in gt(w, "show", "HEAD:docs/LESSONS-towns.md"))
        real = Batch.PUSH_SCRIPT
        bn = subprocess.run(["bash", "-n", real], capture_output=True, text=True) if Path(real).exists() else None
        ck("G1 真的 push-and-watch.sh 語法 OK（bash -n）", bn is not None and bn.returncode == 0, "" if bn is None else bn.stderr)
        ck("G1 SUMMARY 開頭：上線 2 區", "上線 2 區" in summ(w))
        return R

    @scn
    def g2_pushfail():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g2_pushfail", {}, push=(("2", "push_failed"),))
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G2 push 失敗：exit 30、end_state PUSH_FAILED", r.returncode == 30 and led.get("end_state") == "PUSH_FAILED", f"rc={r.returncode} {r.stdout[-300:]}")
        ck("G2 本批 commit 留在 HEAD、樹乾淨（push 失敗離場也乾淨）", ncommits(w) == 2 and gclean(w), f"n={ncommits(w)} dirty={gdirty(w)}")
        ck("G2 高2：push 沒成功 → lessons 沒跑、LESSONS／計畫沒被動", not has_stage(calls, "lessons") and "<!--fx-->" not in gt(w, "show", "HEAD:docs/LESSONS-towns.md")
           and not any(e["stage"] == "lessons" for e in ev))
        ck("G2 push 失敗就不做 live 驗證、只呼叫一次 push", not live_state["g2_pushfail"]["log"] and npush(w) == 1)
        ck("G2 SUMMARY 寫 PUSH_FAILED", "PUSH_FAILED" in summ(w))
        n0 = len(calls)
        r2 = grun(w, fxd)
        led2, ev2, calls2 = gled(w)
        ck("G2 終態不自動重跑：再跑一次仍 exit 30、沒有新的模型呼叫、沒有第二次 push", r2.returncode == 30 and len(calls2) == n0 and npush(w) == 1, f"rc={r2.returncode} {r2.stdout[-300:]}")
        return R

    @scn
    def g3_cired():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g3_cired", {}, push=(("1", "failed"),))
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G3 CI 紅：exit 30、end_state CI_RED、樹乾淨、沒跑 lessons", r.returncode == 30 and led.get("end_state") == "CI_RED" and gclean(w) and not has_stage(calls, "lessons"), f"rc={r.returncode}")
        return R

    @scn
    def g4_verifyred():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g4_verifyred", {})
        live_state["g4_verifyred"]["wrong"] = {"img/taoyuan-guishan/01.webp"}
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G4 本批的圖在 live 站大小不符：VERIFY_RED、exit 30、樹乾淨、沒跑 lessons", r.returncode == 30 and led.get("end_state") == "VERIFY_RED" and gclean(w) and not has_stage(calls, "lessons"),
           f"rc={r.returncode} es={led.get('end_state')} {r.stdout[-300:]}")
        ck("G4 SUMMARY 點名壞圖", "taoyuan-guishan/01.webp" in summ(w) or "VERIFY_RED" in summ(w))
        return R

    @scn
    def g5_imgbad():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        inj = [{"county": "taoyuan", "units": [{"id": "taoyuan-guishan", "done": True, "images_bad": ["01.webp 不是 webp"]}, {"id": "taoyuan-xinwu", "done": True}]}]
        w, fxd = gprep("g5_imgbad", {"check_images_out": inj})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G5 towns_status --check-images 回 rc 0 但 JSON 有壞圖：由 run_batch 解析判 VERIFY_RED（不靠 rc）", r.returncode == 30 and led.get("end_state") == "VERIFY_RED" and gclean(w), f"rc={r.returncode} {r.stdout[-300:]}")
        return R

    @scn
    def g6_writefail_plan():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g6_writefail", {"districts": {"guishan": {"write": "fail_always"}}})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        pl = plan_head(w)
        rg, rx = repl(fxd, "guishan"), repl(fxd, "xinwu")
        ck("G6 高3：假回應的兩區計畫修補都是非空（測試不會空轉）", rg and rx and rg.endswith("（fixture 更正）") and rx.endswith("（fixture 更正）"))
        ck("G6 高3：寫作失敗的區 NEEDS_REVIEW、exit 10", r.returncode == 10 and led["districts"]["guishan"]["state"] == NR and led["districts"]["guishan"].get("nr_stage") == "write", f"rc={r.returncode}")
        ck("G6 高3：commit 的計畫書沒有失敗區（guishan）的修補、有成功區（xinwu）的修補", rg not in pl and rx in pl, f"guishan修補在={rg in pl} xinwu修補在={rx in pl}")
        ck("G6 高3：失敗區的頁不在 commit、成功區的頁在", not in_head(w, "content/taoyuan/guishan.md") and in_head(w, "content/taoyuan/xinwu.md") and in_head(w, "site/pages/taoyuan-xinwu.html")
           and not in_head(w, "site/pages/taoyuan-guishan.html"))
        ck("G6 exit 10 離場：樹乾淨、commit 已 push", gclean(w) and npush(w) >= 1, gdirty(w))
        return R

    @scn
    def g7_preflight_retry():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g7_pfretry", {}, pf_ok=False)
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G7 中1：preflight 沒過＝exit 1、沒有任何模型呼叫、不是終態", r.returncode == 1 and not calls and led.get("end_state") in ("PREFLIGHT_FAILED", None, ""), f"rc={r.returncode} es={led.get('end_state')} {r.stdout[-300:]}")
        (w / "preflight-ok").write_text("1")
        r2 = grun(w, fxd)
        led2, ev2, calls2 = gled(w)
        ck("G7 中1：修好環境後同一條指令重跑 preflight 通過、整批 exit 0（失敗沒被記成終態）", r2.returncode == 0 and ncommits(w) == 3 and gclean(w), f"rc={r2.returncode} {r2.stdout[-300:]}")
        return R

    @scn
    def g8_fatal_resume():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g8_fatal", {"districts": {"xinwu": {"redteam": "usage_limit"}, "guishan": {"redteam": "usage_limit"}}})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G8 額度用完：exit 20、ledger.fatal 有寫", r.returncode == 20 and led.get("fatal"), f"rc={r.returncode}")
        ck("G8 exit 20 離場：樹乾淨、沒有 commit、沒有 push", gclean(w) and ncommits(w) == 1 and npush(w) == 0, f"n={ncommits(w)} {gdirty(w)}")
        set_beh(fxd, {})
        r2 = grun(w, fxd)
        led2, ev2, calls2 = gled(w)
        ck("G8 中3：額度恢復後同一條指令續跑＝exit 0（不再回 20）", r2.returncode == 0, f"rc={r2.returncode} {r2.stdout[-300:]}")
        ck("G8 中3：台帳 fatal 已清、SUMMARY 不再寫『整批中止』", not led2.get("fatal") and "整批中止" not in summ(w), (summ(w)[:200]))
        ck("G8 續跑後 commit＋push 完成、樹乾淨", ncommits(w) == 3 and gclean(w) and npush(w) == 2, f"n={ncommits(w)} {gdirty(w)}")
        return R

    @scn
    def g9_exclude():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        mark = "# run_batch:ty-b5"
        seed = ("# user-top\n" + mark + ":start\ncontent/taoyuan/xinwu.md\nsite/pages/taoyuan-xinwu.html\ncontent/taoyuan/guishan.md\nsite/pages/taoyuan-guishan.html\n"
                + mark + ":end\nuser-tail-1\nuser-tail-2\n")
        w, fxd = gprep("g9_exclude", {"exclude_seed": seed})
        r = grun(w, fxd, extra=("--make-exclude",))
        led, ev, calls = gled(w)
        ex = (w / "tree" / ".git" / "info" / "exclude").read_text(encoding="utf-8")
        ck("G9 中4：--make-exclude 的新頁都進了 commit（exclude 在算檔案清單前已移除）", r.returncode == 0 and all(in_head(w, x) for x in (
            "content/taoyuan/xinwu.md", "content/taoyuan/guishan.md", "site/pages/taoyuan-xinwu.html", "site/pages/taoyuan-guishan.html")) and gclean(w), f"rc={r.returncode} dirty={gdirty(w)} {r.stdout[-300:]}")
        ck("G9 低1：移除 exclude 區塊只刪本程式寫的行，檔尾別人的行完整保留", ex == "# user-top\nuser-tail-1\nuser-tail-2\n", repr(ex))
        return R

    @scn
    def g10_final_fix_rebuild():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g10_finalfix", {"batch": {"final_r0": "ok@nogo"}, "stray": {"guishan.fixF_r1": [{"path": "content/taoyuan/guishan.md", "append": True, "text": "\n（FIXF-MARK 最後驗收修正補一句。）\n"}]}})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        html = gt(w, "show", "HEAD:site/pages/taoyuan-guishan.html")
        md = gt(w, "show", "HEAD:content/taoyuan/guishan.md")
        ck("G10 中5：最後驗收 NO-GO → 定點修（改了 md）→ 複驗 GO → exit 0", r.returncode == 0 and "FIXF-MARK" in md and led["batch_stages"]["final_r1"]["state"] == DONE, f"rc={r.returncode} {r.stdout[-400:]}")
        ck("G10 中5：commit 的 html 是修正後重建的（含修正句）", "FIXF-MARK" in html, "html 沒有修正句＝沒重鏈")
        ck("G10 樹乾淨", gclean(w), gdirty(w))
        return R

    @scn
    def g11_base_moved():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g11_basemoved", {"stray": {"guishan.check": [{"path": "docs/HANDOFF-towns-expansion.md", "append": True, "text": "\nFOREIGN-SESSION-LINE\n", "git_commit": True}]}})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G11 中6：別的 session 在批進行中 commit 了基底檔（HANDOFF）→ BASE_MOVED、exit 40", r.returncode == 40 and led.get("end_state") == "BASE_MOVED", f"rc={r.returncode} es={led.get('end_state')} {r.stdout[-300:]}")
        ck("G11 中6：別人的 commit 沒被蓋掉（HEAD 的 HANDOFF 仍有那一行）、本批沒 commit、沒 push", "FOREIGN-SESSION-LINE" in gt(w, "show", "HEAD:docs/HANDOFF-towns-expansion.md")
           and ncommits(w) == 2 and npush(w) == 0, f"n={ncommits(w)}")
        ck("G11 exit 40 離場：樹乾淨", gclean(w), gdirty(w))
        return R

    @scn
    def g12_stray_write():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        st = {"xinwu.write": [{"path": "content/taoyuan/zz-extra.md", "text": "越界新檔\n", "attempt": 1}, {"path": "docs/LESSONS-towns.md", "append": True, "text": "\nSTRAY-LESSONS\n", "attempt": 1}]}
        w, fxd = gprep("g12_stray", {"stray": st}, yaml_edit=serial)
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        row = led["districts"]["xinwu"]["write"]
        ck("G12 中7：寫作階段越界寫檔（新檔＋改 tracked 檔）＝該次沒過閘、重跑一次後過", r.returncode == 0 and row.get("attempts") == 2 and row["state"] == DONE, f"rc={r.returncode} row={row}")
        ck("G12 中7：越界的 tracked 檔被還原、untracked 檔進 quarantine、都不在 commit", "STRAY-LESSONS" not in gt(w, "show", "HEAD:docs/LESSONS-towns.md") and not in_head(w, "content/taoyuan/zz-extra.md")
           and any((w / "quarantine").rglob("zz-extra.md")), "")
        ck("G12 樹乾淨", gclean(w), gdirty(w))
        return R

    @scn
    def g13_tamper():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        st = {"xinwu.check": [{"path": "scripts/page_gate.py", "append": True, "text": "\n# TAMPER\n"}, {"path": "docs/batch-templates/district-check.md", "append": True, "text": "\nTAMPER\n"}]}
        w, fxd = gprep("g13_tamper", {"stray": st})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G13 中7：模型改了閘門腳本／範本 → SCRIPTS_TAMPERED、整批 exit 40", r.returncode == 40 and led.get("end_state") == "SCRIPTS_TAMPERED", f"rc={r.returncode} es={led.get('end_state')} {r.stdout[-300:]}")
        ck("G13 腳本與範本已還原、沒有任何 commit、沒 push、樹乾淨", "TAMPER" not in gt(w, "show", "HEAD:scripts/page_gate.py") and "TAMPER" not in (w / "tree/scripts/page_gate.py").read_text(encoding="utf-8")
           and "TAMPER" not in (w / "tree/docs/batch-templates/district-check.md").read_text(encoding="utf-8") and ncommits(w) == 1 and npush(w) == 0 and gclean(w), f"n={ncommits(w)} {gdirty(w)}")
        ck("G13 全部區都標 NEEDS_REVIEW", all(led["districts"][x]["state"] == NR for x in ("xinwu", "guishan")))
        return R

    @scn
    def g13b_tamper_committed():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        st = {"_batch.accept_r0": [{"path": "scripts/page_gate.py", "append": True, "text": "\n# TAMPER-COMMITTED\n", "git_commit": True}]}
        w, fxd = gprep("g13b_tamper_commit", {"stray": st})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G13b 中7：越界改動被 commit 掉（git status 看不見）→ 只有 script_hashes 比對能抓到：SCRIPTS_TAMPERED、exit 40",
           r.returncode == 40 and led.get("end_state") == "SCRIPTS_TAMPERED", f"rc={r.returncode} es={led.get('end_state')} {r.stdout[-300:]}")
        ck("G13b 本批沒 commit、沒 push", ncommits(w) == 2 and npush(w) == 0, f"n={ncommits(w)}（基底 1＋模擬別人那筆 1）")
        return R

    @scn
    def g14_plan_edit():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g14_planedit", {"stray": {"xinwu.check": [{"path": "docs/taoyuan-writing-plan.md", "append": True, "text": "\nSTRAY-PLAN-LINE\n", "attempt": 1}]}}, yaml_edit=serial)
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G14 中7：唯讀階段（check）改了計畫書 → 還原、該次沒過閘、重跑後過；commit 的計畫書沒有越界行", r.returncode == 0 and "STRAY-PLAN-LINE" not in plan_head(w) and repl(fxd, "xinwu") in plan_head(w)
           and led["districts"]["xinwu"]["check"]["attempts"] == 2 and gclean(w), f"rc={r.returncode}")
        return R

    @scn
    def g15_sigterm():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g15_term", {"delay": {"guishan.redteam": 300, "xinwu.redteam": 300}})
        env = dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
        p = subprocess.Popen(gcmd(w, fxd, ("--fake-timeout-s", "600")), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        t0 = time.time()
        while time.time() - t0 < 180 and len(pids_of(w)) < 2:
            time.sleep(0.3)
        time.sleep(1.0)
        pids = pids_of(w)
        lk = (w / "run.lock").read_text() if (w / "run.lock").exists() else ""
        pgs = [ln.split()[1] for ln in lk.splitlines() if ln.startswith("pg ")]
        ck("G15 中2：lock 檔記了在途子行程組（兩個 claude 的行程組 id 都在）", len(pids) >= 2 and all(str(os.getpgid(x)) in pgs for x in pids), f"pids={pids} lock={lk!r}")
        p.send_signal(signal.SIGTERM)
        try:
            rc = p.wait(timeout=90)
        except subprocess.TimeoutExpired:
            p.kill()
            rc = None
        out = p.stdout.read() if p.stdout else ""
        time.sleep(0.5)
        ck("G15 中2：收到 SIGTERM → 在 90 秒內以 130 結束", rc == 130, f"rc={rc} {out[-300:]}")
        ck("G15 中2：沒有孤兒 claude 行程（在途子行程組都被終止）", pids and not [x for x in pids if pid_alive(x)], str([x for x in pids if pid_alive(x)]))
        ck("G15 中2：run.lock 已移除、樹乾淨、SUMMARY 寫 INTERRUPTED", not (w / "run.lock").exists() and gclean(w) and "INTERRUPTED" in summ(w), f"{gdirty(w)}")
        set_beh(fxd, {})
        r2 = grun(w, fxd)
        led2, ev2, calls2 = gled(w)
        ck("G15 續跑：同一條指令 exit 0、end_state 不再是 INTERRUPTED、已 commit", r2.returncode == 0 and led2.get("end_state") != "INTERRUPTED" and ncommits(w) == 3 and gclean(w), f"rc={r2.returncode} {r2.stdout[-300:]}")
        return R

    @scn
    def g16_sigkill_orphans():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g16_kill9", {"delay": {"guishan.redteam": 600, "xinwu.redteam": 600}})
        env = dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
        p = subprocess.Popen(gcmd(w, fxd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        t0 = time.time()
        while time.time() - t0 < 180 and len(pids_of(w)) < 2:
            time.sleep(0.3)
        time.sleep(1.0)
        pids = pids_of(w)
        p.kill()
        p.wait()
        time.sleep(0.5)
        ck("G16 前提：主程式被 SIGKILL 後 claude 子行程成孤兒（仍活著）", pids and all(pid_alive(x) for x in pids), str(pids))
        set_beh(fxd, {})
        r2 = grun(w, fxd)
        led2, ev2, calls2 = gled(w)
        alive = [x for x in pids if pid_alive(x)]
        for x in alive:
            subprocess.run(["kill", "-9", str(x)])
        ck("G16 中2：重開後先清掉上次殘留的子行程組（孤兒全死）", not alive, str(alive))
        ck("G16 重開後續跑完成 exit 0、樹乾淨", r2.returncode == 0 and gclean(w) and ncommits(w) == 3, f"rc={r2.returncode} {r2.stdout[-300:]}")
        return R

    @scn
    def g17_grouping():
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))

        def wrong(cfg):
            cfg["done_batches"] = [{"batch": 1, "districts": ["taoyuan-district", "daxi"]}, {"batch": 2, "districts": ["zhongli"]},
                                   {"batch": 3, "districts": ["luzhu", "dayuan"]}, {"batch": 4, "districts": ["fuxing", "longtan"]}]
        w, fxd = gprep("g17_grouping", {}, yaml_edit=wrong)
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G17 中8：done_batches 分批與計畫書 §3 不符（舊的錯誤寫法）→ preflight 擋下、exit 1、沒有模型呼叫、點名不符的批", r.returncode == 1 and not calls and "分批" in (r.stdout + summ(w)), f"rc={r.returncode} {r.stdout[-400:]}")
        return R

    # ---- 第二輪驗收（高1）：並行階段的越界還原不准「復活」別區的越界寫入 ----------------------------
    H_STRAY = [{"path": "docs/HANDOFF-towns-expansion.md", "append": True, "text": "\nSTRAYH-LINE\n", "attempt": 1},
               {"path": "site/data/pages-index.json", "append": True, "text": "zz-STRAY-JSON", "attempt": 1}]

    @scn
    def g18_race_resurrect():
        """時序釘死：新屋寫作呼叫越界寫共用檔（HANDOFF、pages-index.json）→ 龜山寫作呼叫在那之後才取快照、呼叫跨過新屋的還原 → 龜山結束。
        舊程式：龜山結束時把新屋的越界內容「還原成動手前」寫回去，跟著 commit。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        beh = {"stray": {"xinwu.write": H_STRAY},
               "sync": {"xinwu.write": {"post": [{"touch": "xinwu-strayed", "attempt": 1}, {"wait": "guishan-started", "attempt": 1}]},
                        "guishan.write": {"pre": [{"touch": "guishan-started", "attempt": 1}, {"wait_gone": {"path": "docs/HANDOFF-towns-expansion.md", "text": "STRAYH-LINE"}, "attempt": 1}]}},
               "hold": {"guishan.write": {"wait": "xinwu-strayed", "attempt": 1}}}
        w, fxd = gprep("g18_race", beh)
        r = grun(w, fxd, extra=("--fake-timeout-s", "600"))
        led, ev, calls = gled(w)
        sd = w / "sync"
        ck("G18 前提：時序真的照排（越界寫入→B 呼叫開始→A 被還原→B 結束），沒有同步逾時", (sd / "xinwu-strayed").exists() and (sd / "guishan-started").exists() and not (sd / "TIMEOUT").exists(),
           (sd / "TIMEOUT").read_text() if (sd / "TIMEOUT").exists() else str(sorted(x.name for x in sd.glob("*"))))
        ck("G18 高1：HEAD 的 HANDOFF、pages-index.json 沒有越界內容（沒被復活、沒被 commit）",
           "STRAYH-LINE" not in gt(w, "show", "HEAD:docs/HANDOFF-towns-expansion.md") and "zz-STRAY-JSON" not in gt(w, "show", "HEAD:site/data/pages-index.json"), "")
        ck("G18 高1：樹乾淨、exit 0", r.returncode == 0 and gclean(w), f"rc={r.returncode} {gdirty(w)} {r.stdout[-200:]}")
        ck("G18 高1：並行中判斷不了是誰越界＝不扣任何一區的重試（兩區寫作都只 1 次）、並留事件",
           led["districts"]["xinwu"]["write"].get("attempts") == 1 and led["districts"]["guishan"]["write"].get("attempts") == 1
           and any("無法判定" in str(x) for x in (led.get("review") or [])), f"{led['districts']['xinwu']['write'].get('attempts')} {led['districts']['guishan']['write'].get('attempts')} {led.get('review')}")
        return R

    @scn
    def g19_pre_chain_escape():
        """漏網污染（不經模型呼叫、邊界檢查看不到）在機械鏈之前蓋進共用檔：第一次 chain_once 前一律先回 base、留事件。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        hooks = {"pre_chain": [{"path": "scripts/hero-prompts.yaml", "text": "zz-escaped: \"x\"\n"}, {"path": "docs/HANDOFF-towns-expansion.md", "text": "\nESCAPED-HANDOFF\n"}]}
        w, fxd = gprep("g19_prechain", {"hooks": hooks})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G19 高1-2：chain 前共用檔被污染→還原成 base、不進 commit、留事件", r.returncode == 0 and "zz-escaped" not in gt(w, "show", "HEAD:scripts/hero-prompts.yaml")
           and "ESCAPED-HANDOFF" not in gt(w, "show", "HEAD:docs/HANDOFF-towns-expansion.md") and any("開批基準不同" in str(x) for x in (led.get("review") or [])), f"rc={r.returncode} {led.get('review')}")
        ck("G19 樹乾淨", gclean(w), gdirty(w))
        return R

    @scn
    def g20_gate_regen():
        """commit 前機械閘：機械鏈之後、commit 之前共用檔被污染（HANDOFF 在標記區塊外）→ 還原成 base 後重產；重產後乾淨就 commit。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        hooks = {"pre_gate": [{"path": "docs/HANDOFF-towns-expansion.md", "text": "\nGATE-HANDOFF\n"}, {"path": "scripts/search-golden.json", "text": " ", "append": True}]}
        w, fxd = gprep("g20_gate", {"hooks": hooks})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G20 高1-3：commit 前閘抓到標記區塊外的 HANDOFF／來源不明的共用檔改動→重產後才 commit，HEAD 沒有污染",
           r.returncode == 0 and "GATE-HANDOFF" not in gt(w, "show", "HEAD:docs/HANDOFF-towns-expansion.md") and any("commit 前閘" in str(x) for x in (led.get("review") or [])), f"rc={r.returncode} {led.get('review')} {r.stdout[-200:]}")
        ck("G20 樹乾淨", gclean(w), gdirty(w))
        return R

    @scn
    def g20b_gate_abort():
        """重產後仍不符（污染一直在）→ 整批 NEEDS_REVIEW（SHARED_MISMATCH、exit 40）、不 commit、樹乾淨。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        hooks = {"pre_gate": [{"path": "docs/HANDOFF-towns-expansion.md", "text": "\nGATE-HANDOFF\n", "times": 9}]}
        w, fxd = gprep("g20b_gate", {"hooks": hooks})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G20b 高1-3：重產後仍不符＝SHARED_MISMATCH、exit 40、沒有本批 commit、樹乾淨",
           r.returncode == 40 and led.get("end_state") == "SHARED_MISMATCH",
           f"rc={r.returncode} {led.get('end_state')} {r.stdout[-300:]}")
        ck("G20b HEAD 沒有污染、樹乾淨", "GATE-HANDOFF" not in gt(w, "show", "HEAD:docs/HANDOFF-towns-expansion.md") and gclean(w) and ncommits(w) == 1, f"{ncommits(w)} {gdirty(w)}")
        return R

    @scn
    def g21_accept_draft_verdict():
        """中2：驗收呼叫撞 max_turns 時檔裡已有草稿的 VERDICT GO 行 → 不採信、重驗一次（第二次正常結束才算）。fresh／最後驗收各一。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g21_draft", {"batch": {"accept_r0": ["max_turns_files", "ok"], "final_r0": ["max_turns_files", "ok"]}})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        a, f = led["batch_stages"]["accept_r0"], led["batch_stages"]["final_r0"]
        ck("G21 中2：fresh 驗收撞 max_turns（檔裡有草稿 GO）→ 閘不過、重驗，第二次正常結束才 DONE", a.get("attempts") == 2 and a["state"] == DONE, f"{a}")
        ck("G21 中2：最後驗收撞 max_turns（檔裡有草稿 GO）→ 閘不過、重驗，第二次正常結束才 DONE", f.get("attempts") == 2 and f["state"] == DONE, f"{f}")
        ck("G21 中2：整批仍 exit 0、樹乾淨（重驗後正常上線）", r.returncode == 0 and gclean(w), f"rc={r.returncode} {gdirty(w)}")
        return R

    @scn
    def g22_batch_error_whole_nr():
        """中1：一區自己機械鏈失敗、同輪又有整批錯誤（source_titles）→ 整批 NR、exit 40、不 commit（不因有區自己失敗就把整批錯誤略過）。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g22_batcherr", {"ext_fail": ["upload:taoyuan-guishan", "source_titles"]})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        nr = [s for s, d in led["districts"].items() if d.get("state") == NR]
        ck("G22 中1：區自己失敗＋整批錯誤同輪出現 → 整批 NR（兩區都 NR）、exit 40、沒有本批 commit、樹乾淨",
           r.returncode == 40 and sorted(nr) == ["guishan", "xinwu"] and ncommits(w) == 1 and gclean(w), f"rc={r.returncode} nr={nr} commits={ncommits(w)} {r.stdout[-300:]}")
        return R

    @scn
    def g22b_rechain_after_nr():
        """中1：commit 前最後驗收有區 NO-GO、定點修也失敗 → 該區 NR → GO 清單變了要再重產：commit 的共用檔（索引、hero-prompts、市級頁）不留 NR 區的條目。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g22b_rechain", {"batch": {"final_r0": "ok@nogo"}, "districts": {"guishan": {"fixF_r1": "fail_always", "fixF_r2": "fail_always"}}})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        pi = gt(w, "show", "HEAD:site/data/pages-index.json")
        hp = gt(w, "show", "HEAD:scripts/hero-prompts.yaml")
        city = gt(w, "show", "HEAD:site/pages/taoyuan.html")
        ck("G22b 中1：最後驗收 NO-GO 區定點修失敗＝NR（exit 10）、另一區上線", r.returncode == 10 and led["districts"]["guishan"].get("state") == NR and led["districts"]["xinwu"].get("state") != NR, f"rc={r.returncode} {r.stdout[-300:]}")
        nd = sum(len(x["districts"]) for x in yaml.safe_load((w / "batch.yaml").read_text(encoding="utf-8"))["done_batches"]) + 1      # 已上線區數＋GO 的 xinwu（隨 min_batch_yaml，不寫死）
        ck("G22b 中1：NR 後重產——commit 的 pages-index／hero-prompts／市級頁都沒有 guishan 條目、市級頁「GO 區＋已上線區」/ 13",
           "taoyuan-guishan" not in pi and "taoyuan-guishan" not in hp and f"{nd} / 13" in city and "taoyuan-xinwu" in pi, f"pi={'taoyuan-guishan' in pi} hp={'taoyuan-guishan' in hp} city{nd}={f'{nd} / 13' in city}")
        ck("G22b 樹乾淨", gclean(w), gdirty(w))
        return R

    @scn
    def g23_resume_after_commit():
        """中3：commit 之後（收教訓時）被硬殺、樹上留著本批自己未 commit 的檔 → 同一條指令續跑要收進 discarded/ 並接著跑完（不能回 1）。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        beh = {"sync": {"_batch.lessons": {"post": [{"wait": "never-created"}]}}}
        w, fxd = gprep("g23_resume", beh)
        env = dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
        p = subprocess.Popen(gcmd(w, fxd, ("--fake-timeout-s", "600")), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, start_new_session=True)
        t0 = time.time()
        while time.time() - t0 < 240 and not (len(pids_of(w, "lessons")) >= 1 and "fx" in gt(w, "diff", "--", "docs/LESSONS-towns.md")):
            time.sleep(0.3)
        pids = pids_of(w, "lessons")
        dirty0 = gdirty(w)
        p.kill()                                                 # 只殺主程式本人（SIGKILL，來不及收樹）；假 claude 孤兒用記下的 pid 清
        p.wait()
        for x in pids:
            subprocess.run(["kill", "-9", str(x)], capture_output=True)
        time.sleep(0.5)
        ck("G23 前提：commit 之後、教訓階段被硬殺時樹上留著本批自己未 commit 的檔（LESSONS）", "LESSONS-towns.md" in dirty0 and ncommits(w) == 2, f"dirty={dirty0!r} commits={ncommits(w)}")
        set_beh(fxd, {})
        r2 = grun(w, fxd)
        led2, ev2, calls2 = gled(w)
        ck("G23 中3：續跑 exit 0（不是 1）、教訓階段做完、樹乾淨", r2.returncode == 0 and led2["batch_stages"]["lessons"]["state"] == DONE and gclean(w), f"rc={r2.returncode} {r2.stdout[-400:]}")
        ck("G23 中3：本批自己未 commit 的檔被收進工作夾 discarded/（不刪）", any((w / "discarded").rglob("LESSONS-towns.md")), str(list((w / "discarded").rglob("*"))[:5]) if (w / "discarded").exists() else "沒有 discarded")
        return R

    @scn
    def g24_git_sync_preflight():
        """中4：preflight 擋「目前分支不是 main」「origin/main..main 有未推 commit」「落後 origin/main」（用真暫存 git＋本機 bare origin 替身；從不碰真 origin）；
        續跑時只認本批自己的 commit，多一個別人的未推 commit 就擋。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        for tag, gs, want in (("branch", {"branch": "dev"}, "不是 main"), ("ahead", {"ahead": 1}, "未推 commit"), ("behind", {"behind": 1}, "落後 origin/main")):
            w, fxd = gprep(f"g24_{tag}", {"git_setup": gs})
            r = grun(w, fxd)
            led, ev, calls = gled(w)
            ck(f"G24 中4：{tag} → preflight 擋下、exit 1、訊息點名、沒有模型呼叫、沒有 commit", r.returncode == 1 and want in (r.stdout + summ(w)) and not calls, f"rc={r.returncode} calls={len(calls)} {r.stdout[-300:]}")
        # 續跑：commit 後被硬殺，本批 commit 未推（push 替身沒推）→ 續跑通過；再多一個別人的未推 commit → 擋
        beh = {"sync": {"_batch.lessons": {"post": [{"wait": "never-created"}]}}}
        w, fxd = gprep("g24_resume", beh)
        env = dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
        p = subprocess.Popen(gcmd(w, fxd, ("--fake-timeout-s", "600")), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, start_new_session=True)
        t0 = time.time()
        while time.time() - t0 < 240 and not (len(pids_of(w, "lessons")) >= 1 and "fx" in gt(w, "diff", "--", "docs/LESSONS-towns.md")):
            time.sleep(0.3)
        pids = pids_of(w, "lessons")
        p.kill()
        p.wait()
        for x in pids:
            subprocess.run(["kill", "-9", str(x)], capture_output=True)
        time.sleep(0.5)
        gt(w, "checkout", "--", "docs/LESSONS-towns.md")
        gt(w, "-c", "user.name=x", "-c", "user.email=x@x.invalid", "commit", "-q", "--allow-empty", "-m", "foreign unpushed")
        set_beh(fxd, {})
        r2 = grun(w, fxd)
        ck("G24 中4：續跑時多了一個不是本批的未推 commit → 擋下（exit 1、點名）", r2.returncode == 1 and "未推 commit" in (r2.stdout + summ(w)), f"rc={r2.returncode} {r2.stdout[-300:]}")
        return R

    @scn
    def g25_relay_blocked_by_nr():
        """中5：本批有 NR 區（guishan 機械鏈失敗）→ SUMMARY 寫「上一批有 NR 區：guishan，處理後才接」；--find-next 不寫下一批 batch.yaml、印同一句。
        對照：全區上線（g1 的結果）的批，find-next 照舊會寫下一批。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g25_nr", {"districts": {"guishan": {"write": "fail_always"}}})
        cfg25 = yaml.safe_load((w / "batch.yaml").read_text(encoding="utf-8"))      # 收官的接批邏輯（SUMMARY 的 NR 擋接批句）要有 pending 才會跑：done_batches 照舊（preflight 比對 repo 現況用），另外補 pending
        cfg25["pending_batches"] = [x for x in cfg25["done_batches"] if int(x["batch"]) > int(cfg25["batch"])]
        (w / "batch.yaml").write_text(yaml.safe_dump(cfg25, allow_unicode=True, sort_keys=False), encoding="utf-8")
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        ck("G25 前提：guishan NR、xinwu 上線、exit 10、收官做完", r.returncode == 10 and led["districts"]["guishan"]["state"] == NR and led["batch_stages"]["wrap"]["state"] == DONE, f"rc={r.returncode} {r.stdout[-200:]}")
        ck("G25 中5：SUMMARY 寫「上一批有 NR 區：guishan，處理後才接」", "上一批有 NR 區：guishan，處理後才接" in summ(w), summ(w)[:300])
        root = Path(tempfile.mkdtemp(prefix="rb_fn_", dir=str(base)))
        dd = root / "geo-ty-b5"
        dd.mkdir()
        copy_batch_yaml_pending(w / "batch.yaml", dd / "batch.yaml")
        shutil.copy2(w / "ledger.json", dd / "ledger.json")
        lines = []
        code, found = find_next(root, out=lines.append)
        txt = "\n".join(lines)
        ck("G25 中5：--find-next 不寫下一批（沒有 geo-ty-b6）、印「上一批有 NR 區：guishan，處理後才接」", not (root / "geo-ty-b6").exists() and "上一批有 NR 區：guishan，處理後才接" in txt, txt[:400])
        # 對照：同一份台帳把 guishan 改回 ACTIVE（全上線）→ 照舊寫下一批
        led2 = json.loads((dd / "ledger.json").read_text(encoding="utf-8"))
        led2["districts"]["guishan"]["state"] = "ACTIVE"
        (dd / "ledger.json").write_text(json.dumps(led2, ensure_ascii=False), encoding="utf-8")
        lines2 = []
        find_next(root, out=lines2.append)
        ck("G25 對照：沒有 NR 區的已完成批，--find-next 照舊寫下一批（geo-ty-b6）", (root / "geo-ty-b6" / "batch.yaml").exists(), "\n".join(lines2)[:300])
        shutil.rmtree(root, ignore_errors=True)
        return R

    @scn
    def g26_killed_call_recorded():
        """低1：呼叫一開始就在 calls.jsonl 記一行 start；被硬殺的呼叫只有 start 沒有 end，但仍留得下；續跑後 SUMMARY 的呼叫數把它算進去。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        beh = {"sync": {"_batch.lessons": {"post": [{"wait": "never-created"}]}}}
        w, fxd = gprep("g26_killed", beh)
        env = dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
        p = subprocess.Popen(gcmd(w, fxd, ("--fake-timeout-s", "600")), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, start_new_session=True)
        t0 = time.time()
        while time.time() - t0 < 240 and len(pids_of(w, "lessons")) < 1:
            time.sleep(0.3)
        pids = pids_of(w, "lessons")
        p.kill()
        p.wait()
        for x in pids:
            subprocess.run(["kill", "-9", str(x)], capture_output=True)
        time.sleep(0.5)
        rows = lambda: [json.loads(x) for x in (w / "calls.jsonl").read_text().splitlines() if x.strip()]
        rs = rows()
        starts = [r for r in rs if r.get("phase") == "start"]
        ends = {r.get("call_id") for r in rs if r.get("phase") == "end"}
        orphan = [r for r in starts if r["call_id"] not in ends]
        ck("G26 低1：被硬殺的 lessons 呼叫在 calls.jsonl 有 start 行、沒有 end 行", len(orphan) == 1 and orphan[0].get("stage") == "lessons", f"orphan={orphan} starts={len(starts)} ends={len(ends)}")
        ck("G26 低1：其餘每通完成的呼叫都是 start＋end 成對", all(r["call_id"] in ends for r in starts if r is not orphan[0]) if orphan else False, "")
        set_beh(fxd, {})
        r2 = grun(w, fxd)
        rs2 = rows()
        ids = {r.get("call_id") for r in rs2}
        m = re.search(r"整批合計\*\*：呼叫 (\d+)", summ(w))
        ck("G26 低1：續跑完成後 SUMMARY 的呼叫數＝所有不同 call_id（被殺的那通也算）", r2.returncode == 0 and m and int(m.group(1)) == len(ids), f"rc={r2.returncode} summary={m.group(0) if m else None} ids={len(ids)}")
        return R

    @scn
    def g27_kill_group_and_lock_owner():
        """低4：組長已被殺、孩子還活著 → kill_group 照樣清掉；組長還活但起始時間不符（pid 被重用）→ 不殺。
        低5：run.lock 的持鎖行程 pid 活著但起始時間對不上（pid 被別的行程重用）→ 視為死鎖：acquire_lock 接手、batch_state 不說進行中、--wait 的 holder 不等。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        tdir = Path(tempfile.mkdtemp(prefix="rb_g27_", dir=str(base)))
        def alive(pid):
            try:
                os.kill(pid, 0)
                return True
            except ProcessLookupError:
                return False
        # ---- 低4：組長死、孩子活 ----
        cf = tdir / "child.pid"
        lead = subprocess.Popen(["sh", "-c", f"sleep 300 & echo $! > {cf}; sleep 300"], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            if cf.exists() and cf.read_text().strip():
                break
            time.sleep(0.05)
        child = int(cf.read_text().strip())
        ls = _lstart(lead.pid)
        subprocess.run(["kill", "-9", str(lead.pid)])
        lead.wait()
        time.sleep(0.3)
        ck("G27 前提：組長已死、孩子還活著", alive(child) and not _lstart(lead.pid), f"child={child}")
        ok1 = kill_group(str(lead.pid), expect_lstart=ls)
        time.sleep(0.5)
        ck("G27 低4：組長已死、孩子還活著 → kill_group 回 True、孩子被清掉", ok1 is True and not alive(child), f"ret={ok1} child_alive={alive(child)}")
        ck("G27 低4：組已空 → kill_group 回 False、不報錯", kill_group(str(lead.pid), expect_lstart=ls) is False)
        # 組長還活著、但登記的起始時間對不上（pid 被重用）→ 不殺
        keep = subprocess.Popen(["sleep", "300"], start_new_session=True)
        ck("G27 低4：組長活著但起始時間不符 → 不殺", kill_group(str(keep.pid), expect_lstart="Mon Jan 1 00:00:00 2001") is False and keep.poll() is None)
        ck("G27 低4：組長活著且起始時間相符 → 殺", kill_group(str(keep.pid), expect_lstart=_lstart(keep.pid)) is True and keep.wait(timeout=10) is not None)
        # ---- 低5：鎖主人 ----
        me = os.getpid()
        okl = lambda txt: lock_owner_state(txt)[1]
        ck("G27 低5：pid 活著＋起始時間相符 → alive", okl(f"{me} t ls={_lstart(me).replace(' ', '_')}") == "alive")
        ck("G27 低5：pid 活著但起始時間不符（被重用）→ dead", okl(f"{me} t ls=Mon_Jan_1_00:00:00_2001") == "dead")
        ck("G27 低5：舊格式（沒記起始時間）只比 pid → alive；死 pid → dead", okl(f"{me} x") == "alive" and okl("999999 x") == "dead")
        wd = tdir / "w"
        wd.mkdir()
        (wd / "batch.yaml").write_text("county: x\n")

        class A3:
            batch = str(wd / "batch.yaml")
            fake_model = None
            fake_timeout_s = None
            make_exclude = False
            relay = False
        b3 = Batch(A3)
        (wd / "run.lock").write_text(f"{os.getppid()} t ls=Mon_Jan_1_00:00:00_2001\n")
        ck("G27 低5：鎖裡的 pid 活著但起始時間對不上 → _pid_alive 回 None（不說進行中）", _pid_alive(wd / "run.lock") is None)
        ck("G27 低5：同上 → acquire_lock 接手（不是「已有行程在跑」）", b3.acquire_lock()[0] is True)
        (wd / "run.lock").write_text(f"{os.getppid()} t ls={_lstart(os.getppid()).replace(' ', '_')}\n")
        ck("G27 低5：起始時間相符的活鎖 → 仍拒絕、_pid_alive 回該 pid", b3.acquire_lock()[0] is False and _pid_alive(wd / "run.lock") == os.getppid())
        (wd / "run.lock").write_text(f"{os.getppid()} t ls=Mon_Jan_1_00:00:00_2001\n")
        (wd / "exit.code").write_text("0 2026-12-05T00:00:01 abc\n")
        (wd / "SUMMARY.md").write_text("# SUMMARY\n**上線 1 區**\n")
        buf = io.StringIO()
        code = wait_batch(wd / "batch.yaml", cap_s=5, interval_s=0.1, grace_s=0.05, out=buf)
        ck("G27 低5：--wait 遇到 pid 被重用的殘鎖 → 不傻等，回批次的退出碼", code == 0 and "退出碼 0" in buf.getvalue(), buf.getvalue()[-200:])
        shutil.rmtree(tdir, ignore_errors=True)
        return R

    @scn
    def g28_hold_push():
        """hold_push：batch.yaml 的 run.hold_push 或 --hold-push 任一個＝本機 commit 後停手（exit 70、樹乾淨、沒有 push／CI／驗圖／教訓／收官）；
        --find-next 印「等放行」且不可啟動、--wait 回 70；放行＝拿掉 hold_push 後同一條指令再跑，從 push 接著做、不重做已完成階段；
        再 hold 一次照樣 70；hold 期間多了別人的 commit → 放行被擋（不把別人的東西一起推上去）。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        # ---- A：batch.yaml 的 run.hold_push ----
        w, fxd = gprep("g28_hold", {}, yaml_edit=lambda c: c.setdefault("run", {}).__setitem__("hold_push", True))
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        sm = summ(w)
        ck("G28 hold：exit 70、end_state＝HOLD_PUSH、樹乾淨、本機只多本批 1 個 commit", r.returncode == 70 and led.get("end_state") == "HOLD_PUSH" and gclean(w) and ncommits(w) == 2, f"rc={r.returncode} n={ncommits(w)} dirty={gdirty(w)} {r.stdout[-300:]}")
        ck("G28 hold：沒有呼叫 push 替身、沒有 push／lessons／wrap 階段、沒有 verify 請求", npush(w) == 0 and led["batch_stages"].get("push", {}).get("state") != DONE
           and led["batch_stages"].get("lessons", {}).get("state") != DONE and led["batch_stages"].get("wrap", {}).get("state") != DONE and not live_state["g28_hold"]["log"],
           f"push={npush(w)} stages={ {k: v.get('state') for k, v in led['batch_stages'].items()} } reqs={live_state['g28_hold']['log'][:3]}")
        ck("G28 hold：SUMMARY 以「已本機 commit <sha>，等放行；放行＝拿掉 hold_push 後同一條指令再跑」開頭，並列出 commit 的檔案（git show --stat）",
           re.search(r"\*\*已本機 commit [0-9a-f]{8}，等放行；放行＝拿掉 hold_push 後同一條指令再跑\*\*", sm.split("\n", 3)[2] if len(sm.split("\n")) > 2 else "")
           and "content/taoyuan/xinwu.md" in sm.split("已本機 commit 的檔案", 1)[-1], sm[:600])
        ck("G28 hold：exit.code 檔＝70", (w / "exit.code").read_text().startswith("70 "))
        # find-next／wait
        root = Path(tempfile.mkdtemp(prefix="rb_fn_", dir=str(base)))
        dd = root / "geo-ty-b5"
        dd.mkdir()
        copy_batch_yaml_pending(w / "batch.yaml", dd / "batch.yaml")
        shutil.copy2(w / "ledger.json", dd / "ledger.json")
        lines = []
        code, found = find_next(root, out=lines.append)
        txt = "\n".join(lines)
        ck("G28 hold：--find-next 印「等放行」、沒有啟動指令、不可啟動（退出碼 50）、不寫下一批", "等放行" in txt and "啟動：" not in txt and code == EXIT_NONE and not (root / "geo-ty-b6").exists(), txt[:400])
        shutil.rmtree(root, ignore_errors=True)
        buf = io.StringIO()
        wc = wait_batch(w / "batch.yaml", cap_s=5, interval_s=0.1, grace_s=0.05, out=buf)
        ck("G28 hold：--wait 回 70", wc == 70 and "退出碼 70" in buf.getvalue(), f"{wc} {buf.getvalue()[-200:]}")
        # 放行：拿掉 hold_push、同一條指令
        ev_n = len(ev)
        cfg = yaml.safe_load((w / "batch.yaml").read_text(encoding="utf-8"))
        cfg["run"].pop("hold_push")
        (w / "batch.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        r2 = grun(w, fxd)
        led2, ev2, calls2 = gled(w)
        rec = pushrec(w)
        head_batch = gt(w, "log", "-1", "--format=%H", "--", "content/taoyuan/xinwu.md").strip()
        ck("G28 放行：exit 0、收官做完、樹乾淨、本批 commit＋收官 commit", r2.returncode == 0 and led2["batch_stages"]["wrap"]["state"] == DONE and gclean(w) and ncommits(w) == 3 and not led2.get("end_state"),
           f"rc={r2.returncode} n={ncommits(w)} end={led2.get('end_state')} {r2.stdout[-300:]}")
        ck("G28 放行：push 替身收到本批的 commit（push 當下 HEAD＝本批 commit）", f"HEAD={head_batch}" in rec and npush(w) == 2, rec)
        redo = [e for e in ev2[ev_n:] if e.get("event") == "start" and e.get("stage") in ("commit", "chain", "write", "check", "collect", "accept", "final")]
        ck("G28 放行：沒有重做 commit 之前的階段（續跑後的事件裡沒有它們的 start）", not redo, str(redo[:4]))
        ck("G28 放行：lessons、verify 在放行後才做", led2["batch_stages"]["lessons"]["state"] == DONE and bool(live_state["g28_hold"]["log"]))
        # ---- B：命令列 --hold-push；再 hold；再放行 ----
        w, fxd = gprep("g28_cli", {})
        r = grun(w, fxd, extra=("--hold-push",))
        n1 = ncommits(w)
        r_b = grun(w, fxd, extra=("--hold-push",))
        led_b, ev_b, _ = gled(w)
        ck("G28 --hold-push：第一次 exit 70；再 hold 一次仍 70、不多 commit、沒 push", r.returncode == 70 and r_b.returncode == 70 and ncommits(w) == n1 == 2 and npush(w) == 0 and gclean(w) and led_b.get("end_state") == "HOLD_PUSH",
           f"{r.returncode} {r_b.returncode} n={ncommits(w)} push={npush(w)} {r_b.stdout[-300:]}")
        r_c = grun(w, fxd)
        ck("G28 --hold-push：不帶旗標再跑＝放行、exit 0、push 替身收到本批 commit", r_c.returncode == 0 and npush(w) == 2 and ncommits(w) == 3 and gclean(w), f"rc={r_c.returncode} push={npush(w)} n={ncommits(w)} {r_c.stdout[-300:]}")
        # ---- C：hold 期間多了別人的 commit ----
        w, fxd = gprep("g28_extra", {}, yaml_edit=lambda c: c.setdefault("run", {}).__setitem__("hold_push", True))
        r = grun(w, fxd)
        gt(w, "-c", "user.name=x", "-c", "user.email=x@x.invalid", "commit", "-q", "--allow-empty", "-m", "foreign during hold")
        cfg = yaml.safe_load((w / "batch.yaml").read_text(encoding="utf-8"))
        cfg["run"].pop("hold_push")
        (w / "batch.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        r2 = grun(w, fxd)
        ck("G28 hold 期間多了別人的 commit：放行被擋（exit 1、點名未推 commit）、沒有 push", r.returncode == 70 and r2.returncode == 1 and "未推 commit" in (r2.stdout + summ(w)) and npush(w) == 0, f"{r.returncode} {r2.returncode} push={npush(w)} {r2.stdout[-300:]}")
        return R

    @scn
    def g22c_batch_error_alone():
        """中1：沒有任何一區自己失敗、只有整批錯誤（source_titles）→ 照樣整批 NR、exit 40、不 commit（不能因為「各區都沒壞」就放行）。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        w, fxd = gprep("g22c_alone", {"ext_fail": ["source_titles"]})
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        nr = [s for s, d in led["districts"].items() if d.get("state") == NR]
        ck("G22c 中1：只有整批錯誤 → 兩區都 NR、exit 40、沒有本批 commit、樹乾淨", r.returncode == 40 and sorted(nr) == ["guishan", "xinwu"] and ncommits(w) == 1 and gclean(w), f"rc={r.returncode} nr={nr} commits={ncommits(w)} {r.stdout[-300:]}")
        return R

    @scn
    def g29_post_chain_stray():
        """高1（鏈後越界）：機械鏈做完、最後驗收（批級呼叫）時模型動了鏈產物（本區頁＋市級頁）→ 還原成開批基準、標記重產；commit 的頁面是重產後乾淨的版本
        （本區頁是新檔、HEAD 沒有：只還原成 HEAD 會把它整個搬進 quarantine，commit 就少一頁）。"""
        R = []
        ck = lambda n, c, e="": R.append((n, bool(c), e))
        st = {"_batch.final_r0": [{"path": "site/pages/taoyuan-xinwu.html", "append": True, "text": "\nSTRAY-PAGE\n", "attempt": 1},
                                  {"path": "site/pages/taoyuan.html", "append": True, "text": "\nSTRAY-CITY\n", "attempt": 1}]}
        w, fxd = gprep("g29_postchain", {"stray": st}, yaml_edit=serial)
        r = grun(w, fxd)
        led, ev, calls = gled(w)
        pg = gt(w, "show", "HEAD:site/pages/taoyuan-xinwu.html")
        cp = gt(w, "show", "HEAD:site/pages/taoyuan.html")
        ck("G29 鏈後越界：exit 0、樹乾淨、本批 commit＋收官 commit", r.returncode == 0 and gclean(w) and ncommits(w) == 3, f"rc={r.returncode} n={ncommits(w)} dirty={gdirty(w)} {r.stdout[-300:]}")
        ck("G29 鏈後越界：commit 裡的本區頁與市級頁都在、沒有越界字樣（是重產後的乾淨版本）", len(pg) > 500 and "STRAY-PAGE" not in pg and len(cp) > 500 and "STRAY-CITY" not in cp, f"page={len(pg)} city={len(cp)}")
        ck("G29 鏈後越界：留了事件說明（還原成開批基準、commit 前重產）", any("開批基準" in x or "重產" in x for x in led.get("review", [])), str(led.get("review", [])[:4]))
        return R

    with ThreadPoolExecutor(max_workers=4) as gex:
        futs = {k: gex.submit(fn) for k, fn in G.items() if not only or k in only}
        for k, fu in futs.items():
            try:
                for n, c, e in fu.result(timeout=2400):
                    check(n, c, e)
            except Exception as ex:      # noqa: BLE001
                import traceback
                check(f"{k} 情境執行完畢（沒有例外）", False, traceback.format_exc()[-600:])
    live_srv.shutdown()

    # ---- 低2：lock 原子建立（多行程同時搶，只有一個拿得到）
    lkdir = base / "lockrace"
    shutil.rmtree(lkdir, ignore_errors=True)
    lkdir.mkdir()
    (lkdir / "batch.yaml").write_text("county: x\n", encoding="utf-8")
    racer = lkdir / "racer.py"
    racer.write_text(
        "import sys, time, importlib.util, pathlib\n"
        "sys.dont_write_bytecode = True\n"
        "spec = importlib.util.spec_from_file_location('rb', sys.argv[1]); rb = importlib.util.module_from_spec(spec); spec.loader.exec_module(rb)\n"
        "class A: batch = sys.argv[2]; fake_model = None; fake_timeout_s = None; make_exclude = False; relay = False\n"
        "b = rb.Batch(A)\n"
        "go = pathlib.Path(sys.argv[3])\n"
        "while not go.exists(): time.sleep(0.005)\n"
        "ok = b.acquire_lock()[0]\n"
        "print('GOT' if ok else 'REFUSED', flush=True)\n"
        "time.sleep(3 if ok else 0)\n", encoding="utf-8")
    procs = [subprocess.Popen([sys.executable, str(racer), str(HERE), str(lkdir / "batch.yaml"), str(lkdir / "go")], stdout=subprocess.PIPE, text=True) for _ in range(8)]
    time.sleep(2.5)
    (lkdir / "go").write_text("1")
    outs = [pp.communicate(timeout=60)[0].strip() for pp in procs]
    check("低2 lock 原子建立：8 個行程同時搶，只有 1 個拿到、其餘 7 個被拒（O_EXCL）", outs.count("GOT") == 1 and outs.count("REFUSED") == 7, str(outs))

    # ---- 中9：--wait（只讀、有上限）
    wd = base / "waitcase"
    shutil.rmtree(wd, ignore_errors=True)
    wd.mkdir()
    (wd / "batch.yaml").write_text("county: x\n", encoding="utf-8")
    buf = io.StringIO()
    code = wait_batch(wd / "batch.yaml", cap_s=5, interval_s=0.1, grace_s=0.05, out=buf)
    check("中9 --wait：沒有鎖也沒有結束紀錄＝說明並 exit 1（不空等）", code == EXIT_ENV and "沒有在跑" in buf.getvalue(), buf.getvalue()[-200:])
    holder_p = subprocess.Popen(["sleep", "60"])
    (wd / "run.lock").write_text(f"{holder_p.pid} x\n")
    buf = io.StringIO()
    t0 = time.monotonic()
    code = wait_batch(wd / "batch.yaml", cap_s=1.0, interval_s=0.2, grace_s=0.05, out=buf)
    el = time.monotonic() - t0
    check("中9 --wait：持鎖行程還活著、到牆鐘上限＝正常結束（exit 60、說明不是批次失敗）、沒有超時空轉", code == EXIT_WAIT_TIMEOUT and 0.9 <= el < 5 and "不是批次失敗" in buf.getvalue(), f"code={code} el={el:.1f} {buf.getvalue()[-200:]}")
    holder_p.terminate()
    holder_p.wait()
    (wd / "exit.code").write_text("10 2026-12-05T00:00:00 abc\n")
    (wd / "SUMMARY.md").write_text("# SUMMARY — 測試\n\n**上線 1 區／NEEDS_REVIEW 1 區**\n", encoding="utf-8")
    buf = io.StringIO()
    code = wait_batch(wd / "batch.yaml", cap_s=5, interval_s=0.1, grace_s=0.05, out=buf)
    check("中9 --wait：持鎖行程已死（殘鎖）＝視為結束，印 SUMMARY 開頭與退出碼 10，回傳批次的退出碼", code == 10 and "上線 1 區" in buf.getvalue() and "退出碼 10" in buf.getvalue(), buf.getvalue()[-300:])
    (wd / "run.lock").unlink()
    short = subprocess.Popen(["sleep", "1.2"])
    threading.Thread(target=short.wait, daemon=True).start()          # 收屍；殭屍行程對 kill -0 仍算活著
    (wd / "run.lock").write_text(f"{short.pid} x\n")
    (wd / "exit.code").write_text("0 2026-12-05T00:00:01 abc\n")
    buf = io.StringIO()
    code = wait_batch(wd / "batch.yaml", cap_s=10, interval_s=0.2, grace_s=0.05, out=buf)
    check("中9 --wait：等到持鎖行程結束才回（exit 0 的批）", code == 0 and "退出碼 0" in buf.getvalue(), buf.getvalue()[-200:])
    # 續跑時舊的 exit.code 還在、新行程還沒拿到鎖的空檔：不能回舊退出碼（防 20 → 續跑 → --wait 立刻回 20）
    (wd / "run.lock").unlink(missing_ok=True)
    (wd / "exit.code").write_text("20 2026-12-04T00:00:00 oldrun\n")
    newp = subprocess.Popen(["sleep", "2.0"])
    threading.Thread(target=newp.wait, daemon=True).start()

    def _late_start():
        time.sleep(0.4)
        (wd / "exit.code").unlink(missing_ok=True)                 # go() 開頭清掉舊的
        (wd / "run.lock").write_text(f"{newp.pid} x\n")
        newp.wait()
        (wd / "exit.code").write_text("0 2026-12-05T00:00:09 newrun\n")
        (wd / "run.lock").unlink(missing_ok=True)
    th = threading.Thread(target=_late_start, daemon=True)
    th.start()
    buf = io.StringIO()
    code = wait_batch(wd / "batch.yaml", cap_s=20, interval_s=0.2, grace_s=1.0, out=buf)
    th.join(timeout=10)
    check("中9 --wait：舊 exit.code 還在、新行程 0.4 秒後才拿到鎖 → 不回舊的 20，等到新的結果 0", code == 0, f"code={code} {buf.getvalue()[-200:]}")
    (wd / "run.lock").unlink(missing_ok=True)
    before = sorted(x.name for x in wd.iterdir())
    cli = subprocess.run([sys.executable, str(HERE), "--wait", "--batch", str(wd / "batch.yaml"), "--wait-cap-s", "2", "--wait-grace-s", "0.05"], capture_output=True, text=True)
    check("中9 --wait 從命令列：印 SUMMARY 開頭與退出碼、回傳批次退出碼、不在工作夾建任何檔", cli.returncode == 0 and "退出碼 0" in cli.stdout and sorted(x.name for x in wd.iterdir()) == before, cli.stdout[-300:] + cli.stderr[-300:])

    fr = base / "findroot"
    shutil.rmtree(fr, ignore_errors=True)
    fr.mkdir()
    lines = []
    rc0, _f0 = find_next(fr, out=lines.append)
    check("find-next 空目錄：退出碼 50＋明確訊息", rc0 == EXIT_NONE and any("沒有待跑" in x for x in lines), str(lines))
    # 未完成／已完成接力：用 s3 的 workdir（有台帳）與一份手寫的已完成台帳
    wd_a, wd_b = fr / "geo-ty-b8", fr / "geo-ty-b9"
    for wd, pend in ((wd_a, False), (wd_b, True)):
        shutil.copytree(base / "s2_ok", wd, ignore=shutil.ignore_patterns("tree", "packs"), symlinks=True)
        bc = yaml.safe_load((wd / "batch.yaml").read_text(encoding="utf-8"))
        bc["batch"] = 8 if wd is wd_a else 9
        bc["date"] = "2020-01-01"
        bc["pending_batches"] = [{"batch": 10, "districts": ["xinwu"]}] if pend else []
        (wd / "batch.yaml").write_text(yaml.safe_dump(bc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    led_b = json.loads((wd_b / "ledger.json").read_text(encoding="utf-8"))
    led_b.pop("end_state", None)
    led_b["batch_stages"]["wrap"] = {"state": DONE}
    (wd_b / "ledger.json").write_text(json.dumps(led_b), encoding="utf-8")
    led_a = json.loads((wd_a / "ledger.json").read_text(encoding="utf-8"))
    led_a["batch_stages"]["wrap"] = {"state": PENDING}
    led_a.pop("fatal", None)
    (wd_a / "ledger.json").write_text(json.dumps(led_a), encoding="utf-8")
    lines = []
    rc1, f1 = find_next(fr, out=lines.append)
    txt = "\n".join(lines)
    nb = fr / "geo-ty-b10" / "batch.yaml"
    check("find-next：未完成批被列出（路徑＋批號）、已完成批不列", rc1 == 0 and f"BATCH_YAML={wd_a / 'batch.yaml'}" in txt and f"BATCH_YAML={wd_b / 'batch.yaml'}" not in txt, txt[-600:])
    check("find-next：已完成批依 pending 寫下一批，date＝今天、done_batches 含本批", nb.exists()
          and yaml.safe_load(nb.read_text(encoding="utf-8"))["date"] == datetime.date.today().isoformat()
          and any(x["batch"] == 9 for x in yaml.safe_load(nb.read_text(encoding="utf-8"))["done_batches"]), txt[-400:])
    check("find-next 不建 Batch、不留鎖／台帳（只讀）：新批夾沒有 ledger.json", not (fr / "geo-ty-b10" / "ledger.json").exists())
    src = HERE.read_text(encoding="utf-8")
    forbidden = [pat for pat in (r"\binput\s*\(", r"\bwhile\s+True\b", r"\bwhile\s+1\b", r"\bgetpass\b", r"raw_input") if re.search(pat, "\n".join(
        ln for ln in src.splitlines() if "forbidden" not in ln and "re.search" not in ln and "r\"\\b" not in ln))]
    check("原始碼無 input(／無限 while／getpass", not forbidden, str(forbidden))
    shutil.rmtree(_tmpb.parent, ignore_errors=True)
    print("SELFTEST OK" if ok else "SELFTEST FAIL")
    if not os.environ.get("RUN_BATCH_SELFTEST_DIR"):
        shutil.rmtree(base, ignore_errors=True)
    return 0 if ok else 1


EXIT_WAIT_TIMEOUT = 60      # --wait：到時限批次還在跑（不是批次本身的結局）


def wait_batch(batch_yaml, cap_s=43200.0, interval_s=30.0, grace_s=5.0, out=None):
    """--wait：阻塞到該批的 run.lock 消失（或持鎖行程已死）或牆鐘上限（預設 12 小時），然後印 SUMMARY.md 開頭與退出碼。
    只讀、不建任何檔；有上限、不無限迴圈。回傳：批次結束＝批次自己的退出碼（讀 exit.code）；逾時＝60；沒鎖也沒結束紀錄＝1。
    鎖消失後再確認一次（grace_s 秒後），避免剛好卡在『前一個行程剛收、下一個還沒起』的空檔。"""
    out = out or sys.stdout
    w = Path(batch_yaml).resolve().parent
    lk, ec, sm = w / "run.lock", w / "exit.code", w / "SUMMARY.md"
    t0 = time.monotonic()

    def holder():
        try:
            first = lk.read_text().splitlines()[0]
        except (OSError, IndexError):
            return None
        pid, st = lock_owner_state(first)
        return pid if st in ("alive", "unknown") else None

    def say(msg):
        print(msg, file=out, flush=True)
    say(f"[wait] 等 {w} 的批次結束（牆鐘上限 {cap_s / 3600:.1f} 小時，每 {interval_s:.0f} 秒看一次；不輪詢模型、不動任何檔）")
    gone = 0
    while gone < 2:                                       # 有界：持鎖者連兩次不在就結束；持鎖時另有牆鐘上限
        pid = holder()
        if pid is not None:
            gone = 0
            if time.monotonic() - t0 >= cap_s:
                say(f"[wait] 已等 {cap_s / 3600:.1f} 小時，批次（pid={pid}）還在跑——這不是批次失敗，只是本次等待到上限。"
                    f"要繼續等就再跑同一條 --wait；要看進度讀 {w}/PROGRESS.md。")
                return EXIT_WAIT_TIMEOUT
            time.sleep(min(interval_s, max(0.0, cap_s - (time.monotonic() - t0))) or 0.01)
            continue
        gone += 1
        if gone < 2:
            time.sleep(grace_s)
            continue
        break
    code = None
    if ec.exists():
        try:
            code = int(ec.read_text().split()[0])
        except (OSError, ValueError, IndexError):
            code = None
    if sm.exists():
        say(f"[wait] SUMMARY.md 開頭（完整檔：{sm}）：")
        say("\n".join(sm.read_text(encoding="utf-8").splitlines()[:25]))
    if code is None:
        say(f"[wait] 沒有在跑，也沒有結束紀錄（{ec} 不存在）：批次還沒開跑，或行程被硬殺。"
            f"沒開跑＝用 RUNBOOK 的 nohup 指令啟動；被硬殺＝同一條啟動指令續跑（上次殘留的子行程會先被清掉）。")
        return EXIT_ENV
    say(f"[wait] 批次已結束，退出碼 {code}（0 全成功／10 部分 NEEDS_REVIEW／20 額度用完、恢復後同一條指令續跑／30 已 commit 但收尾有問題、讀 SUMMARY 回報不自行強推／"
        f"40 整批作廢未 commit／130 被終止、同一條指令續跑）")
    return code


def main():
    if "--_fake_claude" in sys.argv:
        return fake_claude_main(sys.argv)
    ap = argparse.ArgumentParser(description="認識台灣批次產線驅動腳本（細節見檔頭）")
    ap.add_argument("--batch")
    ap.add_argument("--fake-model", help="假模型夾（behavior.yaml＋files/）；此模式不呼叫 claude、不 commit／push、build 在 <工作夾>/tree")
    ap.add_argument("--fake-timeout-s", type=float, default=None, help="假模式下每次模型呼叫的牆鐘秒數（測逾時用）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--hold-push", action="store_true", help="本機 commit 後停手等放行（不 push、不 CI、不教訓、不接力），退出碼 70；放行＝拿掉它（和 batch.yaml 的 run.hold_push）後同一條指令再跑")
    ap.add_argument("--relay", action="store_true", help="成功收官後依 pending_batches 寫下一批 batch.yaml（不自啟）")
    ap.add_argument("--make-exclude", action="store_true", help="真實模式：把本批在製品寫進 .git/info/exclude（階段 13 移除）")
    ap.add_argument("--no-selftests", action="store_true", help="略過階段 1 的零件 selftest（測試用）")
    ap.add_argument("--make-fixture", metavar="DIR")
    ap.add_argument("--find-next", action="store_true", help="掃 _workspace/geo-*-b*/batch.yaml，印還沒跑完的批（路徑、批號、區名）；已完成的依 pending_batches 寫下一批；只讀台帳")
    ap.add_argument("--find-next-root", help=argparse.SUPPRESS)
    ap.add_argument("--wait", action="store_true", help="阻塞到該批的 run.lock 消失（或牆鐘上限），印 SUMMARY.md 開頭與退出碼；只讀")
    ap.add_argument("--wait-cap-s", type=float, default=43200.0, help="--wait 的牆鐘上限秒數（預設 12 小時）")
    ap.add_argument("--wait-interval-s", type=float, default=30.0, help=argparse.SUPPRESS)
    ap.add_argument("--wait-grace-s", type=float, default=5.0, help=argparse.SUPPRESS)
    ap.add_argument("--retry-nr", dest="retry_nr", action="store_true",
                    help="把 NEEDS_REVIEW 的區從卡住的階段重設為 PENDING（quarantine 的檔搬回原位，搬不回就報錯不動）後再跑；原因排除後由人決定才加，對話不自行重跑")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.find_next:
        return find_next(Path(a.find_next_root) if a.find_next_root else None)[0]
    if a.make_fixture:
        make_fixture(Path(a.make_fixture).resolve())
        print(f"假模型夾已建：{a.make_fixture}（behavior.yaml 可改）")
        return 0
    if not a.batch or not Path(a.batch).exists():
        print("需要 --batch <work>/batch.yaml")
        return EXIT_ARGS
    if a.wait:                        # 只讀；不建 Batch、不建任何檔
        return wait_batch(a.batch, a.wait_cap_s, a.wait_interval_s, a.wait_grace_s)
    b = Batch(a)
    if a.no_selftests:
        b.cfgraw["selftest_scripts"] = []
    if a.dry_run:
        b.prep_tree = lambda: None
        return b.dry_run()
    return b.go()


if __name__ == "__main__":
    sys.exit(main())
