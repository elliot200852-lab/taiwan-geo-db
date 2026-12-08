# 鄉鎮頁批次流程手冊（BATCH-RUNBOOK）

> **2026-12-06 起預設改回〈手動流程〉（下方步驟 0–14）**：David 在桃園批 7 撤回 run_batch 自動封包（「修修不完、一直有洞，擺在主畫面跑，該修就修」）。主對話照步驟 0–14 逐步派 subagent、卡住當場修；零件腳本（fill_brief、brief_lint、spec_pack、site_xref、page_gate、fact_gate、towns_status、chain_run）照用。機械鏈手動呼叫法見 `chain_run.py` 檔頭與批 7 工作夾 `chain-manual.py`。**不要對進行中的批跑 run_batch.py**（收尾會隔離、丟棄手動成果）。

## 自動流程入口（2026-12-06 撤回預設，僅留參考；細節一律以 `run_batch.py --help` 與腳本檔頭說明為準）

口令「認識臺灣地理下一批」「<城市>區下一批」（例：「桃園區下一批」）＝照下面三步做，照抄照跑；細節以 `run_batch.py --help` 與腳本檔頭為準。

**① 找下一批**（只讀台帳；已完成的批會依 `pending_batches` 自動寫好下一批的 `batch.yaml`）：
```bash
cd ~/MyWork/taiwan-geo-db
.venv/bin/python3 scripts/run_batch.py --find-next
```
它印每個待跑批的 `BATCH_YAML=<絕對路徑>`、批號、區名、狀態（未開跑／上次中途停了／整批中止）與「啟動：」那一行。只有一批就用它；多於一批先問 David；印「沒有待跑的批」（退出碼 50）＝回報「已無下一批」就結束。想先看階段計畫與每階段的 `claude -p` 指令：同一路徑加 `--dry-run`。新縣市、或 `pending_batches` 沒有下一批時，才手寫 `<work>/batch.yaml`（欄位定義在 `scripts/fill_brief.py` 檔頭，選用欄位在 `scripts/run_batch.py` 檔頭）。

**② 先啟動（②a）、再等完成通知（②b）**（`<BATCH_YAML>`＝①印的路徑、`<work>`＝它所在的夾）：

②a **用 nohup 脫離啟動**（session 掛了、關了也繼續跑；Claude Code 對這種背景行程**不會**通知，所以要搭②b 等結果）：
```bash
cd ~/MyWork/taiwan-geo-db && nohup caffeinate -i .venv/bin/python3 scripts/run_batch.py --batch <BATCH_YAML> > <work>/run.out 2>&1 &
```
（直接抄 `--find-next` 印的「啟動：」那行即可。）

②b **用 run_in_background 跑 `--wait` 等通知**（它只讀、不動任何檔；阻塞到該批的 `run.lock` 消失或牆鐘上限，結束時印 `SUMMARY.md` 開頭與退出碼，這個背景指令結束＝完成通知）：
```bash
cd ~/MyWork/taiwan-geo-db && .venv/bin/python3 scripts/run_batch.py --batch <BATCH_YAML> --wait
```
`--wait` 自己有上限（預設 12 小時，可用 `--wait-cap-s <秒>` 改）；到時限批次還在跑就正常結束、印說明、退出碼 **60**（不是批次失敗，再跑同一條 `--wait` 續等）。批次沒在跑也沒有結束紀錄時，它印說明、退出碼 1。②a 先啟動、②b 後等，兩條不衝突，**正常流程兩條都要做**（只做②b＝沒人在跑、立刻印說明結束；只做②a＝批次會跑完但沒有完成通知）。`--wait` 看到鎖消失後會隔幾秒再確認一次，所以②a 剛啟動、新行程還沒拿到鎖的空檔不會被誤判成結束，也不會讀到上一輪留下的舊退出碼。不需要脫離時，可改把②a 那行換成 run_in_background 直接跑 `.venv/bin/python3 scripts/run_batch.py --batch <BATCH_YAML>`（此時 session 一掛批次也停，續跑＝同一條指令），這種做法的完成通知就是該指令本身結束，不必再跑②b。

**session 重開時**：直接再跑②b 的 `--wait`（批次還在跑就接著等、已結束就立刻印結果），或再跑①的 `--find-next`（會告訴你哪批是「上次中途停了」）；批次沒在跑就用②a 的同一條指令續跑。啟動後**只等完成通知**：不輪詢、不另派 subagent、不手動補做任何階段；缺的階段由腳本續跑補。驅動腳本沒有任何「停下來等人」的分支：每種失敗只有三種結局——重試一次、該區 NEEDS_REVIEW（其他區續跑）、整批收尾結束。沒過驗收的頁一律不 commit、不 push。

