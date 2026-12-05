# 批次範本・手動備援與範本用途（manual-fallback）

> 本檔不給模型常態讀。各範本〈開工第一步〉的腳本（`geo_collect`、`site_xref`、`spec_pack`、`page_gate`）STATUS 不是 OK、標 `cached`、或跑不起來時，才讀對應那一節手動做；不是停手理由。原文逐字搬自各範本原〈附錄 Z〉，只把 `【填：…】` 槽改成 `<…>` 佔位（`<cc>`＝城市碼、`<W>`＝批工作夾）。

## 各範本用途（原範本首兩行；搬出以縮減派工單體積）

### prep-common
用途：本批每區「prep」派工單的共同段範本（紅隊實查＋產出三份派工單：寫作共同段、寫作區段、查核）；本區專屬重點寫在「本區重點」槽位。
給誰：Sonnet（prep；每區 1 支，單區批 1 支、兩區批 2 支平行）。

### district-common
用途：本批各區「寫作」派工單的共同段範本（限制、第一步讀檔、文風、事實紀律、人口面積、文資件數、機械閘、說書稿、撞題、圖片、篇幅、回報、總論可抄性）；本區專屬內容在區段派工單。
給誰：Opus（寫作；兩區批每區各填一份，各自的 slug 與 id）。

### district-writer
用途：每區「寫作」派工單的區段範本（本區專屬：配重、硬紀律、互斥表、文資逐筆、分工、說書稿槽位、鄰頁對照、驗收專屬）；規格主體在同批共同段。
給誰：Opus（寫作；每區 1 支，單區批與兩區批每區各填一份）。

### district-check
用途：每區「查核」派工單範本（寫作完成後、fresh 驗收前，逐項查引文真偽、範圍、越層、文風、圖片、互斥；只讀不改）。
給誰：Sonnet（每區 1 支；單區批與兩區批每區各填一份）。

### accept-common
用途：每批「fresh 驗收」派工單的共同段範本（寫作、查核、修正後，由與前面各關無關的驗收者獨立驗；只讀不改，判定只有 GO／NO-GO）。
給誰：Sonnet（單區批 1 支驗 1 頁；兩區批 1 支驗兩頁、依序做、不准扇出）。

### chain-common
用途：每批「上線機械鏈」派工單範本（hero、fetch、Drive、source-titles、build、搜尋 golden、towns_status、計畫與 HANDOFF 回填）。
給誰：Sonnet（每批 1 支；單區批與兩區批共用本檔，兩區批依序做）。

### final-acceptance
用途：每批「整批最後驗收」派工單範本（push 前最後一道；A 頁面最後驗收、B 總論口徑可抄性、C 本批新增教訓條目）。
給誰：Opus（1 支；單區批與兩區批共用本檔）。

## <prep-common>
腳本沒問題就不必讀本附錄。下列各節是原本文被腳本取代的手動步驟（指令字串與規格保留，敘述略有濃縮，字串清單為避免殘留填空標記略有改寫；規格細節以主文限制與〈通則〉為準）；**用到哪一節，就在回報寫「哪一項走了手動、為什麼」**。

### Z-1　原「紅隊怎麼做」第 1 點讀檔清單（讀本失敗或未納入時照此直接開原檔讀）
1. 先讀 `docs/<縣市 id>-writing-plan.md` 全文（§1、§1-A、§2-A、§2-B、§3、§4-A、§4-B、§4-C、§5、§6、§7、§8-2；`grep -n '<區名>' docs/<縣市 id>-writing-plan.md` 全部掃過，再掃<本區題材關鍵字與 Y 條號>）。再讀 `docs/HANDOFF-towns-expansion.md` 該市節（尤其「特有坑」與進度斷點最末幾條）；底稿 `~/MyWork/_workspace/geo-<城市碼>-plan/research.md` 與本區有關的節；市級母本全文；已上線各區頁中與本區有關的句子；`content/themes/{…}.md` 中寫到本區的句子（`grep -n`，主題頁通論只准一句指過去）；`content/<他縣市>/…md` 中與本區重疊的句子。**另讀 `docs/LESSONS-towns.md`（標「prep」的條目必讀）與上一批的最後驗收報告 C 節、上一批紅隊報告的 R 清單與末節（唯讀，只當線索，不抄結構）**。

