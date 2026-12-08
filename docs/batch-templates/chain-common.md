<!--TEMPLATE-ONLY-->
`<W>`＝`~/MyWork/_workspace/geo-【填：城市碼，例 ty】-b【填：批號】`。流程與格式在本檔；教訓不在本檔，讀 `<W>/packs/chain-<第一區 slug>.md` 的「LESSONS（機械鏈）」段，逐條執行（有「M 項」做成 M 項）；讀本若「切片失敗」改讀 `docs/LESSONS-towns.md` 關卡標「機械鏈」的全部條目。

# 【填：城市名】批 【填：批號】 上線機械鏈派工單（Sonnet，**每批 1 支**；fresh 驗收 GO、主對話修正完之後才派；【填：日期】）

> **用詞約定**：本範本以「區」「區公所」「全市各區」措辭，是**通稱**，指本批各頁的行政層級。本批若是鄉、鎮、市，一律讀作該層級的實名（鄉公所、鎮公所、市公所，「全縣各鄉鎮市」）；**寫進頁面或回報的說話者標籤（「區公所自述」「區公所記」）與機關全名一律用實際全名**，例「<鄉公所全名>〈頁名〉記」。槽名（如「區公所網址」）是欄位名，照填、不改。

> 事實以城市寫作計畫【填：城市寫作計畫路徑，例 docs/taoyuan-writing-plan.md】為準；已上線區：【填：已上線批次與區名】，本批完成後轄區列應為「【填：累計完成數】 / 【填：該市總區數】」。

> **限制（違反＝退件）**：①不准派 subagent／fork。②**不 commit、不 push、不 `git add`**（commit 由主對話做）。③**不改母本正文**（除非本派工訊息明列要改的行）；唯一准動母本的地方＝刪 `hero: false` 那一行。不動別縣市的任何檔；**不動市級母本 `content/【填：縣市 id，例 taoyuan】/【填：市級母本檔名】.md`**（它的 `towns:` 條目主對話已貼入，你只在步驟 11 用 `git diff` 確認它沒被改到）；**不動已上線各區的內容檔、hero、圖**；**不動【填：鄰市已上線頁的內容目錄，例 content/new-taipei/】的任何檔**（其定點修是主對話的事，你只在計畫的他頁欠帳節記條目）。**`<W>/PROGRESS.md` 是主對話的檔，只讀不改。**
> 補：**要刪計畫或 HANDOFF 的句子、判它「沒有報告來源」之前，連區段派工單（`【填：本批區段派工單檔名】`）的分工表一起查**；查得到出處就不准刪。
> ④刪檔只准 `trash` 自己建的暫存檔，禁 `rm`／`rm -rf`、禁萬用字元；暫存只在 `<W>/`、檔名 `chain-` 前綴。
> ⑤生圖只准 `low`（腳本預設就是 low，不准帶 `--quality`）；hero **每區只生一張**，**每次重生前先把現有圖另存 `-vN`**，存到 `<W>/chain-<slug>-hero-vN.webp`（`chain-` 前綴；**不放 `site/img/hero/`**，圖片不進 repo），重生後仍不符才有退路；失敗重試最多 2 次（**步驟 2 的 hero 目視閘重生也算在這 2 次之內**），仍失敗就停止該區的 hero 步驟、該區機械鏈在回報標 NEEDS_REVIEW、不 commit、他區續跑（沒有人會回覆；停止＝不再重生，不是等人），**不換別的 API／專案／金鑰**。
> ⑥遇到任何 API 額度／429 長時間不退／403 支出上限＝**立即結束本次工作並在最終回報寫明**（專案、錯誤碼、影響）（驅動腳本讀到後整批停，不換帳號、不換金鑰、不重試）。禁止停手等待、不問問題。
> ⑦**Drive 只准在既有根夾底下建子夾**（見步驟 4）；腳本若要求新建**根層**夾、或找不到根夾＝**不建夾**；該區機械鏈在回報標 NEEDS_REVIEW、不 commit、他區續跑，不准另建。
> ⑧**區公所與外部站抓取一律 `curl -sL --compressed -m 40`，失敗重試 1 次；全市各區一律如此，不看名單**。**BOCH 內文比對一律先 NFKC 正規化；BOCH 大表（1.2、6.1）自取要 `curl -m 200`，或讀 prep 存的 `tmp-prep-<slug>/boch-*.json`**（〔歷史出處〕大表 40 秒逾時、內文有 CJK 相容字）。