**③ 讀 `<work>/SUMMARY.md` 回報，依退出碼處理**：開頭一行總判（上線幾區、NEEDS_REVIEW 幾區、整批中止原因），每區一列，NEEDS_REVIEW 每條寫卡在哪階段；文末有分階段／分區／分模型的呼叫與 token 合計表。退出碼：**0** 全部上線→回報成果與下一批的 `--find-next` 結果｜**10** 部分區 NEEDS_REVIEW→回報哪區卡在哪、不自己補做。原因排除後可用 `--retry-nr` 重跑卡住的區，**由人決定**，對話不自行重跑（它把 NEEDS_REVIEW 的區從卡住的階段重設為 PENDING、quarantine 的檔搬回原位；搬不回就報錯、什麼都不動）。限制：其他區已 commit 的批（本條，退出碼 10）它會拒絕（退出碼 2、什麼都不動），那種要人工處理。｜**20** 額度用完（用量上限、登入或帳單類）→回報；**退出碼 20＝額度恢復後同一條指令續跑**（②a 的啟動指令，已完成的階段會跳過）；不換帳號、不碰金鑰｜**30** 已 commit 但收尾有問題（`DIRTY_AFTER_COMMIT`／`PUSH_FAILED`／CI 或 verify 不綠）→**已 commit 但收尾有問題：讀 SUMMARY 回報、不自行強推**（也不自己重跑、不自己補 push；這類結局腳本不會自動重跑）｜**40** 全部區 NEEDS_REVIEW，或整批作廢（`SCRIPTS_TAMPERED`：模型動了閘門腳本或範本；`BASE_MOVED`：別的 session 在批進行中改了共用檔；`SHARED_MISMATCH`：commit 前閘發現共用檔內容不是腳本步驟產生的、重產後仍不符；`COMMIT_FAILED`）、都沒有 commit→回報。全區 NEEDS_REVIEW（沒有整批作廢）時，原因排除後可用 `--retry-nr` 重跑卡住的區，**由人決定**，對話不自行重跑（它把 NEEDS_REVIEW 的區從卡住的階段重設為 PENDING、quarantine 的檔搬回原位；搬不回就報錯、什麼都不動）。整批作廢者不適用（先人工處理）｜**1** preflight／環境錯（修好環境後同一條指令重跑；preflight 現在也會擋「目前分支不是 main」「有未推 commit」「落後 origin」，照訊息處理；commit 之後被硬殺的續跑，腳本會先把本批自己未 commit 的檔收進工作夾 `discarded/` 再繼續，樹上若還有別人的改動才會回 1）｜**70** 已本機 commit、等人放行（batch.yaml 的 `run: {hold_push: true}` 或 `--hold-push`）：**讀 SUMMARY 回報，不自行拿掉 `hold_push`、不自行 push**；放行＝David 說可以之後，拿掉 `hold_push` 同一條指令再跑（從 push 接著做，已完成階段不重做）｜**2** 參數錯｜**130** 被終止（SIGTERM／SIGINT），在途子行程已清、同一條指令續跑；**50** 是 `--find-next` 專用（沒有可啟動的批）、**60** 是 `--wait` 專用（等到上限、批次仍在跑）。

**看進度（執行中）**：讀 `<work>/ledger.json`（台帳，原子寫）、`events.jsonl`（每階段 start／done／skip）、`PROGRESS.md`，收尾讀 `<work>/SUMMARY.md`（開頭一行總判：上線幾區、NEEDS_REVIEW 幾區、整批中止原因；每區一列；NEEDS_REVIEW 每條寫卡在哪階段與最後一次閘輸出路徑）。**不要用手動指令補做某一階段**，缺了就看台帳、再跑同一條指令續跑。退出碼（以檔頭為準）：0 全部上線｜10 部分區 NEEDS_REVIEW｜20 額度用完（額度恢復後同一條指令續跑）｜30 已 commit 但收尾有問題（`DIRTY_AFTER_COMMIT`／`PUSH_FAILED`／CI 或 verify 不綠；讀 SUMMARY 回報、不自行強推）｜40 全部區 NEEDS_REVIEW 或整批作廢｜1 preflight／環境錯｜2 參數錯｜130 被終止、同一條指令續跑｜60 `--wait` 等到上限。

