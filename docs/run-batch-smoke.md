# run_batch 冒煙測試 T1–T5（本機 `claude -p`，實測）

- 實測日：2026-12-05；`claude` 2.1.337；登入＝現有訂閱（init 的 `apiKeySource: none`，環境無 `ANTHROPIC_API_KEY`）。
- 規則：未用任何 API key、未用 `--bare`；cwd 一律是空目錄 `.../scratchpad/geo/smoke/`（不在 MyWork 根）；每次 `< /dev/null`、外包 `timeout`。
- 全程沒有遇到用量上限、餘額不足或意外登入失效（T5c 的未登入是刻意用空的 `CLAUDE_CONFIG_DIR` 模擬，沒動真實登入）。
- 共 12 次呼叫（T1×1、T2×3、T3×4、T4×1、T5×3），總花費每次約 0.02–0.07 USD 的「list 價」估算（訂閱下不另計費）。
- 原始輸出在 scratchpad `geo/smoke-out/*.out|.err|.rc`，不進 repo。

## 結論總表（給 `run_batch.py` 實作者）

| 項 | 結論 |
|---|---|
| T1 `--max-turns` | **可用**，本機接受（`--help` 沒列但實際有效）。 |
| T2 `LINE_CHAT_CHANNEL` | **部分可用**：只把「有守衛的 hook」的實際工作跳過（hook 殼仍執行、exit 0、無輸出），不是「hook 不跑」。要完全不跑 hook 請加 **`--setting-sources project`**（實測 hook 事件 0 個）。 |
| T3 權限 | `--allowedTools` 單獨用**不會限制**：使用者 `~/.claude/settings.json` 已 allow `Bash(*)`、WebSearch、WebFetch 等，`dontAsk` 下仍全放行。**要真的最小權限必須加 `--setting-sources project`**，之後 `dontAsk`＋`--permission-prompts none`＋`--allowedTools` 才有效；被拒進 `permission_denials`，不卡。 |
| T4 撞 `--max-turns 1` | exit code **1**、`subtype: error_max_turns`、`is_error: true`、**沒有 `result` 欄**；已寫的檔保留。 |
| T5 失敗長相 | 用量上限未重現（見下，只能依官方文件）；已量到：未知模型、預算撞頂、未登入三種。**注意 `subtype` 可能仍是 `success` 但 `is_error: true`**。 |

## T1：`--max-turns`、JSON 欄位

指令：

```bash
cd <空目錄> && claude -p "回覆 ok" --model sonnet --max-turns 2 --output-format json < /dev/null
```

- exit 0、約 5 秒、stderr 空；`--max-turns`、`--model sonnet`（解析為 `claude-sonnet-5-5`）、`--output-format json` 都被接受。
- 輸出是**單一 JSON 物件**（不是陣列）。頂層欄位：`type`("result")、`subtype`("success")、`is_error`(false)、`terminal_reason`("completed")、`stop_reason`("end_turn")、`result`("ok")、`num_turns`(1)、`session_id`、`uuid`、`total_cost_usd`、`duration_ms`、`duration_api_ms`、`ttft_ms`、`usage`{input/output/cache_*tokens、iterations…}、`modelUsage`{<模型>:{inputTokens, outputTokens, costUSD, contextWindow:1000000, maxOutputTokens:128000…}}、`permission_denials`([])、`api_error_status`(null)、`subagent_stats`、`safety_stops`、`credential_expires_at`、`fast_mode_state`。
- 結論：**可用**。判定用 `is_error` ＋ `terminal_reason`，不要只看 `subtype`（見 T5）。

## T2：`LINE_CHAT_CHANNEL` 與 hooks

指令（三次，皆 `--output-format stream-json --verbose --include-hook-events`）：

```bash
claude -p "回覆 ok" --model sonnet --max-turns 2 <旗標>                          # t2a：基準
LINE_CHAT_CHANNEL=x claude -p "回覆 ok" --model sonnet --max-turns 2 <旗標>      # t2b
claude -p "回覆 ok" --model sonnet --max-turns 2 <旗標> --setting-sources project # t2c
```