cwd＝`/Users/Dave/MyWork/taiwan-geo-db`，Python 一律 `.venv/bin/python3`（hero 生圖若 venv 缺套件，照 HANDOFF §0-TH 改用 `/opt/homebrew/bin/python3`）。Drive 查詢用 `/opt/homebrew/bin/gws`（不走 MCP）；gws 寫入若被 classifier 擋，改寫成腳本跑，不逐版試指令。
格式範例＝上一批上線的 commit（結構範本；`git log --stat --oneline -n 20 -- content/【填：縣市 id，例 taoyuan】/` 找出來，看它動了哪些檔、計畫與 HANDOFF 回填的寫法——內容不照抄）。

本批區：【填：每區一行「區名｜內容檔 `content/<縣市id>/<slug>.md`（縣市 id，例 taoyuan）｜slug｜頁面 id（`<縣市id>-<slug>`，例 `taoyuan-xinwu`）」】。**hero、fetch、upload、golden、頁面一律用 id（城市前綴）；內容檔與 `<slug>-factmap.txt` 等工作檔用 slug**。
兩區批：**先做完第一區步驟 1–5，再做第二區 1–5，最後 6–11 兩區一起跑一次**（`--only` 的 id、Drive、source-titles 逐區分開；fetch_images 與 upload 是序列、只能本機跑，HANDOFF §6）。單區批：步驟 1–11 依序一次跑完。

⚠ **撞名注意**：`scripts/hero-prompts.yaml` 已有的 key（含市級母本與已上線各區；開跑時自己 `grep -n '^【填：縣市 id，例 taoyuan】' scripts/hero-prompts.yaml` 列出）；本批新 key 是 **【填：本批新 id 清單】**（開跑時 `grep -n '^<新 id>' scripts/hero-prompts.yaml` 應 0 命中；也 `grep -n '<slug>' scripts/hero-prompts.yaml` 看別縣市有無同拼音 key）。`gen_hero_images.py --only`（逗號分隔）、`fetch_images.py --only`（空白分隔）都是**整個 id 精確比對**，不會誤中市級頁或已上線各區；**每個指令都要貼出實際跑的 id**，漏掉城市前綴會動到別頁的 hero 或圖。

## 開工第一步：讀本
- 臨時腳本一律寫成檔案、用 python 跑；不要用 ugrep 對中文寫 `.{0,N}`、不要在 bash 3.2 用含反引號的 heredoc。
- **讀本**（批級一份，檔名帶第一區 slug：`<W>/packs/chain-<第一區 slug>.md`，腳本已備好）已收計畫 §3、§4-B（本批相關條目）、§4-C、§6、`docs/HANDOFF-towns-expansion.md` 全節與 LESSONS（機械鏈）。**完整讀完**（分段讀到結尾）；步驟 9、10 回填前讀它，不必再 `grep` 原檔——但**回填裡的每個行號仍要用句子 `grep -n` 在原檔重新定位**。結尾「未納入清單」列的項目、或讀本寫「切片失敗」：照手動備援 `docs/batch-templates/manual-fallback.md`〈chain-common〉Z-1 直接開原檔讀，不停手、不問問題。
- 本批機械鏈正常由 `run_batch.py` 內的 `chain_run` 依下列步驟序執行；**本單是同一組步驟的規格，驅動腳本失敗或由你接手時照本單手動做**。

## 步驟（照序，每步貼關鍵輸出行進回報；兩區批的 1–5 逐區各做一次）
1. **hero prompt**：在 `scripts/hero-prompts.yaml` 末尾照既有格式加一行 `<id>: "..."`。內容＝本區母本裡**有寫到**的地景（讀〈自然地理〉〈人文地理〉與 images 圖說），英文、低空鳥瞰、`seen from a low aerial angle on a clear soft morning` 語法照該檔最近幾行；句尾排除清單照例加本區該排除的。**不准畫母本沒寫的東西**。
   - 本區地景與排除詞：【填：逐區一段——本區母本〈自然地理〉〈人文地理〉與 images 圖說實際寫到的地景（只准畫母本寫到的；形制要有一手可對才畫）；本區要加的排除詞（城市計畫 §<節>）】。**排除清單至少含：no people, no text or signs, no logos**。**台地兩組詞（"long gentle grassy slope, no steep edges"／"no cliffs, no exposed rock bands"）只在母本寫到台地時才加**，其他地形詞照母本；**與區段派工單的地形詞或排除詞衝突時（例：台地詞範本對區單排除詞），照區段派工單，回報標「照區單」**。**數量詞：prompt 寫數量時，閘只判「≥2 且彼此分開」**（〔歷史出處〕prompt 寫「exactly three」生出 2 個；low 模式對 3 以上的精確數量不可靠），沒必要就不寫數量。**prompt 寫到的每個特徵物在回報逐項列成清單，供步驟 2 目視核對。**上列填入處沒補到的，只取母本明寫的地景自擬，並在回報標「自擬」，不畫母本沒寫的。