**階段對零件**（P＝程式、M＝模型窄呼叫；階段名與順序以 `run_batch.py --help` 與檔頭為準）：

| 階段 | 誰 | 用到的零件 | 產出（在 `<work>/` 下） |
|---|---|---|---|
| preflight、selftest | P | `dispatch-preflight.sh`、各零件 `--selftest`（失敗的零件記台帳，範本自動走手動備援） | `ledger.json` |
| 批級單（brief_batch） | P＋M | `fill_brief.py`、`brief_lint.py`（判斷槽由模型只寫 yaml） | `briefs/`、`slots/`、`fill/` |
| collect | P | `geo_collect.py`、`site_xref.py` | `collect/<slug>/`、`xref/<slug>/` |
| 紅隊（redteam） | M | `spec_pack.py --stage redteam` | `redteam/`、`packs/redteam-<slug>.md` |
| 計畫回改 | P | `plan_patch.py` | 城市計畫（本機 commit） |
| 填槽（slots） | M＋P | `spec_pack.py --stage slots`、`fill_brief.py`、`brief_lint.py` | `slots/*.yaml`、三份區派工單 |
| 寫作（write） | M | `spec_pack.py --stage writer`、`geo_collect.py --stage writer`、`site_xref.py`、`page_gate.py` | 母本、factmap、writer-report、`gate/` |
| 查核（check） | M | `spec_pack.py --stage check`、`geo_collect.py --stage check`、`site_xref.py`、`page_gate.py` | `<slug>-check.md` |
| 修正裁決（fix） | M | `page_gate.py` | `<slug>-fixes.md` |
| fresh 驗收（accept） | M | `spec_pack.py --stage fresh`、`geo_collect.py --stage fresh`、`site_xref.py` | `<slug>-acceptance.md` |
| 機械鏈（hero、chain） | P＋M | `chain_run.py`（由 run_batch 呼叫；hero 地形詞一次窄呼叫） | `chain/`、圖、Drive 子夾 |
| 最後驗收（final） | M | `spec_pack.py --stage final`、`geo_collect.py --stage final`、`site_xref.py` | `final-acceptance.md` |
| commit、push | P | `push-and-watch.sh <repo路徑>`、`verify_live_images.py` 的 `check()`（只驗本批頁面引用的圖；全站舊圖漂移不算本批）、`towns_status.py --check-images --json`（由 run_batch 解析輸出） | 台帳 |
| 教訓（lessons） | M＋P | `spec_pack.py --stage lessons`、`spec_pack.py --reconcile` | `docs/LESSONS-towns.md`、`template-proposals.md` |
| 收尾（wrap） | P | — | HANDOFF 進度行、`SUMMARY.md`、清理快取 |

範本（`docs/batch-templates/*.md`）在自動流程中由 `fill_brief.py` 填、`brief_lint.py` 驗；範本的〈開工第一步〉是模型自己在該階段跑的零件指令，**零件的 STATUS 不是 OK 或跑不起來就走 `docs/batch-templates/manual-fallback.md` 手動備援、不停手**。固定層（範本、腳本、本檔）的改動不自動套用，只寫進 `template-proposals.md`，由人決定。