### Z-2　手抓備援（geo_collect／site_xref 失敗、標 cached、或逾時時）
規格照限制④（`curl -sL --compressed -m 40`，失敗重試 1 次；BOCH 不偽裝 UA；暫存只准建在本批工作夾的 `tmp-prep-<slug>/`，夾內寫 `INDEX.txt`）。內容、篩法、要核的欄位照「共通」第 2–5、9 點全文。原手動步驟：
- 人口加總（原共通第 2 點）：用資料集（`curl -sL --compressed`，`utf-8-sig`）；腳本骨架請你**開跑當天重跑並把結果貼進共同段「人口與面積」節**：
   ```python
   import csv
   rows = list(csv.reader(open('pop.csv', encoding='utf-8-sig')))
   # 先讀表頭判欄位：區域別、里數（現有門牌／戶籍登記）、鄰數、戶數、性別、人口數
   # 每區依資料集結構加總；全市＝各區相加
   ```
- 你自己這一輪抓成功的 13 表存進 `tmp-prep-<slug>/boch-*.json`，派工單寫明後續各關用這份（大表 `1.2`、`6.1` 抓取要 `curl -m 200`，各關從你存檔讀；存檔寫明抓取時間）。
- 區公所探活：先用 `curl -sL --compressed -m 40` 探活本區區公所網域，把日期與結果寫進區段派工單的「本頁站別」。
- 撞名：在 `~/MyWork/taiwan-geo-db` 跑 `grep -rc '<slug>\|<區名關鍵字>' content/ scripts/hero-prompts.yaml scripts/search-golden.json site/data/search-index.json site/data/pages-index.json`（通用詞先用 `-c` 看分布，再逐檔 `grep -n`），命中逐行寫進三份派工單的撞名段並判讀。

### Z-3　手填派工單（fill_brief.py 跑不起來時；原產法步驟）
三份派工單照 `district-common.md`、`district-writer.md`、`district-check.md` 手填：先把範本第 3 行（固定標記行 `<!--TEMPLATE-ONLY-->`；舊範本是「這是範本：…」那一行）刪掉；槽內並列「單區批…／兩區批…」兩種寫法時，只留本批型態那一種、另一種整句刪，不得並存；全部填完後 `grep -c '【[填]' <檔>` 必須是 0，再 `wc -c` 量體積（上限見「產法」）。

### Z-4　手動殘留自檢（brief_lint.py 有 SKIP 項或跑不起來時；原殘留自檢六條，字串清單由 batch.yaml 與你自己列）
- 先跑範本標記行（第 3 行）的閘：三份派工單各先刪除範本第 3 行，再 `grep -c '【[填]' <檔>` 必須是 0；再量體積：共同段 ≤55KB、區段 ≤30KB、查核 ≤28KB（`wc -c`）。
- 用 `grep -n` 逐一自查三份派工單，殘留字串清單＝上一批的檔名前綴與工作夾名（`<城市碼>-b<上一批>` 類，城市碼不等於縣市 id）、上一批各區的 slug 與中文名、上一批的名次、人口與面積數字與行號、上一批的總論代號當**本頁**總論的句子、單區批填「兩區」「兩頁」「同批平行頁」「互驗」／兩區批填「單區」、舊的轄區進度寫法（上一批結束時的「N / M」「N／M」「N/M」三種寫法）、已作廢的舊條款字樣、起手批。命中行只准是主文〈殘留自檢〉列的五種，其餘一律是殘留，清掉。
- 再跑舊口徑一條，逐行判：`grep -n '7 區\|名單內\|不在名單\|三說\|三區\|按 addresses 篩'`，放行條件見主文。
- 再用計畫 §9 第 3 條列的三個字串（英文縣市名、中文縣市名、批次檔名前綴；字串以該條為準）逐一 `grep -n` 三份派工單，命中行只准主文列的三種。
- 轄區列寫法自檢：三份派工單裡轄區列都寫「累計完成數 / 該市總區數」（三種寫法對應三個輸出：轄區連結列「N / M」、`towns_status.py` 總計行「N／M」、HANDOFF「N/M」，不混用）；以「上一批結束時的累計數」為分子、該市總區數為分母的字樣，只准留在「上一批之後已上線 N 區」的出處說明行；以「下一批結束時的累計數」為分子的字樣必須 0 命中（` *[/／] *` 同時涵蓋三種寫法）。
- 三份派工單之間的一致性也要自檢：slug／id 表、後引頁名單、「另見」名單、hero 禁畫詞、轄區列寫法，寫法要相同。