- t2a（無變數）：10 組 hook 事件（SessionStart×2、UserPromptSubmit×7、Stop×1）；第一個 SessionStart 的 stdout 是一大段 `additionalContext` JSON（會把開工資訊塞進 context）。
- t2b（`LINE_CHAT_CHANNEL=x`）：**事件數一樣 10 組**，但該 SessionStart 的 stdout 變空字串。原因：`~/.claude/settings.json` 的 hook 命令寫成 `[ -n "$LINE_CHAT_CHANNEL" ] || <腳本>`，變數有值就短路、不跑腳本、exit 0。
- t2c（`--setting-sources project`，cwd 空目錄＝無專案設定）：**0 個 hook 事件**；init 工具數、行為同，但不載入使用者設定（含 hooks 與 permissions allow）。
- 限制：測試 cwd 在 MyWork 之外，**MyWork 專案層 `.claude/settings.json` 的 hooks 沒被實測**（依規則不在 MyWork 根下跑 `claude -p`）。該檔的 hook 命令也都有同樣的 `[ -n "$LINE_CHAT_CHANNEL" ] ||` 守衛（`grep` 確認），行為應同 t2b，但**未實測**。
- 沒有在 `_logs/work-sessions/` 產生新檔（前後 `git status` 相同）。
- 結論：`LINE_CHAT_CHANNEL` **可跳過有守衛的 hook 的實際工作**；加 `--setting-sources project` 才是「全部不跑」。run_batch 建議**兩者都帶**。
- 另見：`--include-hook-events` 的 stream-json 另含 `rate_limit_event`：`rate_limit_info.status`("allowed")、`rateLimitType`("five_hour")、`unifiedWindows.five_hour.utilization`（0.2）、`unifiedWindows.seven_day.utilization`（0.47）、`resetsAt`（epoch）。**可當開跑前的用量預檢**（`overageStatus: rejected` 表示不會超額計費）。

## T3：權限模式

四次呼叫（皆 `--permission-mode dontAsk --permission-prompts none --allowedTools "Bash(curl *)" "Bash(python3 *)" Write Edit --output-format json --max-turns 6–12`，`LINE_CHAT_CHANNEL=geo-batch`）：

| 呼叫 | 額外旗標 | 結果 |
|---|---|---|
| t3 | 無 | Write、Edit、`curl -sI`（302）、`python3 -c`、`ls /tmp` 全成功；`permission_denials: []`。 |
| t3b | 無 | `touch`、`echo hi > d2.txt` 也成功（不在 allowedTools 內）。 |
| t3c | 無 | `git --version`、`rm`、寫到 cwd 外的檔、WebSearch、`sh -c` **全放行**。→ `--allowedTools` 被使用者設定的 `Bash(*)` 蓋過，**沒有任何限制效果**。 |
| t3d | `--setting-sources project` | Write 成功、`curl` 成功（allowedTools 內）；`git --version`、`touch`、WebSearch 被拒，各自出現在 `permission_denials`。 |

- `permission_denials` 長相（t3d，節錄）：

  ```json
  [{"tool_name":"Bash","tool_use_id":"toolu_…","tool_input":{"command":"git --version","description":"Show git version"}},
   {"tool_name":"WebSearch","tool_use_id":"toolu_…","tool_input":{"query":"hello","mode":"standard"}}]
  ```

- 被拒時整體仍 `subtype: success`、`is_error: false`、exit 0、不卡住；模型會在 `result` 文字裡說被拒（「don't ask 模式下拒絕」）。
- 副作用提醒：t3 系列在 smoke/ 內留下 `w.txt`、`denied.txt`、`d2.txt`、`w2.txt`（scratchpad，不進 repo）；`rm` 一度在 t3c 實跑（只刪 smoke/d2.txt）。
- 結論：**可用，但必須帶 `--setting-sources project`**，否則 `--allowedTools` 形同虛設。若階段要用的工具也得在 `--allowedTools` 明列（含 `Read`、`Grep`、`Glob`、`Write`、`Edit`、各 `Bash(<指令> *)`）；專案層若有 `.claude/settings.json` 的 allow 仍會生效（`project` 來源）。`--tools` 旗標（本機 help 有列）未測。
- 備註：每次呼叫會在 `~/.claude/projects/-private-tmp-…-smoke/` 留 session 紀錄；批次若不要留，可加 `--no-session-persistence`（help 有列，**未實測**）。

## T4：撞 `--max-turns 1`

```bash
LINE_CHAT_CHANNEL=geo-batch claude -p "用 Write 建立 t4.txt 內容 done，然後再用 Bash 跑 curl … ，最後回報。" \
  --model sonnet --max-turns 1 --output-format json --setting-sources project \
  --permission-mode dontAsk --permission-prompts none --allowedTools "Bash(curl *)" Write Edit
```

- **exit code 1**；stderr 空。JSON：`subtype: "error_max_turns"`、`is_error: true`、`terminal_reason: "max_turns"`、`stop_reason: "tool_use"`、`errors: ["Reached maximum number of turns (1)"]`、`num_turns: 2`（比上限大 1）、`permission_denials: []`、**沒有 `result` 欄**。
- `t4.txt` 已寫出、內容 `done`（第 1 輪的 Write 有執行），後面的 curl 沒跑 → **撞上限不丟已寫檔**。
- 結論：與 R4 一致，判定要看輸出檔與閘；exit 1 不能單獨當失敗。解析時 `result` 要用 `.get()`。

## T5：失敗長相（用量上限、rate limit、登入失效）