**Commons 429（圖片候選被站方限流）——自動處理，不需要人介入**：
- **所有打 Commons／upload.wikimedia.org 的請求**（`geo_collect.py` 的 API 與縮圖）都排同一條隊：全機共用一把檔案鎖（`/tmp/taiwan-geo-db-commons.lock`），任兩次請求（含兩區並行的不同行程）相隔 ≥3.1 秒；某個行程吃到 429，冷卻也寫在鎖檔裡，其他行程一起等，不重複去撞。縮圖寬改用站方標準寬 330，且只下載資料面可用的候選（缺作者／授權、他頁已用、非點陣圖、寬<800 的不下載，縮圖 GET 欄記 -1）。
- **寫作、檢查、fresh、最後驗收各關不重抓圖片候選**：`run_batch.py` 給各關的 `geo_collect` 指令一律帶 `--skip commons,contact`（`collect_hint`），候選與拼版以 prep 夾為準；一批打 Commons 的只剩每區 prep 一輪（約 34 次請求）加必要時的補抓。頁面實際用到的圖，各關仍照派工單自己對授權與 200。
- **429 時依 Retry-After 等**，等完從同一個請求接著做；單次上限 900 秒、累計上限 1800 秒（`geo_collect.py` 的 `COMMONS_WAIT_*` 常數，理由寫在原地）。超過上限才放棄，該項記 PARTIAL（已抓到的保留，之後的縮圖記 -429）。
- **collect 首跑只等短的**（單次 ≤60、累計 ≤120 秒，`COMMONS_FIRST_PASS_WAIT`）：碰到長 Retry-After（常見 600）就放棄記 PARTIAL，同區其他項與紅隊、slots 先走，不卡批次。
- **寫作前自動補抓一次**（`run_batch.py` 的 `commons_backfill`，在 `s_write` 開頭；寫手要讀 prep 的 `commons.tsv`／`contact-*.jpg` 挑圖）：該區 Commons 仍是 PARTIAL／FAIL 就跑 `geo_collect.py --only commons,contact --into <prep 夾>`，沿用已抓到的縮圖、只補缺的，按上面的冷卻規則等；有改善才換進 prep 夾並改寫其 SUMMARY／run.json。每區累計最多補 2 次（台帳 `commons_backfill.attempts`），同一次執行只補一次；補抓本身出事不擋寫作。
- **補不到**：不繞道、不換來源；SUMMARY「需要 David 看」會有「【影像候選不足】<區>…」一行（含可用張數與 prep 夾位置），寫作照一般規則走，圖不夠的由人決定。人要再補：`.venv/bin/python3 scripts/geo_collect.py --county <縣> --slug <區> --name <名> --stage prep --only commons,contact --into <prep 夾>`。

**仍須人決定的事（不在自動流程內）**：新縣市開工（§4：排序草稿、城市寫作計畫）、固定層改動、寄信／發 LINE 等對外動作。

---

## 手動流程（備援）

自動流程跑不起來、或要單步重做時，照下面手動做；**步驟編號不變**（其他文件引用的「RUNBOOK 步驟 N」指這裡）。

> 2026-12-03 立（桃園批 4 上線後的「架構收斂」，David 拍板：固定層先寫好，每批照著跑、跑完再微調）。
> **適用**：每一批鄉鎮頁（桃園批 5 起，以及之後的新縣市）。口令「<城市中文>區下一批」＝照本手冊從步驟 0 做到步驟 14。
> 本手冊不分縣市；城市專屬的東西一律寫在城市寫作計畫裡，本檔只放指標。

## 0. 文件分工（一條規則只完整寫在一處）

| 層 | 檔 | 放什麼 | 多久變一次 |
|---|---|---|---|
| 固定 | 本檔 | 流程步驟、型號、閘、接力、清理 | 很少；改了要記在檔尾「修訂」 |
| 固定 | `docs/writing-brief-template.md` | 寫作規格（字數、文風、事實、圖片、說書稿） | 很少 |
| 固定 | `docs/batch-templates/*.md`（7 份） | 派工單範本，每批填【填：…】槽 | 很少 |
| 累積 | `docs/LESSONS-towns.md` | 歷批最後驗收教訓，按關卡分、條號 `Lnn` | 每批收官併一次（步驟 12） |
| 滾動 | 城市寫作計畫（例 `docs/taoyuan-writing-plan.md`） | 區表、主軸、排批、各區事實口徑（§4-B）、他頁欠帳（§4-C）、人口面積來源 | 每批回填 |
| 滾動 | `docs/HANDOFF-towns-expansion.md` §0-<城市碼大寫> | 進度斷點、接力狀態（接或暫停）、每批額度 | 每批收官 |

**區級派工單（寫作共同段、寫作區段、查核）每批由 prep 現寫**：後頁要照抄前頁定稿口徑、上一批的教訓要先併進 LESSONS，所以不能事先寫好。固定的是它們的格式（`district-*.md` 範本）。

## 1. 接力與結束

- 一批一個乾淨 session。一批上線 verify 全綠後，先讀 HANDOFF §0-<城市碼大寫> 的「接力」行：
  - **接力中**：在 cmux 開新空白 session 送「<城市中文>區下一批」：`/Applications/cmux.app/Contents/Resources/bin/cmux new-workspace --name "<城市中文>區下一批" --cwd ~/MyWork --command "mw <城市中文>區下一批"`，再用 `cmux read-screen` 確認 claude 起來、字有送出。
  - **暫停**（David 說「這批做完就停」）：不開新 session，只回報。David 再說口令才接。