## <district-common>
腳本沒問題就不必讀本附錄。下列各節是原本文被腳本取代的手動步驟（指令字串與規格保留，敘述略有濃縮；規格細節以主文限制與〈通則〉為準）；**用到哪一節，就在回報寫「哪一項走了手動、為什麼」**。

### Z-1　原「第一步：完整讀完這些檔」十項（讀本失敗或未納入時照此直接開原檔讀）
1. `docs/writing-brief-template.md` 的 **§A 篇幅、§B 文風、§C 數字、§E-0 新制（說書稿槽位＋撞題）、§F 事實、§G 圖片、§H 併發安全、§I frontmatter、§J 邊界、§K 回報**。§D 與 §E-1 是舊制，不用讀。
2. `docs/CONTENT-SPEC.md` 全文。
3. `content/<縣市 id>/<母本檔名>.md` 市級母本全文——你這頁是它的**深入探討**（規則見 §1）。
4. `docs/<縣市 id>-writing-plan.md`（城市寫作計畫）的 §1、§1-A、§2-A、§2-B 本區那一列、§3 本批列、§4 全節（尤其 §4-A 循序、§4-B 與本批相關的各條、§4-C）、§5、§7、§8、§9；再 `grep -n '<區名>' docs/<縣市 id>-writing-plan.md` 全部掃過（**節界一律 `grep -n '^## \|^### '` 定位，不憑行號**）。⚠ **計畫對本區若干句話已被 prep 實查改寫（見紅隊報告），以紅隊報告為準，並在回報指出**。
5. `docs/HANDOFF-towns-expansion.md` 中該市對應節（<節名>）。
6. **紅隊報告**：`<紅隊報告路徑>`（本檔與區段派工單引用的 R 編號都在那裡）。
7. 區段派工單：`<W>/briefs/<區段派工單檔名>`（本頁主軸、硬紀律、多來源互斥表、文資逐筆、說書稿禁則、可抄段落、鄰頁對照段、驗收本頁專屬）。
8. **體例標竿＝已上線的〈<標竿頁名>〉`content/<標竿頁路徑>`**：只取**結構與資料密度**（章節配置、每段事實密度、資料時點標法、並陳寫法、frontmatter 與 sources 寫法、說書稿四欄填法）。**不取段末句節奏**（§3 第 1 點，全頁 ≤2 句是硬限制），**不取它的任何事實**。本市已上線各頁可看它們的 frontmatter 與 `stats` 欄寫法，**只取格式，不取事實，不搬用它們的圖**。
9. <同名先例頁與用途>。
10. **結構範本（prep／主對話對照用，寫作端不必讀、讀了也不取其事實）**：`~/MyWork/taiwan-geo-db/docs/batch-templates/district-{common,writer,check}.md`（本檔由此範本填成）。

### Z-2　手抓備援（0-A 的 geo_collect／site_xref 失敗或標 cached 時）
人口 CSV、表六 xls、BOCH 13 類表、區公所頁一律照限制④的規格抓（`curl -sL --compressed -m 40`，失敗重試 1 次；BOCH 不偽裝 UA）；內容、篩法、要核的欄位照 5-A、5-B、§3-A、§9 全文。人口加總範例（原 5-A）：
  ```python
  import csv
  rows = list(csv.reader(open('pop.csv', encoding='utf-8-sig')))
  h = rows[0]; ix = {n: i for i, n in enumerate(h)}   # 欄名以表頭為準
  # 照上段欄位結構，每區加總；全市＝各區相加
  ```