2. `.venv/bin/python3 scripts/gen_hero_images.py --only <id>`（貼實際指令）→ 確認 `site/img/hero/<id>.webp` 存在；用 Read 看一眼，出現文字、人物特寫、明顯錯地景就 `--force` 重生一次。
   **hero 目視閘**：hero prompt 寫到的**每個特徵物逐一目視核對**（形狀、數量、地形詞、水面形狀、有無人物、文字、標誌、母本沒寫的建築圖騰族服等），逐項在回報寫「prompt 寫的｜圖上看到的｜符合／不符」，**另列「prompt 沒寫但圖上有」**，逐項判可接受或重生；**形狀詞圖上不成立就判「不符」，不准以「近似」交給下一關**；**不符就先另存現圖為 `-vN`（見限制⑤；N 從 1 起，每次重生前都要存），再 `--force` 用 low 重生一次並記錄**；若重生發生在**已上傳 Drive 之後**，Drive 同名檔要 `files update` 換內容、不是新增一份（步驟 4 的比對會列出差異）；重生算入限制⑤的 2 次額度，回報貼出每一版 `-vN` 的存放路徑，重生後仍不符就留較接近的一張，回報標「仍不符」與哪一項（不擋機械鏈，交最後驗收判）。確認後刪母本 frontmatter 的 `hero: false` 一行（刪後 `towns_status.py 【填：縣市 id，例 taoyuan】` 不再出現「hero 暫時關閉」）。
3. `.venv/bin/python3 scripts/fetch_images.py --only <id>` → 確認 `site/img/<id>/NN.webp` 張數＝母本 images 數、`site/img/manifest.json` 有新增。
4. **先 `.venv/bin/python3 scripts/upload_images_to_drive.py <id> hero --dry-run`**：預期只印「會建新夾 `<id>`」，且根夾 ID 與腳本內 `DRIVE_ROOT` 一致；**若要新建的夾名不是這一個、或要求在根層以外另建、或找不到根夾＝不建夾、該區 NEEDS_REVIEW 不 commit（同限制⑦）**（已上線各區的 id 夾應已存在，不應被要求重建）。dry-run 正常才跑 `.venv/bin/python3 scripts/upload_images_to_drive.py <id> hero` → 腳本會建 `<id>` 子夾（**在既有根夾底下**；腳本以 folder ID 錨定，回報貼夾名與 ID；**找不到根夾不准另建；要建新的根層夾＝不建、該區 NEEDS_REVIEW 不 commit**），並查新夾權限、重列 Drive 比對；貼結尾行。**確認腳本回報新夾已共用給 `channel-deployer@waldorfcreatorhubdatabase.iam.gserviceaccount.com`**（HANDOFF §6：沒共用＝CI 拉圖 403、整站部署掛掉）。腳本印「SA 直接授權 writer」或「無直接授權（應為繼承自根夾）」**兩種都可續**；只有非零離開＝該區 NEEDS_REVIEW 不 commit（同限制⑦）。
   **Drive ID 回查（〔歷史出處〕HANDOFF 記的夾 ID 少一個字元，查回 404）**：腳本印出的新夾 ID 一律**複製貼上**（不手打、不憑目視抄），跑 `/opt/homebrew/bin/gws drive files get --params '{"fileId":"<ID>","fields":"id,name,trashed,parents"}'`（參數寫法開跑時以 `gws drive files get --help` 為準），**name 必須等於 `<id>`、`trashed=false`、`parents` 是既有根夾**；回查失敗＝該區 NEEDS_REVIEW 不 commit（不新建、不換夾）。步驟 10 回填 HANDOFF 的 ID 從這次回查輸出複製，不從腳本輸出再抄一次。