- **用量上限／rate limit：未重現**（無法安全重現，也不應重現）。本檔不編造其 JSON 長相；依 R5，遇到第一次時把 stdout／stderr／exit code 原文存進台帳。可預先使用的訊號：T2 的 `rate_limit_event`（`status`、`utilization`、`resetsAt`）。
- 已實測的三種失敗（皆 exit 1、皆 `is_error: true`）：

| 情境 | 指令差異 | `subtype` | `terminal_reason` | 其他 |
|---|---|---|---|---|
| 未知模型 | `--model no-such-model-x` | **"success"** | "api_error" | `api_error_status: 404`、`result: "There's an issue with the selected model (no-such-model-x)…"`、stderr 一行 `[claude-code:unrecognized_model] {…}`、費用 0 |
| 預算撞頂 | `--max-budget-usd 0.0001` | "error_max_budget_usd" | "budget_exhausted" | `errors: ["Reached maximum budget ($0.0001)"]`、無 `result`；費用已記 0.0195（預算判定在回合之後） |
| 未登入（刻意模擬） | `CLAUDE_CONFIG_DIR=<空目錄>` | **"success"** | "api_error" | `api_error_status: null`、`result: "Not logged in · Please run /login"`、費用 0、stderr 空 |

- 結論：
  1. **`subtype` 不可靠**，必須同時看 `is_error` 與 `terminal_reason`；`api_error` 類的 `subtype` 可能仍是 "success"。
  2. 「登入失效」可用 `result` 含 `Not logged in` 比對（6-4 比對字樣的已實測值）；用量上限字樣**待遇到時補**。
  3. `--max-budget-usd` 可用，但實際費用會略超過上限（先花後判）；訂閱下 `total_cost_usd` 是「list 價」估算，不是帳單金額。

## 附：實作 geo_collect.py 時量到的資料源事實（給後面的實作者）

- **BOCH**（`data.boch.gov.tw/opendata/v2/assetsCase/<表>.json`）：回應是 JSON 陣列。`1.1` 約 2.5MB／1,065 筆，**首位元組要等約 51 秒**（總 53 秒）；`1.3` 約 90KB、1.5 秒。曾有一次 `6.1` 在 90 秒內 0 位元組逾時，同一小時內 `1.1` 又成功——**慢是常態、不一定是 WAF**，`curl -m` 要給足（腳本用 200 秒、先以小表 `1.3` 探活）。
- BOCH 每筆的 `addresses` 是 `[{itemNo, cityName, distName, address}]`，**`address` 文字通常不含區名**（龜山憲光二村：`明德路203巷44號`）。批 5 紅隊的「addresses 字串篩」＝把整個 `addresses` 欄序列化後找區名（等於含 `distName` 欄），所以龜山 distName 9＝addresses 9。腳本的 A 旗標沿用此定義。另有 `landlotList[].distName`（地號所在區），腳本以 L 旗標列出（例：新莊樂生療養院的地號在龜山）。
- **人口 CSV**（桃園民政局）：62 欄、無「全市」列；每區男女各一列，戶數與里鄰只在男列；全市＝加總（2,358,720 人、1,009,124 戶，與計畫 §7 相符）。
- **表六 xls**：28 張工作表，`114` 是 114 年底。**同一縣市名稱會出現兩次**：第 6 列是上方的縣市總表（底下接別的縣市），第 86 列才是桃園市區明細。列名含全形空白、`※`（復興區）、多重空白，要先正規化；**不可寫死列號**，要取「底下收得到最多區」的那一列。表六自帶的密度欄不用，腳本以人口÷面積自算。
- **區公所**（`www.guishan.tycg.gov.tw`）：`curl -sL --compressed -m 40` 預設 UA 全部 200，約 3,000 字／頁；首頁連結文字含「認識本區／沿革」等詞可發現頁，龜山首頁多發現 `n=26913`（行政區域圖）。
- **Commons／upload.wikimedia.org**：API 的正確分類名是 `Category:<Name> District, Taoyuan`（`Category:Guishan District` 不存在）；分類本身多半只有子分類，檔案在第一層子分類。**`upload.wikimedia.org` 對原圖 HEAD 會回 429，連發後帶 `retry-after: 600`**（本機 IP 被限流，退避 10 分鐘；試了就撞，間隔 0.4 秒時第一張原圖 HEAD 就是 429，縮圖 GET 當時尚可）。因此腳本**不對原圖發 HEAD**，改以「縮圖 GET 回 200」當檔案可取得的證據；遇到長 Retry-After 就停止本次後續請求並標 PARTIAL，**不換 UA、不繞道**。
- `commons.tsv` 的「可用」判定：縮圖 GET 200＋有作者與授權＋未被站內他頁／manifest 使用＋點陣圖且寬≥800。
- 拼版縮圖用 Pillow：`.venv` 沒有；腳本改用另一個有 Pillow 的 python（`/usr/bin/python3` 的 PIL 11.3.0）以 `-I -c` 子行程畫圖，找不到就標 FAIL，不安裝套件。