- 最後一批收官後沒有下一批（城市做完）→ 寫總結後結束，不自行開跑下一縣市；下一縣市的排序草稿是另一件事（形制同 `docs/taoyuan-ordering-draft.md`），不在本流程內。
- 自動流程的接力：HANDOFF「接力中」且無 fatal → 同一支驅動腳本接下一批（`--relay` 依 `pending_batches` 寫下一批 `batch.yaml`、不自啟；以 `run_batch.py --help` 為準；**本批有 NR 區就不寫**，SUMMARY 與 `--find-next` 都會說「上一批有 NR 區：<區>，處理後才接」，NR 區處理完、補進 done_batches 後才接下一批）；「暫停」或城市做完 → 寫總結結束。
- 每批工作夾放一份 `~/MyWork/_workspace/geo-<城市碼>-b<N>/PROGRESS.md`，**只有主對話寫**，每完成一步加一行（步驟號、結果、額度）。session 中斷時下一個 session 從這份接。

## 2. 型號與預算

| 工作 | 型號 | 支數 |
|---|---|---|
| 填批級派工單（步驟 1） | 主對話；槽多時派 Sonnet worker | 1 |
| prep（紅隊實查＋三份區派工單） | Sonnet | 每區 1 支 |
| 寫作 | Opus | 每區 1 支，兩區平行 |
| 查核 | Sonnet | 每頁 1 支 |
| 修正 | 主對話自己動手（整段重寫才派 Opus） | — |
| fresh 驗收 | Sonnet | 每批 1 支（兩區批一支驗兩頁、不准扇出） |
| 上線機械鏈 | Sonnet | 每批 1 支（兩區序做） |
| 整批最後驗收 | Opus | 1 支 |

預算約每批 3.5M tokens（單區批約 1.7–2.0M），不含主對話。**開跑第一句回報預估量**（David 已拍板直接跑，不等回覆）。並行上限 2 支。派工一律寫明 model。

## 3. 步驟（照序；任何一步紅＝該區該階段重試一次，仍紅就該區 NEEDS_REVIEW、其他區續跑；不跳關卡）

路徑記號（三個「城市」詞不可混用）：**`<城市碼>`**＝工作夾與派工單檔名用的短碼（桃園＝`ty`，例 `geo-ty-b5/`、`ty-b5-prep-common.md`、HANDOFF 節 §0-TY 的 TY＝`<城市碼大寫>`）；**`<城市>`**＝縣市 id（範本槽名「縣市 id」；＝`content/<城市>/` 資料夾名、`towns_status.py <城市>` 參數、頁面 id 前綴、紅隊檔名與 Drive 子夾前綴、`docs/<城市>-writing-plan.md`；桃園＝`taoyuan`）；**`<城市中文>`**＝桃園（只用在口令、回報、「再犯：…批 N」）。另：`<repo>`＝`~/MyWork/taiwan-geo-db`；`<briefs>`＝`~/MyWork/_workspace/geo-<城市碼>-briefs/b<N>/`；`<work>`＝`~/MyWork/_workspace/geo-<城市碼>-b<N>/`。

**0. preflight**（cwd＝`<repo>`）
```bash
~/MyWork/_scripts/dispatch-preflight.sh ~/MyWork/taiwan-geo-db
git fetch && git status -sb && git worktree list   # 本地 stale 或有平行 worktree＝先對齊，別重複派工
mkdir -p <work> <briefs>
.venv/bin/python3 scripts/towns_status.py <城市>   # 完成數要等於 HANDOFF 記的數
```
**在製品保護**：把本批各區的 `content/<城市>/<slug>.md`、`site/pages/<id>.html` 寫進 `.git/info/exclude`（本機、不進 repo；平行 session 收工會把在製品推上公開 repo）。步驟 9 commit 前才移除。開 PROGRESS.md 記第一行。