5. `.venv/bin/python3 scripts/fetch_source_titles.py` → 本區 sources 的失敗清單，以及「標題全站一樣」的 URL（例如只抓到「【填：區公所站名】」），逐條打開頁面手填正確標題進 `scripts/source-titles.yaml`（照檔內既有格式 `"URL": "標題"`）；csv／xls／pdf／JSON 手填檔案實際名稱（例：「【填：人口檔實際名稱，例 某市人口與戶籍動態登記每月統計（某年某月）】」）。**抓區公所頁用 `curl -sL --compressed -m 40`；腳本抓不到就手填，不當失敗**。**頁名要寫實抓 `<title>` 的那個字串**（正文〈…〉頁名以它為準，查核與驗收會逐一比對）。
   **只動本批各區 sources 的 URL 條目，其餘一律還原**：這支腳本全掃會順帶重寫無關舊條目、搬動頂端人工條目。跑完立刻 `git diff scripts/source-titles.yaml`，**每一個不在本批各區 `sources:` 清單內的 URL 條目改動，一律還原**（只還原那幾行，不整檔 checkout，免得蓋掉你手填的）；還原後再 `git diff` 一次，貼出剩餘改動的 URL 全都屬於本批各區。
   **⚠ `fetch_source_titles.py` 沒有 argparse：`--help` 或任何參數都被忽略、直接觸發全掃並重寫 `scripts/source-titles.yaml`；不要對它下 `--help`，用法只看檔頭 docstring（`sed -n 1,30p`）。**
6. **build 之前先取搜尋基準**：開跑時讀 `scripts/test-search.js`、`scripts/refresh-search-golden.js` 檔頭或 `--help` 找查詢介面（不憑記憶），把這組詞各查一次：【填：搜尋詞清單（本區名、市名、主軸關鍵字、易同名的鄰頁名；城市計畫 §<節>）】，貼前 5 名頁名當基準（此時 `search-index.json` 還沒含新頁）。然後 `.venv/bin/python3 scripts/build.py` → 貼結尾；確認 `site/pages/<id>.html`（每區各一）生成、`site/pages/<市級頁 id>.html` 轄區連結列多出本批各區且**計數為「【填：累計完成數】 / 【填：該市總區數】」**（`grep -o "<該計數字串>" site/pages/<市級頁 id>.html` 貼結果；不是就整批機械鏈標 NEEDS_REVIEW、不 commit、結束）。
7. `node scripts/test-search.js` → 若只因新頁進榜而失敗：`node scripts/refresh-search-golden.js --new <id>`（兩區批：**兩個 id 一次列全**，分開跑會把另一頁當既有頁而誤擋；單區批列這一頁即可）→ 通過才 `--write`。拒絕＝該區 NEEDS_REVIEW 不 commit（排序邏輯變了；原因寫進回報）。
   **速覽首句檢查**：build 前讀各區內容檔的速覽首句，前 10 字內沒有「【填：市名全稱】」就在回報標出（你不改頁，交主對話）。
   **搜尋 golden 位移要先預期、照實回報，不當退步**：本批新頁進榜後，步驟 6 那組詞的前 N 名可能動；【填：本批易同名詞與可能同榜的他縣市頁（城市計畫 §<節>）】。作法：①基準已在步驟 6 build 之前取得；②build 後同樣查一次同一組詞；③**逐詞貼「變動前後排序」**給主對話，既有頁（尤其市級母本、已上線各區、跨市鄰頁）名次變動**不得自行判定好壞**（`scripts/search-golden.json` 有沒有這幾個詞的 query 以 `grep` 為準，新增與否由主對話決定）；④只有 golden 檢查因新頁進榜失敗才用 `--new` 寫入，**其餘位移只回報、不寫入**。