### Z-3　事實機械閘三段式（page_gate 的 G15 SKIP 或跑不起來時手動跑；原 §6 開頭全文）
## 6. 事實機械閘（收稿必經；計畫 §3-P）
寫完後跑（`<縣市 id>`、`<slug>` 換成本批值）：
```
.venv/bin/python3 scripts/fact_gate.py content/<縣市 id>/<slug>.md > ~/MyWork/_workspace/geo-<城市碼>-b<批號>/<slug>-facts.txt
```
它把 stats 三欄與正文裡**每個年份（含括號年份、民國年、日期）、帶單位的數量詞、機構名**抽出來編號。你寫一份對照表 `~/MyWork/_workspace/geo-<城市碼>-b<批號>/<slug>-factmap.txt`，一行一條：
```
<項目#>  <sources 第幾條（可逗號多條）>  <該來源頁面裡 ≥8 字的逐字引文>
<項目#>  待查證        ← 只有該項目前後 20 字內正文真的寫了「待查證」才收
<項目#>  互指          ← 只有該項目前後 20 字內正文真的指向〈○○〉頁才收
```
然後跑：
```
.venv/bin/python3 scripts/fact_gate.py content/<縣市 id>/<slug>.md --map ~/MyWork/_workspace/geo-<城市碼>-b<批號>/<slug>-factmap.txt --fetch
```
**必須印出「✓ 機械閘通過」才准回報**。規則：
（手動跑時，**必須印出「✓ 機械閘通過」才准回報**。）

## <district-writer>
腳本沒問題就不必讀本附錄。下列是原本文被腳本取代的手動說法；**用到哪一節，就在回報寫「哪一項走了手動、為什麼」**。

### Z-1　原「讀檔」要求（讀本失敗時照〈district-common〉Z-1 直接開原檔讀）
本檔沒有獨立的讀檔清單；規格主體在共同段，其 §0 的原十項清單見〈district-common〉Z-1。教訓條目讀 `docs/LESSONS-towns.md` 中關卡標「寫作」的全部條目，逐條執行（有「M 項」的做成 M 項）。

### Z-2　被取代的手動說法（geo_collect／site_xref 失敗或標 cached 時，仍照這些原句手動做）
- §E 原句：面積／人口／名次（prep 實測，你自己跑 N 區重排）：N 區人口、戶數、表六面積、密度、里、鄰、全市加總與各項名次，全部自己用人口 CSV 與表六 xls 重排（手抓與加總範例見〈district-common〉Z-2）。
- §E-2 原句：撞名實查（逐行判；同共同段撞名節，開工時重跑以你的結果為準）；命中以句子 `grep -n` 為準（`grep -rc` 看分布，再逐檔 `grep -n`）。
- §D 原句：文資逐筆（distName 篩；你自己重算，以當天數字為準）：13 類表自己 `curl` 下載、按 distName 與 addresses 雙篩（做法見〈district-common〉Z-2）。

## <district-check>
腳本沒問題就不必讀本附錄。**用到哪一節，就在報告寫「哪一項走了手動、為什麼」**；BOCH 用到 prep 副本時，該項一律寫「未獨立覆核」。

### Z-1　原「先讀」第 4 項的計畫範圍（讀本失敗時照此直接開原檔讀）
`<城市寫作計畫路徑>`——只讀：§1、§1-A、§2-A、§2-B 本區列、§3、§4-B 所有提到本區的條目、§4-C、§7、§8-2；LESSONS 讀 `docs/LESSONS-towns.md` 中關卡標「查核」的全部條目。