**1. 填批級派工單（步驟 1 只填 prep-common）**：確認上一批最後驗收 C 節已併進 `LESSONS-towns.md`（HANDOFF 該批收官行會寫「LESSONS 已併」；沒有就先照步驟 12 併）。然後把 `docs/batch-templates/{prep-common,accept-common,chain-common,final-acceptance}.md` 複製到 `<briefs>`，檔名加前綴 `<城市碼>-b<N>-`。**此時只把 `prep-common` 填完才放行步驟 2**；其他三份只填現在就知道的槽（批號、區名、slug、id、日期、計畫路徑），不設閘——accept、chain、final 裡要等 prep 產出才有資料的槽（區段派工單檔名、紅隊報告路徑〔含日期〕、鄰頁定稿對照、可抄段落、總論定稿、待核表格列）留到步驟 2 收件後填。
```bash
# 各檔先刪第 3 行再數（新範本第 3 行＝固定標記 `<!--TEMPLATE-ONLY-->`；舊格式是含【填】標記的「這是範本：…」；兩種手動填單時都先刪；`fill_brief.py` 會自動刪）
grep -c '【填' <briefs>/<城市碼>-b<N>-prep-common.md   # 步驟 2 派工前＝0
```
**不得拿上一批的派工單改寫**（會把舊口徑與整段舊教訓一起抄過來）。
**舊範本第 3 行原文（手動填單規則，七份範本現已改成固定標記，規則搬到這裡）**：「這是範本：填完所有【填：…】才可派；填完後以 `grep -c '【填' <檔>` 檢查必須是 0（本行填完即刪：本行本身含填空標記，先刪本行再數，否則多算 1）。槽內並列「單區批…／兩區批…」兩種寫法時，只留本批型態那一種、另一種整句刪，不得並存。」

**2. prep**（每區 1 支 Sonnet，平行）：prompt＝「完整讀 `<briefs>/<城市碼>-b<N>-prep-common.md` 照做；本次負責〈○區〉」。產出：紅隊報告 `~/MyWork/_workspace/geo-kh-reviews/<城市>-redteam-b<N>-<slug>-<日期>.md`＋三份區派工單（照 `district-{common,writer,check}.md` 填）＋ R 清單。
主對話收件後：R【寫作前改】回改城市計畫（本機 commit，不 push），**同步改本批已產出的派工單**（或在派工訊息裡寫明「與計畫 §4-B 不一致時以計畫為準」）；三份區派工單先刪各檔第 3 行再 `grep -c '【填'`＝0；體積用 `wc -c` 量，上限只認 `prep-common` 的「填完體積上限」那一處（單位 bytes）。
**同時（收件後、派下一步之前）把 accept、chain、final 三份剩下的槽填完**，各自最晚在該步派工前 `grep -c '【填'`＝0（同樣先刪第 3 行）：`accept-common` 在步驟 7 前、`chain-common` 在步驟 8 前（hero 槽可留到步驟 8 派工時填，PROGRESS 記一行）、`final-acceptance` 在步驟 10 前。

**3. 寫作**（每區 1 支 Opus，平行）：prompt＝「先完整讀 `<briefs>/<城市碼>-b<N>-common-<slug>.md`，再讀 `<城市碼>-b<N>-<slug>.md`，照做。」派出後掛看門狗 `~/MyWork/_scripts/agent-liveness-watch.sh 20 300 120 <transcript…>`。全部回報前不 commit、不動它們的檔。

**4. 收稿閘**（腳本，收稿當場跑；任一不過退回該支）：
```bash
.venv/bin/python3 scripts/towns_status.py <城市>          # 字數／教學比／速覽／圖 6–10／跨頁圖重複
.venv/bin/python3 scripts/fact_gate.py content/<城市>/<slug>.md --map <work>/<slug>-factmap.txt --fetch
bash scripts/check-duplicate-titles.sh
.venv/bin/python3 scripts/build.py    # 檢查頁面 <blockquote> 內 <li>＝3 段×3＝9
git restore site/                     # build 產物先還原，機械鏈才正式 build
```
（自動流程這一步由 `page_gate.py` 一支取代，下面五行是手動備援。）
另用 `towns_status.py <城市> --json` 人工比對 4,600–4,900 字（硬線 4,500–5,200）／教學 ≥35%。fact_gate 已一律帶 `--compressed`、無副檔名 PDF 會標「?」（2026-12-03 起，LESSONS L61）；仍印「?」的條目（PDF、xls、ods、SPA、403、逾時）才交查核端人工開。

**5. 查核**（每頁 1 支 Sonnet，平行）：prompt＝「完整讀 `<briefs>/<城市碼>-b<N>-check-<slug>.md` 照做。」

**6. 修正**（主對話自己動手）：照查核報告高／中／低逐條裁決，記到 `<work>/<slug>-fixes.md`；改完重跑步驟 4 的 fact_gate（重抽重填 factmap 編號）與 towns_status。把改了哪幾行記下來，貼進 fresh 驗收派工訊息。

