# 鄉鎮頁批次流程手冊（BATCH-RUNBOOK）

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

## 1. 接力與停手

- 一批一個乾淨 session。一批上線 verify 全綠後，先讀 HANDOFF §0-<城市碼大寫> 的「接力」行：
  - **接力中**：在 cmux 開新空白 session 送「<城市中文>區下一批」：`/Applications/cmux.app/Contents/Resources/bin/cmux new-workspace --name "<城市中文>區下一批" --cwd ~/MyWork --command "mw <城市中文>區下一批"`，再用 `cmux read-screen` 確認 claude 起來、字有送出。
  - **暫停**（David 說「這批做完就停」）：不開新 session，只回報。David 再說口令才接。
- 最後一批收官後沒有下一批 → 新 session 寫下一縣市排序草稿交 David 裁（形制同 `docs/taoyuan-ordering-draft.md`），不自行開跑。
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

## 3. 步驟（照序；任何一步紅就停在那一步修，不跳）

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
# 各檔先刪第 3 行（那行本身含【填】標記），再數
grep -c '【填' <briefs>/<城市碼>-b<N>-prep-common.md   # 步驟 2 派工前＝0
```
**不得拿上一批的派工單改寫**（會把舊口徑與整段舊教訓一起抄過來）。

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
另用 `towns_status.py <城市> --json` 人工比對 4,600–4,900 字（硬線 4,500–5,200）／教學 ≥35%。fact_gate 已一律帶 `--compressed`、無副檔名 PDF 會標「?」（2026-12-03 起，LESSONS L61）；仍印「?」的條目（PDF、xls、ods、SPA、403、逾時）才交查核端人工開。

**5. 查核**（每頁 1 支 Sonnet，平行）：prompt＝「完整讀 `<briefs>/<城市碼>-b<N>-check-<slug>.md` 照做。」

**6. 修正**（主對話自己動手）：照查核報告高／中／低逐條裁決，記到 `<work>/<slug>-fixes.md`；改完重跑步驟 4 的 fact_gate（重抽重填 factmap 編號）與 towns_status。把改了哪幾行記下來，貼進 fresh 驗收派工訊息。

**7. fresh 驗收**（1 支 Sonnet）：prompt＝「完整讀 `<briefs>/<城市碼>-b<N>-accept-common.md` 照做。本頁專屬：〔修正輪改了哪幾行、要特別驗什麼〕。驗收對象＝主對話修正後的版本，報告開頭寫行數。」判定只認 hand-back。NO-GO＝主對話修 → 定點複驗（同一份單、只驗那幾條）→ GO 才往下。

**8. 上線機械鏈**（1 支 Sonnet）：prompt＝「完整讀 `<briefs>/<城市碼>-b<N>-chain-common.md` 照做。」內容：圖片鏈、hero（low，David 已授權不必問；重生上限 2 次，舊版另存 `<work>/chain-<slug>-hero-vN.webp`）、Drive 子夾 `<城市>-<slug>`（＝頁面 id）（`gws` 回查 name、trashed＝false、parents＝根夾；腳本要求新建**根層**夾＝停手）、build、golden、來源標題（全掃會重寫無關條目，只留本批新增）、HANDOFF 進度行、計畫回填（append-only）。

**9. 本機 commit**（主對話）：先移除 `.git/info/exclude` 的在製品行；`git diff --cached --stat` 確認只有本批檔；一批一個 commit（manifest、source-titles、search-index 拆不開）；**不 push**。message 寫區名、字數／教學％／圖／源、fact_gate、查核與驗收結論、計畫回填。

**10. 整批最後驗收**（1 支 Opus）：prompt＝「完整讀 `<briefs>/<城市碼>-b<N>-final-acceptance.md` 照做。」報告 `<work>/final-acceptance.md`，C 節＝給下一批的教訓。NO-GO＝主對話照行號定點修、補 commit；字面替換以 grep 驗，需要時請它定點複驗。

**11. push → CI → verify**：
```bash
~/MyWork/_scripts/push-and-watch.sh          # push 後等 CI 綠（約 50 分鐘）
.venv/bin/python3 scripts/verify_live_images.py     # 全綠才算上線（CI 綠 ≠ 圖在）
.venv/bin/python3 scripts/towns_status.py <城市> --check-images
```
各頁與 hero live 200、城市頁轄區列數字正確。push 失敗或衝突＝停手問 David，不強推。既有「大小不符」漂移不算本批問題（open-item geo-live-local-webp-size-drift）。

**12. 收教訓＋handoff**（主對話）：
- 把 `<work>/final-acceptance.md` C 節併進 `docs/LESSONS-towns.md`：同型＝在原條補「再犯：<城市中文>批 N」，並把該條「例：」換成最新這一個實例（舊實例不留）；新型＝加新號並標關卡；屬於某區事實口徑的進城市計畫 §4-B，屬於他頁待修的進 §4-C。**不准在任何地方附「批 N 之後補的 X 條」整段。**
- 能變成腳本或閘的教訓（例 fact_gate 的 `--compressed`、`%PDF`）就改工具，LESSONS 那條註「工具已處理」，並拿掉該條的「寫作」標籤、只留查核／機械鏈等關卡。
- **LESSONS 防膨脹三條**（與 `docs/LESSONS-towns.md` 檔頭一致）：①LESSONS 上限 50KB（`wc -c`），併完超過就由主對話把同類條目合併到上限內才算收官；②「工具已處理」的條目拿掉「寫作」標籤，只留查核／機械鏈等；③每條「例：」只留最新一個實例。
- HANDOFF §0-<城市碼大寫> 進度斷點補：上線 commit、CI run、verify 結果、最後驗收結論、額度一行、「LESSONS 已併（Lxx–Lyy）」、接力狀態。commit＋push。

**13. 清理**：`<work>` 裡的下載快取（`tmp-prep-*/`、`*-src/`、`*.xls`／`*.xlsx`、>1 MB 的 BOCH json）移垃圾桶、不用 rm；`final-acceptance.md`、各報告 md、PROGRESS.md 留著。

**14. 回報＋接力**：回報 David「<城市中文>批 N ○區上線（x/總數）」＋一行摘要＋額度；照 §1 接力或停手。

## 4. 新縣市開工（批 1 前多三步）

1. 排序草稿（形制同 `docs/taoyuan-ordering-draft.md`）交 David 裁縣市與排批。
2. David 點頭後寫城市寫作計畫（形制同 `docs/taoyuan-writing-plan.md`：區表、主軸、排批、§4-B 口徑、§7 人口面積來源），`towns:` 貼進市級母本（只貼一次）；HANDOFF 開 §0-<城市碼大寫>。
3. 批 1 照本手冊步驟 0–14（批 1 也派 prep）。

## 修訂

- 2026-12-05：桃園批 5 後微調（範本第 3 行七份一致並加「分叉槽只留一種」；prep-common 重排工具路徑行補「結構範本」、本區重點補兩區批版型、轄區列槽名統一並註三種寫法對應三個輸出；chain-common 補 hero 地形詞照區單、`fetch_source_titles.py` 無 argparse 警告；district-writer／check 互不越界句收斂為全頁一行〔段三〕；LESSONS 併入 L84–L87、L56／L70 併入他條）。
- 2026-12-03：驗收後修訂（fresh 驗收 H1–H3／M1–M6／L1–L5）：路徑記號拆出 `<城市碼>`／`<城市>`／`<城市中文>`；步驟 1 只填 prep-common、其餘三份移到步驟 2 收件後填；體積上限唯一出處＝prep-common；步驟 12 加防膨脹三條。
- 2026-12-03：初版。取代 `~/MyWork/_workspace/geo-tc-briefs/b1/README.md`（臺中 14 步，歷史出處）與各批 PROGRESS 裡的「步驟 A／B」口頭用法；新步驟 1＝填範本（舊步驟 A＝改寫上一批派工單，已廢）、步驟 2＝prep（舊步驟 B）、步驟 12 新增「收教訓」。