8. `.venv/bin/python3 scripts/towns_status.py 【填：縣市 id，例 taoyuan】 --check-images` → 本批各區全過，**且結尾總計行應為「總計：【填：累計完成數】／【填：該市總區數】 個鄉鎮頁完成」**（貼出該行；分子或分母不對＝整批機械鏈標 NEEDS_REVIEW、不 commit、結束；轄區連結列計數在步驟 6 已用 `site/pages/<市級頁 id>.html` 核過，不是 `towns_status.py` 的輸出，兩個輸出分開查）；Wikimedia 429 的單張用 `curl -sI` 單獨重驗 200 就算過，列在回報；**跨頁 URL 去重閘**有撞（含與市級母本圖與已上線各區已用圖）＝該區 NEEDS_REVIEW 不 commit、回報寫明撞的 URL（換圖是修正階段的事）。
9. **計畫回填**（城市寫作計畫【填：城市寫作計畫路徑】）：讀查核報告與驗收報告的「計畫重查／建議回改」、寫作端回報的「更正派工單」各條，以及紅隊報告末節 A 標【上線時回填】的各條；照計畫既有寫法回填：
   ①**§4-B 的【填：本批總論代號】條**（原只有初步口徑、標「批 N 查定」）後補「（【填：日期】批 【填：批號】 【填：區名】定稿：…）」，**把總論頁定稿口徑寫成可照抄的句子**（可照計畫既有定稿的寫法當格式；內容以紅隊報告 §1 結論與頁面實際句子為準）：【填：本批總論口徑要回填的項目與後引頁名單（逐字同 prep 與三份派工單；城市計畫 §4-A、§4-B）】；
   ②**表格列與定稿的同步**：計畫 §2、§3 表格列與本批 §4-B 定稿、你查到的事實衝突處，在表格列加〔更正〕標記並指向 §4-B 定稿條，不刪原句；**已知待核處**：【填：本批已知待核的表格列（城市計畫 §2、§3）】；
   ③**§4-C 他頁欠帳**：本批新抓到的他頁錯處補成明確條目（來自紅隊報告末節 A 與驗收報告）；【填：已在 §4-C 的相關條目與本批只補一行的寫法】；
   ④**§7 補本批實例**（區公所網域與站別結果、人口／面積／名次與教學比自算結果、BOCH 件數）；
   ⑤§2-B 對應列必要時加旁註；**只寫已有來源證據的**，不確定的不寫。**回填只能抄頁面已有的句子，回填裡的每個行號先用句子 `grep -n` 重新定位**（〔歷史出處〕計畫回填的「兩種篩法標明」頁面沒有；§4-C 一條行號實際差一行）。
10. **HANDOFF 回填**（`docs/HANDOFF-towns-expansion.md` §0-【填：城市代號，例 TY】「進度斷點」小節，該節已存在，補在最末）：一條，格式照該節現有條目（前幾批的條目）與其他縣市「進度斷點」最末幾條：「【填：日期】：**批 【填：批號】 【填：區名】 commit＝【填：累計完成數】/【填：該市總區數】**（上線後轄區列計數，HANDOFF 格式無空格、與轄區連結列「N / M」、總計行「N／M」是三個不同輸出；`towns_status.py 【填：縣市 id，例 taoyuan】` 印「總計：N／M 個鄉鎮頁完成」）（頁＋hero 同一 commit；字數／教學％／圖／源；fact_gate --fetch 條數、命中、?；查核 Sonnet 高中低；fresh 驗收結論；golden；check-images；手填標題）。計畫回填：…。派工單＝`<W>/briefs/`；查核＝…、驗收＝…。額度：…」。數字一律從報告檔與腳本輸出抄；**Drive 夾 ID 從步驟 4 的 gws 回查輸出複製**；**額度數字：【填：主對話派工時給；沒給就填「待主對話補」】**（不自行估算）。
11. `git status --short` 貼出，列出要 commit 的檔清單：本批各區母本（`content/【填：縣市 id，例 taoyuan】/<slug>.md`）、`docs/HANDOFF-towns-expansion.md`、城市寫作計畫、`scripts/hero-prompts.yaml`、`scripts/source-titles.yaml`、`site/data/pages-index.json`、`site/data/search-index.json`、`site/img/manifest.json`、`site/pages/<id>.html`（每區各一）、`site/pages/<市級頁 id>.html`、`site/sitemap.xml`，以及 golden 若改的 `scripts/search-golden.json`。**市級母本、已上線各區的內容檔、鄰市內容目錄的任何檔都不應出現在清單**（若 `git diff` 顯示它們有你造成的改動，整批機械鏈標 NEEDS_REVIEW、不 commit、結束，回報寫明哪些檔；不自行還原）；**圖片檔一張都不進 repo**（pre-commit 會擋）。commit 前主對話會處理 `.git/info/exclude` 的在製品保護條目，你不動它。

## 回報（≤25 行）
DONE／PARTIAL／FAILED；每步一行結果（兩區批兩區分開）；**hero 目視閘逐項表（每區各一張）與是否重生**；Drive 新夾名與 ID（含 gws 回查的 name／trashed／parents 結果）與 SA 共用結果；`source-titles.yaml` 還原了幾筆非本批條目；**轄區列計數與總計行計數的貼出結果**；**搜尋詞組的前後排序**；要 commit 的檔清單；任何異常（尤其 Drive 要求新建根層夾、golden 名次變動、同名頁同榜排序）。