**7. fresh 驗收**（1 支 Sonnet）：派前先預產每區 fresh 讀本（`<W>/packs/` 沒有就是沒跑）：`.venv/bin/python3 scripts/spec_pack.py --stage fresh --county <縣市 id> --slug <slug> --name <區名> --batch <N> --briefs <briefs> --city-code <城市碼> --out <W>/packs/fresh-<slug>.md`。prompt＝「完整讀 `<briefs>/<城市碼>-b<N>-accept-common.md` 照做。本頁專屬：〔修正輪改了哪幾行、要特別驗什麼〕。驗收對象＝主對話修正後的版本，報告開頭寫行數。」判定只認 hand-back。NO-GO＝主對話修 → 定點複驗（同一份單、只驗那幾條）→ GO 才往下。

**8. 上線機械鏈**（1 支 Sonnet）：prompt＝「完整讀 `<briefs>/<城市碼>-b<N>-chain-common.md` 照做。」內容：圖片鏈、hero（low，David 已授權不必問；重生上限 2 次，舊版另存 `<work>/chain-<slug>-hero-vN.webp`）、Drive 子夾 `<城市>-<slug>`（＝頁面 id）（`gws` 回查 name、trashed＝false、parents＝根夾；腳本要求新建**根層**夾＝不建夾、該區 NEEDS_REVIEW、不 commit）、build、golden、來源標題（全掃會重寫無關條目，只留本批新增）、（手填來源標題一律標「（PDF）」或「（DOCX）」並附公告日）、HANDOFF 進度行、計畫回填（append-only）。

**9. 本機 commit**（主對話）：先移除 `.git/info/exclude` 的在製品行；`git diff --cached --stat` 確認只有本批檔；一批一個 commit（manifest、source-titles、search-index 拆不開）；**不 push**。message 寫區名、字數／教學％／圖／源、fact_gate、查核與驗收結論、計畫回填。

**10. 整批最後驗收**（1 支 Opus）：派前先預產讀本：批級 `--stage final`（同上參數，`--slug <第一區 slug> --out <W>/packs/final-<第一區 slug>.md`）與每區 `--stage fresh`（重產，因頁面已改）；`<W>/packs/` 缺檔就先補。prompt＝「完整讀 `<briefs>/<城市碼>-b<N>-final-acceptance.md` 照做。」報告 `<work>/final-acceptance.md`，C 節＝給下一批的教訓。NO-GO＝主對話照行號定點修、補 commit；字面替換以 grep 驗，需要時請它定點複驗。

**11. push → CI → verify**：
```bash
~/MyWork/_scripts/push-and-watch.sh ~/MyWork/taiwan-geo-db   # 必帶 repo 路徑；push 後等 CI 綠（約 50 分鐘）；最後一行 RESULT=…
.venv/bin/python3 scripts/verify_live_images.py     # 本批頁面引用的圖要全綠才算上線（CI 綠 ≠ 圖在）；全站舊圖漂移（非本批）不算
.venv/bin/python3 scripts/towns_status.py <城市> --check-images --json   # 退出碼永遠 0，要讀輸出：本批區的 images_bad 要空
```
各頁與 hero live 200、城市頁轄區列數字正確。push 失敗或衝突＝不強推、記 `PUSH_FAILED`、結束（是結束，不是等人）。既有「大小不符」漂移不算本批問題（open-item geo-live-local-webp-size-drift）。

**12. 收教訓＋handoff**（主對話）：
- 把 `<work>/final-acceptance.md` C 節併進 `docs/LESSONS-towns.md`：同型＝在原條補「再犯：<城市中文>批 N」，並把該條「例：」換成最新這一個實例（舊實例不留）；新型＝加新號並標關卡；屬於某區事實口徑的進城市計畫 §4-B，屬於他頁待修的進 §4-C。**不准在任何地方附「批 N 之後補的 X 條」整段。**
- 能變成腳本或閘的教訓（例 fact_gate 的 `--compressed`、`%PDF`）就改工具，LESSONS 那條註「工具已處理」，並拿掉該條的「寫作」標籤、只留查核／機械鏈等關卡。
- **LESSONS 防膨脹三條**（與 `docs/LESSONS-towns.md` 檔頭一致）：①LESSONS 上限 50KB（`wc -c`），併完超過就由主對話把同類條目合併到上限內才算收官；②「工具已處理」的條目拿掉「寫作」標籤，只留查核／機械鏈等；③每條「例：」只留最新一個實例。
- HANDOFF §0-<城市碼大寫> 進度斷點補：上線 commit、CI run、verify 結果、最後驗收結論、額度一行、「LESSONS 已併（Lxx–Lyy）」、接力狀態。commit＋push。