### Z-2　被取代的手動做法（腳本 STATUS 不是 OK、標 cached 或跑不起來時照做；指令字串逐字，敘述略有濃縮）
- 項目 A 原指令：`.venv/bin/python3 scripts/fact_gate.py content/<縣市 id>/<slug>.md --map ~/MyWork/_workspace/geo-<城市碼>-b<批號>/<slug>-factmap.txt --fetch`，貼結果那一行（要見「✓ 機械閘通過」）。
- M-頁名①原指令：`grep -o '〈[^〉]*〉' content/<縣市 id>/<slug>.md | sort -u > ~/MyWork/_workspace/geo-<城市碼>-b<批號>/acc-<slug>-names.txt`。
- M-撞名原指令：`grep -rn '<slug>\|<區名>' content/ scripts/hero-prompts.yaml scripts/search-golden.json site/data/search-index.json site/data/pages-index.json`，逐行判。
- BOCH／人口／表六／區公所頁：照限制③④的規格自己 `curl`（`curl -sL --compressed -m 40`，失敗重試 1 次；BOCH 不偽裝 UA；13 類表 `https://data.boch.gov.tw/opendata/v2/assetsCase/{1.1,…,6.1}.json`，distName 與 addresses 兩種篩法都算、列出差集），人口與面積用寫作共同段「人口與面積」節的腳本（檔名 `acc-<slug>-pop.py`）。

## <accept-common>
腳本沒問題就不必讀本附錄。**用到哪一節，就在報告寫「哪一項走了手動、為什麼」**。

### Z-1　原「先讀」第 4 項的計畫範圍（讀本失敗時照此直接開原檔讀）
`<城市寫作計畫路徑>` §1、§1-A、§2-A、§2-B 本批區那一列、§3 本批列、§4-B 本批總論條、§4-C、§7、§8-2；LESSONS 讀 `docs/LESSONS-towns.md` 中關卡標「fresh」的每一條。

### Z-2　手抓備援（geo_collect 的 STATUS 不是 OK、標 cached 或跑不起來時照做；規格在限制④與〈通則〉）
BOCH 13 類表、人口 CSV、表六 xls、區公所頁一律照限制④自己 `curl -sL --compressed -m 40`（失敗重試 1 次；BOCH 不偽裝 UA；大表 `1.2`、`6.1` 用 `curl -m 200`，內文比對前 NFKC 正規化）；distName 與地址兩種篩法都算並列出差集；人口與面積用寫作共同段「人口與面積」節的腳本（檔名 `acc-<slug>-pop.py`）當天自己重排名次。BOCH 副本只能標「未獨立覆核」。

## <chain-common>
腳本沒問題就不必讀本附錄。**用到哪一節，就在回報寫「哪一項走了手動、為什麼」**。

### Z-1　原讀法（讀本失敗時照此）
`docs/LESSONS-towns.md` 中關卡標「機械鏈」的全部條目，逐條執行（有「M 項」的做成 M 項）；計畫 §3、§4-B（本批相關條目）、§4-C、§6 與 `docs/HANDOFF-towns-expansion.md` 該市節（`grep -n '^## \|^### '` 定位節界，不憑行號）直接開原檔讀。

## <final-acceptance>
腳本沒問題就不必讀本附錄。**用到哪一節，就在報告寫「哪一項走了手動、為什麼」**。

### Z-1　原 LESSONS 讀法（讀本失敗時照此）
`docs/LESSONS-towns.md` 中關卡標「最後驗收」的全部條目，逐條執行（有「M 項」的做成 M 項）；標「fresh」的條目也一併列入逐條表。

### Z-2　手抓備援（geo_collect 的 STATUS 不是 OK、標 cached 或跑不起來時照做；規格在限制④）
BOCH 13 類表、人口 CSV、表六 xls、區公所頁一律照限制④自己 `curl -sL --compressed -m 40`（失敗重試 1 次；BOCH 不偽裝 UA；大表 `1.2`、`6.1` 用 `curl -m 200`，內文比對前 NFKC 正規化）；distName 與地址兩種篩法都算並列出差集；人口與面積用寫作共同段「人口與面積」節的腳本當天自己重排名次。BOCH 副本只能標「未獨立覆核」。