**13. 清理**：`<work>` 裡的下載快取（`tmp-prep-*/`、`*-src/`、`*.xls`／`*.xlsx`、>1 MB 的 BOCH json）移垃圾桶、不用 rm；`final-acceptance.md`、各報告 md、PROGRESS.md 留著。

**14. 回報＋接力**：回報 David「<城市中文>批 N ○區上線（x/總數）」＋一行摘要＋額度；照 §1 接力或結束。

## 4. 新縣市開工（批 1 前多三步）

1. 排序草稿（形制同 `docs/taoyuan-ordering-draft.md`）交 David 裁縣市與排批。
2. David 點頭後寫城市寫作計畫（形制同 `docs/taoyuan-writing-plan.md`：區表、主軸、排批、§4-B 口徑、§7 人口面積來源），`towns:` 貼進市級母本（只貼一次）；HANDOFF 開 §0-<城市碼大寫>。
3. 批 1 照本手冊步驟 0–14（批 1 也派 prep）。

## 修訂

- 2026-12-08：南投批 1 回饋。①`fill_brief.py` 偵測表格裸【填】列 REVIEW（行號、欄名）、已存在且【填】較少的輸出拒絕覆寫（exit 4，`--force` 才蓋）、寫完印體積與距上限剩餘 bytes（同源 `brief_lint.py`）；②步驟 7、10 前加 spec_pack 預產讀本指令（`run_batch.py` 本就在 verify_loop 派驗收前自產）；③`run_batch.py` 區名剝尾改共用函式 `strip_district_suffix`（剝一個「區鎮鄉市」尾字，剝完少於 2 字不剝）；④`page_gate.py --cross` 同批互驗；⑤五份範本〈開工第一步〉加臨時腳本註記、步驟 8 加手填來源標題標註。
- 2026-12-06：預設改回手動流程（David 撤回 run_batch 自動封包，桃園批 7 起）；頁首加說明，〈自動流程入口〉降為參考。批 7 手動跑完 13/13。
- 2026-12-05：產線瘦身落地。①最上方新增〈自動流程入口〉（`run_batch.py --batch <work>/batch.yaml`、階段對零件對照、進度讀台帳與 `SUMMARY.md`；一律以 `run_batch.py --help` 為準）；②原步驟 0–14 標為〈手動流程（備援）〉、編號不變；③停手點依瘦身規格 §6-5 改寫（§1、§3 標題、步驟 8、步驟 11、步驟 14：改成重試一次、該區 NEEDS_REVIEW、`PUSH_FAILED` 後結束）；④七份範本第 3 行改固定標記 `<!--TEMPLATE-ONLY-->`，舊第 3 行的手動填單規則搬進備援步驟 1；範本新增〈開工第一步〉（讀本與零件腳本）與〈附錄 Z〉（手動備援，原手動步驟保留（指令與規格不變，敘述略有濃縮））。
- 2026-12-05：桃園批 5 後微調（範本第 3 行七份一致並加「分叉槽只留一種」；prep-common 重排工具路徑行補「結構範本」、本區重點補兩區批版型、轄區列槽名統一並註三種寫法對應三個輸出；chain-common 補 hero 地形詞照區單、`fetch_source_titles.py` 無 argparse 警告；district-writer／check 互不越界句收斂為全頁一行〔段三〕；LESSONS 併入 L84–L87、L56／L70 併入他條）。
- 2026-12-03：驗收後修訂（fresh 驗收 H1–H3／M1–M6／L1–L5）：路徑記號拆出 `<城市碼>`／`<城市>`／`<城市中文>`；步驟 1 只填 prep-common、其餘三份移到步驟 2 收件後填；體積上限唯一出處＝prep-common；步驟 12 加防膨脹三條。
- 2026-12-03：初版。取代 `~/MyWork/_workspace/geo-tc-briefs/b1/README.md`（臺中 14 步，歷史出處）與各批 PROGRESS 裡的「步驟 A／B」口頭用法；新步驟 1＝填範本（舊步驟 A＝改寫上一批派工單，已廢）、步驟 2＝prep（舊步驟 B）、步驟 12 新增「收教訓」。
