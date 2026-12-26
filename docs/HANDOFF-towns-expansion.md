# 鄉鎮頁擴充——交接與續做檢查點（SSOT）

> 2026-07-27 立。這條線會分很多批、跨很多 session 做完，**中途一定會斷**
> （usage limit、關視窗、換機器）。這份檔存在的唯一目的，是讓「斷掉之後接回來」
> 花 5 分鐘而不是重來一次。
>
> **續做的人（包含未來的我）進來第一件事，是跑狀態盤點，不是讀這份檔的進度表。**

```bash
cd ~/MyWork/taiwan-geo-db
.venv/bin/python3 scripts/towns_status.py            # 做到哪了、還剩什麼、卡在哪一步
.venv/bin/python3 scripts/towns_status.py new-taipei # 只看新北
```

它同時是**規格閘門**，不只是進度表。這些原本要派一支 agent 用讀的才量得出來，現在是腳本的事：
正文字數、`教學特點` 佔比（低於 1/3 直接判未完成）、`定位速覽` 字數、圖片張數上下限與
授權三欄齊不齊、AI 腔句式掃描、hero 旗標。加 `--check-images` 會再逐張連出去驗 URL。

⚠️ **AI 腔掃描只抓句式，不是文風的全部**。它抓不到「機械對仗排比」「每段收一句金句」
這類要讀才看得出來的問題，也抓不到尾綴否定的變形。過了不代表文風沒問題——
它是篩子不是閘門。第一批仍然需要一支 fresh-context agent 讀過才抓得完整。

進度的**唯一事實來源是磁碟**（母本在不在、字數、圖片授權欄位、頁面產出、hero），
不是任何人的記憶，也不是這份檔案裡寫的數字。這份檔只放**規則與決策**。

---

## 0-NT. 南投批（13 鄉鎮市）

- **計畫**＝`docs/nantou-writing-plan.md`（David 2026-12-07 點名南投，說「只做一批、前面的坑要避開、做到底」；主軸 §2、排批 §3＝2 session／7 批：6 批×2＋批 4 信義單鄉、口徑 §4、`towns:` 13 條 §6〔已貼入 `nantou.md`〕、人口面積 §7＝人口鎖戶政司 m0s8 115 年 10 月、面積表六 114 年底）。事實底稿＝`~/MyWork/_workspace/geo-nt-plan/research.md`。排序草稿＝`docs/nantou-ordering-draft.md`（紀錄；與計畫不同處以計畫為準）。
- **流程**＝`docs/BATCH-RUNBOOK.md` 手動步驟 0–14（批 1 也派 prep；不對進行中的批跑 `run_batch.py --batch`）；派工單從 `docs/batch-templates/` 填空，教訓只在 `docs/LESSONS-towns.md`（原住民族題材 L77–L83 幾乎每頁適用）。城市碼＝`nt`、縣市 id＝`nantou`；派工單夾＝`~/MyWork/_workspace/geo-nt-briefs/b<N>/`、工作夾＝`~/MyWork/_workspace/geo-nt-b<N>/`、紅隊報告＝`~/MyWork/_workspace/geo-kh-reviews/nantou-redteam-b<N>-<slug>-<日期>.md`。
- **接力**：**暫停**（David 2026-12-07「只做一批」）——批 1（集集・竹山）上線 verify 全綠後不開新 session，只回報；David 再說「**南投區下一批**」才接批 2。
- **在製品保護**：每批開跑前把兩頁 md＋html 寫進 `.git/info/exclude`，commit 前才移除（同 §0-TY）。
- **南投特有坑**：①公所站多數 WAF 403（集集、竹山、南投市、中寮、魚池、水里；名間子頁；國姓 SSL 失敗）——不偽裝 UA、不繞、不加 -k，標「無法覆核」，**批 1 兩頁不准寫「公所記」**，鎮史改用縣府、BOCH、臺電、總統府等一手（計畫 §1）；②人口源 m0s8 是 **xls**（底稿 12-07 實測 `run_pop` 只吃 CSV、pop 項 PARTIAL；腳本當日有未 commit 的 xls 支援，以 `geo_collect.py` 檔頭為準），寫作端可用 xlrd 直讀；③南投市檔名 `nantou-city.md`、**id `nantou-nantou`**；④`nantou-sources.yaml` 國姓鍵 `guoshing` 與 slug `guoxing` 不一致（批 7 前改）。

### 進度斷點（磁碟才是事實來源，這裡只放指標）

- 2026-12-07：**批 1 集集鎮、竹山鎮 commit＝2/13**（主對話手動流程，機械鏈 2026-12-08 跑完；上線後轄區列計數 `tn-count">2 / 13</span>`，`towns_status.py nantou` 印「總計：2／13 個鄉鎮頁完成」；頁＋hero 同一 commit）。集集鎮：字數 5,069／教學 36.8%／圖 8／源 20／fact_gate ✓ 97 條全部指得到（--fetch 命中 66、無法取得 31＝「?」，逐條人工對一手）／查核 Sonnet 高0中3低10／fresh 驗收 GO（高0中0低3）／手填標題 11 條（xls、ODRP014、BOCH 文件、kmweb PDF；臺電標題改為頁面實名）；竹山鎮：字數 4,984／教學 36.6%／圖 6／源 18／fact_gate ✓ 62 條全部指得到（命中 40、無法取得 22＝「?」，逐條人工核）／查核 Sonnet 高0中1低8／fresh 驗收 GO（高0中1低1）；hero 兩張 quality low（集集重生 1 次，v1 畫出紅屋頂村落與「no buildings」不符，舊版存 `<W>/chain-nantou-jiji-hero-v1.webp`；竹山生成 1 次未重生、含 `no tribal buildings, no totems, no ethnic costumes`）；golden：「地震」既有頁順序不變、新頁 nantou-jiji、nantou-zhushan 進榜，以 `--new` 寫入 23 組、`test-search.js` 全綠；check-images 兩區 OK；Drive 夾 nantou-jiji `11_nw5T7G4BhnXjMAisgRcbzuR-8KoRm8`、nantou-zhushan `19tswS3U3BZxRFtgGbWUlokU5ebeHmQVE`（gws 回查複製，upload 腳本逐檔同名比對通過）。計畫回填：`docs/nantou-writing-plan.md` §4-B N1／N2／N3 定稿口徑、§1 竹山公所列〔更正〕、§1-A L49 列、§2-B 旁註、§4-C 新增第 8 條與指標、§7 本批實例（紅隊 R3／R4／R6／R9／R10／R11／R13、驗收報告建議回改）。派工單＝`~/MyWork/_workspace/geo-nt-b1/briefs/`；查核＝`<W>/{jiji,zhushan}-check.md`、修正＝`<W>/{jiji,zhushan}-fixes.md`、驗收＝`<W>/{jiji,zhushan}-acceptance.md`、紅隊＝`~/MyWork/_workspace/geo-kh-reviews/nantou-redteam-b1-{jiji,zhushan}-20261207.md`。額度：prep 2 支 Sonnet＋寫作 2 支 Opus（約 25 萬）＋查核 2 支 Sonnet（約 24 萬）＋修正 2 支 Sonnet（約 20 萬）＋fresh 1 支 Sonnet（約 17 萬），不含機械鏈、最後驗收與主對話。
- 2026-12-08：**批 1 上線**（push-and-watch RESULT=success run=47892655597；verify_live_images 兩頁 16 張 0 錯、check-images 全空）。最後驗收 Opus：兩頁 GO（集集 低1；竹山 中1＝圖 5 紫南宮群眾照有人臉幼童→換 `File:紫南宮巅.jpg` 屋脊交趾陶，Drive files update；禁則欄碑名貶稱不重現；計畫 L192 R13 不成立〔1981 是南投鎮改制為市〕、N3 轉引改回）。上線後字數：集集 5,094／竹山 5,033。驗收＝`<W>/final-acceptance.md`、定點修＝`<W>/final-fixes.md`；LESSONS 改寫 12 條、新增 L91–L93；固定層工具欠帳 12 項待人裁＝`<W>/template-proposals.md`。批 2 起可抄的本批口徑（N1／N2／N3 適用哪些區、信義地號欄要自跑、信義仁愛沿用 L77–L83 且禁則欄不列貶義原文）＝`<W>/final-acceptance.md` C 節①⑥；§1-A 母本不準 L49、earthquake L12／L114 已記計畫 §4-C 第 8 條。**接力暫停**：下一批（批 2）等 David 說「南投區下一批」才開。
- 2026-12-10：**批 2 埔里鎮、南投市 commit＝4/13**（機械鏈 2026-12-11 跑完；轄區列計數 `tn-count">4 / 13</span>`，`towns_status.py nantou` 印「總計：4／13 個鄉鎮頁完成」；頁＋hero 同一 commit，南投市頁 id `nantou-nantou`、slug `nantou-city`）。埔里鎮：字數 4,921／教學 36.6%／圖 6／源 20／fact_gate ✓ 85 條全部指得到（--fetch 命中 60、無法取得 10）／查核 Sonnet 高0中7低9／fresh 驗收 GO（高0中1低7）；南投市：字數 4,903／教學 36.6%／圖 7／源 10／fact_gate ✓ 78 條全部指得到（命中 46、「?」32＝xls／PDF，逐條人工核）／查核 Sonnet 高0中3低12／fresh 驗收 GO（高0中1低7）；hero 兩張 quality low 各生成 1 次未重生（埔里只有盆地、山、溪，含 `no tribal buildings, no totems, no ethnic costumes`；南投市只有山麓與溪、含 `no archway, no paifang`，正文無族群詞故無族群排除詞；兩張皆未套台地詞）；golden：「颱風」新頁 nantou-nantou、「地震」新頁 nantou-puli 進榜，既有頁順序不變（但 hualien-fenglin〔颱風〕、nantou〔地震〕被擠出榜尾，最後驗收 L66 補記），以 `--new` 寫入 23 組、`test-search.js` 全綠；check-images 兩區 images_bad 0、images_unverified 0（逐張驗約 18 分，Commons 共用鎖限流）；已上線集集 5 張、竹山 4 張 429 未驗者以 `curl -sI` 間隔 6 秒重驗全 200；手填標題 6 條（5 份 BOCH 附件 PDF＋茄苳坑排水幹線報告 PDF）＋自動 3 條；Drive 夾 nantou-puli `1cnBrRI0T-3qt_bmTlcGQb0TFZlzHsx1N`、nantou-nantou `15DYcp_sByxWDoAp7lIZvLJGklZSOvSea`（gws 回查複製，upload 腳本逐檔比對通過）。計畫回填：`docs/nantou-writing-plan.md` §4-B N4／N5 定稿抄句（含下游限定語與【上線時回填】逐項結果）與 N1 補行、§4-A 指標、§2-A N5 列與 §2-B 南投市列旁註、§4-C 新增第 9–13 條與第 3、4 條後指標、§7 本批實例、§8-2 第 6 條旁註（紅隊 埔里 R13–R17、南投市 R1、R4、R5、R7、R8 與兩份驗收報告「計畫建議回改」；南投市 R7 頁面無對應句、不回填；§1／§2 其他〔更正〕標記原已齊、未再動）。派工單＝`~/MyWork/_workspace/geo-nt-b2/briefs/`；查核＝`<W>/{puli,nantou-city}-check.md`、修正＝`-fixes.md`、驗收＝`-acceptance.md`、紅隊＝`~/MyWork/_workspace/geo-kh-reviews/nantou-redteam-b2-{puli,nantou-city}-20261210.md`。額度：prep-common 填單 Sonnet 8.7 萬＋prep 2 支 Sonnet（5.7＋11.4 萬）＋寫作 2 支 Opus（7.1＋7.6 萬）＋查核 2 支 Sonnet（8.5＋12.6 萬）＋修正 2 支 Sonnet（13.6＋15.1 萬）＋批級三單 Sonnet 16.5 萬＋fresh 1 支 Sonnet 7.6 萬＋機械鏈 Sonnet 11.3 萬≈126 萬，不含最後驗收與主對話。
- 2026-12-11：**批 2 上線**（push-and-watch RESULT=success run=48611034215；verify_live_images 本批兩頁 0 錯〔全站 29 張既有「大小不符」漂移非本批〕、check-images 兩區 images_bad 空；兩頁＋兩 hero live 200、nantou.html `4 / 13`）。最後驗收 Opus：兩頁 GO（埔里 中2低4、南投市 中1低4、批級低1）；主對話定點修 commit 398264e（總論句去「本頁」、明新書院 1875 與縣府 1884 並陳、人口面積標法一致、HANDOFF 補 golden 擠出），上線後字數：埔里 5,006（硬線內）／南投市 4,901。驗收＝`~/MyWork/_workspace/geo-nt-b2/final-acceptance.md`、定點修＝`<W>/final-fixes.md`、`<W>/fresh-fixes.md`。**LESSONS 已併（新增 L94–L96；改寫 L06／L10／L16／L48／L51／L57／L63／L64／L66／L75／L83，49,989 B）**。工具：site_xref 加 `--id`、brief_lint 接受連字號 slug；欠帳＝`docs/batch-templates/accept-common.md` id 欄仍是字面 `<縣市id>-<slug>`（南投市要人工加註）。**未覆核**：ris.gov.tw 12-10～12-11 全日 503，兩頁人口、面積、名次為副本值、頁面標「待覆核」，端點恢復後覆核（R17）。最後驗收額度：Opus 11.7 萬＋LESSONS Sonnet 12 萬。**接力暫停**：批 3（魚池・草屯）等 David 說「南投區下一批」或「台灣地理下一批」才開。
- 2026-12-25：**批 3 魚池鄉、草屯鎮 commit＝6/13**（轄區列計數 `tn-count">6 / 13</span>`，`towns_status.py nantou` 印「總計：6／13 個鄉鎮頁完成」；頁＋hero 同一 commit；**David 當晚指示先存檔、與批 4 信義鄉一起 push**）。魚池鄉：字數 4,883／教學 35.2%／圖 6／源 24／fact_gate ✓ 77 條全部指得到（--fetch 命中 54、無法取得 23＝xls／PDF，逐條人工核）／查核 Sonnet 高1中5低9／fresh 驗收 GO（高0中0低2）；草屯鎮：字數 4,849／教學 35.5%／圖 9／源 20／fact_gate ✓ 90 條全部指得到（命中 72、「?」18，逐條人工核）／查核 Sonnet 高0中5低5／fresh 驗收 GO（0）；hero 兩張 quality low 各生成 1 次未重生（魚池＝湖、環湖丘陵與山、盆地田野；草屯＝烏溪河床、河岸平地、尖峰深溝；兩張都含 `no tribal buildings, no totems, no ethnic costumes`，未套台地詞）；golden：「原住民」新頁 nantou-yuchi 進榜（hsinchu-county 擠出榜尾），既有頁順序不變，以 `--new` 寫入 23 組、`test-search.js` 全綠；check-images 兩區 images_bad 空（全縣 21 張遇 Wikimedia 429 未驗；本批 15 張在機械鏈步驟 3 已逐張下載成功）；手填標題 6 條（ODRP014 兩條、PDF 三份、水利署電子報改寫實名）；Drive 夾 nantou-yuchi `1F7XMqb3I3lnTXgBlKQ_epjxCesBROrii`、nantou-caotun `1YSBk_E9qz4qNU-HHj7XaTct08TkSuedT`（gws 回查 name／trashed／parents 相符）。計畫回填：`docs/nantou-writing-plan.md` §4-B N6–N9 定稿抄句、N1 補兩鄉鎮 921、N12 補魚池紅茶、§2-A／§2-B 旁註、§4-C 新增第 14–16 條、§7 本批實例。**R17 已結清**：ris.gov.tw 三端點 2026-12-25 恢復，批 2 兩頁（埔里、南投市）人口、面積、名次覆核相符，「待覆核」標記已拿掉（commit 69284aa）。派工單＝`~/MyWork/_workspace/geo-nt-b3/briefs/`；查核＝`<W>/{yuchi,caotun}-check.md`、修正＝`-fixes.md`、驗收＝`-acceptance.md`、紅隊＝`~/MyWork/_workspace/geo-kh-reviews/nantou-redteam-b3-{yuchi,caotun}-20261225.md`。額度：寫作 2 支 Opus 約 28 萬＋查核 2 支與批級三單共 35 萬＋修正 2 支 24 萬＋fresh 1 支 8 萬＋計畫回填 1 支 15 萬≈110 萬，不含 prep、最後驗收與主對話。
- 2026-12-26：**批 4 信義鄉 commit＝7/13**（轄區列計數 `tn-count">7 / 13</span>`，`towns_status.py nantou` 印「總計：7／13 個鄉鎮頁完成」；頁＋hero 同一 commit；**與批 3 一起 push**，David 12-25 晚指示）。字數 4,881／教學 35.03%／圖 6／源 30／fact_gate ✓ 47 條全部指得到（--fetch 命中 30、無法取得 17＝xls／PDF，寫手與查核逐條人工核）／查核 Sonnet 高5中2低4（全修）／fresh 驗收 GO（高0中1低5；中 1、低 3 已修，低 2 因字數與教學比餘裕不足不改）；hero quality low 生成 1 次未重生（高山、兩側山林、礫石河谷；含 `no tribal buildings, no totems, no ethnic costumes`，未套台地詞）；golden：「玉山」「國家公園」新頁 nantou-xinyi 進榜（各擠出榜尾 1 頁），既有頁順序不變，以 `--new` 寫入 23 組、`test-search.js` 全綠；check-images 信義 images_bad 空、unverified 空；手填標題 4 條（ODRP014、《河川之美》PDF、核定部落公告 PDF、氣象署 etour 補景點名）。Drive 夾 nantou-xinyi `19tcjp7xFKqrC_y6hA0HRWYm81JwbukQF`（gws 回查 name／trashed／parents 相符）。機械鏈修 1 個錯：`chain_run.py` 併標題時只比網址開頭，會用 …/AncientRoad 蓋掉卓溪頁的 …/AncientRoad1；改成整條相符並加自測，遺失條目已補回。計畫回填：`docs/nantou-writing-plan.md` §4-B N10 定稿與可抄段、N1 補信義 921、R11–R18、§4-C 新增第 17、18 條、§7 本批實例。派工單＝`~/MyWork/_workspace/geo-nt-b4/briefs/`（有就地手改，勿重跑 fill_brief）；查核＝`<W>/xinyi-check.md`、修正＝`xinyi-fixes.md`、驗收＝`xinyi-accept.md`、紅隊＝`~/MyWork/_workspace/geo-kh-reviews/nantou-redteam-b4-xinyi-20261225.md`。額度：寫作與 LESSONS 併檔 2 支 21 萬＋查核與批級三單 2 支 28 萬＋fresh 1 支 14 萬＋計畫回填 1 支 13 萬≈76 萬，不含 prep、最後驗收與主對話。
- 2026-12-26：**批 3（魚池・草屯）＋批 4（信義）一起上線**（push-and-watch RESULT=success run=51825458999；三頁＋三 hero live 200 且與本機逐位元組相同、nantou.html `7 / 13`；verify_live_images 本批三頁 0 錯〔全站其他頁既有「大小不符」漂移非本批〕；check-images：信義 6 張、魚池 6 張、草屯 9 張全 200；批 2 埔里、南投市兩頁的人口覆核版一併上線）。最後驗收 Opus：批 3 GO（高0中0低3）、批 4 GO（高0中0低1），已定點修（`~/MyWork/_workspace/geo-nt-b3/final-fixes.md`、`geo-nt-b4/final-fixes.md`）。LESSONS 已併：批 3 新增 L97–L99、刪併 L84／L93／L95／L96；批 4 11 條全併舊條（現 49,986 B，**下一批併檔前先騰位**）。**改信義頁要注意**：教學比 35.03%，教學以外的段落再加約 3 字就低於 35%，要加字先刪字。〔2026-12-26 David 裁「日月潭舊寫法一起改」：母本 `nantou.md` 與 `themes/springs.md` 已修，計畫 §4-C 第 14、15 條〕待 David 裁：母本 L114 族群句（第 18 條）、卓溪頁 L115 拼寫（第 17 條）要不要定點修。**接力暫停**（David 2026-12-25「今天晚上再多做一區」）：不開新 session；David 再說「南投區下一批」才接批 5（仁愛・中寮；仁愛引計畫 §4-B N10 可抄段，核定部落公告列 24 部落）。
- 2026-12-26：**批 5 仁愛鄉、中寮鄉 commit＝9/13**（轄區列計數 `tn-count">9 / 13</span>`，`towns_status.py nantou` 印「總計：9／13 個鄉鎮頁完成」；頁＋hero 同一 commit；David 12-26「台灣地理再完成兩區，然後部署上線」）。仁愛鄉（N11 總論頁，prep 判單頁吃得下、未拆）：字數 4,900／教學 35.6%／圖 7／源 25／page_gate PASS（fact_gate 81 條，xls／PDF 逐條人工核）／查核 Sonnet 高1中3低5／fresh 驗收 NO-GO（高1低2：主對話修正輪自己加的「中原三社」句缺年份與水壩，會被讀成事件後同一次遷居）→已改成帶民國 25 年萬大水壩；中寮鄉：字數 4,834／教學 35.5%／圖 6／源 22／查核 Sonnet 高0中3低3／fresh 驗收 GO（中1低1，已修）；**fact_gate #53 人工判成立**（永平街決議，國土管理署 `900703.doc` 對自動抓取回擋頁，閘把空正文存成快取判 ✗；prep 當日原檔 `<W>/tmp-prep-zhongliao/nlma900703.txt2` 第 82 行逐字相符；工具欠帳：空正文應視為抓不到、`.doc` 應列二進位）。圖：中寮集集大山照拍攝點在鹿谷→換龍鳳瀑布；永平街照車牌與代書姓名電話可讀→拿掉。hero 兩張**本次改用 Codex 內建生圖、沒走 API**（David 12-26 只限這一次，腳本預設不變），各生成 1 次未重生（仁愛＝高山草坡、針葉林、深溪谷；中寮＝淺山、兩道溪谷、龍眼樹；裁邊後轉 1200×800 webp 先落位，機械鏈就不會呼叫 gen_hero_images；都含 `no tribal buildings, no totems, no ethnic costumes`，未套台地詞）。golden：「九份」新頁 nantou-zhongliao 進榜（內文有九份二山），既有頁順序不變，以 `--new` 寫入 23 組、`test-search.js` 全綠。手填標題 8 條（ODRP014 兩條、PDF 五份、DOC 一份），另把仁愛公所五頁（站方每頁同名）與四個只寫短名的標題補上機關或村名。Drive 夾 nantou-renai `1bK1cSSG8xNA7KHijPl7HfNDnnhNI-Jea`、nantou-zhongliao `17D8mufkwzI-oynYtmOpc2V4R1meBxoNY`（gws 回查 name／trashed／parents 相符）。計畫回填：`docs/nantou-writing-plan.md` §4-B N11 定稿與可抄段、N1 補兩鄉 921 與「死亡率最高」縣域限定、§2-A／§2-B／§3 旁註、§4-C 新增第 19–22 條、§7 本批實例。派工單＝`~/MyWork/_workspace/geo-nt-b5/briefs/`（有就地手改，勿重跑 fill_brief district）；查核＝`<W>/{renai,zhongliao}-check.md`、修正＝`-fixes.md`、驗收＝`-accept.md`、紅隊＝`~/MyWork/_workspace/geo-kh-reviews/nantou-redteam-b5-{renai,zhongliao}-20261226.md`。額度：prep 3 支 Sonnet 35 萬＋寫作 2 支 Opus 23 萬＋查核與批級三單 3 支 29 萬＋fresh 與計畫回填 2 支 16 萬≈103 萬，不含最後驗收與主對話。

## 0-TY. 桃園批（13 區）

- **計畫**＝`docs/taoyuan-writing-plan.md`（David 2026-11-28 點名桃園、說「升格成正式計畫，開跑」；主軸 §2、排批 §3＝2 session／7 批：6 批×2 區＋批 4 復興單區、口徑 §4、`towns:` 13 條 §6〔已貼入 `taoyuan.md`〕、人口面積 §7＝人口鎖民政局 115 年 10 月、面積表六 114 年底）。事實底稿＝`~/MyWork/_workspace/geo-ty-plan/research.md`。排序草稿＝`docs/taoyuan-ordering-draft.md`（紀錄）。
- **流程（批 5 起，2026-12-03 架構收斂）**＝`docs/BATCH-RUNBOOK.md`（不分縣市的 14 步；派工單從 `docs/batch-templates/` 填空，**不再改寫上一批派工單**；教訓只在 `docs/LESSONS-towns.md`，每批收官併一次）。城市碼＝`ty`（工作夾與派工單檔名用）、縣市 id＝`taoyuan`（`content/taoyuan/`、`towns_status.py taoyuan`、頁面 id 前綴、紅隊檔名、`docs/taoyuan-writing-plan.md` 用）；派工單夾＝`~/MyWork/_workspace/geo-ty-briefs/b<N>/`、工作夾＝`~/MyWork/_workspace/geo-ty-b<N>/`、紅隊報告＝`~/MyWork/_workspace/geo-kh-reviews/taoyuan-redteam-b<N>-<slug>-<日期>.md`。〔批 1–4 歷史出處：照 `~/MyWork/_workspace/geo-tc-briefs/b1/README.md` 的 14 步＋步驟 A 改寫上一批四份批級派工單、步驟 B prep；批 1 也派 prep。〕
- **接力**：一批上線 verify 全綠後，在 cmux 開新空白 session 送「**桃園區下一批**」（同 2026-11-27 臺中規則）；批 7 收官後沒有下一批→寫下一縣市排序草稿交 David 裁。
- **在製品保護**：每批開跑前把兩區 md＋html 寫進 `.git/info/exclude`，commit 前才移除（同 §0-TC 紅隊 H1）。
- **桃園特有坑**：區公所 13 區一律 `curl -sL --compressed -m 40`（LESSONS L61）；桃園區網域 `www.tao.tycg.gov.tw`；桃園區檔名 `taoyuan-district.md`、id `taoyuan-taoyuan`；人口檔是 CSV（男女兩列相加）不是 xlsx。

### 進度斷點（磁碟才是事實來源，這裡只放指標）

- 2026-11-28：計畫寫成、`towns:` 貼入；批 1（桃園區・大溪）開跑。批 1 prep 兩支完成（紅隊報告 `geo-kh-reviews/taoyuan-redteam-b1-{taoyuan-district,daxi}-20261128.md`）；R 清單【寫作前改】已回改計畫（桃園大圳 1923 一手查無＝〈三峽區〉欠帳成立；桃園區實有區公所地方史頁 n=6270／6271／6272／6274）。
- 2026-11-28：**批 1 桃園區 commit＝1/13**（頁＋hero 同一 commit；4,870 字／教學 35.4%／圖 7／源 18；`fact_gate --fetch`「✓ 101 條全部指得到；命中 92、無法取得 9」〔9＝表六 xls 二進位等，查核端人工驗〕；查核 Sonnet **高 1／中 2／低 11**〔高 1 L92 開墾者薛啟隆／薛啟盛／薛奇龍、中 1 件數句缺時點、中 2 景福宮文資局內部 1810／1813——皆已修〕；fresh 驗收 Sonnet 首輪 **NO-GO**〔高 1＝L94 廳名年代〕→ 主對話改 L94 並陳兩頁寫法後定點複驗 GO（L94 廳名兩頁年代並陳，Sonnet 33k））；golden 未動既有排序，新頁進榜只影響「頭城」一組（大溪）；`--check-images` 兩區 13 張全過；hero `taoyuan-taoyuan` 一次生成、未重生（圖上有 prompt 沒寫的大片農田、遠處小橋、水閘橋式結構，樓房偏疏散，交最後驗收判）；Drive 新夾 `taoyuan-taoyuan`（ID `19TIazBdVhFaf_IvkkhbUmR8eIyMP82R5`，腳本回報「直接授權（writer）」）；手填標題 5 條〔桃園市人口 CSV、景福宮／忠烈祠／無線受信所三份公告 PDF、國教院〈大嵙崁事件〉PDF〕，其餘 sources 自動抓到頁名）。
- 2026-11-28：**批 1 大溪 commit＝2/13**（上線後轄區列「2 / 13」，`towns_status.py taoyuan` 印「總計：2／13 個鄉鎮頁完成」；頁＋hero 同一 commit；4,859 字／教學 35.9%／圖 6／源 26；`fact_gate --fetch`「✓ 69 條全部指得到；命中 66、無法取得 3」〔3＝表六 xls 與另一條 tycg 站，人工驗〕；查核 Sonnet **高 0／中 2／低 11**〔中 1 桃園大圳 1928 主語、中 2 L116 越層句——皆已修〕；fresh 驗收 Sonnet **一次 GO**（高 0）；golden「頭城」新頁進榜（大溪）、其餘 22 組零改變，已 `--write`（23 組）；`--check-images` 6 張全過；hero `taoyuan-daxi` **重生 1 次**（首版台地與河階邊緣露裸土壁、與「gently grassy」不符，舊版存 `~/MyWork/_workspace/geo-ty-b1/chain-daxi-hero-v1.webp`；重生版河階合格，西側台地邊坡仍偏陡，標「仍不符」交最後驗收判）；Drive 新夾 `taoyuan-daxi`（ID `1e6KU1OARKNArjhbEDI4_YAFtnJvDgQv1`，「直接授權（writer）」）；手填標題含上列共用 5 條。
  **批 1 搜尋排序變動（交主對話判，機械鏈未自行判定）**：「桃園」前 5 由 taoyuan、theme-soil… 變為 taoyuan-taoyuan、**taoyuan（市級頁由第 1 退第 2）**、taoyuan-daxi、theme-soil、theme-landforms；「大溪」taoyuan-daxi 進第 1、**taoyuan 由第 1 退第 2**；「龍潭」taoyuan-daxi 插第 3、yilan-jiaoxi 退第 4；「桃園市」taoyuan 仍第 1，**kaohsiung-taoyuan 由第 4 退第 6**（被兩個新頁插到前面）、「桃園」前 10 內不見它；「桃園區」「大溪區」新頁第 1。
  計畫回填：§4-B Y1／Y2／Y3／大嵙崁四條補「2026-11-28 批 1 定稿」口徑（升格 2014-12-25 只掛〈大事記〉、虎頭山僅忠義里、廳名並陳、桃園大圳 1916 興工／1924-05-26 通水／取水口石門／1928 兩義項、1923 一手查無、大嵙崁兩件各一句）；§4-C 第 2 條補「三種結果之一＝第②種」；§7 補桃園區、大溪實例（區公所網域與站別、人口面積名次、BOCH 件數）與驗收建議回改三點。派工單＝`~/MyWork/_workspace/geo-ty-briefs/b1/`；查核＝`_workspace/geo-ty-b1/{taoyuan-district,daxi}-check.md`、驗收＝`{taoyuan-district,daxi}-acceptance.md`、寫作端回報＝`{taoyuan-district,daxi}-writer-report.md`。額度：批級派工單改寫 Sonnet 166k｜prep Sonnet 137k＋151k｜寫作 Opus 218k＋185k｜查核 Sonnet 108k＋103k｜fresh 驗收 Sonnet 123k｜定點複驗 Sonnet 33k｜機械鏈 Sonnet 143k｜Opus 最後驗收 124k。

- 2026-11-28：**批 1 Opus 整批最後驗收＝NO-GO→定點修**（報告 `~/MyWork/_workspace/geo-ty-b1/final-acceptance.md`）：高 1＝大溪 L89、L91、L135 頁名「大溪區公所〈歷史沿革〉」實為〈本所沿革〉（與農水署〈歷史沿革〉撞名），已改、grep 0；低＝桃園區 L85 東門溪／小檜溪主從並陳 6270 原句；計畫 §4-B Y1 升格句標明是轉述、Y3 補 22,000 公頃／甲與 13,875／18,886 兩組並陳。字面替換以 grep 驗，未再派複驗。**已知未修（中）**：大溪 hero 西側台地邊坡偏陡、桃園區 hero 稻田偏多樓房偏疏——兩張皆無岩壁，留用，批 2 起 hero prompt 台地邊坡寫 "long gentle grassy slope, no steep edges"。批 2 派工單要補的 14 型見該報告 C 節。

- 2026-11-28：**批 1 上線＝2/13**：CI run 46106802668 綠；兩頁與兩張 hero live 200、〈桃園市〉轄區列「2 / 13」；`verify_live_images` 2227 張，本批兩頁零問題，其餘只剩既有 29 張「大小不符」漂移（非本批，同 open-item geo-live-local-webp-size-drift）。**下一步＝在新 cmux session 送「桃園區下一批」跑批 2（中壢・蘆竹）**；批 2 prep 先讀 `~/MyWork/_workspace/geo-ty-b1/final-acceptance.md` C 節（派工單要補的 14 型）與兩份紅隊報告。

- 2026-11-28：**批 2 中壢 commit＝3/13**（頁＋hero 同一 commit；4,801 字／教學 35.8%／圖 8／源 26；`fact_gate --fetch`「✓ 88 條全部指得到；命中 64、無法取得 22」〔22＝TCMB、xls、pdf 等，查核端人工驗〕；查核 Sonnet **高 0／中 1／低 4**〔中 1＝L104 桃園廳前導句把三件不同的事稱「三種寫法」；低 4——皆已修〕；fresh 驗收 Sonnet **GO**（高 0／中 0／低 5，L104 前導句與 factmap 表頭已追改）；golden 只有「客家」新頁進榜（taoyuan-zhongli），其餘 22 組零改變，已 `--write`（23 組）；`--check-images` 兩區共 27 張全過；hero `taoyuan-zhongli`（prompt 機械工依母本自擬）**重生 2 次**〔v1 只畫 2 條溪、與 several 不符，舊版存 `~/MyWork/_workspace/geo-ty-b2/chain-zhongli-hero-v1.webp`；v2 五條溪合格但池塘偏多、台地升坡看不出，存 `chain-zhongli-hero-v2.webp`；v3 池塘 3 個、五條溪、市區在兩溪之間合格，「台地向遠處緩升」圖上仍看不出（只見平坦至地平線，無岩壁無陡坡），標「仍不符」交最後驗收判；圖上另有 prompt 沒寫的農舍、紅瓦屋頂、方格農田〕；Drive 新夾 `taoyuan-zhongli`（ID `1VYIsr_wPiZS9pZGfQIkqM-yZNu1eXWYS`，「直接授權（writer）」）；來源標題本頁 0 條手填（sources 全部自動抓到頁名）；`fetch_source_titles.py` 全掃會重寫無關舊條目，已還原、只保留本批兩區 16 條新增（自動 13＋手填 3，手填 3 條見蘆竹條））。
- 2026-11-28：**批 2 蘆竹 commit＝4/13**（上線後轄區列「4 / 13」，`towns_status.py taoyuan` 印「總計：4／13 個鄉鎮頁完成」；頁＋hero 同一 commit；4,913 字／教學 37.2%／圖 6／源 25；`fact_gate --fetch`「✓ 68 條全部指得到；命中 50、無法取得 18」；查核 Sonnet **高 0／中 4／低 7**〔中＝L95 四社引文缺前導句、L115 件數篩法、L101 大華診療所地址欄、L125 天井 1924／現況，皆已修；低 2 五大庄兩份名單未改〕；fresh 驗收 Sonnet **GO**（高 0／中 0／低 2）；golden 同上一組寫入（`--new taoyuan-zhongli taoyuan-luzhu` 兩頁一次列全）；`--check-images` 全過；hero `taoyuan-luzhu`（prompt 自擬）**重生 1 次**〔首版丘陵偏高偏大、佔畫面近半、海岸線偏長，與「約三分之一／短海岸」不符，舊版存 `chain-luzhu-hero-v1.webp`；重生版丘陵縮到右側一角、河曲入海、無機場跑道飛機，丘陵仍略偏高、海岸帶仍略長，標「可接受、偏高」交最後驗收判；圖上另有 prompt 沒寫的沙灘、樹籬、方格農田〕；Drive 新夾 `taoyuan-luzhu`（ID `1Thert2PTV4ZNzUjhdHFODOkAYXoKGho6`，「直接授權（writer）」）；手填標題 3 條〔《續修蘆竹市志》壹土地篇、玖附錄兩份 PDF，與登錄「南崁五福宮五大庄聯合中元普度」的桃園市政府公告 PDF〕，其餘 sources 自動抓到頁名）。
  **批 2 搜尋排序變動（交主對話判，機械鏈未自行判定；變動前→後）**：「中壢」taoyuan、taoyuan-taoyuan、new-taipei-xinzhuang… → **taoyuan-zhongli 新第 1（195）**、taoyuan 退第 2、taoyuan-taoyuan 退第 3；「蘆竹」new-taipei-linkou 第 1 → **taoyuan-luzhu 新第 1（195）**、new-taipei-linkou 退第 2；「南崁」taoyuan-taoyuan 單獨第 1（5）→ taoyuan-luzhu（5）插第 1、taoyuan-taoyuan 退第 2；「桃園」taoyuan-taoyuan、taoyuan、taoyuan-daxi、theme-soil、theme-landforms → taoyuan-taoyuan、taoyuan、taoyuan-zhongli、taoyuan-daxi、taoyuan-luzhu（theme-soil、theme-landforms 被擠出前 5，taoyuan-daxi 由第 3 退第 4）；「路竹」前 5 不變（kaohsiung-luzhu 仍第 1，taoyuan-luzhu 不在前 5）；「luzhu」前後都無結果（搜尋不比拼音）。`search-golden.json` 無這幾個詞的 query，新增與否由主對話決定。
  計畫回填：`docs/taoyuan-writing-plan.md` 的 §4-B Y5（中壢）／Y6（蘆竹）定稿口徑回填由主對話在 commit 前做，機械鏈不改計畫檔。派工單＝`~/MyWork/_workspace/geo-ty-briefs/b2/`；查核＝`_workspace/geo-ty-b2/{zhongli,luzhu}-check.md`、驗收＝`{zhongli,luzhu}-acceptance.md`、更正＝`{zhongli,luzhu}-fixes.md`、寫作端回報＝`{zhongli,luzhu}-writer-report.md`。額度：批級派工單改寫 Sonnet 119k｜prep Sonnet 60k（中壢）＋79k（蘆竹）｜寫作 Opus 181k（中壢）＋134k（蘆竹）｜查核 Sonnet 159k（中壢）＋87k（蘆竹）｜fresh 驗收 Sonnet 164k（一支兩頁）｜機械鏈 Sonnet 94k｜Opus 最後驗收 131k。

- 2026-11-28：**批 2 Opus 整批最後驗收＝NO-GO→定點修**（報告 `~/MyWork/_workspace/geo-ty-b2/final-acceptance.md`；判語「修完不必重派驗收」）：高 2＝①蘆竹南崁地名只寫區公所「相傳」斷崖說、市志頁 42 引文截掉「因而得名」（病根在派工單「不寫其他說法」）——已補成「…南崁社所在地，因而得名」（地名一說）並在〈地名由來〉句末並陳市志「地名來源眾說紛紜」；②計畫 §4-B Y5 定稿⑤把 170／70 的主詞寫成中壢台地面，一手主詞是「本區」（中壢區）——已改，中壢頁同步改回「在講中壢台地面的段落記…本區南端…」。中＝計畫 §4-C 第 10 條〈林口區〉十八坪位與 BOCH 一致、不是欠帳（已更正）；本檔中壢 Drive 夾 ID 少一字元（已更正為 `1VYIsr_wPiZS9pZGfQIkqM-yZNu1eXWYS`，gws 回查 name＝taoyuan-zhongli、trashed＝false）。低＝計畫 L37 區公所一律加 `--compressed`、三處舊口徑加〔批 2 更正〕、63,111 改「市話成功訪問…人」，皆已改。修後：中壢 4,799 字／教學 35.7%（88 條）、蘆竹 4,950 字／36.9%（68 條），fact_gate、重複小標、`test-search.js`（golden 23 組）全過；字面修正以 grep 與閘驗，未再派複驗。hero 兩張留用（中壢看不出遠處升高、蘆竹丘陵偏高海岸偏長，皆判非事實誤導）；搜尋排序變動全部接受。TCMB 作者欄：fresh 驗收對（有撰寫者），頁面未寫作者不受影響。**批 3（龍潭・大園）prep 必讀＝該報告 C 節 8 條與①–⑤**（地名起源兩說以上一律並陳、引文不截述語；照抄口徑回一手核主詞；數字分層不互換；件數句按 distName 篩；Drive ID 用 gws 回查；計畫表格列以 §4-B 定稿為準）。
- 2026-11-28：**批 2 定點複驗（原 Opus 驗收者驗 ee2290e）**：高-1、高-2、中壢兩句主詞改寫、計畫其餘更正皆 PASS；FAIL 1＝計畫 §4-B Y6 定稿①南崁句把「眾說紛紜」當成第二說——已改成「兩說並陳（斷崖說／社名說），頁 50 屬社名說補述、不算第三說」。**驗收報告 C 節第 1 條寫的「三說並陳」作廢，以計畫 Y6 定稿①為準**（報告檔已加註）。未改低項：中壢 L140 小標「讀中壢台地的坡向」配的是本區數字，可改「讀中壢區的坡向」（選修，下次動中壢頁時順手改）。
- 2026-11-28：**批 2 上線＝4/13**：commit 0600a81＋最後驗收定點修 ee2290e；CI run 46123002001 綠；中壢、蘆竹兩頁與兩張 hero live 200、〈桃園市〉轄區列「4 / 13」、live 頁已含定點修兩句；`verify_live_images` 2243 張，本批兩頁零問題，其餘只剩既有 29 張「大小不符」（同批 1）；`towns_status.py taoyuan --check-images` 27 張全過。**下一步＝新 session 送「桃園區下一批」跑批 3（龍潭・大園）**：prep 先讀 `~/MyWork/_workspace/geo-ty-b2/final-acceptance.md` C 節與 `~/MyWork/_workspace/geo-kh-reviews/taoyuan-redteam-b2-{zhongli,luzhu}-20261128.md`；批級派工單範本＝`~/MyWork/_workspace/geo-ty-briefs/b2/`。

- 2026-11-28：**批 3 龍潭 commit＝5/13**（頁＋hero 同一 commit；4,775 字／教學 36.7%／圖 8／源 29；`fact_gate --fetch`「✓ 64 條全部指得到；命中 46、無法取得 18」〔數字抄寫作端與查核報告，機械鏈未重跑 --fetch〕；查核 Sonnet **高 0／中 1／低 3**（主對話已修，見 longtan-fixes.md）；fresh 驗收 Sonnet **GO**（高 0／中 0／低 4）；golden 只有「客家」新頁進榜（taoyuan-longtan），其餘 22 組零改變，已 `--write`（23 組，與大園同一次 `--new taoyuan-longtan taoyuan-dayuan` 列全）；`--check-images` 6／13 全過（大園 1 張 Wikimedia 429，`curl -sI` 複驗 200，重跑通過）；hero `taoyuan-longtan`（prompt 機械工依母本自擬，台地類已加 no cliffs／no exposed rock bands）**重生 1 次**〔v1 地平線出現海帶（龍潭在內陸）、只見 2 條溪，舊版存 `~/MyWork/_workspace/geo-ty-b3/chain-longtan-hero-v1.webp`；v2 補 no sea／no coastline 與 exactly three streams，海帶消失、池塘約 6 個、茶樹行在近側、低層市鎮合格，**溪仍只看得出 2 條**（prompt 寫 3、頁面寫七條不衝突），標「仍不符：條數 2 對 3」交最後驗收判；圖上另有 prompt 沒寫的紅瓦屋頂、土路、樹〕；Drive 新夾 `taoyuan-longtan`（ID `1s7AJ9-BeCW01Yu_WsGMt73o1QykunHDE`，gws 查得 name＝taoyuan-longtan、trashed＝false、parents＝根夾 `1JGRyJhoRQyuPCF4UMp92mhSWcXkc4fkY`；SA「直接授權（writer）」；逐檔比對通過）；來源標題本頁手填 1 條〔水利署電子報專欄 `Article_Detail.aspx?s=1341&n=30173`：該站 `<title>` 全站同為「水利署電子報-主題式查詢」，改填頁內 og:title「水利署電子報-1964年6月14日－石門水庫竣工典禮」〕，其餘自動抓到頁名；`fetch_source_titles.py` 全掃重排整份並掉 1 條無關舊條目（台中 676408），已整份還原到原文、只保留本批兩區 22 行新增（無任何無關條目值改變；格式重排與掉的 1 條都已還原）。
- 2026-11-28：**批 3 大園 commit＝6/13**（上線後轄區列「6 / 13」，`towns_status.py taoyuan` 印「總計：6／13 個鄉鎮頁完成」；頁＋hero 同一 commit；4,882 字／教學 35.7%／圖 6／源 29；`fact_gate --fetch`「✓ 91 條全部指得到；命中 78、無法取得 13」〔抄報告，未重跑〕；查核 Sonnet **高 0／中 2／低 11**（主對話已修）；fresh 驗收首輪 **NO-GO**（高 1＝航空城「公告實施」主詞：都發局記桃園市政府、民航局連結標題寫內政部，頁面原把兩者併寫；中 1＝古物動詞）→ 主對話修正輪 2（dayuan-fixes.md）→ 定點複驗 Sonnet **GO**（56k）；golden 同上一組寫入；`--check-images` 全過；hero `taoyuan-dayuan`（prompt 自擬）**重生 2 次（上限）**〔v1 兩條河合流、小丘陡成圓頂，舊版存 `chain-dayuan-hero-v1.webp`；v2 兩河分流合格但小丘大如山丘，存 `chain-dayuan-hero-v2.webp`；v3 兩河分開各自入海、低緩長形小丘、單一圓池塘、無機場，小丘近側暗邊讀起來略陡，標「大致符合」交最後驗收判；圖上另有 prompt 沒寫的沙灘與紙張風格邊框〕；Drive 新夾 `taoyuan-dayuan`（ID `1APCoTjOlhCZ77FD9cRnw_R-w_1wprW_g`，gws 查得 name＝taoyuan-dayuan、trashed＝false、parents＝根夾 `1JGRyJhoRQyuPCF4UMp92mhSWcXkc4fkY`；SA「直接授權（writer）」；逐檔比對通過；後續 hero 重傳顯示「Drive 已有 244，要傳 0」＝Drive 上是最終版）；手填標題 1 條〔民航局表 3 ods `caa.gov.tw/FileAtt.ashx?lang=1&id=42026`：下載檔名 115年1~12月_1736_114526.ods，填「表3 民航運輸各機場營運量－按機場分（…檔名…）」〕，其餘自動抓到頁名；來源標題總計：本批兩區新增 22 行（龍潭 10、大園 11、手填 caa ods 1），無關條目 0 條值改變。
  **批 3 搜尋排序變動（交主對話判，機械鏈未自行判定；變動前→後，前 5）**：「桃園」taoyuan-taoyuan、taoyuan、taoyuan-zhongli、taoyuan-daxi、taoyuan-luzhu → taoyuan-taoyuan、taoyuan、**taoyuan-dayuan（65）**、taoyuan-zhongli、taoyuan-daxi（luzhu 被擠出前 5）；「客家」theme-migration、taoyuan-zhongli、hualien-fenglin、hsinchu-county、taichung-dongshi → …、hsinchu-county、**taoyuan-longtan（5）**（taichung-dongshi 被擠出）；「龍潭」taichung-xitun、taoyuan、taoyuan-daxi、taoyuan-zhongli、yilan-jiaoxi → **taoyuan-longtan 新第 1（195）**、taichung-xitun、taoyuan、taoyuan-daxi、taoyuan-zhongli（yilan-jiaoxi 被擠出）；「大園」taoyuan-luzhu、taoyuan、taoyuan-zhongli → **taoyuan-dayuan 新第 1（195）**、taoyuan-luzhu、taoyuan、taoyuan-zhongli；「石門水庫」theme-typhoon、taoyuan、taoyuan-daxi、new-taipei-sanxia、theme-landforms → theme-typhoon、**taoyuan-longtan（5）**、taoyuan、taoyuan-daxi、new-taipei-sanxia（theme-landforms 被擠出）；「機場」taipei-songshan、taichung-shalu、taipei-zhongzheng、kaohsiung-xiaogang、taichung-xitun → taipei-songshan、**taoyuan-dayuan（5）**、taichung-shalu、taipei-zhongzheng、kaohsiung-xiaogang（taichung-xitun 被擠出）；「龍潭湖」前後都只有 yilan-jiaoxi（1），taoyuan-longtan 不在內。`search-golden.json` 只新增「客家」榜的 taoyuan-longtan，其餘詞未入 golden。
  計畫回填（本批由機械鏈做，append-only）：`docs/taoyuan-writing-plan.md` §4-B Y4（龍潭）、Y7（大園）補「2026-11-28 批 3 定稿」口徑，並在 Y7 prep ④ 後補〔更正〕（公告實施主詞兩說並陳）；§2／§3 表列 5 列尾補〔批 3〕指標或更正；§4-B 新增「待決事項」兩條（(a) §3 寫龍潭引大溪 Y3 與中壢 Y5、§4-A Y3 後引名單不含龍潭；(b) R13 大園不在 Y5 後引名單且三組客家數字互異，兩邊原文並列、未代決）與「更正彙整」（Y12 客家事務局、Y5 表 3-5／附表 A-1 與 A-2 頁碼、龍潭 11 件補傳統工藝 1、§2 大園主軸、Y4 列提供機關）；§4-C 補第 11、12 條（〈桃園市〉石門峽谷、國門、全臺運量最大、北桃園閩南為主；農業部／農田水利署名稱不一致）；§7 補龍潭、大園實例。母本正文未動，僅刪 `hero: false`。派工單＝`~/MyWork/_workspace/geo-ty-briefs/b3/`；查核＝`_workspace/geo-ty-b3/{longtan,dayuan}-check.md`、驗收＝`{longtan,dayuan}-acceptance.md`（大園另 `dayuan-acceptance-recheck.md`）、更正＝`{longtan,dayuan}-fixes.md`、紅隊＝`_workspace/geo-kh-reviews/taoyuan-redteam-b3-{longtan,dayuan}-20261128.md`。
  額度（批 3）：批級派工單改寫 Sonnet 146k；prep Sonnet 118k（龍潭）＋80k（大園）；寫作 Opus 156k（龍潭）＋200k（大園）；查核 Sonnet 134k（龍潭）＋96k（大園）；fresh 驗收 Sonnet 107k（一支兩頁）；大園定點複驗 Sonnet 56k；機械鏈 Sonnet 估 約 0.5M（含兩次 hero 重生輪與一次 context 壓縮續跑，估）；Opus 最後驗收＝待主對話補。
- 2026-11-28：**批 3 Opus 整批最後驗收＝GO**（報告 `~/MyWork/_workspace/geo-ty-b3/final-acceptance.md`；高 0、中 3，push 前主對話定點修，commit 0000e5c）：①龍潭〈灌區環境〉主詞「石門大圳區域」改回一手「本處事業區域」、「現供」改「實際灌溉面積」（計畫 Y4④⑤ 同步、⑤補十二鄉鎮市逐字名單）；②大園 a=17157 支線句補全「第3至第8支線是灌溉中壢市及觀音、大園區」；③龍潭 hero 溪流像直渠道→另存 `chain-longtan-hero-v2.webp` 後 low 重生（溪改自然蜿蜒；第 2 次重生、額度用完；清楚可見仍約 2 條、池塘多於 six，判非誤導留用），Drive 同名檔 `files update` 換內容（md5 b5f27b75… 對上）。計畫待決 (a)(b) 依驗收裁決結清：§4-A Y3 補龍潭（限時序與取水口兩句）；大園不列 Y5 後引、全計畫不寫大園客家比例。修後龍潭 4,803 字／36.5%、大園 4,903 字／35.5%，fact_gate 64／90 條全過、golden 23 組全過。**批 4（復興）prep 必讀＝該報告 C 節 12 條（再犯 5：型 2、7、8、20、22；新增 7：同組並列句不截、文資類別動詞、件數跨表各計一件、流程序位詞、在世個人名、hero 數量詞閘只判 ≥2 且分開、並陳每說各一條 factmap）與①–⑤**（復興沒有現成「庫區上游」句、Y8 要自己從一手寫；不得把 32 鄉鎮區或灌區名單寫成含復興）。Opus 最後驗收 189k。
- 2026-11-28：**批 3 上線＝6/13**：commit b6692f2（prep 回改計畫）＋6244106（兩頁）＋0000e5c（最後驗收定點修）；CI run 46142735099 綠；龍潭、大園兩頁與兩張 hero live 200（龍潭 hero live 249,012 bytes＝重生版）、〈桃園市〉轄區列「6 / 13」、live 龍潭頁已含「本處事業區域」；`verify_live_images` 2259 張，本批兩頁零問題，其餘 29 張既有「大小不符」＋1 張 `taitung/01.webp` 暫時 503（複驗 200）；`towns_status.py taoyuan --check-images` 全過。
  **接力暫停**：David 2026-11-28 說『這一批做完就停了，不再做下一批了』——批 3 上線後不開新 session、不自動接批 4；David 再說『桃園區下一批』才照本節接批 4（復興）。

- 2026-12-03：**批 4 復興 commit＝7/13**（上線後轄區列 7 / 13，`towns_status.py taoyuan` 印「總計：7／13 個鄉鎮頁完成」；頁＋hero 同一 commit；4,947 字／教學 35.7%／圖 7／源 21；`fact_gate --fetch`「✓ 63 條全部指得到；命中 47、無法取得 16」〔無法取得＝TCMB、xls、pdf 等，查核端與驗收端人工驗〕；查核 Sonnet **高 0／中 2／低 7**〔中＝L123 探究 5 欄位歸屬、段末收束句超額；低 7 含 7093 四至補入、「各頁未寫」改指三頁、說書稿禁則兩處、圖 7 caption「河面」改「水面」、資料集頁名補「(114年11月起)」——皆已修，fixes＝`fuxing-fixes.md`〕；fresh 驗收 Sonnet **GO**（高 0／中 3／低 4；中 M1 悠遊網「制高點」引文補到「所故此得名」、M3 說書稿禁則補 H 節已修，M2 Balung「據傳」漂流檜木補述因字數取捨接受，低 4 交最後驗收判）；golden 新頁進榜**零組改變**（`test-search.js` 26 項區塊、golden 23 組全過，未動 `search-golden.json`）；`--check-images` 第一次「總計 6／13」＝蘆竹 #5 Wikimedia 429（`curl -sIL` 複驗 200），重跑後「總計：7／13」，復興 7 張全過、跨頁去重閘無撞；hero `taoyuan-fuxing`（prompt 依主對話指定的母本地景：山稜層疊、大漢溪河谷、河階、雲霧、角板山式小聚落、遠處單座吊橋；排除 no dam／no reservoir／no tribal buildings, totems or costumes）**一次生成、未重生**〔圖上六項特徵皆見；河階只見約 2 處平坦台面；另有 prompt 沒寫的小片裸岩崖面、河灘礫石、白水急流，皆可接受；圖上聚落屋頂為一般磚紅、無族群形式〕；Drive 新夾 `taoyuan-fuxing`（ID `1OaGf-lsEvcEk-Woq5fXV9WEvEmA8XmX6`，gws 回查 name＝taoyuan-fuxing、trashed＝false、parents＝根夾 `1JGRyJhoRQyuPCF4UMp92mhSWcXkc4fkY`；SA「直接授權（writer）」；逐檔比對通過）；來源標題手填 2 條〔國教院〈原住民族重大歷史事件補充教材：大豹社事件〉PDF（無 `<title>`）、`recreation.forest.gov.tw/News/News?id=20230320001`（`<title>` 為全站同名「訊息公告 - 台灣山林悠遊網」，加上頁內標題「拉拉山國家森林遊樂區4月18日正式開園，收費優惠至9月30日」）〕，其餘 9 條自動抓到頁名；`fetch_source_titles.py` 全掃重排整份（433 增／402 刪）並掉 1 條無關舊條目（台中 676408），已整份還原到 HEAD、只追加本頁 11 行新增（含上列手填 2）。
  **批 4 搜尋排序變動（交主對話判，機械鏈未自行判定；變動前→後，前 5）**：「復興」taoyuan-daxi、kaohsiung-taoyuan、taoyuan、taoyuan-longtan、kaohsiung-alian → **taoyuan-fuxing 新第 1**、taoyuan-daxi、kaohsiung-taoyuan、taoyuan、taoyuan-longtan（kaohsiung-alian 被擠出；高雄〈桃源區〉仍在榜、龍潭仍在榜）；「拉拉山」taoyuan → **taoyuan-fuxing**、taoyuan；「角板山」前無結果 → taoyuan-fuxing；「石門水庫」theme-typhoon、taoyuan-longtan、taoyuan、taoyuan-daxi、new-taipei-sanxia → …、taoyuan-daxi、**taoyuan-fuxing**（new-taipei-sanxia 被擠出）；「大溪」taoyuan-daxi、taoyuan、tainan-xiaying、taoyuan-longtan、taoyuan-zhongli → taoyuan-daxi、taoyuan、**taoyuan-fuxing**、tainan-xiaying、taoyuan-longtan（taoyuan-zhongli 被擠出）；「桃園」「泰雅」「三峽」前 5 不變（「泰雅」前 5 仍是烏來、宜蘭大同、南澳、三星、新竹縣，復興未進前 5）。速覽首句前 10 字含「桃園市」。`search-golden.json` 無這八個詞的 query，新增與否由主對話決定。
  計畫回填：`docs/taoyuan-writing-plan.md` §4-B Y8 補「2026-12-03 批 4 復興定稿」十點口徑（大豹社年份三並陳、瓦旦燮促與志繼、大嵙崁事件歸復興並與戰役拆開、區名地名並陳、拉拉山與巨木一手、原住民族名稱並列、庫區上游僅區公所自述、木材兩句、不寫「唯一」、BOCH 16 件），註明供〈三峽區〉定點修、跨市頁與主題頁引用；§2-A Y8 列與 §2-B 復興列補〔更正〕與旁註（§3 批 4 列「復興無區公所史頁」已由 prep 加〔更正〕，確認不動）；§4-C 第 1 條補「復興頁已定稿照 1923」並新增第 13–15 條（〈桃園市〉L31／L101、〈烏來區〉L124、〈龍潭區〉L94 四至與 towns／4.1 行政區欄）；§7 補復興實例。**fresh 驗收指出派工單 `ty-b4-accept-common.md` 第 12 項 ① 仍是舊口徑（1921／詩朗／「求和」／「融入今復興區」），本鏈未改（派工單夾不在本鏈範圍），下批若沿用要先改成「教材 p.14 年份並陳、詩朗不寫成遷入地、用『和解（sbalay）』」。**派工單＝`~/MyWork/_workspace/geo-ty-briefs/b4/`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taoyuan-redteam-b4-fuxing-20261202.md`；查核＝`_workspace/geo-ty-b4/fuxing-check.md`、驗收＝`fuxing-acceptance.md`、更正＝`fuxing-fixes.md`、寫作端回報＝`fuxing-writer-report.md`。額度（批 4）：批級派工單改寫 Sonnet 57k｜prep Sonnet 132k｜寫作 Opus 156k｜查核 Sonnet 142k｜fresh 驗收 Sonnet 72k｜機械鏈 Sonnet 估 約 0.35M（估）｜Opus 最後驗收＝待主對話補。
- 2026-12-03：**批 4 Opus 整批最後驗收＝NO-GO→定點修**（報告 `~/MyWork/_workspace/geo-ty-b4/final-acceptance.md`；Opus 66k；判語「修 L130 一句即可 push，不必重跑驗收鏈」）：高 1＝L130 BOCH 案名只寫 Sbtunux，實為兩寫（文化部〈Lmuhuw na Msbtunux(泰雅族大嵙崁群口述傳統)〉寫 Msbtunux、桃園市政府案寫 Sbtunux）——已改並陳；中 1＝L108「13 區中第 4」緊接泰雅族 9,040 易誤讀，名次改緊貼原住民總數 9,690；低＝L90「其餘寫法」、L92「樹齡最大者」、L138「光復初設鄉時」加引號；計畫 Y8⑥⑨ 同步（⑨引文逐字：7091「唯一」、7092／7101「境內唯一」）、§4-C 第 1 條補〈三峽區〉L187 第一人稱代言、第 15 條收斂。不修：Balung「據傳」、L122 刪節號、L84「同一句」、L110 欄名、L128 合併木、可選低 L4／L5。修後 5,049 字／教學 37.0%，fact_gate 63 條過、golden 23 組過；commit d0cc728。hero 一次生成、目視全符；搜尋位移屬正常。**批 5（新屋・龜山）prep 必讀＝該報告 C 節 9 型（新型 4、再犯 5）與①–⑥**〔2026-12-03 架構收斂：本行各子句已併入計畫 §4-B Y4 與 `docs/LESSONS-towns.md`，僅存歷史；批 5 起照 `docs/BATCH-RUNBOOK.md`〕：紅隊回改計畫後同批派工單要一起回改（本批 `ty-b4-accept-common.md`、`prep-common`、`chain-common` 仍留舊口徑）；名次詞緊貼它描述的數字；件數句欄名全批一致；**新屋要寫「名單列有新屋」，不得照抄復興的「未列」**；4.1 行政區欄兩次抓取可能不同，開跑日重抓並記差異（原 §4-C 第 15 條③移此）。
- 2026-12-03：**批 4 上線＝7/13**：commit d964212（prep 回改計畫）＋37d9be5（復興頁）＋d0cc728（最後驗收定點修）；CI run 46935614160 綠；復興頁與 hero live 200（hero 199,038 bytes）、〈桃園市〉轄區列「7 / 13」、live 頁已含 Msbtunux 兩寫；`verify_live_images` 2267 張，本批零問題，其餘只剩既有 29 張「大小不符」；`towns_status.py taoyuan --check-images` 復興 7 張全過、「總計：7／13」。額度（批 4）：批級派工單改寫 Sonnet 57k｜prep Sonnet 132k｜寫作 Opus 156k｜查核 Sonnet 142k｜fresh 驗收 Sonnet 72k｜機械鏈 Sonnet 153k｜Opus 最後驗收 66k（合計約 0.78M，不含主對話）。
  **接力暫停**：David 2026-12-02『今天就只做一批』——批 4 上線後不開新 session、不接批 5；David 再說『桃園區下一批』才照本節接批 5（批 5 組成見計畫 §3）。
- 2026-12-03 架構收斂：LESSONS 已併（批 1–4 C 節 → L01–L83）；批 5 起照 `docs/BATCH-RUNBOOK.md`。
- 2026-12-05：**批 5 新屋・龜山 機械鏈完成（未 commit；待主對話 commit＝9/13）**：兩頁 fresh 驗收皆 GO（`~/MyWork/_workspace/geo-ty-b5/acceptance.md`）；`towns_status.py taoyuan --check-images` 印「總計：9／13 個鄉鎮頁完成」〔第一次跑 8／13＝〈中壢區〉#5 Wikimedia 429，與批 4 同型，隔段時間重跑即 9／13〕；新屋 4,782 字／教學 35.3%／圖 7／源 29、龜山 4,869 字／教學 35.8%／圖 7／源 25；fact_gate（驗收端重跑）新屋「67 條全部指得到；命中 56、無法取得 11」、龜山「88 條全部指得到；命中 81、無法取得 7」；查核 Sonnet 新屋 高 0／中 2／低 8、龜山 高 0／中 3／低 7（皆已修，fixes＝`geo-ty-b5/{xinwu,guishan}-fixes.md`）；`build.py` 後 `site/pages/taoyuan.html` 轄區列 9 / 13、新增 `taoyuan-xinwu.html`、`taoyuan-guishan.html`。**hero**（`gen_hero_images.py`，quality low，David 已授權）：`taoyuan-xinwu` 一次生成（178,762 B；平原農田、兩小圓池塘、遠處一條筆直海岸線；排除族群建築圖騰、廟宇、高樓、工廠煙囪、機場、石滬、漁港、河口、沙丘、山丘、河階、崖面、裸岩）；`taoyuan-guishan` 重生 2 次到上限、第 3 版入選（218,428 B；v1 236,726 B、v2 229,218 B）〔v1＝台地邊緣崖面與瀑布、v2＝像谷地盆地平原，皆非正文所寫；prompt 改為「一整片桌面般平坦的台地頂、邊緣樹覆圓緣、遠方低矮森林山脈、兩條淺河床小溪」並加 no waterfalls、no bare soil faces；舊版存 `~/MyWork/_workspace/geo-ty-b5/chain-guishan-hero-v1.webp`、`-v2.webp`〕。**hero 目視閘**：新屋——平坦農田（見）、兩個小圓池塘（見，近處一個圓、遠處一個偏橢圓，符合）、遠端一條筆直海岸線與海（見）、無人無字無標誌（符合）、無族群建築圖騰廟宇高樓煙囪機場石滬漁港河口沙丘山丘河階崖面（皆無）；prompt 沒寫但圖上有：道路、紅瓦與灰瓦農舍、海岸邊一條防風林帶、散布樹叢，皆可接受。龜山 v3——一整片平坦地面（見）、遠緣一帶樹覆圓緣（見）、後方低矮綠色森林山脈（見）、兩條在淺河床中蜿蜒、向前流的小溪（見，左右各一）、無人無字無標誌、無瀑布無崖面無裸土（符合）；prompt 沒寫但圖上有：紅瓦與灰瓦農舍、稻田方塊、松樹，皆可接受；圖面讀起來偏盆地式遠景、台地邊緣只靠樹帶暗示，已用盡重生額度，標「接近、非完全貼合台地」。**圖片**：`fetch_images.py --only` 兩頁各 7 張，`manifest.json` 2030→2037 筆；`upload_images_to_drive.py <id> hero` 與兩頁圖片全上 Drive，子夾建在根夾下：`taoyuan-xinwu`＝`1slr5HyCpRMo9362_pnbqzFpA0nlMaVdO`、`taoyuan-guishan`＝`13_LL0Fp47qtgSu6m80ZF5yMG960LfTW4`（gws 回查：兩夾 name 等於夾名、trashed＝false、parents＝根夾 `1JGRyJhoRQyuPCF4UMp92mhSWcXkc4fkY`；hero 檔 `taoyuan-guishan.webp` Drive md5＝本機 md5；再跑 `--dry-run` 兩夾「本機 7｜Drive 已有 7｜要傳 0」；本機圖片不進 repo）。**來源標題**：`fetch_source_titles.py` 沒有 argparse，`--help` 直接全掃重排整份 yaml（855 行差異、掉台中 676408 一條），已還原到 HEAD、只追加 9 行（註解＋8 條批 5 新來源，皆對 live `<title>` 逐條核）；〔此腳本別再用 `--help` 探，直接讀原始碼；批 4 同型坑已記，本批再犯一次〕。
  **批 5 搜尋排序變動（機械鏈未自行判定；變動前→後，前 5；`search-golden.json` 另行處理）**：「新屋」taoyuan、taoyuan-zhongli → **taoyuan-xinwu 新第 1**、taoyuan、taoyuan-zhongli；「新屋區」taoyuan-zhongli → taoyuan-xinwu、taoyuan-zhongli；「埤塘」taoyuan、theme-soil、theme-irrigation、theme-landforms、kaohsiung-renwu → taoyuan、**taoyuan-xinwu**、theme-soil、theme-irrigation、theme-landforms（kaohsiung-renwu 被擠出）；「藻礁」taoyuan、new-taipei-shimen、new-taipei-sanzhi、taoyuan-daxi → taoyuan、**taoyuan-xinwu**、new-taipei-shimen、new-taipei-sanzhi、taoyuan-daxi；「石滬」「范姜」「蚵間」「永安」「迴龍寺」新屋、龜山頁進榜（永安：kaohsiung-yongan、kaohsiung-qieding、**taoyuan-xinwu**、yilan-wujie、kaohsiung-mituo，taitung-luye 被擠出）；「龜山」前無龜山區頁 → **taoyuan-guishan 新第 1**、yilan-toucheng、kaohsiung-zuoying、new-taipei-linkou、new-taipei-xindian（kaohsiung-gushan 被擠出）；「龜山區」→ **taoyuan-guishan 新第 1**（taoyuan-taoyuan 仍在榜，退至第 5）；「憲光」「龜崙」「眷村」「竹林山」「陸光」同樣龜山新進榜；「桃園」taoyuan-taoyuan、taoyuan、taoyuan-dayuan、taoyuan-zhongli、taoyuan-daxi → …、**taoyuan-guishan**、taoyuan-zhongli（taoyuan-daxi 被擠出）；「鶯歌」第 4 位、「林口」第 5 位龜山新進（鶯歌：new-taipei-yingge、shulin、keelung-anle、**taoyuan-guishan**、taipei-beitou；taipei-beitou 降第 5、new-taipei-sanxia 被擠出；林口：new-taipei-linkou、theme-landforms、theme-soil、new-taipei-taishan、**taoyuan-guishan**，taoyuan-luzhu 被擠出）；「中壢」「樹林」前 5 不變。**`test-search.js` 唯一失敗＝`search-golden.json`「客家」組**（新屋進榜）：`refresh-search-golden.js --new taoyuan-xinwu taoyuan-guishan` 檢查通過（22 組完全相同、1 組新頁進榜、0 組既有排序改變），已 `--write`，`search-golden.json` +2／−2（「客家」組加 `taoyuan-xinwu`、尾位 `taiwan taitung-guanshan` 被擠出）；`test-search.js` 之後全過。
  計畫回填：`docs/taoyuan-writing-plan.md` §4-B Y9 補「2026-12-05 批 5 龜山定稿」九點（眷村兩件歷史建築、1949 句掛引述者、「唯一」三種範圍、62／63 四句並陳、龜崙社、竹林山寺六區／7 區、四至桃園側標歸屬、地名兩說、不寫清單）與 §4-B Y10 補「批 5 新屋定稿」八點（埤塘四組並陳含石管處三種寫法、灌區與支線、藻礁、客家設籍推估、桃園大圳與石門水庫、新屋由來四說、文資 10 件、不寫清單）；§2-A Y9／Y10／Y13 列、§2-B 龜山／新屋列、§3 TY-S2 列補〔更正〕與旁註；§1-A 第 1、3、7 條補批 5 定稿；§4-C 新增第 16 條（新屋：母本藻礁段漏新屋、石管處 10882 現版與舊快取數字不同）、第 17 條（龜山：〈林口區〉L117 的 1801 與十八坪位、〈樹林區〉L108 煤田句、大華診療所、龜山鄰數兩欄 918／912）；§7 補批 5 實例。`ty-b5-xinwu.md`／`ty-b5-guishan.md` §N 第 2 項所列回填已全做；§N 第 1 項的他頁欠帳已併入 §4-C 第 7、9、16、17 條。**驗收提出、不是本鏈範圍**：LESSONS L36／L10 建議補一條「開放資料文件檔名帶『公告』時，稱呼仍寫『開放資料記文號』」（`acceptance.md` 〈計畫建議回改〉第 3 項），待主對話決定。額度：無。派工單＝`~/MyWork/_workspace/geo-ty-briefs/b5/`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taoyuan-redteam-b5-{xinwu,guishan}-20261204.md`；查核、驗收、更正＝`~/MyWork/_workspace/geo-ty-b5/`。
- 2026-12-05：**批 5 上線＝9/13**（新屋・龜山；首批照 BATCH-RUNBOOK）：commit 0f06aa0（prep 回改計畫）＋106662f（兩頁）＋61721ee（最後驗收定點修：龜山桃園灌區面積主詞、新屋古物文號與開墾主詞）；CI run 47398710677 綠；兩頁與 hero live 200、〈桃園市〉轄區列「9 / 13」、live 已含定點修句；`verify_live_images` 2283 張只剩既有 29 張「大小不符」、本批零問題；`towns_status.py taoyuan --check-images`「總計：9／13」。最後驗收 NO-GO（龜山高 1、新屋中 2）→ 定點修 GO。LESSONS 已併（再犯 L02／L17／L32／L36／L48／L57／L64；新增 L84–L87；L56→L57、L70→L71 合併；49,977 B）；範本依本批不順 8 條微調（RUNBOOK 修訂 2026-12-05）。額度（批 5）：批級填單 Sonnet 41k＋39k｜prep Sonnet 140k＋115k｜寫作 Opus 111k＋71k｜查核 Sonnet 119k＋97k｜fresh Sonnet 115k｜機械鏈 Sonnet 122k｜Opus 最後驗收 126k｜收教訓 Sonnet 125k（合計約 1.22M，不含主對話）。
  **接力暫停**（沿用批 4 David 指示）：不開新 session；David 再說「桃園區下一批」或「認識臺灣地理下一批」（自動流程見 BATCH-RUNBOOK 最上方）才接批 6（平鎮・觀音；觀音 prep 先查 §4-C 18① 藻礁接續公告）。

<!-- run_batch:ty-b6:start -->
- 2026-12-05：**批 6 平鎮區、觀音區 commit＝11/13**（run_batch 機械產生；上線後轄區列計數、頁＋hero 同一 commit）。平鎮區：字數 4729／教學 36.2%／圖 6／源 22／fact_gate ✓ 77 條全部指得到／查核 高0中1低3／fresh GO（r0）／最後驗收 GO（r0）；觀音區：字數 5322／教學 36.3%／圖 7／源 24／fact_gate ✓ 83 條全部指得到／查核 高1中2低10／fresh GO（r0）／最後驗收 GO（r1）。派工單＝`~/MyWork/_workspace/geo-ty-b6/briefs/`（本批工作夾）。額度：見該夾 SUMMARY.md。
<!-- run_batch:ty-b6:end -->

<!-- run_batch:ty-b7:start -->
- 2026-12-06：**批 7 楊梅區、八德區 commit＝13/13**（主對話手動流程，回填由 chain_run.write_backfill 產生；上線後轄區列計數、頁＋hero 同一 commit）。楊梅區：字數 4718／教學 36.6%／圖 6／源 28／fact_gate ✓ 71 條全部指得到／查核 高0中3低8／fresh GO（r0）／最後驗收 GO（r0）；八德區：字數 4929／教學 37.0%／圖 7／源 22／fact_gate ✓ 84 條全部指得到／查核 高0中2低8／fresh GO（r0）／最後驗收 GO（r0）。派工單＝`~/MyWork/_workspace/geo-ty-b7/briefs/`（本批工作夾）。額度：見該夾 SUMMARY.md。
<!-- run_batch:ty-b7:end -->

## 0-TC. 臺中批（29 區）

- **計畫**＝`docs/taichung-writing-plan.md`（主軸 §2、排批 §3＝3 session／15 批：14 批×2 區＋批 3 和平單區、口徑 §4、`towns:` 29 條 §6、人口面積 §7＝人口鎖 2026-08 民政局、面積 2017-08 民政局）。
- **批 1 派工單**＝`~/MyWork/_workspace/geo-tc-briefs/b1/`（中區・大甲；`README.md`＝開跑後主對話照序做的 14 步）。批 2 起 prep 範本＝同夾 `tc-b1-prep-common.md`。
- **流程**＝§0-TN 同一套（Opus 寫作、Sonnet 查核每頁 1 支、修正主對話、fresh Sonnet 每批 1 支、Opus 整批最後驗收），差別只在並行度：**2026-09-28 David 拍板：一批 2 區平行寫作，計畫寫完即直接開跑、不必再問；一批全鏈走完（上線 verify 全綠）就停手，等 David 說「繼續」才開下一批。**（**2026-11-27 David 改**：一批上線後在 cmux 開一個新的空白 session 打「台中區下一批」接力，不再停手等「繼續」；**臺中 29/29 已收官、沒有下一批**→新 session 改寫下一個縣市的排序草稿〔照 `docs/taichung-writing-plan.md` §3 形制，附建議縣市與理由〕交 David 裁，不自行開跑寫作批。）
- **狀態（2026-09-28 深夜）**：`towns:` 29 條已貼入 `taichung.md`（被平行 session 收工 commit 617e4db 一起推上 origin）；紅隊關卡已跑（報告＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b1-20260928.md`，高 4 中 9 低 9，修正落實見計畫 §3 上方註記）；**批 1 開跑**。fresh 驗收改回每頁 1 支。
- **在製品保護（紅隊 H1）**：平行 session 收工會把 geo-db 在製品逐路徑推上公開 repo（2026-09-28 23:22 實際發生）。每批開跑前把該批兩區 md＋html 寫進 `.git/info/exclude`，commit 前才移除；pre-acceptance 的 build 跑完即 `git restore site/`。
- **上線後收尾（2026-10-29 Deep Review W1，批 6、批 7 沒清、下載快取 92 MB 差點被收工寫進 MyWork 歷史）**：批上線 verify 全綠後，清 MyWork 端 `_workspace/geo-tc-b<N>/` 的下載快取（`*-src/`、`tmp-prep-*/`、`*-boch/`、`*.xls`／`*.xlsx`、>1 MB 的 BOCH json）**移垃圾桶、不 rm**；`final-acceptance.md` 一定留（下批 prep 只讀它）；其餘紀錄 md 與 `_workspace/geo-tc-briefs/b<N>/`、`geo-kh-reviews/taichung-redteam-b<N>-*` **逐路徑點名 commit**，不靠「全部收」掃。MyWork `.gitignore` 已有 `_workspace/geo-*/` 快取通則作保險。
- **fact_gate 2026-09-28 修**：SPA 空殼（含 `{{`、<3,000 字）與 `awFastDownload`／NUL 位元組的二進位回應一律當「抓不到」→ 標「?」，不再誤判 ✗（紅隊 H2：臺中人口平台、戶政司表六）。

### 進度斷點（磁碟才是事實來源，這裡只放指標）
- 2026-09-29：**批 1 中區、大甲兩頁機械鏈跑完＝2/29（尚未 commit——依批 1 派工單限制①，兩區母本與 `site/pages/taichung-{zhong,dajia}.html` 目前寫在 `.git/info/exclude` 防平行 session 誤推，commit 由主對話移除該擋名單後執行）**。
  中區：4,820 字／教學 35.68%／lede 92 字／圖 9／源 26；`fact_gate --fetch`「✓ 88 條全部指得到；命中 77、無法取得 11」；`check-duplicate-titles.sh` 通過；查核 Sonnet 280k（高 0／中 0／低 2；報告＝`_workspace/geo-tc-b1/zhong-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0），查核 agent 未落檔、由主對話照其 hand-back 補寫）；主對話修正兩處：中山綠橋圖 `section` 自然地理→人文地理、factmap 62/63 附註）；fresh 驗收 Sonnet 207k **一次 GO**（高 0；低 2＝factmap 第 62 條引文誤植〔表六第 101 列中區列，純文件瑕疵不擋上線〕、定位速覽末句用字供參考）；golden「日治時期」新頁進榜、既有 19 組排序零改變已重定基準（20 組）；`--check-images` 全過、零 429。
  大甲：4,861 字／教學 35.20%／lede 98 字／圖 8／源 32；`fact_gate --fetch`「✓ 107 條全部指得到；命中 92、無法取得 15」；`check-duplicate-titles.sh` 通過；查核 Sonnet 291k（報告＝`_workspace/geo-tc-b1/dajia-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0），計畫大甲區列重查 3 條）；主對話已依查核與 fresh 回報逕行修正兩處：L118「文資局記」改「維基的路線圖記」、說書稿第 3 段禁則補溪北日南一句；fresh 驗收 Sonnet 220k **一次 GO**（高 0；低 0）。
  `--check-images` 兩區共 17 張（9＋8）逐張 `curl -sI` 全 200，零 429，去重閘 `images_bad=[]`。
  派工單＝`~/MyWork/_workspace/geo-tc-briefs/b1/`；查核＝`_workspace/geo-tc-b1/{zhong,dajia}-check.md`；驗收＝`{zhong,dajia}-acceptance.md`；寫作端回報＝`{zhong,dajia}-writer-report.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）。
  額度：計畫撰寫 Opus 538k（一次性，批 1 整批）＋紅隊 Opus 314k（一次性）；寫作 Opus 中區 364k／大甲 383k；查核 Sonnet 中區 280k／大甲 291k；fresh 驗收 Sonnet 大甲 220k／中區 207k；修正＝主對話（未計 subagent token）；機械鏈 Sonnet 287k；整批最後驗收 Opus 273k。。
  **plan 回填（同批，隨頁一起等待 commit）**：§2-B 第 11 列「鎮瀾宮建廟年與遶境文資兩層」→「四張公文」；§4-B 新增／改寫四條——「中區・市區改正年代」官方一手回填（臺師大論文引《臺中縣報》第198號〔明治33年即1900-01-06 縣告示第5號〕、臺中廳告示第178號〔1911-08-17 臺中廳報第1253號附錄〕）、「中區・綠川命名」補柳川得名年 1916（維基〈柳川〉）、「中區・臺中驛」第三代啟用日回填 2016-10-16、「大甲・大甲媽祖遶境進香的文資層次」補第四張公文 2018-12-03（臺中市依§111重新登錄地方層）、「大甲・大甲西社事件」平定年月回填 1732 年 9 月（事典）、「大甲・海線鐵路」覆核確認現有文字無需修改；§7 補中區／大甲實例（區公所網域、stats 三值、名次自排）。

- 2026-09-29：**批 1 整批 Opus 最後驗收 GO**（高 0／中 3／低 3；報告＝`~/MyWork/_workspace/geo-tc-b1/final-acceptance.md`）。push 前主對話已改：中區 L147「六件文化資產」→「六處古蹟與歷史建築」（6.1 古物另有 6 件）、中區柳川整治年份註明是中正柳橋到南屯柳橋段、大甲五年級題 1732 投降改「清曆 3 月或 5 月（事典兩詞條不同）」、計畫 §4-B 大甲路線沿革改定稿口徑（不寫 2010 起始年）、大甲西社事件維基「八月」註記不用、平定年月改「清曆 9 月」。低項「湄洲相傳每 12 年」未改（加字會打亂 factmap 編號，留給後頁）。
  **批 2 prep 必讀＝該報告 C 節「附：臺中批 1 之後補的 13 條」**（X 記要在 X 找得到原句；文資機關看公文字號字頭判當年機關；文資件數跨表數；設施以本體座落里判區；派工單轉述出處一律重開；清曆月份標「清曆」；總論定稿後計畫 §4-B 整條改寫……），照臺南形制寫進 `tc-b2-common-*.md` 文末。
- 2026-09-29 02:20：**批 1 上線＝2/29 驗證全綠**。commit 1875d64＋0ff9f88；CI run 36457820991 綠（54 分）；兩頁與 hero live 200、`taichung.html` 轄區列「2 / 29」；`verify_live_images.py` 1,993 張中 29 條「大小不符」全是既有頁漂移（open-item geo-live-local-webp-size-drift），臺中 17 張＋hero 2 張零異常。批 1 subagent 合計 ≈ 3.8M（含一次性計畫 538k＋紅隊 314k；扣除後 ≈ 2.9M／2 頁）。**停手，等 David 說「繼續」開批 2（霧峰・神岡）**。

- 2026-09-29：**批 2 霧峰 commit＝3/29**（頁＋hero 同一 commit；4,876 字／教學 36.5%（1,780 字）／lede 104／圖 9／源 28；`fact_gate --fetch`「✓ 122 條全部指得到；命中 90、無法取得 32」〔32＝疾管署 PDF、民政局 xls／人口 SPA、地調所 Big5 存檔、TREIF CSV，查核端人工開檔核實〕；`check-duplicate-titles.sh` 通過；ai_prose 0；查核 Sonnet **高 1／中 3／低 10**〔H1 草湖溪河床不是霧峰境內事實、M1 29 失蹤／11,305 受傷被綁進消防署 12-15、M3 下厝與宮保第建年對象不同——皆已修〕；fresh 驗收 Sonnet **一次 GO**（高 0；低 A–F 六條，A 引文殘留、C／D／E 措辭已追改）；golden「地震」新頁進榜（霧峰）、既有 19 組排序零改變已 `--write`；`--check-images` 臺中 33 張（含批 1 兩區）全過、零 429；hero `taichung-wufeng` 一次生成通過；Drive 新夾 `taichung-wufeng`（ID `1By8-Q112SSwlE74OE0sf1gRR0gIVRnmL`，腳本回報「直接授權（writer）」給 channel-deployer SA）；手填標題 5 條〔疾管署 PDF、TREIF CSV、地調所〈地震的斷層現象〉原站與存檔兩個網址、BOCH 3.1 json〕，另 TEM 2020 站名改成頁名；`fetch_source_titles.py` 全掃時順帶重寫的無關舊條目已還原，只留本批兩區 URL）。計畫回填：§2-B 第 26 列補定稿註（斷層現場改光復國中操場／乾溪河床／烏溪橋、草湖溪交大里批、議政博物館 2007 官網有、議事大樓與更名日、疏遷 1954／1955、九九峰面積）；§4-B 霧峰條補「批 2 霧峰定稿回填」六點（分項死亡表補新社／豐原／潭子、疾管署 2,329／2,328 自相不一、操場三說動詞、「不同用途」無出處、園區時間軸摘錄等）＋新立「林家、議事大樓與光復新村的文資層次」「林家與林爽文事件的邊界」兩條；大肚條加 R10 註、太平／北屯列加 R8 註；§7 補霧峰實例。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b2/`；查核＝`_workspace/geo-tc-b2/wufeng-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`wufeng-acceptance.md`、修正紀錄＝`wufeng-fixes.md`、寫作端回報＝`wufeng-writer-report.md`；紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b2-wufeng-20260929.md`。額度：prep Sonnet 522k／寫作 Opus 444k／查核 Sonnet 353k／fresh 驗收 Sonnet 309k；修正＝主對話（未計）；機械鏈與批 2 最後驗收由主對話事後補。
- 2026-09-29：**批 2 神岡 commit＝4/29**（頁＋hero 同一 commit；4,944 字〔高於人工口徑 4,900 上限約 44 字，來源：離任年三說與割地換水並陳修正，查核與驗收皆判不構成退件；模板 §A 上限 5,200〕／教學 35.3%（1,743 字）／lede 104／圖 7／源 28；`fact_gate --fetch`「✓ 60 條全部指得到；命中 50、無法取得 10」〔10＝民政局人口 xlsx 空殼、面積 xls、鄭螢憶 PDF〕；`check-duplicate-titles.sh` 通過；ai_prose 0；查核 Sonnet **高 0／中 2／低 12**〔中 1 維基引《臺中縣古地圖研究》而非鄉志、中 2 張達京離任年改三說並陳——已修〕；fresh 驗收 Sonnet **一次 GO**（高 0；低 14 條，其中【中】2 條＝說書稿禁則欄漏 11 項〔字數無餘裕，改記進計畫 §4-B〕、鄭螢憶因果內部兩層〔已記 §4-B〕）；golden 未進榜（既有排序零改變）；`--check-images` 同上全過；hero `taichung-shengang` 一次生成通過；Drive 新夾 `taichung-shengang`（ID `1GdVvx9DpGWg_nfVAt88qg_T1m4F-detj`，「直接授權（writer）」給 SA）；手填標題 3 條〔BOCH 3.1〔與霧峰共用〕、BOCH 6.1 json、鄭螢憶 PDF〕，其餘 sources 皆自動抓到頁名）。計畫回填：§2-A T8 列補后里「潘敦仔 750 甲」待核（柯志明 2008：1759 大由仁墾號報墾、1760 發墾照原報 235 甲，750 甲是 1776 年合約推估）、西屯 1716＝康熙 55 年曉諭與國寶信牌分開、大雅阿河巴；§2-B 第 16 列補定稿註（1935 段未進定稿、蓬萊塗一句、筱雲山莊 1866「興建」／「落成」、維基單源標記 R11）；§4-B 岸裡社與割地換水條補 10 點（1733 合約出處＝《台中縣岸裡社開發史》、浮圳同筆另有 1725、樸仔籬口用字四寫法、張達京離任年三說、2/14 出處＝農水會存檔頁、鄭螢憶因果兩層、年號換算錯清單、麻薯舊社原居地等）＋新立「岸裡大社國寶信牌與地名」「浮圳與文資日期」兩條；§7 補神岡實例。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b2/`；查核＝`_workspace/geo-tc-b2/shengang-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`shengang-acceptance.md`、修正紀錄＝`shengang-fixes.md`、寫作端回報＝`shengang-writer-report.md`；紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b2-shengang-20260929.md`。額度：prep Sonnet 506k／寫作 Opus 401k／查核 Sonnet 394k／fresh 驗收 Sonnet 307k；修正＝主對話（未計）；機械鏈與批 2 最後驗收由主對話事後補。
  **神岡「往下一層」取捨與被字數擠掉的已查證素材（紅隊 R12，供西屯／豐原／潭子／后里／北屯／大雅取用）**：1935 新竹—臺中大地震（區公所死者 537／傷 2,150／房屋近 3,000 棟／規模 7.1、屯仔腳斷層經新庄里；氣象署引震災誌神岡庄 508 人／規模 6.9〔Mw 7.2〕；事典記三城門震後市區改正拆除；追悼碑 1936 神岡路 2 號、1935-05-22 追悼會〔庄長呂季園〕）；區公所高程 207.2／110 公尺與鄉志三地形區；入水口 1939 整修與〈豐榮水利之碑〉、1977 石岡水壩後改引；事典引 1733 合約 9,300 兩／十分之八歸張振萬／萬定汴；張達京「番駙馬」（事典）、七品京官（水利署）、萬興宮長生祿位、晚年東西保水利糾紛 1768 碑；岸裡國小古碑〈勒買番榖示禁碑〉〈埤圳水份碑〉；1771 潘敦仔卒（事典〈敦仔〉生卒 1705–1771；原記 1770，2026-11-10 批 10 潭子 prep 更正）；1785 大社社學；文書四處典藏；筱雲軒 1878 命名；林振芳 1905 逝世與後藤新平慰問書（圖說有）；岸裡公學校 1916 分校／1918 獨立／升旗臺 1929；農水會存檔頁下埤灌溉神岡、大雅各一部分約 1,000 餘甲。正文無「往下一層」互指外的展開：割地範圍只寫阿河巴、入水口只一句「在豐原區」、不寫溫雨量與清泉崗句、不寫 921 傷亡。
  **批 2 欠帳（不在本批動）**：①`themes/earthquake` 主題頁「2007 年開放成園區」須改「2004-09-21 保存館開放、2007-09-21 全區開放營運」、「地表裂開近百公里」與 80／85／91.9／100／105 公里多套並存須改不寫數字或改「約 105 公里（園區官網）」（霧峰查核 R4）；②霧峰說書稿禁則欄漏 7 條、神岡漏 11 項（正文無違規，字數無餘裕；後頁寫手照計畫 §4-B 走）；③大里批（批 8）需另找官方一手處理草湖溪河床斷層現場位置〔2026-11-09 批 8 結案：官方證不到＝不寫，大里頁只引《大里市史》斷層通過東部、健民橋受損；地調所三站無法覆核〕；④太平批（批 11）找車籠埔命名地官方一手；⑤后里批（批 12）處理「潘敦仔 750 甲」；⑥說書稿禁則欄出現「不寫林爽文、拍瀑拉、樸仔籬社群、清泉崗」（神岡）：若說書稿日後抽出對外公開，這四個禁止語會外露，標記備查。**批 2 兩頁已機械鏈完成、commit 前由主對話移除 `.git/info/exclude` 在製品擋名單；批 2 上線驗證（push→CI→`verify_live_images.py`）尚未跑。**
- 2026-09-29：**批 2 整批 Opus 最後驗收 GO**（高 0／中 3／低 9；報告＝`~/MyWork/_workspace/geo-tc-b2/final-acceptance.md`）。push 前主對話已改三處中項：霧峰 L111 刪「不同用途」（後頁照抄句）；神岡 L105／L138 契字引文補主詞子句「張振萬自己能出工本開築埤圳之位，」；神岡 L103「假契」改為轉述柯志明（雍正元年「可能沒有實施」、張耀琨與臺博館版本「很有可能是假契」，鄭螢憶不完全同意）。改後神岡 5,014 字（模板 §A 4,500–5,200 內，人工口徑 4,900 超出來源同上）、霧峰 4,871 字；兩頁 fact_gate 條目不變、全過。BOCH 6.1 手填標題「古物」最後驗收已開檔核實。計畫 §4-B 補 TREIF 原市區分項、921 當時「市」的稱呼、清曆年底月份換算、契字主詞與假契出處。
  **批 3（和平）prep 必讀＝該報告 C 節 15 條**（和平直接用到第 5、6、11、12 條：和平當時是「臺中縣和平鄉」，分項死亡疾管署 24／TREIF 41），照批 2 形制寫進 `tc-b3-common-heping.md` 文末「附：臺中批 2 之後補的 15 條」。另：`tc-b2-final-acceptance.md` 標題寫「T1、T5、T6、T7 總論頁」是批 1 殘留，批 3 複製時改成該批總論代號。
- 2026-09-30：**批 2 上線＝4/29 驗證全綠**。commit 7cf441c＋最後驗收修正 commit；CI run 36593382246 綠；霧峰、神岡兩頁與 hero live 200、`taichung.html` 轄區列「4 / 29」；`verify_live_images.py` 2,011 張中 29 條「大小不符」全是既有頁漂移（同批 1，open-item geo-live-local-webp-size-drift），臺中 0 條；`towns_status.py taichung --check-images` 無失敗。批 2 subagent 合計 ≈ 3.77M（prep Sonnet 522k＋506k；寫作 Opus 444k＋401k；查核 Sonnet 353k＋394k；fresh 驗收 Sonnet 309k＋307k；機械鏈 Sonnet 206k；最後驗收 Opus 327k）＝≈ 1.9M／頁（含 prep ≈ 0.5M／頁，批 1 無此項）。**停手，等 David 說「繼續」開批 3（和平，單區）**。
- 2026-10-17：**批 3 和平 commit＝5/29**（單區批；寫作到 fresh 驗收在雲端 session 做〔2026-10-17，分支 `claude/taichung-heping-b3-s89rix`〕，生圖、圖片鏈、build、commit 拉回本機；頁＋hero 同一 commit；**4,997 字**〔高於人工口徑 4,900 約 1.98%，來源＝查核中 1 八仙山同頁三組起訖並陳、中 2 裡冷語支詞條內不一、說書稿禁則補項、驗收後補市府頁來源；b2 final C 第 14 條 ≤2% 不退件；模板上限 5,200〕／教學 35.6%／圖 10／源 44；`fact_gate --fetch`「✓ 128 條全部指得到；命中 91、無法取得 37」〔37＝民政局 xlsx／xls、人口 SPA、水利署壩堰表 PDF、LIHI PDF、公路局簡報 PDF、疾管署 PDF、國家公園署 PDF、BOCH 1.2 大檔逾時，查核端人工開檔皆成立〕；`check-duplicate-titles.sh` 通過；查核 Sonnet **高 0／中 2／低 12**〔中 1 八仙山林保署同頁 1914／1915–1963／八O年代停伐只採一說、中 2 事典〈裡冷部落〉概述澤敖利 vs 名稱欄賽考利克——皆已修〕；fresh 驗收 Sonnet **一次 GO**〔高 0／中 1／低 14；中＝臺中市政府〈區公所〉頁記 103-12-25「改為自治區」，說書稿「和平官方頁查無」不成立——已補 sources #44 並改正文市府頁那段與說書稿禁則句〔雲端版 L136、L196，母本拿掉 `hero: false` 後為 L135、L195〕；低 14 條留最後驗收〕；golden「國家公園」新頁進榜（和平）、既有 19 組排序零改變已 `--write`（20 組）；`--check-images` 臺中 5 頁共 43 張逐張驗過全過、零 429、去重閘 `images_bad=[]`〔雲端 VM 對 upload.wikimedia.org 限流，圖片 200 留本機驗，已驗〕；hero `taichung-heping` 一次生成通過（low、重試 0 次；成圖無文字、無人物、無災害畫面，母本 `hero: false` 已刪並覆蓋回 `_workspace/geo-tc-b3/heping.md`）；Drive 新夾 `taichung-heping`（ID `1lfbpDu_-bU6dEmVMNH0pSf7kjiI828Gt`，腳本回報「直接授權（writer）」給 channel-deployer SA；本批 hero 1＋圖 10 共 11 檔上傳、逐檔比對通過）；手填標題 7 條〔自動抓不到的 4 條：水利署《現有水庫壩堰概況》PDF、LIHI 馬鞍審查報告 PDF、谷關工務段〈台8臨37便道管制緣由及目前管制概況〉簡報 PDF、國家公園署〈百岳分級〉PDF；站名一樣被抓成全站標題的 3 條：中華郵政〈特120德基水庫郵票〉、武陵農場〈簡介與歷史〉、茂林區代表會〈簡介〉〕，其餘 29 條自動抓到、8 條舊條目沿用；`fetch_source_titles.py` 全掃時順帶重寫的無關舊條目與頂端 5 條人工條目搬位已還原，只留本批 36 條 URL）。計畫回填：§1-A 市級頁不準句補 4 處（第一座拱壩、客家人湧上山、七十公里落差一千公尺、雪山在境內）；§2-A T2／T3／T10 列補定稿註（五座與壩堰座落、馬鞍廠房交東勢、白冷圳分段查定、下游只寫到石岡壩、南勢里區公所自相矛盾）；§2-B 第 10、19、29 列補定稿註；§3 批 3 列補 46.86%；§4-B 和平條改寫為三條（電廠群與德基、中橫與谷關—德基段、921 在和平）＋新立「八仙山與白冷圳入水口」；§5 補註；§7 補和平實例。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b3/`；查核＝`_workspace/geo-tc-b3/heping-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`heping-acceptance.md`、修正紀錄＝`heping-fixes.md`、寫作端回報＝`heping-writer-report.md`、回填清單＝`plan-backfill.md`；紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b3-heping-20261017.md`。額度：prep Sonnet 716k／寫作 Opus 477k／查核 Sonnet 358k／fresh 驗收 Sonnet 342k；修正＝雲端主對話（未計）；機械鏈 Sonnet 163k；最後驗收 Opus 218k。**最後驗收（本機 Opus）**：首判 NO-GO，高 1＝L143 谷關—德基段「仍在審查」是 2023-09 狀態寫成現在式（2024-02-16 行政院已核定可行性研究）→ 改「交國發會審查」，計畫 §4-B 同步；順手改低 2 條（L125 去引號、圖 9 圖說出處改 Commons 檔案描述）；修完重跑機械閘即 push（報告＝`_workspace/geo-tc-b3/final-acceptance.md`，B 可抄段落表、C 批 4 補 15 條在內）。
  **後頁（東勢批 5、石岡批 6、新社批 9）要帶走的**：①馬鞍發電廠房行政區（東勢頁核對：LIHI／維基寫和平、OSM 反查東勢區慶福里）；②台電主站 `www.taipower.com.tw`、公路局 `thb.gov.tw`、交通部、東勢林區管理處、web.archive.org 在雲端 VM 取不到——後頁若需原文在本機開；③被字數擠掉的已查證素材：地方制度法 83-4 條與 2014-01-29 公布日、BOCH 和平 8 筆分類與七家灣「海拔最高之遺址」、事典〈集團移住〉三期分法、黃漢貴、谷關分廠 2008-10-25 啟用與 18→21.28 萬瓩、武陵 1969-11-01 更名、白冷圳文化景觀 2016-01-14／2016-03-30。
  **批 3 欠帳**：①雪山圖（`IMGP3241-雪山.jpg`）Commons 無座標，圖說已改「自武陵農場旅遊路線眺望」；②說書稿禁則欄未補的通用項（五座全名、虛構不對應真實人物、不引張良棟、八里與里數、白冷圳日期、佳陽屬梨山里）照 b2 final C 第 13 條放 §4-B，不在頁面補。
- 2026-10-17：**批 4 大肚 commit＝6/29**（頁＋hero 同一 commit；4,905 字〔人工口徑上限 4,900、硬線 4,500–5,200 內；fresh 驗收後補「（黃豐隆撰）」6 字所致〕／教學 35.7%／圖 7／源 32；`fact_gate --fetch`「✓ 84 條全部指得到；命中 68、無法取得 16」；查核 Sonnet 高 0／中 3／低 16〔中＝水裡社等三社今址句、454 人社員缺轉折、速覽自評收束句；主對話全修，紀錄＝`_workspace/geo-tc-b4/dadu-fixes.md`〕；fresh 驗收 Sonnet **一次 GO**（高 0／中 0／低 9）；golden 零改變（`test-search.js` 全過、未動 `search-golden.json`）；`--check-images` 兩區全過；手填標題 3 條〔Gutenberg《裨海紀遊》、文化局《走讀臺中・烏日庄》PDF、牛罵頭協進會〈尋找大肚山史前人類的足跡〉PDF〕，另 7 頁區公所／事典／維基文庫標題由腳本自動抓到。Drive 新夾 `taichung-dadu`（`1tmP5oatsJwse186g_Sbd9pg47kL9KCvF`，腳本回報「直接授權（writer）」給 channel-deployer SA）。計畫回填：§2-A T4／T5／T6／T7 列與水系分段、§2-B 第 7、24 列、§3 批 4 列、§4-B 拍瀑拉條整條改寫成大肚定稿口徑〔後五頁照抄前先貼 `dadu.md` L101–L111〕、§7 大肚實例；紅隊 R1–R14 寫作前改項已落實於定稿並回改計畫原文，R15–R18 上線時回填已套用。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b4/`；查核＝`_workspace/geo-tc-b4/dadu-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`dadu-acceptance.md`、紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b4-dadu-20261017.md`。額度：prep Sonnet 683k、寫作 Opus 375k、查核 Sonnet 490k、fresh 驗收 Sonnet 399k、修正＝主對話（未計）、機械鏈＝Sonnet 約 0.2M（含兩區，自估）、最後驗收＝Opus 0.33M（GO）。**欠帳**：sources 第 3、18 條未用（孤兒），下次動母本時移除（現在移除會使 sources 全部重編號、factmap 對號失效）。）
- 2026-10-17：**批 4 西屯 commit＝7/29**（頁＋hero 同一 commit；4,958 字〔高於人工上限 4,900 約 1.2%，<2% 並陳修正超量不退件，硬線內〕／教學 35.0%／圖 7／源 32；`fact_gate --fetch`「✓ 110 條全部指得到；命中 63、無法取得 47」〔47 條多為中科大事紀 PDF 掃描檔、議會 PDF、xls，交查核端人工開〕；查核 Sonnet 高 0／中 3／低 12〔中＝速覽「中科都在區內」與跨區口徑衝突、「張廖一姓有三座祠堂」、「二期兩側面積官方查無」被彰化縣政府二林中科基地報告推翻；主對話全修，紀錄＝`_workspace/geo-tc-b4/xitun-fixes.md`〕；fresh 驗收 Sonnet **一次 GO**（高 0／中 1／低 7；中項＝L106 區公所四至「同」李文良表一，實少「南至大姑婆」，已改「相近，只少南至大姑婆」並同改探究 3 年份與清武家廟敘述）；golden 零改變；`--check-images` 兩區全過；手填標題 16 條〔中科〈大事紀要〉附件 PDF 10 份（88–91、92、93、101、102、103、104、111、113 上、113 下；前三份為圖檔掃描、目視頁首標題）、臺中市議會兩份專案報告 PDF、李文良〈清代臺灣岸裡社熟番的地權主張〉PDF、客語辭典〈生廖死張〉PDF、BOCH 考古遺址 JSON、東海大學永續處〈學校沿革〉〕。Drive 新夾 `taichung-xitun`（`1LCeuKN8xc6xgtgakUZETskqr4k3aRa7Q`，直接授權 writer）。計畫回填：§2-A T13 列、§2-B 第 6 列〔1701／1716／張廖家廟／產業園區／水湳／東海大學定稿註〕、§3 批 4 列、§4-B「中科臺中園區」條整條改寫〔後大雅、后里照抄前先貼 `xitun.md` L111–L113〕並新立「三座名字相近的祠堂」「水湳機場原址整體開發區」「臺中產業園區與筏子溪」「說書稿禁則通用口徑」四條、§7 西屯實例；紅隊 R1–R14 已落實於定稿，R15、R16 已套用。**給後頁的 as-of／待核**：①中科管理局大事紀記 2025-03-05 擴建二期廢止徵收案，西屯頁未寫（大雅頁自核）；②彰化縣政府二林中科基地報告轉引規劃報告書的一期 331.03（縣 138.31／市 192.72）、二期 81.83（縣 44.55／市 37.28），為二手轉引的規劃值，大雅、后里要用須另開規劃報告書一手；③大事紀 94/06/27 后里園區、95/01/03 七星農場（OCR 未目視）供批 12。查核＝`_workspace/geo-tc-b4/xitun-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`xitun-acceptance.md`、紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b4-xitun-20261017.md`。額度：prep Sonnet 648k、寫作 Opus 446k、查核 Sonnet 418k、fresh 驗收 Sonnet 310k、修正＝主對話（未計）、機械鏈＝同上（兩區合計）、最後驗收＝Opus 0.33M（GO）。）
  **批 4 機械鏈備註**：①`fetch_source_titles.py` 全掃會重寫無關舊條目並把頂端人工條目搬位（批 2、3 教訓再現：本次多出 73 增 11 刪），已還原、只保留本批 51 條 URL；②`towns_status.py taichung --check-images` 本次僅 神岡區 第 0 張 429，`curl -sI` 單獨重驗 200 即過；③兩區 hero 各生 1 張、一次成功、零重試；兩張 hero 皆無文字、無人像；大肚 hero 遠景畫出海面與遠山（母本只寫海岸平原與大肚溪、未寫遠山）、西屯 hero 畫了帳篷形教堂與園區廠房，主體地景與母本相符，未重生，若要更貼母本可 `--force` 重生一次。
- 2026-10-17：**批 4 上線＝7/29 驗證全綠**。commit 7563c96＋最後驗收修正 5176584；CI run 39042795767 綠；大肚、西屯兩頁與 hero live 200、`taichung.html` 轄區列「7 / 29」；`verify_live_images.py` 2,038 張中 29 條「大小不符」全是既有頁漂移（同批 1–3，open-item geo-live-local-webp-size-drift），臺中 0 條。**最後驗收（本機 Opus 286k＋複驗）**：首判 NO-GO，高 2 皆在大肚 T4 段——①貓霧捒社族別是事典內部兩說（〈大肚王〉巴布薩族 vs 人物詞條〈阿甲〉id=8608 等拍瀑拉族），不是「事典 vs 文資局」，sources 第 18 條孤兒〈阿束社〉換〈阿甲〉；②連橫 1670 與嘉慶以後遷埔里被寫成同一事的不同年份（「相差約一個半世紀」，附二第 16 條型），改「其他來源寫到的遷埔里年代都在嘉慶以後」；中 1 大肚四至補維基西屯、伸港；西屯低 1（53.08 公頃＝擴建區納入保稅）；計畫 §2-A T4 補黃叔璥《臺海使槎錄》、刪梧棲「沙轆社活動範圍」。定點複驗 GO。修後大肚 4,961 字／35.6%、西屯 4,958／35.0%（貼線，後頁照抄西屯段勿再加字）。報告＝`~/MyWork/_workspace/geo-tc-b4/final-acceptance.md`（B 可抄段落表；**C 節 16 條＝批 5 共同段「附五：臺中批 4 之後補的 16 條」**）。批 4 subagent 合計 ≈ 4.8M（prep 683k＋648k／寫作 375k＋446k／查核 490k＋418k／fresh 399k＋310k／機械鏈 197k／最後驗收 295k）。欠帳：大肚 sources 第 3 條未用、dadu-factmap 未列 8608（L101 無數字，閘不抽）。**下一步＝批 5（東勢・梧棲），停手等 David 說「繼續」。**
- 2026-10-22：**批 5 東勢 commit＝8/29**（頁＋hero 同一 commit；**4,988 字**〔人工口徑上限 4,900 約 1.8%，<2% 並陳修正超量不退件，硬線內〕／教學 35.5%（1,772 字）／lede 84／圖 7／源 33；`fact_gate --fetch`「✓ 106 條全部指得到；命中 60、無法取得 46」〔46＝PDF、xls／xlsx、CSV、TCMB 本機索引等腳本抓不到的來源，查核與驗收端人工開檔核實〕；`check-duplicate-titles.sh` 通過；ai_prose 0；查核 Sonnet **高 0／中 4／低 12**〔中 1 大埔腔辭典句「多數版本」與「大埔腔版另列和平」、中 2 東勢線段缺線名別稱與林保署原句後半「還建造了銜接臺中與東勢的鐵路」、中 3 五年級木材題只引一份來源、中 4 說書稿禁則缺項；主對話全修，紀錄＝`_workspace/geo-tc-b5/dongshi-fixes.md`〕；fresh 驗收 Sonnet **一次 GO**（高 0／中 1／低 10；中＝馬鞍句「壩在和平區」本頁無來源，已改「〈和平區〉頁記馬鞍壩在和平區，廠房屬哪一區，所列來源沒有交代」）；golden「客家」新頁進榜（東勢）、既有 19 組排序零改變已 `--write`（20 組）；`--check-images` 東勢 7 張全過（同次掃描神岡第 6 張 Wikimedia 429，`curl -sI` 單獨重驗 200）；hero `taichung-dongshi` 一次生成通過（low、重試 0 次；大甲溪河階、山城、金門橋型石拱橋、林業園區貯木池與舊製材廠、東側林山，皆母本有寫；無文字、無人物、無災害、無火車），母本 `hero: false` 已刪；Drive 新夾 `taichung-dongshi`（ID `1FKMJ0BqrNRlDQa0zUhnyUpgM7Lpknmh4`，腳本回報「直接授權（writer）」給 channel-deployer SA；hero 1＋圖 7 共 8 檔上傳、逐檔比對通過）；手填標題 5 條〔主計處 109 年客家人口通報 PDF、教育部〈臺灣大埔腔客家語簡介〉PDF、客委會巧聖仙師廟與新丁粄節兩份文史資料 PDF、TREIF 921 災損 CSV〕，其餘區公所／市府新聞／客家雲／數位典藏／觀光署等標題由腳本自動抓到）。計畫回填：§1-A 市級頁不準句補 ⑦⑧（〈臺中市〉「日本人修了連接臺中與東勢的鐵路」來源是林保署園區頁無年代句、不可抄也不可直接駁成「日治沒有鐵路」；「東勢…成了木材的轉運中心」分戰前戰後）；§2-A T2／T3／T10／T15 列補定稿註（T3 馬鞍核對結果＝不判區、T15 標題改「停駛後路廊轉為東豐自行車綠廊，跨三區」）；§2-B 第 9、10 列（枋寮→枋料、1913 賴來事件刪、921 改疾管署 322／TREIF 358、高接梨三說標「未寫」、豐原木材集散補文資局原句）；§3 批 5 列；§4-B 東勢線整條改寫並新立「客家山城」「新丁粄節與巧聖仙師廟」「東勢林業文化園區與八七水災」「921 與文資」四條、馬鞍與和平條補核對結果；§5 補註；§7 補東勢實例。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b5/`；查核＝`_workspace/geo-tc-b5/dongshi-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`dongshi-acceptance.md`、修正紀錄＝`dongshi-fixes.md`、寫作端回報＝`dongshi-writer-report.md`；紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b5-dongshi-20261021.md`（R1–R18 寫作前改、R19–R22 上線時回填，已套用）。額度：prep Sonnet 0.73M（harness 計；被額度切斷續跑一次，agent 自估 1.2M）／寫作 Opus 0.46M／查核 Sonnet 0.42M／fresh 驗收 Sonnet 0.35M；修正＝主對話（未計）；機械鏈＝Sonnet 0.27M（兩區合計）；最後驗收＝Opus 0.30M（兩區合計）。）
- 2026-10-22：**批 5 梧棲 commit＝9/29**（頁＋hero 同一 commit；**4,998 字**〔人工口徑上限 4,900 約 2.0%，來源＝並陳修正與說書稿禁則補項超量，貼 ≤2% 線，b2 final C 第 14 條不退件；模板上限 5,200〕／教學 36.2%（1,807 字）／lede 69／圖 7／源 36；`fact_gate --fetch`「✓ 108 條全部指得到；命中 52、無法取得 56」〔56＝鎮志與區公所、港務分公司、市府 PDF（多為圖檔掃描）、xlsx／xls 等腳本抓不到的來源，查核與驗收端人工目視核實〕；`check-duplicate-titles.sh` 通過；ai_prose 0；查核 Sonnet **高 0／中 3／低 11**〔中 1 特定區面積句作者掛成「都市發展局說明書」實為港務分公司說明書（載於都發局網站）、中 2 三個面積缺說話者與時點、中 3 說書稿禁則缺項；主對話全修，紀錄＝`_workspace/geo-tc-b5/wuqi-fixes.md`〕；fresh 驗收 Sonnet **一次 GO**（高 0／中 2／低 8；中 1 範圍圖引文「河堤堤頂」實為「河堤頂」〔開圖 300dpi 目視〕、中 2 T9 園區段「本頁所列官方來源」後頁照抄會懸空；皆零加字修正；另 2025-12-30 市府公告實為「擬定」細部計畫案公開展覽，正文已改「公告展覽的擬定細部計畫面積約 19,469.1003 公頃，剔除兩處另擬細部計畫」）；golden 未進榜（既有排序零改變，`--new` 兩頁一次列全）；`--check-images` 梧棲 7 張全過；hero `taichung-wuqi` 一次生成通過（low、重試 0 次；防風林、排水溝與農田、老街廟宇、海埔沙灘、防波堤與港池、碼頭、倉儲與園區廠房；無文字、無人物、無公司標誌；**備註**：成圖的碼頭起重機與遠處幾艘無字船是提示詞所加，母本只寫碼頭、倉儲轉運專業區，未寫起重機與錨泊船，主體地景相符、未重生，若要更貼母本可 `--force` 重生一次），母本 `hero: false` 已刪；Drive 新夾 `taichung-wuqi`（ID `1KOm6b5lNw_32G8m-Exn9WtM9rYytUg-f`，「直接授權（writer）」給 SA；hero 1＋圖 7 共 8 檔上傳、逐檔比對通過）；手填標題 14 條〔梧棲鎮志九份 PDF（境域、地質與地形、水文、歷史沿革概況、商業及金融、臺中港的興建過程、清代的梧棲港、臺中港之營運與特定區之開發、〈重建臺中港〉）、〈梧棲好所在〉走讀小冊、港務分公司《臺中港港區範圍圖》PDF、差別容積管制說明書 PDF、特定區細部計畫公展宣傳單 PDF、大庄媽北港進香回鑾遶境變更廢止公告 PDF〕，另檔管局〈潮起潮落五十年〉頁（腳本只抓到「歷史文章」共用標題）與關連產業園區頁（標題只有「首頁」）手改成具體名稱；其餘自動抓到）。**`fetch_source_titles.py` 全掃再度重寫無關舊條目並搬位（批 2–4 教訓再現，+145／−65 行），已整檔還原、只插入本批兩區 53 條 URL，現 diff 為純新增。**計畫回填：§2-A T4 梧棲格改判（鎮志沿革篇有沙轆社出處但維持只寫〈大肚區〉一句）、T9 列（刪「梧棲為港區主體」，標題改港務分公司原話）；§2-B 第 14 列改寫成定稿口徑（定名四份用字、帆船貿易鎮志兩寫法、老街、面積並陳、園區與關連園區、網域）；§3 批 5 列；§4-B「臺中港」條整條改寫為七點（沿革分層、定名與清代港口、港區範圍與「河堤頂」、特定區三套面積、園區、文資六筆、照抄補丁）；§5 補註；§7 補梧棲實例。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b5/`；查核＝`_workspace/geo-tc-b5/wuqi-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`wuqi-acceptance.md`、修正紀錄＝`wuqi-fixes.md`、寫作端回報＝`wuqi-writer-report.md`；紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b5-wuqi-20261021.md`（R1–R15 寫作前改、R16–R20 上線時回填，已套用）。額度：prep Sonnet 0.71M（harness 計；被額度切斷續跑一次，agent 自估 1.2M）／寫作 Opus 0.38M／查核 Sonnet 0.40M／fresh 驗收 Sonnet 0.36M；修正＝主對話（未計）；機械鏈＝Sonnet 0.27M（兩區合計）；最後驗收＝Opus 0.30M（兩區合計）。）
- 2026-10-22：**批 5 欠帳／給後頁**（東勢＋梧棲，commit 前主對話移除 `.git/info/exclude` 四行擋名單；push→CI→`verify_live_images.py` 尚未跑）。
  **照抄前必做（正本行號＝母本拿掉 `hero: false` 後）**：①**梧棲 T9 段＝`wuqi.md` L111–L121（龍井批 7、沙鹿批 8、清水批 10）**：連 L111 一起貼（「文資局」「港務分公司」定義在 L111、「檔管局」定義在 L115）；「鎮志」略稱共 5 處（L113×3、L117×1、L121×1）一律換「梧棲鎮志」；L121「管理局頁與法規沿革沒寫設立年」是梧棲頁的指稱，抄時改成各頁自己的說法；L119 的 19,469.1003 公頃是 2025-12-30 市府公告、115-01-05 起公開展覽 30 天的**擬定**細部計畫案面積，不是核定現行面積，抄前先查是否已核定（教學特點兩處「2025 年市府公告」未加「擬定」，字數貼頂）；範圍圖原話是「河堤頂」，定稿前曾誤引「河堤堤頂」，勿從舊稿抄。②**東勢 T10／T15 段＝`dongshi.md` L104–L118（石岡、豐原批 6，新社批 9）**：縮寫補全名（客委會＝臺中市政府客家事務委員會、客家委員會＝行政院客家委員會、文資局＝文化部文化資產局、林保署＝農業部林業及自然保育署，因 L110／L112 沒在段內定義）；東勢線段（L112）補「當時屬臺中縣東勢鎮」；921 段（L116）TREIF 358 補「2014 年 7 月 29 日更新」；豐原、石岡自己補日治八仙山森林鐵道一句（林保署〈八仙山〉）與綠廊起點在石岡區（觀光署地址石岡區石城街1號），定稿因字數未補；L118 馬鞍句「〈和平區〉頁記…所列來源沒有交代」是東勢頁的指稱，石岡、新社抄半句時自己改，且不得把馬鞍廠房寫在任何一區；L114 林保署「還建造了銜接臺中與東勢的鐵路」並陳是處理〈臺中市〉該句的範例（計畫 §1-A ⑦⑧）。③〈臺中市〉「連接臺中與東勢的鐵路」「東勢…成了木材的轉運中心」兩句已記入計畫 §1-A，各區頁不得照抄。
  **給後頁要帶走的事實**：梧棲——塗葛堀、水裡港屬龍井；梧棲漁港座落清水區（農委會 103-10-17 農漁字第 1031314962 號公告地號在清水區海濱段臨港小段）；臺鐵臺中港車站在清水區（維基）；梧棲鎮志 PDF 是圖檔掃描、OCR 不可靠，引句要目視；特定區第四次通盤檢討 2026-01 公開展覽（頁面未寫）；鎮志開港篇「沙轆社在康熙六十年（一七二二年）改為迴馬社」換算錯（康熙 60 年＝1721），沙鹿頁不引；說明書作者是港務分公司，不是都發局；檔管局兩篇專文作者不同（陳怡行／林聖峰）、專文「占地50公頃」筆誤不引；原住民人口 1,353 不是拍瀑拉後裔人數。東勢——馬鞍廠房行政區已核＝不判區；批 3 和平條「後頁要帶走的」② 回填：台電主站要瀏覽器 UA、林保署 `recreation.forest.gov.tw` 與 `forest.gov.tw` 可直接開、`tsfs.forest.gov.tw` 連不上，公路局與 web.archive.org 本輪未開；高接梨起源 66 年／64–65 年／64 年三說並陳（農業部同站兩條目＋農改場）、不寫面積與產值；入墾五套說法不擇一；〈東勢聖家堂十字苦像〉BOCH 行政區欄誤植豐原區，按區篩會漏；`caseId` 的 20190718 不是文化景觀公告日（2019-06-14）；東勢客家文化園區 2026-06-01 起閉館，現況句掛「2026 年 10 月查」；〈臺中市〉標「客家委員會八仙山林場報導」查無原頁，句型最接近林保署園區頁；說書稿被字數擠掉的素材：東勢站 47 年 2 月興建與全線 1958-03-14 開工（維基單源）是不同對象、觀光署「80 年 9 月鐵路停駛」、綠廊 2003 石岡段旅客服務中心、江俊龍簡介的張達京敘事與神岡定稿不一致。
  **兩頁 fresh 驗收未處理的低項**：東勢——①L106 劉文進「乾隆末葉」是渡臺時點，探究 3 仍把它排進「開墾」時間軸（建議題幹改「各份紀錄各寫了什麼動作」）；②圖說生態池（貯木池已成野鳥昆蟲棲息環境）與金門橋（糯米橋做法）的細節正文沒有對應敘述（來源指得到，邊界）；③說書稿禁則缺項（段 1：東勢站 47 年 2 月興建與全線開工不同對象、觀光署 80 年 9 月、不寫末班車情緒、虛構敘事者字樣；段 2：新丁粄節 9／12 年並陳、江俊龍張達京不採、廟數不寫；段 4：921 全臺口徑互指〈霧峰區〉、文資件數數字）；④藝術題「照這個順序畫四格連環圖」——客委會原文沒說順序、也不只四項，建議「選四項」；⑤L112 缺「當時屬臺中縣東勢鎮」與兩件 T15 配套（見上）。梧棲——①T9 段「鎮志」5 處（見上）；②說書稿禁則缺「老街範圍兩說」「設立年無官方一手」，且第 2 段仍寫「鎮志 18.4063 倒數第二」，與教學特點已改成掛整句「居倒數第二，僅略大於石岡鄉」兩處口徑沒對齊；③〈自然地理〉296 字低於派工單 350–450 字（素材不足收短，不建議加字）；④L110「文資局」早於 L111 定義（T9 段從 L111 起貼不受影響）；⑤五年級題「1845 塭前開港、1860 年代安良港、1887 改泊塗葛堀」題內沒標國史館；⑥圖 3 朝元宮、圖 7 大庄浩天宮、圖 6 中港分處（辦公樓，不是園區本體）正文未點名；⑦L121「臺中港頁」指臺中港科技產業園區頁，前句主詞是管理局，易誤讀；⑧老街範圍鎮志說未補（國史館一說）。
  **批 6 起派工單附條建議（東勢驗收第 7 點）**：重抽 factmap 要全表並排印出核對、不只看閘過；壓字時刪「互指括號」要連帶檢查該互指是否是唯一支持這個事實的出處（馬鞍案）；壓字時刪「行政層級括號」要補回別處；教學比貼 35% 時，補字只能同節等量。
  **批 5 機械鏈備註**：①hero 兩張各一次成功、零重試；②`fetch_source_titles.py` 全掃教訓同批 2–4；③`towns_status.py taichung --check-images` 本次僅神岡第 6 張 429（批 4 是第 0 張，Wikimedia 限流隨機落點），`curl -sI` 單獨重驗 200 即過；④批 5 暫存在 `~/MyWork/_workspace/geo-tc-b5/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（`acc-`／`chk-`／`dongshi-`／`wuqi-` 前綴，含大量下載來源），最後驗收後主對話可整批清。**下一步＝批 5 整批 Opus 最後驗收、commit／push／CI／`verify_live_images.py`，之後停手等 David 說「繼續」開批 6（豐原・石岡）。**
- 2026-10-22：**批 5 整批 Opus 最後驗收（0.30M）首判 NO-GO → 主對話修完**（報告＝`~/MyWork/_workspace/geo-tc-b5/final-acceptance.md`）。高 1＝梧棲特定區句（T9 正本）三錯：同一說明書自記「61年擬定面積廣達17,674.37公頃」只寫了鎮志 17,692.55、刪「初定時」後丟掉 1972 時點、「2015 年第三次通盤檢討」把 95 年起分階段的通檢壓成單年（19,668.6858＝第三階段，104 年）→ 整句等量改寫並陳 17,674.37（梧棲鎮志記 17,692.55）、「第三次通檢第三階段（2015）」，計畫 §4-B 臺中港 ④ 同步。中 1＝東勢《東勢鎮志》掛「臺中市政府文化局」（只是國家文化記憶庫上傳單位，編者＝東勢鎮志編輯委員會、陳炎正主編）→ 改「國家文化記憶庫的《東勢鎮志》」。低順手改：梧棲短稱「國史館（電子報）」→「文獻館（電子報）」7 處；教學兩處特定區方塊改用 19,668.6858（2015 年通檢，不用擬定案公展值）；說書稿「不寫全縣最小」→「兩個名次各標出處」；東勢圖 3 圖說「每年」刪；計畫 §4-B 東勢線②客家雲只記「停駛」、③「閉館」不加「整建」、縮寫定義行號、T10 正本行號改 L104–L110。改後東勢 4,988／35.5%、梧棲 4,997／36.1%；factmap 重抽（東勢 105、梧棲 104 條）`fact_gate --fetch` 全過。**C 節 12 條＝批 6 共同段「附六：臺中批 5 之後補的 12 條」**。批 5 subagent 合計 ≈ 5.2M（prep 0.71＋0.73／寫作 0.38＋0.46／查核 0.40＋0.42／fresh 0.36＋0.35／機械鏈 0.27／最後驗收 0.30；東勢 prep 被額度切斷一次、SendMessage 續跑）。
- 2026-10-22 03:5x：**批 5 上線＝9/29 驗證全綠**。commit 6e71b44＋最後驗收修正 d80ec8d；定點複驗 GO；CI run 39657243953 綠；東勢、梧棲兩頁與 hero live 200、`taichung.html` 轄區列「9 / 29」、梧棲 live 頁含 17,674.37（修正版）；`verify_live_images.py` 2,054 張中 29 條「大小不符」全是既有頁漂移（同批 1–4，open-item geo-live-local-webp-size-drift），臺中 0 條；`towns_status.py taichung --check-images` 僅神岡 #3 Wikimedia 429，`curl -sI` 單獨重驗 200。**下一步＝批 6（豐原・石岡），停手等 David 說「繼續」**；批 6 prep 範本＝`~/MyWork/_workspace/geo-tc-briefs/b5/tc-b5-prep-common.md`（改批號、兩區重點；共同段文末加「附六：臺中批 5 之後補的 12 條」＝`geo-tc-b5/final-acceptance.md` C 節）。

- 2026-10-27：**批 6 豐原 commit＝10/29**（頁＋hero 同一 commit；**4,940 字**〔人工口徑上限 4,900 約 0.8%，fresh 驗收後為守教學 ≥35% 等量補字；硬線內〕／教學 35.0%（1,727／4,932 起算，補字後 0.3504）／圖 8／源 39；`fact_gate --fetch`「✓ 105 條全部指得到；命中 84、無法取得 21」〔21＝民政局人口 xlsx／面積 xls、疾管署 PDF、TCMB 本機索引等腳本抓不到的來源，查核與驗收端人工開檔核實〕；`check-duplicate-titles.sh` 通過；ai_prose 0；查核 Sonnet **高 1／中 1／低 9**〔高＝維基引用書《臺中市志》實為《豐原市志》，5 處；中＝縣治只寫區公所版、維基另有「縣治由員林遷至豐原鎮」；主對話全修，紀錄＝`_workspace/geo-tc-b6/fengyuan-fixes.md`〕；fresh 驗收 Sonnet **一次 GO**（高 0／低 9；修正逐條驗 PASS，整批最後驗收見下）；golden：豐原未進任何既有 golden 榜，`test-search.js` 全部通過（23 項斷言區塊、golden 20 組）、既有排序零改變、**未動 `search-golden.json`**；`--check-images` 豐原 8 張全過（同次掃描東勢區第 2 張 Wikimedia 429，`curl -sI` 單獨重驗 200）；hero `taichung-fengyuan` 一次生成通過（low、重試 0 次；大甲溪北岸盆地城鎮、東側破碎丘陵與一處平頂台地、舊鋼桁大甲溪鐵橋〔橋面無車〕、日式木造官舍群與縣府大樓型辦公樓、葫蘆墩公園型綠地與小溪，皆母本有寫；無文字、無人物、無火車），母本 `hero: false` 已刪；Drive 新夾 `taichung-fengyuan`（ID `1XmSH4JG3_L6dChmTj13ZJ5U_51ln9K4s`，腳本回報「直接授權（writer）」給 channel-deployer SA；hero 1＋圖 8 共 9 檔上傳、逐檔比對通過）；手填標題 2 條〔維基〈豐原區〉、〈豐原車站 (臺灣)〉的 `action=raw` 網址〕，其餘區公所／文資處／市府新聞／NMTH／國小官網／高公局等標題由腳本自動抓到）。計畫回填：§2-A T2／T15 列補定稿註與兩件配套已補（林保署同頁兩寫法，原「來源沒寫是否通豐原」前提作廢）；§2-B 第 9 列「取豐葦原（維基）」更正為 NMTH 典藏網〈豐原鳥瞰圖〉說明（單源）、「1905 設站」更正為 1904／1905 並陳、漆藝分工結案（豐原＝木胎漆器、蓬萊塗在神岡）、《臺中市志》→《豐原市志》；§3 批 6 列；§4-B 新立「豐原・葫蘆墩總論」12 小項、「臺中三大聚落」補豐原未寫、東勢線 ⑥ 補已補；§7 補豐原實例（160,830／41.1845／約 3,905；人口第 6、面積第 12、密度第 12）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b6/`；查核＝`_workspace/geo-tc-b6/fengyuan-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`fengyuan-acceptance.md`、修正紀錄＝`fengyuan-fixes.md`、寫作端回報＝`fengyuan-writer-report.md`；紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b6-fengyuan-20261027.md`（R1–R14、R21–R22 寫作前改，R15–R20 上線時回填，已套用）。額度：prep Sonnet 0.54M／寫作 Opus 0.37M／查核 Sonnet 0.28M／fresh 驗收 Sonnet 0.30M；修正＝主對話（未計）；機械鏈＝Sonnet 0.23M（實計，兩區合計）；最後驗收＝Opus 0.33M（GO）。）
- 2026-10-27：**批 6 石岡 commit＝11/29**（頁＋hero 同一 commit；**4,996 字**〔人工口徑上限 4,900 約 2.0%，來源＝樸仔籬族別四套並陳、壩尺寸互斥與三套 921 死亡數並陳修正超量，貼 ≤2% 線，b2 final C 第 14 條不退件；模板上限 5,200〕／教學 35.9%（1,790 字）／圖 7／源 33（fresh 驗收後刪圖 8〔921 Earthquake Park，正文已無對應句〕，圖 8→7）；`fact_gate --fetch`「✓ 95 條全部指得到；命中 56、無法取得 39」〔39＝民政局人口 xlsx／面積 xls、疾管署 PDF、水利處 PDF、區公所電子書與旅遊日記 PDF、TREIF CSV、主計處 PDF 等，查核與驗收端人工開檔核實〕；`check-duplicate-titles.sh` 通過；ai_prose 0；查核 Sonnet **高 0／中 3／低 12**〔中 1 壩高與容量三套互斥未標、中 2 客家 47% 誤標「2018 年底資料」〔區公所該句無時點〕、中 3 探究 2「19 道溝」是假設題；主對話全修，紀錄＝`_workspace/geo-tc-b6/shigang-fixes.md`〕；fresh 驗收 Sonnet **一次 GO**（高 0／低 9；主對話等量改 L1–L3 與刪圖 8）；golden：石岡未進任何既有 golden 榜，既有排序零改變（與豐原同一次 `test-search.js` 通過、**未動 `search-golden.json`**）；`--check-images` 石岡 7 張全過；hero `taichung-shigang` 一次生成通過（low、重試 0 次；大甲溪河谷與石岡壩型低矮閘門壩、三層河階果園、傳統合院聚落、碾米穀倉型老建築、支流匯入，皆母本有寫；無文字、無人物、無災害、無火車），母本 `hero: false` 已刪；Drive 新夾 `taichung-shigang`（ID `1CSrYmZYOdJnb_33TEEMdPSs8Dam6PGRC`，腳本回報「直接授權（writer）」給 channel-deployer SA；hero 1＋圖 7 共 8 檔上傳、逐檔比對通過）；手填標題 3 條〔石岡區公所電子書 PDF、旅遊日記 PDF、水利署圖書館 books_71060〔委託研究《石岡壩增加通洪面積及力排砂可行性研究》〕〕，其餘標題由腳本自動抓到）。計畫回填：§2-A T2／T11／T15 列補定稿註（T11 列名「噶哈巫族樸仔籬社群」更正為只採維基一說、族別四套並陳）；§2-B 第 20 列更正五處（族別、土牛主詞與出處、壩 921 以水利署圖書館摘要為主、死亡三套、國家紀念地）並補文資件數（歷史建築 2／古物 1／古蹟 0）；§3 批 6 列；§4-B 新立「石岡（總論）・樸仔籬社群（T11）」「土牛與土牛民番地界碑」「石岡壩」「石岡 921 與壩體」「客家與土牛客家文化館」「東勢線配套與文資件數」六條；§7 補石岡實例（13,561／18.2105／約 745；人口第 28、面積第 23、密度第 23；65 歲以上 25.44% 第 2）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b6/`；查核＝`_workspace/geo-tc-b6/shigang-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`shigang-acceptance.md`、修正紀錄＝`shigang-fixes.md`、寫作端回報＝`shigang-writer-report.md`；紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b6-shigang-20261027.md`（R1–R10、R12–R16、R18–R22 寫作前改，R11、R17、R23、R24 上線時回填，已套用）。額度：prep Sonnet 0.67M／寫作 Opus 0.34M／查核 Sonnet 0.36M／fresh 驗收 Sonnet 0.27M；修正＝主對話（未計）；機械鏈＝Sonnet 0.23M（實計，兩區合計，與豐原共用）；最後驗收＝Opus 0.33M（GO）。）
- 2026-10-27：**批 6 欠帳／給後頁**（豐原＋石岡；commit 前主對話移除 `.git/info/exclude` 四行擋名單；push→CI→`verify_live_images.py` 尚未跑）。
  **照抄前必做（正本行號＝母本拿掉 `hero: false` 後的實際行號；查核／驗收報告引用的行號是修正輪前的，石岡因刪圖 8 的 6 行加刪 `hero: false` 1 行共差 7 行、豐原差 1 行，以此處為準）**：①**石岡 T11 段＝`shigang.md` L104（族名四套）、L106（五小社、社寮角社今址、遷埔里、正名 as-of）**——新社（批 9）照抄前先貼這兩行，並按 fresh 驗收第 10 項可抄性表處理：**可抄**＝事典〈樸仔離社〉句與人物詞條句（先補「可視為巴宰族的亞群」「社寮社又名社寮角社」，頁面已補）、文資處句、事典五小社句（至「五小社」）、遷埔里兩精度句、正名 as-of 句（上線時重查「2026 年 10 月查」）；**要換成新社自己的**＝L104 首句「石岡區的平埔族群」（換主詞）、區公所〈歷史沿革〉引文句（換新社區公所實查或刪）、維基〈石岡區〉句（換〈新社區〉實查）、L106「五小社中今址在石岡區的是社寮角社…」句（改寫水底寮社慶西里、山頂社中正里、大湳社大湳里與協成里，事典原話；茅噠社事典內部不一，不寫）；L104、L106 的「石岡區公所」都帶全名，新社要改名不能原樣貼。②**社名異寫**：事典 7234（潘景文）逐字記「「朴仔籬社」有異寫「樸仔籬社」」，可用來交代異寫；樸仔離（事典詞條名）／樸仔籬／朴仔籬／朴子籬／樸子離口（神岡定稿）無來源明說三者同一，不寫推論。③**豐原段**（潭子批 10、后里批 12、北屯批 13、大雅批 15）：東勢線＋配套＝`fengyuan.md` L120（可直接貼給潭子、后里；要寫「起點」自補維基〈豐原車站 (臺灣)〉端點站句並標維基）；木材集散＝L122（可貼潭子、后里、北屯）；入水口三時期＝L128（可貼大雅、北屯；不重寫割地換水）；921＝L130（句型照〈霧峰區〉，換鄉鎮名與數字，先開疾管署 PDF 表二核對）。貼豐原句時縮寫補全名（文資處、高公局、水保署、林保署、經發局）。④**不寫清單**：豐原不寫客家山城、樸仔籬社群、割地換水因果、臺中三大聚落、北屯區四至；石岡不寫豐原細節、林爽文、新番社、割地換水、馬鞍廠房座落。
  **給後頁要帶走的事實**：豐原——維基〈豐原區〉引用書是《豐原市志》（計畫與派工單口誤《臺中市志》）；「豐葦原」只有 NMTH 典藏網〈豐原鳥瞰圖〉說明（維基與區公所都沒有）；朴口遺址年代兩版（高公局 2018 稿／中時 2020-03-28 報導引考古團隊；官方 2020 稿 502 未能覆核），潭子（國 4 豐潭段另一端）要寫須標；BOCH 6.1 按豐原區篩會多 2 筆誤植（東勢聖家堂十字苦像、貝珠衣〔保管處臺中市政府，臺灣大道三段 99 號，西屯區〕）；TCMB《葫蘆墩季刊》把頭墩、中墩、墩腳並列，與區公所指認不同；林保署同頁記「1926 年八仙山出張所改為營林所台中出張所」（改名，非遷移）。石岡——樸仔籬五小社座落（水底寮、山頂、大湳在新社）、事典總論與人物詞條族別、正名 as-of；土牛碑文資三件（1930 法令頒布年、2013-08-01 登錄一般古物、2020-07-08 指定重要古物）分開，文資處簡介內 3.33／3.3 兩種換算比例；石岡壩尺寸互斥（頁面只引水利署現頁有效容量 141.7 萬）；921 石岡三套 177／174／179；「國家紀念地」改為區公所電子書圖說有「國家震災景觀紀念地」稱呼、文資處與文資局清單無此身分；客家 47% 區公所無時點；〈和平區〉L139「水利署《現有水庫壩堰概況》（2001 年底）」與石岡「經濟部水利處（今水利署）」稱呼待統一（只記一行，未改和平頁）。
  **文資資料備註**：①BOCH（`data.boch.gov.tw`）本輪豐原 prep 當天 16:3x–17:1x 斷線、17:17 恢復；石岡 prep 下午斷線約 40 分鐘後恢復、十表完整下載；fresh 驗收自取遇 WAF 資安通知頁，改用查核端副本（`_workspace/geo-tc-b6/{fengyuan,shigang}-chk-boch*`、`shigang-chk-src/boch-*.json`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0））。批 5 舊檔 `geo-tc-b5/*boch-*.json` 只含 6 表。下輪派工單先寫「BOCH 自取受阻就用既有十表副本，不偽裝 UA」。②BOCH 斷線時改用文資處（`tchac`）分類頁清單（加 `&page=N&`）交叉；文資處頁與 BOCH 公文字號常差一字（豐原木胎漆器），字號一律以 BOCH 為準或不寫。
  **兩頁 fresh 驗收未處理的低項**：豐原——①速覽首句已補回「臺中市的」（兩頁皆是；驗收建議非同名區可放寬為「句內含臺中市即可」，已記計畫 §7）；②朴口遺址只引 2018 稿；③說書稿縣治錨點未與 L126 並陳同步；④東勢線起點端點站句；⑤圖 6 豐榮水利之碑 Commons 原檔 530×945 解析度偏低。石岡——①探究 1 題幹「同一個…族群」預設各來源講同一群、氣候圖只有兩月均溫（已改「氣溫雨量簡圖」）；②說書稿禁則缺項（新社三小社、為界＝民番地界、劉文進生平、森林鐵道兩寫法等，通用口徑放計畫 §4-B）；③社名異寫一句（見上）。
  **批 6 機械鏈備註**：①`fetch_source_titles.py` 全掃再現批 2–5 教訓（多出 128 增 77 刪、頂端人工條目搬位），已還原、**只合入本批兩區 URL 的 43 條**（自動 38＋手填 5），`git diff scripts/source-titles.yaml` 僅增行、零刪除；②全掃約 10 分鐘會超過單一前景指令上限，要放背景；③`towns_status.py taichung --check-images` 本次僅東勢區第 2 張 429，`curl -sI` 單獨重驗 200 即過；④hero 兩張各一次成功、零重試；⑤批 6 暫存在 `~/MyWork/_workspace/geo-tc-b6/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（`acc-`／`chk-`／`fengyuan-`／`shigang-`／`fx-`／`tmp-prep-` 前綴與 `PROGRESS.md`）。
- 2026-10-27：**批 6 整批 Opus 最後驗收 GO**（0.33M；報告＝`~/MyWork/_workspace/geo-tc-b6/final-acceptance.md`；高 0／中 0／低 2）。每頁另抽前兩關沒碰過的事實：豐原 11 件全對、石岡 13 件錯 2 件（皆低）→ 主對話已改：石岡 L108「登錄理由稱它是」→「指定理由稱它是」（2020 為指定）、L110「（石岡區公所作石岡水壩）」→「（區公所也寫石岡水壩）」（區公所兩種都寫）。計畫同步 4 處：§4-B 土牛條「指定理由」、§4-B T11 ⑤ 社名改引事典 7234「朴仔籬社有異寫樸仔籬社」、§2-A T11 大題名改「樸仔籬社群（族別四套並陳）」、東勢線條刪「抄前補『當時屬臺中縣東勢鎮』」（數位典藏原頁無「東勢鎮」）。行政區獨立核：葫蘆墩圳入水口在河岸界上，頁面只寫「文資處記在豐原區」正確；石岡壩壩軸跨石岡區石岡里與東勢區埤頭里（OSM），頁面只寫「水利署記」正確。B 表：T11 可直接抄給新社＝事典總論句、人物詞條句、五小社句、遷埔里句、正名句；文資處句要補文件名〈土牛民番地界碑〉；新社三社遷埔里精度不同（山頂社 19 世紀，大湳、水底寮 19 世紀中葉），不可照抄石岡「19 世紀」。**批 7 prep 必讀＝該報告 C 節 15 條**（照批 6 形制寫成共同段「附七：臺中批 6 之後補的 15 條」）。批 6 subagent 合計 ≈ 3.7M（prep 1.21＋寫作 0.71＋查核 0.64＋fresh 0.57＋機械鏈 0.23＋最後驗收 0.33；含兩區 prep 紅隊）。
- 2026-10-27 19:2x：**批 6 上線＝11/29 驗證全綠**。commit 498c58a＋最後驗收修正 ea5d027；CI run 40494464311 綠（約 4 分，CI 增量快取生效）；豐原、石岡兩頁與 hero live 200、`taichung.html` 轄區列「11 / 29」、石岡 live 頁含「指定理由稱它是」（修正版）；`verify_live_images.py` 2,071 張中 29 條「大小不符」全是既有頁漂移（同批 1–5，open-item geo-live-local-webp-size-drift），臺中 0 條；`towns_status.py taichung --check-images` 僅豐原 #7 Wikimedia 429，`curl -sI` 單獨重驗 200。暫存＝`~/MyWork/_workspace/geo-tc-b6/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（批 7 prep 只讀 final-acceptance.md C 節）。**下一步＝批 7（東區・龍井），停手等 David 說「繼續」**。
- 2026-10-28：**批 7 東區 commit＝12/29**（頁＋hero 同一 commit；**4,954 字**〔人工口徑上限 4,900 約 1.1%，來源＝並陳修正與說書稿禁則補項超量，<2% 不退件；硬線內〕／教學 35.5%／圖 7／源 44；`fact_gate --fetch`「✓ 103 條全部指得到；命中 90、無法取得 13」〔13＝民政局人口 xlsx／面積 xls 12 條＋2008 遶境公告掃描 PDF 1 條，查核與驗收端人工開檔、目視核實〕；`check-duplicate-titles.sh` 通過；查核 Sonnet **高 0／中 2／低 7**〔中＝段末收束句 3 句、說書稿禁則漏項；主對話全修，紀錄＝`_workspace/geo-tc-b7/dong-fixes.md`〕；fresh 驗收 Sonnet **首判 NO-GO（高 1）**＝五年級即用「標出北側新民街倉庫群（1935 至 1937 年改建）」把 8、10 號倉庫的改建年代套到整個新民街倉庫群（整群文資處簡介是 1935–1945）→主對話等量改「標出新民街 8、10 號倉庫（1935 至 1937 年改建）與 20 號倉庫群」並刪維基句「在現址」→**定點複驗 GO**；golden：「媽祖」榜新頁進榜（東區進榜，yilan-wujie 被擠出前 10，既有頁相對排序零改變）；`--check-images` 東區 7 張全過；手填標題 4 條〔2008、2018 兩張遶境公告 PDF、樂成宮廟方〈歷史沿革〉與〈遶境〉兩頁同標題改寫〕）。計畫回填：§2-A T1 列、§2-B 東區列旁註、§3 批 7 列、§4-A ✓、§4-B 新增「東區（總論）・新庄仔、省城與東區成立」「東區・臺中驛周邊倉庫群與後站」「東區・帝國製糖與臺中糖廠」「東區・樂成宮與旱溪媽祖遶境十八庄」「東區・921 與文資件數」、§7 批 7 實例。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b7/`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b7-dong-20261028.md`（R1–R16）；查核＝`_workspace/geo-tc-b7/dong-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、修正＝`dong-fixes.md`、驗收＝`dong-acceptance.md`、寫作回報＝`dong-writer-report.md`。額度：prep Sonnet 0.68M／寫作 Opus 0.48M／查核 Sonnet 0.32M／fresh 0.30M＋定點複驗約 0.05M；機械鏈（本 Sonnet，兩區合計）約 0.4M（自估）。
- 2026-10-28：**批 7 龍井 commit＝13/29**（頁＋hero 同一 commit；**4,991 字**〔人工口徑上限 4,900 約 1.9%，來源＝百年志同書互斥並陳修正超量，貼 <2% 線，b2 final C 第 14 條不退件〕／教學 36.4%／圖 7／源 34；`fact_gate --fetch`「✓ 91 條全部指得到；命中 30、無法取得 61」〔61＝百年志 PDF 34、台電兩頁 403 共 9、民政局人口 xlsx／面積 xls、簡報與漁業報告與農業部公告 PDF 等，查核端 60 條全部自己重新下載開檔核實，無一條引文不存在〕；`check-duplicate-titles.sh` 通過；查核 Sonnet **高 0／中 2／低 8**〔中＝面積 34.8→38.0377 只引一半（同書歷史住民篇另記 38.2487）、五年級即用「茄投庄改名」無說話者；主對話全修，紀錄＝`_workspace/geo-tc-b7/longjing-fixes.md`〕；fresh 驗收 Sonnet **一次 GO（高 0／中 1／低 8）**＝中 1 L98 只引百年志「本區無經常流水之溪水」一半→主對話等量改引同書河川章「烏溪於本區麗水里附近入海」；golden：龍井未進任何既有榜（同批 `refresh-search-golden.js --new` 兩頁一次列全，只有東區進「媽祖」榜）；`--check-images` 龍井 7 張全過；手填標題 8 條〔百年志、區公所 2019 簡報、葉高華〈1920 年地名大變革〉、農業部公告附表、市政會議魚苗放流報告 5 份 PDF，BOCH 1.3、3.2 兩個 JSON，文資處龍井區清單標「龍井區清單」〕）。計畫回填：§2-A T4、T9 列、§2-B 龍井列旁註、§3 批 7 列、§4-A ✓、§4-B 拍瀑拉條①改「〈歷史沿革〉帕瀑拉、〈地理環境〉拍瀑拉」＋新增「龍井・龍目井、區名與水裡社」「龍井・臺中港龍井段」「龍井・臺中火力發電廠」「龍井・面積與百年志同書互斥」「龍井・大肚溪口與麗水漁港」、§7 批 7 實例。紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b7-longjing-20261028.md`（R1–R17）；查核＝`_workspace/geo-tc-b7/longjing-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、修正＝`longjing-fixes.md`、驗收＝`longjing-acceptance.md`、寫作回報＝`longjing-writer-report.md`。額度：prep Sonnet 0.63M／寫作 Opus 0.43M／查核 Sonnet 0.35M／fresh 0.30M；機械鏈見東區條。
- 2026-10-28：**批 7 欠帳／給後頁**（東區＋龍井；commit 前主對話移除 `.git/info/exclude` 四行擋名單；push→CI→`verify_live_images.py` 尚未跑）。
  **照抄前必做（正本行號＝母本拿掉 `hero: false` 後的實際行號；查核／驗收報告引用的行號是拿掉前的，差 1 行，以此處為準）**：①**東區 T1 倉庫群與後站＝`dong.md` L117、L119**（南區批 12、西區批 9、北區批 11）：L117 末句「維基記新站體座落在東區新庄里，地址仍登錄在中區綠川里」與〈中區〉L117 逐字同，可直接貼；L115 新庄仔句不可直接貼（各寫各那一層）；L119 8、10 號與 11–17 號的年代要分開，**不得把 1935–1937 改建套整個新民街倉庫群**（fresh 驗收 NO-GO 的高項）；20 號本棟依 BOCH registerReason 是戰後改建、1917–1919 是群組層級。②**東區 T5 遶境＝`dong.md` L125**（大里、太平；先補庄頭自己的 2021 另筆）：2018-12-03 同張公告與〈大甲區〉L117、〈梧棲區〉L123 一致、公告影像目視過（8 項名單）。③**東區糖廠＝L121**（糖業題材頁）：首句「高雄市〈橋頭區〉頁已寫過…」與 `qiaotou.md` L88 逐字同。④**龍井 T4 水裡社＝`longjing.md` L107**（沙鹿批 8、清水批 10）：首兩句與族名並陳可直接貼，〈大肚區〉L101、L125 同寫「龍井區公所寫「帕瀑拉」」，**應加「〈歷史沿革〉」限定**（龍井區公所〈地理環境〉寫「拍瀑拉平族」；大肚頁已上線，本批不改，沙鹿、清水引用時自己限定；若要順手修大肚頁，另開定點修正）。⑤**龍井 T9 臺中港段＝L109、L111**（沙鹿、清水）：與〈梧棲區〉L117、L103、L109 用字一致；貼 L111 前先帶〈梧棲區〉L117 的「港務分公司〈歷史沿革〉寫…」與行政院／交通部文號，沙鹿頁引用前先補縮寫「港務分公司」定義；烏溪／大肚溪（L93、L99、L115）只是各來源各用字，不能當兩名定義貼，後頁要寫兩名關係改貼〈大肚區〉L97。
  **給後頁要帶走的事實**：東區——①臺中車站三處座落（前站國定古蹟文資局中區；新站體東區新庄里、地址中區綠川里；後火車站歷史建築地址欄中區、所在地理區域東區），南區、北區寫車站周邊用〔西區無：BOCH 西區 32 筆沒有車站與倉庫群，2026-11-09 批 9 西區查定〕；②傳統工藝 4.2〈漆藝〉（賴作明，東區）、豐原木胎漆器、神岡蓬萊塗＝臺中三筆漆工藝，〈漆藝〉簡介的 1916 山中工藝所指臺中市區；③BOCH 倉庫群同筆 addresses 東區／landlotList 中區；④2018-12-03 公告影像目視確認 8 項名單（大甲、梧棲、東區、南屯、新社頁共用）；⑤區公所〈歷史沿革〉「合併成立「東區」」句沒寫年份，1945 是段落歸屬，後頁寫「區公所該段記…」；區公所〈歷史沿革〉前半（荷西、明鄭、清初）主詞是南屯、西屯，雍正 10 年（1731）換算對不上，不直述成東區；⑥國家漫畫博物館不在東區、園區官方名是營運方「臺中驛鐵道文化園區」（2.9 公頃，「臺中舊站鐵道文化園區」查無）、新民街倉庫群 2023-07-25 點交／2026-07-24 開工現況（字數刪，要寫掛 as-of）；⑦說書稿被字數擠掉的已查證素材見 `dong-writer-report.md`（後頁要用須重查）。龍井——①百年志 PDF（274 頁、區公所 2011）是一手、可逐頁目視，比梧棲鎮志 OCR 可靠；沙鹿（批 8）水裡社社域含梧棲、沙鹿一部分（百年志）；清水（批 10）塗葛堀 1887 同年（〈梧棲區〉L109）；②**百年志面積 34.8／38.2487／38.0377 三數互斥**，另 7.091×4.908＝34.80（fresh 驗收自算，書中沒明說，34.8 疑為寬×長的粗估），後頁（沙鹿、清水、南屯）若引龍井面積變動不得單用 34.8、不寫「填海增加多少」；③百年志同書自相矛盾處要先限定篇章：地形章「本區無經常流水之溪水」對河川章烏溪「於本區麗水里附近入海」、GT 併聯日 79-05-29／81-05-28、第八號機 86-12-31 對台電 86.06.27、「機組已增至12部」對台電 14 部；④區公所〈地理環境〉也寫「大正九年改制合併各區為「龍井庄」」，後頁引「三區合併」不要只掛百年志；⑤事典「沒有水裡社社名詞條」：搜尋「水裡社」共 40 筆，第一頁 20 筆全是人物詞條，後 20 筆採查核端結論（fresh 驗收分頁參數沒打通）；⑥獅頭製作公告日：文資處 2018-10-12（府授文資遺字第 10702359671 號）、BOCH 4.2 同文號 registerDate 格式異常「1070-12-26」，後頁一律以文資處為準並標主詞；⑦台電頁 `curl` 預設 UA 回 403（919 byte），瀏覽器 UA 被權限分類器擋，本輪 fresh 驗收未繞過、以查核端 2026-10-28 副本覆核，下輪派工單先寫「台電頁取不到就用既有副本」；⑧共同段附一第 2 條「本頁同型」前段仍是批 6 豐原文資清單、accept-common「本頁專屬」兩列要派工訊息補，批 8 起共同段要改；⑨區公所〈歷史沿革〉「南端以大肚溪與彰化市為界」錯（彰化縣伸港鄉），百年志「南屯區」無來源支持，龍井與南屯、烏日無共界。
  **兩頁 fresh 驗收未處理的低項**：東區——①說書稿禁則仍缺：段 1 國家漫畫博物館不在東區、園區官方名、「古蹟只有 8、10 號」明文；段 3「1826 只有廟方」、921 句缺「當時的臺中市東區」「2014-07-29 更新」「全臺口徑互指〈霧峰區〉」、文資句缺「漆藝簡介的 1916 指臺中市區」、四至缺「區公所記」；三段寫「虛構敘事者註明」而非「虛構、不對應真實人物」（皆正文沒寫到對應事，依批 2 final C 第 13 條記低）；②第四市場圖（圖 6）正文只在 L129 名單列一次館名，圖說的「1932 年創設的干城町消費市場」正文沒有；③L123 《彰化縣誌》1832／1836 與座數可能是纂成與刊行兩件事，無法覆核；④建議計畫把「通用口徑在 §4-B、禁則欄只列頁面特有禁項」寫進模板 §E-0。龍井——①說書稿禁則缺：段 1「龍目井傳說三版標相傳」、段 2 範圍圖三項（標「臺中發電廠」、南段沿龍井大排、無行政區界）、段 3 機組表民國年換算、國家級濕地無法覆核、麗水漁港第二類候潮港；②L147「三區合併」只掛百年志政事篇，教學上略失準（區公所〈地理環境〉同頁也寫合併）；③L116「另一種法定指定」可更穩改「另一個公告」；④factmap #18 已改引 BOCH 1.1 的 `govInstitution`，建議共同段註明「否定句（清單沒有 X）的 factmap 引文改指 BOCH 十表之一的表名或留『互指』」。
  **批 7 機械鏈備註**：①hero 兩張各一次成功、零重試（無文字、無人像；東區 hero 畫出後站舊站房、倉庫列、糖廠煙囪、樂成宮與旱溪河床；龍井 hero 畫出台地崖、西瓜田、雙榕古井、河口潮間帶、漁港與電廠煙囪，煙囪無排煙、無標誌）；②Drive 新建子夾 `taichung-dong`（`1C_dwG2y6wf_j7rl-5simF-camZyyxqCm`）與 `taichung-longjing`（`1KmLhJAvv-TJ_Ox6buosl8gCEedDR2nrb`），上傳腳本回報兩夾皆「直接授權（writer）」給 `channel-deployer@waldorfcreatorhubdatabase.iam.gserviceaccount.com`；`upload_images_to_drive.py` 逐檔比對通過；③`fetch_source_titles.py` 全掃再現批 2–6 教訓（多出 143 增 73 刪），已還原、**只合入本批兩區 URL 的 54 條**（自動 42＋手填 12），`git diff scripts/source-titles.yaml` 僅增行（含新註解行「臺中批 7」）、零刪除；全掃超過單一前景指令 120 秒上限，仍要放背景；④`refresh-search-golden.js --new taichung-dong taichung-longjing` 結果「完全相同 19｜只是新頁進榜 1｜既有頁排序改變 0」，`--write` 後 `test-search.js` 全過；⑤`towns_status.py taichung --check-images` 東區、龍井全過，僅西屯、霧峰（既有頁）第一輪 Wikimedia 429、二次跑已無，單張 `curl -sI` 200；⑥批 7 暫存在 `~/MyWork/_workspace/geo-tc-b7/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（`acc-`／`chk-`／`dong-`／`longjing-`／`chain-`／`tmp-prep-` 前綴與 `PROGRESS.md`），最後驗收後主對話可整批清（用 `trash`）。**下一步＝批 7 整批 Opus 最後驗收、commit／push／CI／`verify_live_images.py`，之後停手等 David 說「繼續」開批 8（大里・沙鹿）。**
- 2026-10-28：**批 7 整批 Opus 最後驗收 GO**（0.30M；報告＝`~/MyWork/_workspace/geo-tc-b7/final-acceptance.md`；高 0／中 1／低 4）。每頁另抽前幾關沒碰過的事實 15 件，皆無硬錯。主對話已改（commit 9d263e8）：東區 L113「臺中市政府記 1946 年 1 月 21 日黃克立就任市長，並把 10 區整併…」（1-21 是就任日；維基引《臺中市志》另記 1946-02，計畫 §4-B 東區條同改並陳）；東區漆藝「保存者賴作明（文資處標「歿」）」；龍井「農業部 2025 年 2 月 7 日公告修正的」。計畫同步：§4-B 東區條刪「（總論）」、台電 403 用副本不偽裝 UA、§4-B 龍井面積條補說話者。**後頁注意**：南區（批 12）1881 擇定（市府）／1887 設府（〈中區〉）／1889 建城（市府）三年各掛動作；龍井 1745「甘仔轄」（水裡社土目）≠大肚王 Camachat；市府 1947 範圍句「太平市」是來源用後來的名稱（北屯、太平引用時標明）。照抄段：東區 T1／T2／T5／橋頭、龍井 T4／T9 全忠於正本。**批 8 prep 必讀＝該報告 C 節 17 條**（照批 7 形制寫成共同段「附八：臺中批 7 之後補的 17 條」）。批 7 subagent 合計 ≈ 4.0M（prep 1.31＋寫作 0.91＋查核 0.67＋fresh 0.60＋定點複驗 0.06＋機械鏈 0.23＋最後驗收 0.30）。
- 2026-10-28：**批 7 上線＝13/29 驗證全綠**。commit 8739535＋最後驗收修正 9d263e8；CI run 40636729072 綠；東區、龍井兩頁與 hero live 200、`taichung.html` 轄區列「13 / 29」、東區 live 頁含「黃克立就任市長」（修正版）；`verify_live_images.py` 2,087 張中 29 條「大小不符」全是既有頁漂移（同批 1–6，open-item geo-live-local-webp-size-drift），臺中 0 條；`towns_status.py taichung --check-images` 僅石岡 #1 Wikimedia 429，`curl -sI` 單獨重驗 200。暫存＝`~/MyWork/_workspace/geo-tc-b7/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（批 8 prep 只讀 final-acceptance.md C 節）。**下一步＝批 8（大里・沙鹿），停手等 David 說「繼續」**。
- 2026-11-09：**批 8 大里 commit＝14/29**（頁＋hero 同一 commit；**4,991 字**〔人工口徑上限 4,900 約 1.9%，來源＝並陳修正與補市史經濟篇等超量，<2% 不退件〕／教學 36.2%（1,809 字）／lede 91／圖 7／源 25；`fact_gate --fetch`「✓ 機械閘通過：76 條全部指得到（sources 25 條）；--fetch 引文命中 26、無法取得 50」〔50＝《大里市史》PDF、《看見大里杙》PDF、疾管署 PDF、民政局人口 xlsx／面積 xls、TREIF CSV、印刷廠 PNG，查核端 51 條全部自己開檔核實〕；`check-duplicate-titles.sh` 通過；ai_prose 0；查核 Sonnet **高 0／中 5／低 12**〔中 1 洪雅市史經濟篇另有直述、中 2 河港衰退漏經濟篇「嘉慶以後」、中 3 台中王朝 79 人與表 2-4-4 不一、中 4 「舊名大里杙」缺說話者、中 5 說書稿禁則欄漏項；主對話全修，紀錄＝`_workspace/geo-tc-b8/dali-fixes.md`〕；fresh 驗收 Sonnet **一次 GO（高 0／中 5／低 13）**＝補首見《大里市史》全名與「同一機關」具名、福康安市史 10/29 與維基 12/10 並陳、補「嘉慶以後」鹿港沙淤、補 `hero: false`；中 3 禁則欄缺項（字數頂上限）記進計畫 §4-B 林爽文條末供太平批；golden：大里未進任何既有榜（`test-search.js` 全過、既有排序零改變，未動 `search-golden.json`）；`--check-images` 大里 7 張全過；手填標題 5 條〔《大里市史》卷首與沿革篇／地理篇／經濟篇 3 份 PDF、《看見大里杙》PDF、印刷廠歷史沿革圖 PNG〕；Drive 新子夾 `taichung-dali`＝`19E8ambhR8BtXRD4QEnn_KprIxz2MF7bm`，上傳腳本回報「直接授權（writer）」給 `channel-deployer@waldorfcreatorhubdatabase.iam.gserviceaccount.com`）。計畫回填：§2-A T12 列、§2-B 大里列旁註（洪雅至少三寫、起事清曆 11 月下旬＝1787-01-10～01-18、河港至少五寫、1993 改標《看見》與市史大事記、印刷廠）、§4-B 新增「林爽文事件（總論）」（福康安市史 10/29 與維基 12/10 並陳；921 五套數字、台中王朝 79 人頁面不寫；說書稿禁則欄未補項）＋霧峰林家邊界條與「臺中三大聚落」條各補批 8 定稿、§7 批 8 實例（人口第 3、面積第 20、密度第 6）。**批 2 欠帳③（草湖溪河床斷層）結案＝官方證不到不寫**。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b8/`；查核＝`_workspace/geo-tc-b8/dali-check.md`、修正＝`dali-fixes.md`、驗收＝`dali-acceptance.md`、寫作回報＝`dali-writer-report.md`。額度（2026-11-08～09）：派工單骨架 Sonnet 0.30M（兩區合計）／prep 0.61M／寫作 Opus 0.55M／查核 Sonnet 0.39M／fresh 0.30M。
- 2026-11-09：**批 8 沙鹿 commit＝15/29**（頁＋hero 同一 commit；**4,963 字**〔人工口徑上限 4,900 約 1.3%，<2% 不退件〕／教學 35.06%（1,740 字，餘裕僅約 31 字）／lede 93／圖 7／源 41；`fact_gate --fetch`「✓ 機械閘通過：98 條全部指得到（sources 41 條）；--fetch 引文命中 70、無法取得 27」〔27＝民政局人口 39、面積 xls 41、市府專案報告 PDF 17 等，查核與驗收端皆自己開檔核實〕；`check-duplicate-titles.sh` 通過；ai_prose 0；查核 Sonnet **高 0／中 5／低 10**〔中 1 鎮志〈古蹟〉原句無「埔里」、中 2 營舍案機關掛法（臺中市政府登錄案）、中 3 營舍地址在大雅區而地號在神岡區、中 4 補回鎮志「看天田」限定、中 5 說書稿禁則欄漏項；主對話全修，紀錄＝`_workspace/geo-tc-b8/shalu-fixes.md`〕；fresh 驗收 Sonnet **一次 GO（高 0／中 2／低 9）**＝禁則欄補清泉崗三筆文資在大雅與清水與四至句（為守 35% 刪 L105 末句）、L131 改「按地址欄篩沙鹿區都是 0 筆」；「梧棲鎮志康熙六十年換算錯不引」沙鹿頁禁則未列（字數無餘裕、正文未引該句），照記進計畫 §4-B 清泉崗條；golden：沙鹿未進任何既有榜（同批 `test-search.js` 全過、不必 `refresh-search-golden.js`）；`--check-images` 沙鹿 7 張全過；手填標題 2 條〔市議會專案報告 PDF、BOCH 4.1 傳統表演藝術 JSON〕；Drive 新子夾 `taichung-shalu`＝`1pd-6TAtMiPMVxJr2KROn3qqk8RNWepwM`，同樣回報「直接授權（writer）」給 channel-deployer SA）。計畫回填：§2-A T4（黃叔璥同卷記「迴馬社」得名、1670 三寫）、T14（刪「機場跨區範圍待查證」）列、§2-B 沙鹿列（1670 出處改照 L94、L287；淡水廳廳治設沙轆結案＝官方支持不到不寫；「大學城」官方無此詞）、§3 批 8 列補「引龍井」、§4-B 新增「清泉崗機場（總論）」（可逐字照抄給清水、大雅的一句＝`shalu.md` L116 前半）＋「拍瀑拉」條⑤補批 8、§7 批 8 實例（人口第 11、面積第 13、密度第 14）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b8/`；查核＝`_workspace/geo-tc-b8/shalu-check.md`、修正＝`shalu-fixes.md`、驗收＝`shalu-acceptance.md`、寫作回報＝`shalu-writer-report.md`。額度（2026-11-08～09）：prep Sonnet 0.67M／寫作 Opus 0.53M／查核 Sonnet 0.33M／fresh 0.28M。
- 2026-11-09：**批 8 欠帳／給後頁**（大里＋沙鹿；commit 前主對話移除 `.git/info/exclude` 四行擋名單；push→CI→`verify_live_images.py` 尚未跑）。
  **〈大肚區〉他頁回改清單（本批不改已上線頁，只記此處，要改另開定點修正）**：①〈大肚區〉L101、L125「龍井區公所寫「帕瀑拉」」缺〈歷史沿革〉限定；②〈大肚區〉L101、L125「沙鹿區公所寫「巴布拉族」」缺〈歷史沿革〉限定（同站《沙鹿鎮志》〈地名探源〉〈行政區劃沿革〉寫「拍瀑拉」）；③〈大肚區〉L107、L131「沙鹿區公所記道光、咸豐年間」缺〈歷史沿革〉限定（鎮志〈古蹟〉寫「道光初年」）；④〈大肚區〉L107「四個區公所的沿革頁都沒有 1670」對沙鹿須限定為區公所〈歷史沿革〉（鎮志〈大事紀〉有一列、年號欄空白、無註）；⑤事典〈大甲西社事件再起〉對沙轆社 1732 的敘述（申冤後次日包圍縣衙）比〈大肚區〉L109 只取申冤更完整，日後回改可併補區公所〈歷史沿革〉「參與圍攻彰化縣城」並陳。
  **給太平（批 11）**：大里頁 L96／L98／L102／L104 照抄前要先補機關全名、把「同頁／同書／這場事件」改具名（修正輪已改多處，照現行母本貼）；L104 的「五個數」太平沒有，換自己的疾管署 109／TREIF 86，不抄字樣；台中王朝、奇蹟大樓、金巴黎等句不貼；林石結局他說（林慶弧註 26 對和珅奏摺）太平若寫林石要並陳。大里說書稿禁則欄缺項五句見計畫 §4-B 林爽文條末。**給清水（批 10）、大雅（批 15）**：機場一句照抄 `shalu.md` L116 前半（以現行版為準、不用派工單原版）；BOCH 6.1〈沙鹿鎮南勢坑遺址文化層斷面〉出土地沙鹿、distName＝清水區，清水文資段要寫明；清泉崗三筆文資（營舍＝大雅地址／神岡地號、聖潔教會＝大雅、大楊油庫＝清水）不算沙鹿。
  **未處理的低項與建議**：①沙鹿〈人文地理〉西勢寮 152 公頃看天田：鎮志正文引「民國七十六年台灣省政府農業林廳」農地利用綜合規劃，但註十五指清水鎮公所《清水鎮之農業》；2,012 公頃耕地註二十一指《農地利用綜合規劃─台中縣沙鹿鎮》頁六七、無年份——頁面照鎮志正文寫 1987，註腳不一致記此；②沙鹿 fresh 驗收建議：把「四至」「清泉崗三筆不算沙鹿」「康熙六十年不引」列為禁則欄不可被壓字數壓掉的白名單，派工時預留 ≥40 字專給禁則欄；③大里 fresh 驗收建議：共同段 §10 把「frontmatter 暫掛 `hero: false`」寫進驗收清單（本批大里漏掛即出現 towns_status ⚠，已補）；④大里寫作端另查出、正文未寫：市史 1901「改隸臺中廳大里杙區」對《看見大里杙》「臺中廳藍興堡大里杙街」、金城里里述 1993-11 人口逾 17 萬對市史「超過 15 萬」、卷首「原為平埔族之社域」（洪敏麟）；⑤沙鹿寫作端另查出、正文未寫：鎮志〈大事紀〉記 1946 年 1 月沙鹿街易名沙鹿鎮、〈行政區劃沿革〉寫 1945 年（同書兩寫）；靜宜校史室「近達三十甲」對校務資訊「三十餘甲」；BOCH 南管 3 筆（文資處 2 項）。
  **批 8 機械鏈備註**：①hero 機械鏈兩張各一次成功；沙鹿初版西緣斷層崖畫成峭壁，主對話改 prompt（緩坡、no cliffs）`--force` 重生一次，Drive 同 fileId 以 `files update` 換內容（md5 對上；上傳腳本同名即跳過、不會覆蓋）。初版描述（大里 hero 畫出河床礫灘、草湖溪匯流、東側竹林坑谷丘陵、老街廟宇與 1930 年代風格公所、長排菸葉倉庫群；沙鹿 hero 畫出東側紅土旱田與甘薯田、西緣斷層崖〔畫得偏陡峭〕、西側窄長平原的市街廟宇與小火車站、兩處大學校園、北端跑道與航廈，遠景有山脈剪影；皆無文字、無人像、無飛機）；②兩母本 `hero: false` 已刪，`towns_status.py` 不再出現「hero 暫時關閉」；③Drive 上傳腳本兩次皆「逐檔比對通過」，各上傳 8 檔（7 圖＋hero）；④`fetch_source_titles.py` 全掃再現批 2–7 教訓（多 192 增 139 刪），已還原、**只合入本批兩區 URL 的 41 條**（自動 34＋手填 7，含新註解行「臺中批 8」），`git diff scripts/source-titles.yaml` 僅增 42 行、零刪除；全掃超過 180 秒前景上限，仍要放背景；⑤`test-search.js` 全過（golden 20 組完全相同），不需 `refresh-search-golden.js`；⑥`towns_status.py taichung --check-images` 大里、沙鹿全過，僅東勢（既有頁）#5 Wikimedia 429，`curl -sI` 單獨重驗 200；⑦`build.py` 後 `taichung.html` 轄區列「15 / 29」；⑧批 8 暫存在 `~/MyWork/_workspace/geo-tc-b8/`（`dali-`／`shalu-`／`tmp-prep-`／`chain-` 前綴；`chain-*.bak` 為改動前備份，commit 確認後可 `trash`），最後驗收後主對話可整批清（用 `trash`）。**下一步＝主對話移除 `.git/info/exclude` 四行後 commit／push／CI／`verify_live_images.py`，之後停手等 David 說「繼續」開批 9。**
- 2026-11-09：**批 8 整批 Opus 最後驗收 GO**（0.34M；報告＝`~/MyWork/_workspace/geo-tc-b8/final-acceptance.md`；高 0／中 3／低 5 docs＋3 頁面）。每頁另抽 16 件前關沒碰過的事實，皆無硬錯；兩張 hero Drive md5 與本機一致。主對話已改（最後驗收修正 commit）：計畫 §4-B 林爽文條 TREIF「失蹤 55」→「重傷 55」（太平照抄欄名會錯）、「即今之大里區」不採→並陳、正本行號改 L94–L108、〈臺中國際機場〉／〈交通資訊〉兩頁日期分寫、OSM 句語意；沙鹿 L116「機場門戶變更案」→「機場西側門戶變更案」（4,965 字／教學 35.05%）並在計畫清泉崗條註明照抄不得截掉「西側」；大里 921 句缺收束句「兩套的計量對象與時間不同」，頁面不改、計畫註明太平照〈石岡區〉L112 保留。未改低項：沙鹿 L124 抄〈大肚區〉L109 掉「（清曆）」（教學比例會貼 35.00%）；大里竹仔坑兩段里述範圍不同、「臺中飛行場」維基另指水湳（給批 10、11、15）。**批 9 派工單補 17 條＝final-acceptance.md C 節**。
- 2026-11-09：**批 8 上線＝15/29 驗證全綠**。commit 899c523＋最後驗收修正 ce131d5；CI run 42505282595 綠；大里、沙鹿兩頁與 hero live 200、`taichung.html` 轄區列「15 / 29」、沙鹿 live 頁含「機場西側門戶變更案」（修正版）；`verify_live_images.py` 2,103 張中 29 條「大小不符」全是既有頁漂移（同批 1–7，open-item geo-live-local-webp-size-drift），臺中新頁 0 條；`towns_status.py taichung --check-images` 兩區全過。暫存＝`~/MyWork/_workspace/geo-tc-b8/`（下載快取上線後已移垃圾桶，`final-acceptance.md` 與紀錄 md 留存）。額度合計 ≈ 4.65M（骨架 0.30＋prep 1.28＋寫作 1.08＋查核 0.72＋fresh 0.58＋機械鏈 0.21＋最後驗收 0.34，不含主對話）。
- 2026-11-09：**批 9 西區 commit＝16/29**（頁＋hero 同一 commit；**4,989 字**〔人工口徑上限 4,900 約 1.8%，<2% 不退件；寫作端補完 5,105 後壓字〕／教學 35.86%／lede 108／圖 7／源 30；`fact_gate --fetch`「✓ 機械閘通過：103 條全部指得到（sources 30 條）；--fetch 引文命中 87、無法取得 15」〔15＝民政局人口 API xlsx 13 條、面積 xls 1 條、〈大忠里〉PDF 1 條〕；`check-duplicate-titles.sh` 通過；查核 Sonnet **高 0／中 5／低 7**〔中 1 國定古蹟範圍寫成只有州廳本體、中 2 州廳只寫 1913 招標漏 1912／1913 動工並陳、中 3 浴場年份寫法與區公所「明治36年」句、中 4 大和村「大正年間」誤併成第三套年份、中 5 說書稿禁則欄缺項；主對話全修，紀錄＝`_workspace/geo-tc-b9/xi-fixes.md`〕；fresh 驗收 Sonnet **一次 GO（高 0／中 1／低 9）**＝浴場句「沒有動詞」改「這句沒寫這年建了什麼」、速覽補回「舊臺中市（2010 年縣市合併前的省轄市）」定義，其餘低項未採者記 fixes.md 末節；golden：西區未進任何既有榜；`--check-images` 西區 7 張，僅 #6（國美館圖）Wikimedia 429，`curl -sI` 單獨重驗 200；手填標題 6 條〔〈大忠里〉PDF、州廳附件 PDF 4 份（2002 登錄／2006 指定／2019 國定指定／2019 廢止）、都發局〈審計新村〉存檔頁〕；Drive 新子夾 `taichung-xi`＝`1vAqpQH2eaGwjnYh1DHwH5LFsf9HXIOgQ`，上傳腳本回報「直接授權（writer）」給 `channel-deployer@waldorfcreatorhubdatabase.iam.gserviceaccount.com`）。計畫回填：§2-A T1 列（「柳川西側官署街」改「州廳座落西區；官署街官方無此詞；柳川方位不寫」＋西區是引 T1 的頁註記）、§2-B 西區列改寫（刑務所四筆、土庫三詞、大和村兩套年份、州廳 1912／1913 動工並陳、國定古蹟範圍照文化部 108-04-25 公告、2002／2006 兩張多案合併公告）、§4-B 東區倉庫群條「西區〔批 9〕」改「西區無」＋東區新庄仔條補指標、新增「西區・州廳、市役所與刑務所（總論＝中區）」條（含西區成立三說與町名差異）、§4-B 霧峰 921 條補西區 TREIF 1／2／16／47（疾管署表二無西區；頁面因字數未寫 921）、§7 批 9 西區實例（人口第 9、面積第 28、密度第 3、性別比 87.67 全市最低）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b9/`；查核＝`_workspace/geo-tc-b9/xi-check.md`、修正＝`xi-fixes.md`、驗收＝`xi-acceptance.md`、寫作回報＝`xi-writer-report.md`。額度（2026-11-09）：派工單骨架 Sonnet 0.38M（兩區合計）／prep 0.54M／寫作 Opus 0.41M／查核 0.30M／fresh 0.25M。
- 2026-11-09：**批 9 新社 commit＝17/29**（頁＋hero 同一 commit；**4,979 字**〔人工口徑上限 4,900 約 1.6%，<2% 不退件〕／教學 35.11%（貼 35% 線，後續修正要先算比例）／lede 97／圖 8／源 31；`fact_gate --fetch`「✓ 機械閘通過：104 條全部指得到（sources 31 條）；--fetch 引文命中 75、無法取得 29」〔「?」＝民政局人口 xlsx／面積 xls、疾管署 PDF、統計通報 PDF、農業局 PDF、BOCH 公告 PDF，查核端逐項人工核過〕；`check-duplicate-titles.sh` 通過；查核 Sonnet **高 0／中 6／低 10**〔中 1 事典 1761 設隘漏「或已」、中 2 養成所年份（文資局記 1913 年設養成所、陳列館為戰後所建）、中 3 探究 2「名字對不起來」改「只有一部分相同」、中 4 速覽河階補「維基記…跨三區」、中 5「1954 年起加引天輪發電廠尾水」越層刪、中 6 說書稿禁則欄缺項；主對話全修，紀錄＝`_workspace/geo-tc-b9/xinshe-fixes.md`〕；fresh 驗收 Sonnet **一次 GO（高 0／中 1／低 9）**＝說書稿禁則補「不寫事件全貌」「土牛溝只一句、互指〈石岡區〉」，為守 35% 刪〈自然地理〉紅土台地堆積層末句，「歷史建築含」「『或已』內層引號」小修，其餘低項未採者記 fixes.md 末節；golden：新社進「客家」榜（既有頁順序不變；兩頁一次 `refresh-search-golden.js --new taichung-xi taichung-xinshe`→`--write`，`search-golden.json` 改 2 行）；`--check-images` 新社 8 張全過；手填標題 4 條〔BOCH 九庄媽登錄／變更廢止／變更三份公告 PDF、農業局《日本香菇菌種及生產栽培考察報告》PDF〕，事典搜尋結果標題補「（新番社）」；Drive 新子夾 `taichung-xinshe`＝`19yY34kSbWLP_6SLV3olBXSry7Hp1Xjex`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA）。計畫回填：§2-B 第 19 列改寫（入墾四套並陳、13 河階跨新社／石岡／豐原且無法覆核、新番社維基單源、白冷圳一筆案件兩次公告、導水路 16.5／16.6 與灌溉 788.24／760 皆無統計年、九庄媽三公告與庄頭兩份名單加 BOCH 同筆自相、香菇只寫官方有的、客家 55.22% 居第三）、§2-A T3／T10／T11 列與 §4-B 和平、東勢、石岡條各補「批 9 新社定稿」、新增「新社・白冷圳圳路、九庄媽與入墾（總論＝和平／東勢／石岡）」條、§7 批 9 新社實例（人口第 25、面積第 5、密度第 28、65 歲以上 24.41% 第 3）。正名 as-of＝自由時報 2026-10-31 原民會草案徵詢（二手），後頁上線月重查一手。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b9/`；查核＝`_workspace/geo-tc-b9/xinshe-check.md`、修正＝`xinshe-fixes.md`、驗收＝`xinshe-acceptance.md`、寫作回報＝`xinshe-writer-report.md`。額度（2026-11-09）：prep 0.53M／寫作 Opus 0.44M／查核 0.31M／fresh 0.29M。
- 2026-11-09：**批 9 欠帳／給後頁**（西區＋新社；commit 前主對話移除 `.git/info/exclude` 四行擋名單；push→CI→`verify_live_images.py` 之後停手等 David 說「繼續」開批 10）：
  **他頁回改清單（本批不改已上線頁，只記此處；行號 2026-11-09 `grep -n` 核過，要改另開定點修正）**：①〈和平區〉L147「圳路的文化景觀登錄在新社區」應補「範圍自和平區入水口起」（BOCH 3.1 範圍「從和平區「白冷圳入水口」…至新社區「種苗改良繁殖場」」；新社 L112 已照此寫）；②〈東勢區〉L116 TREIF「死亡失蹤」358 缺「2014 年 7 月 29 日更新」（新社、石岡、霧峰頁都有標）；③馬鞍兩寫法：〈和平區〉L139「廠房所在行政區待查證」對〈東勢區〉L118「〈和平區〉頁記馬鞍壩在和平區，廠房屬哪一區，所列來源沒有交代」，兩頁寫法不一，建議統一成後者；④批 8 留下的〈大肚區〉L101／L125／L107／L131 四條照舊列在上方批 8「〈大肚區〉他頁回改清單」，本批未動。
  **給後頁**：①國美館圖（`taichung-xi` 圖 6）Commons 原檔只有 400×267（授權、作者無誤），下次有機會換大圖；②北區（批 11）、南區（批 12）照抄〈西區〉引用段前先貼正本（`xi.md` L93、L95、L99、L107，見計畫 §2-A T1 列西區註）；西區無車站與倉庫群（BOCH 西區 32 筆沒有），北區、南區寫車站周邊不要照東區倉庫群條推到西區；③區公所〈歷史沿革〉三處異字（「藍庭珍」「利玉町」「民國三十四年…新社區形成」）引原句保留原字、不替區公所改字，見計畫 §4-B 西區條⑩；④新社樸仔籬正名 as-of 只有二手報導，後頁上線月重查原民會一手。
  **未處理的低項**：西區（fresh 驗收）——大和村判讀句、市府句頁名、儒考棚禁則、國美館圖日期分類、factmap #16 錨點、sources［23］未用、公告兩處範圍字面；新社——未用 sources 三條、圖 8 圖說太空包（圖說自帶農業局出處）、760 公頃前接民國 43 年、九庄媽「清朝中葉以前」、90／23.49 公尺、現況頁時點、九庄媽三公告三動作未補進說書稿段 2（已在錨點，字數）。西區 921 因字數未寫（TREIF 1／2／16／47 已查證，疾管署表二無西區，見計畫 §4-B 霧峰 921 條補註）。
  **批 9 機械鏈備註**：①hero 兩張各一次成功、零重試（皆無文字、無人像；西區 hero 畫出紅磚配白色飾帶與馬薩式屋頂的州廳、旁邊較小的市役所、兩岸植樹的柳川、灰瓦木造官舍群與武道館、帶庭院的儒考棚、現代美術館與草坪池塘、低矮眷舍；新社 hero 畫出階梯狀河階、辮狀的大甲溪床、山腰水圳、過水吊橋、倒虹吸管兩條粗管、花田、石碑、紅磚事務所與菇類遮蔭棚舍；新社遠景山脈比「低矮山丘」高、但無雪峰無水壩，未重生）；②兩母本 `hero: false` 已刪，`towns_status.py` 不再出現「hero 暫時關閉」；③Drive 上傳腳本兩次皆「逐檔比對通過」（西區跑一次上傳 9 檔＝西區 7 圖＋兩張 hero；新社 8 檔）；④`fetch_source_titles.py` 全掃再現批 2–8 教訓（多 231 增 182 刪），已還原、**只合入本批兩區 URL 的 32 條**（自動 21＋手填 11，含註解行「臺中批 9」），`git diff scripts/source-titles.yaml` 僅增 33 行、零刪除；全掃超過 180 秒前景上限，已放背景；⑤`test-search.js` 先因新社進「客家」榜失敗，`refresh-search-golden.js --new taichung-xi taichung-xinshe`（兩頁一次列全；完全相同 19、新頁進榜 1、既有頁排序改變 0）通過後 `--write`，再跑全過（golden 20 組）；⑥`towns_status.py taichung --check-images` 僅西區 #6 Wikimedia 429，`curl -sI` 單獨重驗 200；⑦`build.py` 後 `taichung.html` 轄區列「17 / 29」；⑧批 9 暫存在 `~/MyWork/_workspace/geo-tc-b9/`（`xi-`／`xinshe-`／`tmp-prep-`／`acc-` 前綴），確認 commit 後可整批清（用 `trash`，`xi-fixes.md`／`xinshe-fixes.md`／檢查與驗收報告留存）。額度合計 ≈ 3.7M（骨架 0.38＋prep 1.07＋寫作 0.85＋查核 0.61＋fresh 0.54＋機械鏈約 0.25〔本鏈自估，Sonnet，含讀報告與計畫回填〕，不含主對話）。
- 2026-11-09：**批 9 整批 Opus 最後驗收 GO**（0.27M；報告＝`~/MyWork/_workspace/geo-tc-b9/final-acceptance.md`；高 0／中 1／低 8）。每頁另抽前關沒碰過的事實（西區 15 件、新社 13 件）頁面全對；補抓 BOCH 4.1、5.2、5.3 兩區皆 0 筆，西區 32 筆、新社 6／1／1 即全表總數。主對話已改（最後驗收修正 commit 352a4d2）：計畫西區條⑪傳統工藝改「addresses 只有 distName 西區」（回填把查核已改掉的「只寫保存者」寫回去）、⑥浴場改「兩處並陳」、⑨「審計」3 筆、T3 列「入水口一句互指」與 T3／T10／T11 第 3 欄舊文字更新；新社速覽「南投縣國姓鄉」（4,982 字／教學 35.09%）。未改低項：西區 L117 林之助畫室 2020 改登錄未加括號（字數）、新社 L112 760 公頃原句以「民國43年」開頭（越層子句已刪）。hero 兩張不需重生（西區州廳畫成獨棟、新社遠山偏高，皆非錯地景）。**批 10 派工單補 12 條＝final-acceptance.md C 節**（清水 TREIF 無該列、疾管署表二 1 人，不得寫 TREIF 0；潭子表二 6 人／TREIF 死亡失蹤 7 人、T11 正名上線月重查原民會一手；BOCH 篩件數改用 13 張表）。
- 2026-11-09：**批 9 上線＝17/29 驗證全綠**。commit 6295491＋最後驗收修正 352a4d2；CI run 42643263596 綠；西區、新社兩頁與 hero live 200、`taichung.html` 轄區列「17 / 29」、新社 live 頁含「南投縣國姓鄉」（修正版）；`verify_live_images.py` 2,120 張中 29 條「大小不符」全是既有頁漂移（同批 8，open-item geo-live-local-webp-size-drift），臺中新頁 0 條；`towns_status.py taichung --check-images` 兩區全過。暫存＝`~/MyWork/_workspace/geo-tc-b9/`（下載快取上線後移垃圾桶，`final-acceptance.md` 與紀錄 md 留存）。額度合計 ≈ 4.38M（骨架 0.38＋prep 1.07＋寫作 0.85＋查核 0.61＋fresh 0.54＋機械鏈 0.24＋最後驗收 0.27，不含主對話）。批 10（清水・潭子）由另一 session（mywork-59）接手。
- 2026-11-10：**批 10 清水 commit＝18/29**（頁＋hero 同一 commit；**4,996 字**〔towns_status；≤人工口徑上限 4,998，修正輪並陳補句後貼線，再加字會破〕／教學 35.3%（貼 35% 線，後續修正要先算比例）／lede 101／圖 7／源 33；`fact_gate --fetch`「✓ 機械閘通過：96 條全部指得到（sources 33 條）；--fetch 引文命中 34、無法取得 57」〔「?」＝鎮志上下卷 PDF、保育計畫與公告 PDF、疾管署 PDF、BOCH 大檔、民政局 xlsx／xls、SPA，查核端與驗收端逐項人工核過；數字取自驗收端，驗收後兩處小修未重跑〕；`check-duplicate-titles.sh` 通過；查核 Sonnet **高 0／中 4／低 9**〔中 1 事典〈牛罵頭考古遺址〉引文截成單一範圍、中 2 保護區公告漏 2012-06-22、中 3「三廟都不在文資局開放資料裡」斷言過強（紫雲巖是 6.1 兩塊碑的保管處）、中 4 說書稿三段禁則缺「虛構敘事者註明」；主對話全修，紀錄＝`_workspace/geo-tc-b10/qingshui-fixes.md`〕；fresh 驗收 Sonnet **一次 GO（高 0／中 1／低 9）**＝中 1 L111 特定區句「除梧棲區全部，涵蓋…」缺連接語、改「臺中港特定區涵蓋梧棲區全部，另涵蓋「清水、沙鹿、龍井區大部分」」，低「說書稿段 3『高美』→『高美保護區』」已改，其餘低項未採者記 fixes.md 末節；golden：清水未進任何既有榜，`test-search.js` 不需 `refresh-search-golden.js`、一次全過（golden 20 組）；`--check-images` 清水 7 張全過；手填標題 8 條〔《重修清水鎮志》上下卷 PDF、保育計畫 PDF、2025-12-03 公告 PDF、BOCH 5.2／5.3 兩張 JSON、事典搜尋結果補「（感恩社）」「（牛罵社）」〕；Drive 新子夾 `taichung-qingshui`＝`1TMLplRPD038jzuei1fGbt6Nj87U99MK2`，上傳腳本回報「直接授權（writer）」給 `channel-deployer@waldorfcreatorhubdatabase.iam.gserviceaccount.com`，逐檔比對通過）。計畫回填：§2-A T5／T7／T9／T14 列與水系行（大甲溪出海口兩岸＝清水〔南岸〕、大安〔北岸〕）各補批 10 清水定稿、§2-B 第 12 列補結案註（牛罵頭年代五個說話者、三廟出處與但書、高美跨清水大安與五次公告、遶境駐朝興宮一站、眷村全區 7／中社里內 5，範圍不同）、§4-B 霧峰 921 條補清水（表二 1／TREIF 無清水列）、大甲遶境／大甲西社事件／海線／拍瀑拉／臺中港／清泉崗各條補清水註、新增「清水・牛罵社、牛罵頭遺址、高美保護區與三廟」條、§7 批 10 清水實例（人口第 13、面積第 6、密度第 20、65 歲以上 18.63% 第 17）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b10/`；查核＝`_workspace/geo-tc-b10/qingshui-check.md`、修正＝`qingshui-fixes.md`、驗收＝`qingshui-acceptance.md`、寫作回報＝`qingshui-writer-report.md`、紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b10-qingshui-20261109.md`。額度（2026-11-10）：prep 派工單 0.27M（兩區合計）／prep 0.54M／寫作 Opus 0.42M／查核 0.35M／fresh 0.28M。
- 2026-11-10：**批 10 潭子 commit＝19/29**（頁＋hero 同一 commit；**4,967 字**〔towns_status；人工口徑上限 4,900 約 1.4%，<2% 不退件〕／教學 36.7%／lede 92／圖 8／源 36；`fact_gate --fetch`「✓ 機械閘通過：105 條全部指得到（sources 36 條）；--fetch 引文命中 87、無法取得 18」〔「?」＝民政局人口 xlsx、面積 xls、疾管署 PDF，查核端與驗收端開檔核過；驗收後的小修未重跑〕；`check-duplicate-titles.sh` 通過；查核 Sonnet **高 0／中 2／低 9**〔中 1 說書稿第 2、3 段禁則缺「虛構敘事者註明」、中 2 阿里史社遷徙只寫戶政事務所的埔里、漏區公所〈潭子古物〉嘉慶九年（1804）遷葛瑪蘭五圍；主對話全修，紀錄＝`_workspace/geo-tc-b10/tanzi-fixes.md`〕；fresh 驗收 Sonnet **一次 GO（高 0／中 0／低 6）**＝低 1 五年級 bullet「再畫一支箭頭」會被讀成先後，改「另從潭子畫一支箭頭到宜蘭，兩支不分先後」（轉引姚瑩），其餘低項未採者記 fixes.md；golden：潭子未進任何既有榜，`test-search.js` 一次全過；`--check-images` 潭子 8 張全過；手填標題 4 條〔摘星山莊 1997 指定公告與 2008 擴大劃定公告兩份 BOCH 附件 PDF、管理局〈園區簡介〉標題補「潭子科技園區」、維基〈潭子區〉raw 網址〕；Drive 新子夾 `taichung-tanzi`＝`1G-v4aXSivozhpjhB1HLOlUDNk01tNeij`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，逐檔比對通過）。計畫回填：§2-A T8 列補批 10 潭子定稿、§2-B 第 17 列補結案註（碑改標 BOCH 6.1＋區公所兩動詞並陳、摘星山莊指定歷程與閉園、園區更名日以法規為準、頭家厝是地名）、§4-B 霧峰 921 條補潭子（表二 6／TREIF 7／2／28／10／38）、岸裡割地換水／豐原／東區糖廠各條補潭子註、新增「潭子・阿里史社碑、摘星山莊、科技產業園區與頭家厝」條、§7 批 10 潭子實例（人口第 10、面積第 22、密度第 10、里 16 並列第 18、65 歲以上 17.07% 第 19）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b10/`；查核＝`_workspace/geo-tc-b10/tanzi-check.md`、修正＝`tanzi-fixes.md`、驗收＝`tanzi-acceptance.md`、寫作回報＝`tanzi-writer-report.md`、紅隊＝`_workspace/geo-kh-reviews/taichung-redteam-b10-tanzi-20261109.md`。額度（2026-11-10）：prep 0.55M／寫作 Opus 0.42M／查核 0.28M／fresh 0.26M。
- 2026-11-10：**批 10 欠帳／給後頁**（清水＋潭子；commit 前主對話移除 `.git/info/exclude` 四行擋名單；push→CI→`verify_live_images.py` 之後停手，批 10 最後驗收由主對話派 Opus）：
  **他頁回改清單（本批不改已上線頁，只記此處；要改另開定點修正，行號改前先 `grep -n`）**：①〈豐原區〉L104 宜補「潭子區公所記」（四至句主詞）；②〈梧棲區〉L119 若被他頁以短語引用，宜同時寫「梧棲區全部」避免「除…全部」誤讀，L121 兩句指稱（「臺中港頁…」「管理局頁…沒寫設立年」）仍待回改；③〈沙鹿區〉L116 中段《沙鹿鎮志》「清水、大雅和神岡三鄉鎮」子句與「各區」的先行詞關係（清水頁因字數略去中段，大雅批 15 照抄時要連中段子句一起貼或把「各區」改自然語）；④本檔 L53「1770 潘敦仔卒」：事典〈敦仔〉生卒 1705–1771（乾隆 36 年＝1771），改「1771（事典）」或刪。
  **給後頁**：①大安（批 14）寫高美保護區只引〈清水區〉L106、不重寫公告序列，大甲溪出海口兩岸＝清水（南岸）、大安（北岸）；②南屯（批 14）貓霧捒社不碰牛罵社層；③后里（批 12）、大雅（批 15）照抄〈潭子區〉921 句要改數字並保留收束句〔2026-11-21 批 12 最後驗收更正：北屯 1999 年屬省轄臺中市，走〈東區〉L127 市型，不在此列；后里實際不寫 921〕〔2026-11-27 批 15 大雅紅隊 R1：大雅疾管署表二與 TREIF 都沒有列（TREIF「其它」彙總列不可指派），前提不成立，大雅預設不寫 921、不套潭子四欄〕，寫阿里史社時九社名單只進探究題、不寫成岸裡九社之一；④正名 as-of：T11 樸仔籬社群正名上線月重查原民會一手（批 9 欠帳沿用）；⑤共同段字數口徑：修正輪純文字補句潭子 +111 字、並陳類佔多數，建議後頁派工單的修正輪預留 ≥100 字（現行 ≥60 字不夠）；⑥清水說書稿禁則欄現況：段 1 缺「不引〈神岡區〉L105」「不寫 1670」兩條（1670、割地換水只在段 3 總括句出現）、段 2 缺「不寫凸堤效應」，通用口徑不判 FAIL。
  **未處理的低項**：清水（fresh 驗收）——L-1 機場句「各區」無先行詞（主對話裁定維持）、L-3、L-4 信義新村同筆自相未點明、L-5 鎮志另寫高美跨三里皆屬清水、L-6 車站 1918／1920 與票選 2001／2002 兩寫、L-7 牛罵頭遺址 2006-05-30 在鎮志指文化園區、L-8 五年級即用「界址碑」正文未點名且半句是登錄理由不是碑文、L-9 自然地理 227 字偏短；潭子——低 2 重刻碑註文 1771、低 3 「1950 年底起稱臺中縣潭子鄉」易讀成 1950 才稱鄉、低 4 圖 8 國小宿舍正文只有括號名稱、低 5 速覽「臺中市的潭子區位在臺中市區域東北方」兩個「臺中市」相疊、低 6 圖 6 圖說「法規 2021 年改名後」是條例改名、園區更名日管理局頁沒寫。
  **批 10 機械鏈備註**：①hero 兩張各一次成功、零重試，皆無文字、無人像；清水 hero 畫出鰲峰山樹林丘頂在前景、台地邊坡下的田地與低矮聚落、遠處潮間帶泥灘與海、右側河口沙洲（畫面無飛機、軍事設施、貨櫃起重機、風力發電機）；潭子 hero 畫出紅磚燕尾脊合院、多重護龍、前方水池（畫成橢圓石欄池、不是半月形）、周圍農田與低矮街屋、東側綠色山脊（無糖廠煙囪、無工廠；合院正面像廟，但非任何特定古蹟的複製），未重生；②兩母本 `hero: false` 已刪，`towns_status.py` 不再出現「hero 暫時關閉」；③Drive 上傳腳本兩次皆「逐檔比對通過」（清水上傳 8 檔＝7 圖＋hero；潭子 9 檔＝8 圖＋hero）；④`fetch_source_titles.py` 全掃再現批 2–9 教訓（+267／−213 行），已還原、**只合入本批兩區 URL 的 31 條**（自動 19＋手填 12，含註解行「臺中批 10」），`git diff scripts/source-titles.yaml` 僅增 33 行、零刪除；全掃超過 180 秒前景上限、已放背景；⑤`test-search.js` 兩頁都沒進既有榜，一次全過，`search-golden.json` 不動；⑥`towns_status.py taichung --check-images` 僅霧峰（舊頁）圖 #0 Wikimedia 429，`curl -sI` 單獨重驗 200，清水、潭子零 429；⑦`build.py` 後 `taichung.html` 轄區列「19 / 29」；⑧批 10 暫存在 `~/MyWork/_workspace/geo-tc-b10/`（`qingshui-`／`tanzi-`／`acc-`／`tmp-prep-` 前綴），確認 commit 與上線後依 §0-TC 收尾規則整批清（下載快取用 `trash`；`*-fixes.md`、檢查與驗收報告、`final-acceptance.md` 留存）。額度合計 ≈ 3.37M（prep 派工單 0.27＋prep 1.09＋寫作 0.84＋查核 0.63＋fresh 0.54，不含本機械鏈、最後驗收與主對話）。
- 2026-11-10：**批 10 整批 Opus 最後驗收 NO-GO→修正後 push**（0.36M；報告＝`~/MyWork/_workspace/geo-tc-b10/final-acceptance.md`；高 1／中 3／低 4）。高＝清水 L114 眷村「7／5 兩種寫法」範圍套錯：鎮志 7 個是全區，5 個是〈中社里〉一節的里內眷村（和平新村在南社里、銀聯二村在西社里）——派工單第 8 條、M6、B 組定下、後四關照判 PASS，**照抄「同書兩種寫法」前先確認兩處講的是不是同一範圍**。中＝清水文興宮「三座」改「三處記載、概述那處是否其中一座鎮志沒寫」、潭子 L119 修正輪加的「張達京的離任年」拉回同年異事題材（改回〈豐原區〉L128 原句）、潭子 hero 池塘畫成圓形石欄池且主屋重簷像廟（主對話 low 重生一次：單簷民宅、矮磚緣無欄杆，池形仍偏橢圓，判可接受；Drive 同檔覆寫 md5 對上）。修正 commit 9df833a（清水 4,993／35.3%、潭子 4,960／36.8%；計畫 §2-B 第 12 列④、§4-B 清水條⑧、本節批 10 條「7／5／7」同步更正）。未改低項：清水 L145 界址碑句、說書稿段 1 未補「不引神岡 L105／不寫 1670」（字數，段 3 總括句已涵蓋）。**批 11 派工單補 14 條＝final-acceptance.md C 節**，另兩條流程建議：修正輪字數預留（清水交件 4,892 修完 4,996 貼線、教學比貼 35%）、hero 目視閘（prompt 寫到的特徵物驗收時逐一目視）。
- 2026-11-10：**批 10 上線＝19/29 驗證全綠**。commit 2181be5＋最後驗收修正 9df833a；CI run 42666673965 綠；清水、潭子兩頁 live 200、`taichung.html` 轄區列「19 / 29」；`verify_live_images.py` 2,137 張中 29 條「大小不符」全是既有頁漂移（同批 8、9，open-item geo-live-local-webp-size-drift），臺中新頁 0 條；`towns_status.py taichung --check-images` 兩區全過（舊頁大肚 #6 吃 Wikimedia 429，非本批）。暫存＝`~/MyWork/_workspace/geo-tc-b10/`（下載快取上線後移垃圾桶，`final-acceptance.md` 與紀錄 md 留存）。額度合計 ≈ 3.97M（prep 派工單 0.27＋prep 1.09＋寫作 0.85＋查核 0.63＋fresh 0.54＋機械鏈 0.24＋最後驗收 0.36，不含主對話）。批 11（北區・太平）等 David 說「繼續」。
- 2026-11-17：**批 11 北區 commit＝20/29**（頁＋hero 同一 commit；**4,798 字**／教學 35.85%／圖 6／源 31；`fact_gate --fetch`「✓ 機械閘通過：76 條全部指得到（sources 31 條）；--fetch 引文命中 59、無法取得 17」〔「?」＝民政局人口 xlsx、面積 xls，查核端與驗收端自取檔核過；修正後的小修未重跑〕；查核 Sonnet **高 0／中 1／低 9**〔中＝〈邱厝里〉「町名清單」六名只有 2 個是町，改「舊地名清單」；另有「921 句刪除」派工單內部矛盾，主對話裁決不補〕；fresh 驗收 Sonnet **一次 GO（高 0／中 0／低 10）**，採用低 1、3、4、7，其餘維持，理由記 `bei-fixes.md`；**頁面未寫 921**（字數與教學比；TREIF 北區 0／0／1,205／428〔2014-07-29〕查核端已核，疾管署表二無北區）；golden：北區未進既有榜；`--check-images` 北區 6 張全過；hero `taichung-bei` low、初生＋`--force` 重生 1 次〔首版 prompt 帶母本沒寫的小島、步橋、灰瓦，已刪〕，目視閘逐項符合，圖上多遠景山脈；手填標題 0 條（北區新 URL 全由腳本抓到；tchac 清單頁加「（北區清單）」）；Drive 新子夾 `taichung-bei`＝`1p5nG20C4WhPaqVaZtx9K7YQwPfRnzFN_`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，6 張＋hero 逐檔比對通過）。計畫回填：§2-A T1、T12 與跨區對照列、§2-B 第 5、8 列旁註、§4-B 新增「北區・臺中公園四處文資、一中三義與北區成立」條、L369 註明「北區頁未寫，TREIF 北區 0／0／1,205／428 查核端已核」、§7 批 11 北區實例（新增北區專列，人口第 7、面積第 26、密度第 1、里 36 並列第 4、65 歲以上 22.05% 第 6、性別比 89.40 第 2）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b11/`；查核＝`_workspace/geo-tc-b11/bei-check.md`、修正＝`bei-fixes.md`、驗收＝`bei-acceptance.md`、寫作回報＝`bei-writer-report.md`。額度：派工單（批級）0.14M；prep 太平約 2.5M、北區約 1.5–2M（皆 agent 自估，未精算）；寫作 Opus×2、查核 Sonnet×2、fresh 驗收 Sonnet×2 待 token-audit 補；寫作中途 2026-11-16 晚撞 5 小時額度、SendMessage 續跑。
- 2026-11-17：**批 11 太平 commit＝21/29**（頁＋hero 同一 commit；**4,778 字**／教學 35.75%／圖 7／源 35；`fact_gate --fetch`「✓ 機械閘通過：64 條全部指得到（sources 35 條）；--fetch 引文命中 39、無法取得 24」〔24＝人口 xlsx、面積 xls、區刊物 PDF、科博館 PDF、疾管署 PDF，皆人工開檔核過〕；查核 Sonnet **高 0／中 2／低 5**〔中 1「文資局」首見未補全名、中 2「太平只有車籠埔」把推論寫成事實；主對話全修，紀錄＝`taiping-fixes.md`〕；fresh 驗收 Sonnet **GO（高 0／中 0／低 5）**；golden：「媽祖」榜太平進榜、既有頁排序零改變、`--write`（20 組）；`--check-images` 太平 7 張全過；hero `taichung-taiping` low、初生＋`--force` 重生 1 次〔首版 prompt 帶母本沒寫的梯田、礫石河床，已刪〕，目視閘逐項符合；手填標題 5 條〔taichung.gov.tw 區刊物 PDF〔描述性標題，刊名查無〕、web.archive 區公所舊站〈里的特色〉興隆里、科博館訊第 378 期 6.pdf 與 1.pdf、農業部《農政與農情》333 期〈春神來了，枇杷報到〉PDF〕；Drive 新子夾 `taichung-taiping`＝`1KgWlHnL0wcaGTtXk7P1-fJki-8K36V4C`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，7 張逐檔比對通過）。計畫回填：§2-B 第 8、27 列旁註（命名地＝太平區車籠埔，維基兩頁露頭位置互斥不寫）、T12 備註改「兩句」、§4-B 新增「太平・鳥榕頭、枇杷與車籠埔」條、§7 批 11 太平實例（人口第 4、面積第 2、密度第 18、里 39 並列第 2、65 歲以上 17.04% 第 20）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b11/`；查核＝`_workspace/geo-tc-b11/taiping-check.md`、修正＝`taiping-fixes.md`、驗收＝`taiping-acceptance.md`、寫作回報＝`taiping-writer-report.md`。額度：派工單（批級）0.14M；prep 太平約 2.5M、北區約 1.5–2M（皆 agent 自估，未精算）；寫作 Opus×2、查核 Sonnet×2、fresh 驗收 Sonnet×2 待 token-audit 補；寫作中途 2026-11-16 晚撞 5 小時額度、SendMessage 續跑。
- 2026-11-17：**批 11 欠帳／給後頁**（北區＋太平；commit 前主對話移除 `.git/info/exclude` 四行）：①太平批 HANDOFF L54 ④「車籠埔命名地官方一手」只做到科博館訊 378 單源，地調所官方一手仍未得；②〈中區〉L111、〈西區〉L107 缺大北門「並非清代創建原貌」但書（北區查核 R2，待主對話決定是否回改）；③〈北區〉`bei.md` L104（正文）、L126、L144（教學）／〈東區〉`dong.md` L125 的十七庄≠旱溪十八庄互指句〔2026-11-21 批 13 紅隊 R6：原寫「北區 L105」，L105 現況不含該句，`grep -n '十七庄' content/taichung/*.md` 核過〕兩處同寫，後頁照抄要同步；④南區（批 12）、北屯（批 13）、后里（批 12）見計畫 §4-B 新增兩條；⑤`scripts/fetch_images.py` UA 已改成不帶信箱（David 2026-11-17 拍板）。
- 2026-11-17：**批 11 整批 Opus 最後驗收 GO**（報告＝`~/MyWork/_workspace/geo-tc-b11/final-acceptance.md`；高 0／中 0；頁面低 6、docs 低 1）。北區另抽 10 件、太平 12 件無硬錯；北區 921 不寫的裁決被認可；北區 hero 遠景山脈可接受。主對話已改（commit adcea33）：北區文資篩法統一「按地址欄（addresses）篩」、太平枇杷產區補「等地」、計畫 L369 TREIF「死亡失蹤」欄標欄名並補北區／西屯／南屯／南區／北屯各欄（批 12 南區、批 13 北屯照抄前必讀）。未改低項：北區 L84〈邱厝里〉南界「臺中公園北緣」與公園座落北區互斥（頁面結論對）、太平 L98 河名「另有」寫法、L94 方位句標說話者。**給後頁**：南區、北屯 921 句照〈東區〉L127 句型；南區不要直接貼〈中區〉L111、〈西區〉L107 的大北門 1891 句（缺但書，改互指〈北區〉）。**批 12 派工單補 13 條＝final-acceptance.md C 節（附十二）**。
- 2026-11-17：**批 11 上線＝21/29 驗證全綠**。commit cf13fbc＋最後驗收修正 adcea33；CI run 43978906754 綠；北區、太平兩頁與 hero live 200、`taichung.html` 轄區列「21 / 29」；`verify_live_images.py` 2,152 張中 29 條「大小不符」全是既有頁漂移（同批 8–10），臺中新頁 0 條；`towns_status.py taichung --check-images` 兩區全過（舊頁西區、潭子、沙鹿各吃 Wikimedia 429，非本批）。另：`scripts/fetch_images.py` UA 拿掉信箱（隱私外掛擋送出帳號信箱，David 2026-11-17 拍板），新 UA Wikimedia 未擋。寫作中途 2026-11-16 晚撞 5 小時額度，SendMessage 續跑成功。批 12（南區・后里）等 David 說「繼續」。
- 2026-11-21：**批 12 南區 commit＝22/29**（頁＋hero 同一 commit；**4,998 字**〔towns_status；貼 4,998 線〕／教學 35.65%／圖 6／源 27；`fact_gate --fetch`「✓ 機械閘通過：96 條全部指得到（sources 27 條）；--fetch 引文命中 55、無法取得 41」〔41＝農資學院簡介 PDF、民政局表 01、面積 xls，皆人工開檔核過〕；查核 Sonnet **高 0／中 2／低 4**〔中 1 省城停工年市府 1892 對維基 1891 未並陳、中 2 說書稿禁則⑤⑥縮短；主對話全修，紀錄＝`nan-fixes.md`〕；fresh 驗收 Sonnet **首輪 NO-GO（高 1：酒廠 2002 全區登錄／2009 明定 16 棟，區公所景點頁「2002 年 7 月 16 棟」互斥未並陳）→修正後同支複驗 GO**〔低 3 未改：L97「六」CJK 相容字、L99「本市」、另一條已改〕；golden：`test-search.js` 全過（20 組完全相同），不需 `refresh-search-golden.js`；`--check-images` 南區 6 張全過；hero `taichung-nan` low、初生＋`--force` 重生 1 次〔首版高架鐵路上畫出行駛中的列車，違反排除「no trains in motion」；重生後無列車、祠堂為單一院落〕，目視閘逐項符合〔平坦都市區街廓、紅磚舊廠房群、綠樹校園、單院落紅磚燕尾脊祠堂、遠景高架線；無文字、無人像、無城牆城門、無河山；prompt 沒寫但圖上有：行道樹成列、校園操場草皮、橘瓦屋頂、地平線一條極淡藍灰細帶〔不成稜線〕，皆可接受〕；手填標題 1 條〔國立中興大學農業暨自然資源學院〈簡介〉PDF〕，另自動 9 條〔區公所 6、文資處 2、維基 1〕；Drive 新子夾 `taichung-nan`＝`1LNCUJZt9aWMNbAVzFvGyec6rKYTe4-fj`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，南區 6 張逐檔比對通過）。計畫回填：§1 同名補註（南區 BOCH 6 筆篩法，紅隊 R8）、§2-A T1 列（L91）與 §2-B 第 3 列旁註（R7 橋孜圖三區）、§4-A 舊城三層鏈西區補 ✓、南區補 ✓（R9）、§3 批次表 ✓、§4-A T1 ✓、§4-B「臺中各區分項死亡」補南區 5（R11）、「東區・新庄仔、省城與東區成立」條末補南區成立並陳（R12）、L369 括號補（R11）、新增「南區・省城預定地、中興大學前身、林氏宗祠與酒廠舊區」條、§7 批 12 南區實例（人口第 8、面積第 27、密度第 4、里 22 第 12、鄰 608 並列第 7、65 歲以上 16.74% 第 21）。紅隊 R7–R12 全數回填（R9 的西區 ✓ 一併補）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b12/`；查核＝`_workspace/geo-tc-b12/nan-check.md`、修正＝`nan-fixes.md`、驗收＝`nan-acceptance.md`、寫作回報＝`nan-writer-report.md`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b12-nan-20261120.md`。額度：prep 南區 0.11M＋寫作 Opus 0.19M＋查核 0.145M＋fresh 0.151M（不含機械鏈、最後驗收與主對話）。
- 2026-11-21：**批 12 后里 commit＝23/29**（頁＋hero 同一 commit；**4,844 字**／教學 35.76%／圖 8／源 26；`fact_gate --fetch`「✓ 機械閘通過：93 條全部指得到（sources 26 條）；--fetch 引文命中 67、無法取得 22」〔22＝民政局 xlsx、面積 xls、中科大事紀掃描 PDF 兩份、塩川 PDF，xlsx／xls／塩川逐格或 pdftotext 核過、中科 PDF 以影像目視〕；寫作端首次 fact_gate 撞 `.source-cache` 中科〈發展概況〉10-17 舊頁，主對話清快取後重跑全過；查核 Sonnet **高 0／中 2／低 9**〔中 1 大由仁 235／750 甲未標待查證、中 2「文資局記」13 處措辭；中 1 已修、中 2 見欠帳②；低 9＝計畫 L175「引和平」不成立，已回填〕；fresh 驗收 Sonnet **GO（高 0／中 0／低 5）**；golden：與南區同一次 `test-search.js` 全過（20 組完全相同），不需 refresh；`--check-images` 后里 8 張全過；hero `taichung-houli` low、初生＋`--force` 重生 1 次〔首版東側丘陵畫得偏高、遠景出現藍色山脈、糖廠畫出高煙囪，皆 prompt 沒寫；prompt 收緊（東側僅低緩丘陵、no tall chimney、no distant high mountain ranges、no steep mountains）後重生〕，目視閘逐項符合〔台地邊坡可見的寬平田地與低矮聚落、北南兩側礫石河床大河、東側低緩丘陵、低矮舊糖廠房群、單線鐵道與小站、長條低矮馬廄與草地；無文字、無人像、無馬特寫；prompt 沒寫但圖上有：台地南緣帶樹的崖邊、橘瓦農舍、木柵欄草場、遠端平野薄霧〔無山脈、不像海〕，皆可接受〕；手填標題 3 條〔中科〈大事紀〉附件 PDF 兩份〔94、95 年，影像目視〕、塩川太郎〈1935年台湾新竹-台中地震の台中州における地震記念碑について〉〕，另自動 5 條；Drive 新子夾 `taichung-houli`＝`1dMn7TjYCIlrztAF8L3-xpcIr04dAjJ4B`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，后里 8 張逐檔比對通過）。計畫回填：§2-A T3 備註（后里頁未寫「后里機組引大安溪水」，R13）、§2-A T8 與 §2-B 第 15 列旁註（R8、R16）、§2-B 第 21 外埔列旁註（R15）、§3 批次表 ✓（后里改「引神岡、西屯、豐原」）、§4-A T8 ✓、§4-B 東區帝國製糖條末旁註（L366，R16）、新增「后里・台地、糖廠與樂器」條（標題不帶「總論」，R11）、§7 批 12 后里實例（人口第 22、面積第 8、密度第 22、18 里 263 鄰、戶 18,920；R12）。紅隊 R8、R11–R13、R15、R16 回填計畫；R9、R10 他頁回改只記下方欠帳；R14 併入 §4-B 后里條⑨。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b12/`；查核＝`_workspace/geo-tc-b12/houli-check.md`、修正＝`houli-fixes.md`、驗收＝`houli-acceptance.md`、寫作回報＝`houli-writer-report.md`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b12-houli-20261120.md`。額度：prep 后里 0.16M＋寫作 Opus 0.12M＋查核 0.118M＋fresh 0.078M（不含機械鏈、最後驗收與主對話）。
- 2026-11-21：**批 12 欠帳／給後頁**（南區＋后里；commit 前主對話移除 `.git/info/exclude` 四行）：①**縣型 921 正本三頁不一致**：〈潭子區〉L121 四欄 vs 〈新社區〉L116／〈太平區〉L110 單欄；HANDOFF L117③ 與批 11 final-acceptance C 第 8 條指向不同；本批兩區都不寫 921，**未裁**（最後驗收實查不一致共 9 頁、不只 3 頁，裁法建議見 `final-acceptance.md` C7；大雅、外埔等原臺中縣後頁要寫 921 前先裁；**北屯走〈東區〉L127 市型**）；②**后里「文資局記」寫法**：查核提中（13 處把文資局當主詞），主對話裁**沿用系列慣例**（文資局開放資料＝BOCH 發布者，與〈東勢區〉L114、〈南區〉同；登錄機關另見各筆公告句），fresh 驗收查無事實錯誤；③**南區字數 4,998 貼線**（距 5,000 剩 2 字）：後續任何回改南區要先壓字；另南區低項（行號同樣是拿掉 `hero: false` 前的報告行號，現行少 1）L97「六」為 CJK 相容字 U+F9D1（`fact_gate` 已 NFKC 處理）、L99「本市」未補「（臺中市）」；④計畫／派工單矛盾（南區 fresh 驗收）：「區公所『2002 年 7 月…16 棟』不抄」與「多來源互斥而正文只寫一說＝高」衝突，建議後頁派工單明寫「單一化時必須在正文留一句『區公所同頁另記…』」；⑤南區寫作端覆寫唯讀 prep 快取 `tmp-prep-nan/south-2412378.txt`（已用 prep 的 html2txt.py 由同名 html 重生，查核端比對只差點閱數），記流程違規不追。
- 2026-11-21：**批 12 整批 Opus 最後驗收 GO**（報告＝`~/MyWork/_workspace/geo-tc-b12/final-acceptance.md`；頁面高 0／中 1／低 6，docs 中 2／低 2）。南區另抽 15 件、后里 17 件無硬錯；兩張 hero 目視全符合（后里 flat horizon 可接受）。主對話已改：后里改名年補市府〈歷史沿革〉676408「民國 42 年 10 月 10 日」（1953）並陳、定位速覽標「區公所記 1955」、sources 加 676408（最末，既有編號不位移）、1898 補「頁上原字」、說書稿 921 禁則改「表上無后里列」（4,929 字／教學 35.14%；fact_gate 96 條全過）；本節 L117③、本批欠帳①北屯改市型；計畫 L257「表上沒有的區才標待查證」改寫。**給後頁**：①北屯 921 走〈東區〉L127 市型；②疾管署表二表外 11 鄉鎮＝附註「無人死亡」，不是待查證也不是 TREIF 0，外埔、大雅、大安寫 921 前先查兩表，都沒有列的照〈清水區〉L116 或預設不寫；③縣型 921 欄位裁法見 final-acceptance C7；④引市府〈歷史沿革〉的頁，同一頁的本區年份全掃一次（外埔、大安、大雅設鄉與改名年）；⑤南屯（批 14）、烏日寫鄰接南區時只引南區頁四至那一句（維基 infobox，標說話者；機械鏈誤刪、補回）。〔2026-11-27 批 15 烏日紅隊 R8：烏日區公所〈地理位置〉自寫東邊與南區相鄰，烏日頁放寬為引區公所四至整句、南區頁 L84 只作互驗〕南區低項（六公頃主詞、城隍廟今址）延到下次回改南區時連同壓字一起做（南區 4,998 字貼線）。**批 13 派工單補 8 條＝final-acceptance.md C 節（附十三）**。
- 2026-11-21：**批 12 上線 23/29 驗證全綠**：commit def0d19＋f037517，CI run 44784710273 綠；南區、后里、臺中總頁 live 200（總頁轄區列 23 / 29、后里市府 1953 並陳已上線）；`verify_live_images` 臺中新頁 0 異常（其餘 29 張既有「大小不符」漂移，非本批）。額度：prep 派工單 0.15M＋prep 0.11／0.16＋寫作 Opus 0.19／0.12＋查核 0.145／0.118＋fresh 0.151／0.078＋機械鏈 0.067＋Opus 最後驗收 0.070＝約 1.36M（不含主對話）。**批 13（北屯・外埔）等 David 說「繼續」才開**；派工單先補 final-acceptance C 節 8 條。
  **他頁回改清單（本批不改已上線頁，只記此處；要改另開定點修正，行號改前先 `grep -n`；后里紅隊 R9、R10）**：①〈神岡區〉`shengang.md` L99／L161 寫「事典記它原在后里台地的舊社」「岸裡社雍正年間自后里台地舊社南移」，與計畫麻薯舊社限定不同（取了事典第一句）→ 建議並陳事典兩句或改限定麻薯舊社；②〈豐原區〉L110 與后里區公所各說各的、已並陳，無須改；③〈東勢區〉L92「西連石岡區、后里區」可補「東勢區公所記」；④〈大甲區〉L13 圖說「區公所記鐵砧山在后里台地西北角」可補區公所頁名；⑤低：〈潭子區〉L177、〈清水區〉L170、〈太平區〉L168 說書稿禁則欄「后里…未上線或同批，不寫另見」，批 12 上線後可改成可互指；⑥〈西屯區〉`xitun.md` L113：〈發展概況〉「2024 年 1 月 8 日更新」、〈園區簡介〉「2025 年 9 月 1 日更新」，現頁皆更新 2026/10/22、數字未變 → 回填 as-of 或加註，並補 L113 的 466／556 現頁更新日。〔2026-11-28 批 15 大雅紅隊 R17：工作樹的 `xitun.md` L113 已改成 2026 年 10 月 22 日更新；仍待回改兩項：①專案報告機關措辭（大雅頁已改具名「臺中市政府地政局、都市發展局向市議會的專案報告」，西屯仍寫「臺中市議會專案報告」，西屯教學比 35.06% 貼線、加字會掉到 35% 以下，是否定點修正由主對話決定）；②尚無 2025 年 3 月 5 日廢止徵收審議那一句。大雅頁實際採用見 `docs/taichung-writing-plan.md` §4-B 中科條 ⑦。〕
  **給後頁**：①BOCH 件數句統一用「13 類表按 addresses 篩」（先加 cityName＝臺中市），孿生筆（跨縣市橋）計一次，文化景觀 3.1 納入篩查；②北屯、外埔、南屯、大安、烏日、大雅寫到「后里台地」只指〈盆地、台地與丘陵〉頁；外埔「后里台地西緣的河階崖地名」待外埔頁自查（后里批未查），與〈大甲區〉L101 並讀；③月眉糖廠是后里自己的題材，東區糖業條預設不適用；④后里頁 1,694 只寫「全壞」不帶單位（塩川表欄名「全壊(戸)」與內文「住宅全壊1694棟」不一致），後頁引用照抄；⑤后里中科 255／約 256 並陳，西屯頁 L113 更新日見上；⑥共同段字數口徑：修正輪補句建議預留 ≥100 字（批 11 欠帳⑤沿用，南區本批再現）；⑦批級派工單的共通排名段不可沿用上一批的數字（后里批 §5-A 的排名與面積占比是太平殘留，已由寫作端更正）。
  **未處理的低項**：后里（fresh 驗收；行號是母本拿掉 `hero: false` 之前的報告行號，現行各少 1 行，改前先 `grep -n`）——L100 維基「臺中縣」一邊已並陳、L106 墩子腳／墩仔腳原字照引、L130 Q5「人家」口語、圖 1 位置只靠 Commons 檔名「泰安里」（圖說保留「一帶」）；L32 圖說已補查詢時點。
  **批 12 機械鏈備註**：①hero 兩區各重生 1 次（南區＝首版高架線上畫出行駛列車、后里＝丘陵偏高／遠景山脈／煙囪；后里 prompt 已收緊，見上），皆 low、皆在 2 次額度內，初版暫存 `chain-nan-hero-v1.webp`、`chain-houli-hero-v1.webp`；②兩母本 `hero: false` 已刪；③Drive 上傳腳本兩區皆「逐檔比對通過」、新子夾皆直接授權 writer；④`fetch_source_titles.py` 全掃再現批 2–11 教訓（+323／−286），已還原、**只合入本批兩區 URL 的 18 條**（自動 14＋手填 4，含註解行「批 12（南區、后里）新增」），`git diff scripts/source-titles.yaml` 僅增 21 行、零刪除；全掃超過 180 秒前景上限，已放背景；⑤`build.py` 後 `taichung.html` 轄區列「23 / 29」；⑥`towns_status.py taichung --check-images` 南區、后里全過；僅霧峰（既有頁）#6 Wikimedia 429 使「完成」只印 22／29，`curl -sI` 單獨重驗 200（實為 23／29）；⑦批 12 暫存在 `~/MyWork/_workspace/geo-tc-b12/`（`nan-`／`houli-`／`tmp-prep-`／`acc-`／`chain-` 前綴），最後驗收後主對話可整批 `trash`。**額度（批級合計）**：prep 派工單 0.15M＋prep 南區 0.11／后里 0.16＋寫作 Opus 南區 0.19／后里 0.12＋查核 0.145／0.118＋fresh 0.151／0.078（不含機械鏈、最後驗收與主對話）。**下一步＝主對話移除 `.git/info/exclude` 四行後 commit／push／CI／`verify_live_images.py`，之後停手等 David 說「繼續」開批 13。**
- 2026-11-22：**批 13 北屯 commit＝24/29**（頁＋hero 同一 commit；**4,814 字**／教學 35.52%／圖 6／源 24；`fact_gate --fetch`「✓ 機械閘通過：95 條全部指得到（sources 24 條）；--fetch 引文命中 63、無法取得 30」〔30＝民政局網站殼 2、PDF／二進位數份，查核端與驗收端自取檔人工核過〕；查核 Sonnet **高 0／中 0／低 11**〔主對話修低 1、2、5、6、7、8，不改低 3、4、9、10、11；紀錄＝`beitun-fixes.md`〕；fresh 驗收 Sonnet **一次 GO（高 0／中 0／低 6）**〔採用低 1 頁名改〈臺中市文昌公廟〉、低 2 積善樓 1981 句；未改低 3、4 交 Opus 最後驗收判〕；golden：`test-search.js` 全過（20 組完全相同），北屯、外埔都沒進既有榜，不需 `refresh-search-golden.js`、`search-golden.json` 不動；`--check-images` 北屯 6 張全過；hero `taichung-beitun` low、初生、零重生，目視閘見下機械鏈備註；手填標題 2 條〔北屯區公所《北屯區地方特色》PDF、臺中市社區營造〈四張犁的過去現在與未來〉PDF〕，另自動 9 條；Drive 新子夾 `taichung-beitun`＝`1Au022dXtsgsQANqgGN6JYiPWenDO56Gn`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，6 張＋hero 逐檔比對通過）。計畫回填：§2-B 第 8 列旁註（R7）、§3 批次表批 13 列補 ✓ 與實際互指頁、§4-B 新增「北屯・六館業戶分地、積善樓與文昌廟、水湳三層與 921 市型」條、「臺中三大聚落」條補北屯未寫（R8）、§7 批 13 北屯實例（人口第 1、面積第 7、密度第 9、里 42 第 1、鄰 934 第 2）；本節批 11 欠帳③行號改正（R6：〈北區〉`bei.md` L104、L126、L144／〈東區〉`dong.md` L125，原寫 L105 現況不含該句）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b13/`；查核＝`_workspace/geo-tc-b13/beitun-check.md`、修正＝`beitun-fixes.md`、驗收＝`beitun-acceptance.md`、寫作回報＝`beitun-writer-report.md`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b13-beitun-20261121.md`。額度：prep 派工單（批級）0.17M＋prep 北屯 0.12／外埔 0.04＋寫作 Opus 北屯 0.22／外埔 0.09＋查核 0.077／0.127＋fresh 0.058／0.058（不含機械鏈、最後驗收與主對話）。
- 2026-11-22：**批 13 外埔 commit＝25/29**（頁＋hero 同一 commit；**4,811 字**／教學 36.73%／圖 6／源 27；`fact_gate --fetch`「✓ 機械閘通過：48 條全部指得到（sources 27 條）；--fetch 引文命中 28、無法取得 20」〔20＝民政局 xlsx、面積 xls、塩川 PDF，查核端與驗收端自取檔逐格核過〕；查核 Sonnet **高 0／中 1／低 7**〔中＝圖③ title 區公所四至連結句不證明拍攝位置，改「Commons 分類為外埔區，拍攝位置未經查證」；低 1、2、4、5、6、7a 已修，低 3 照系列慣例不改，低 7b 外埔黃宅維持不寫；紀錄＝`waipu-fixes.md`〕；fresh 驗收 Sonnet **一次 GO（高 0／中 0／低 7）**〔採用低 1「同頁」改具名、低 2 〈參考〉連到大東里；未改低 3 全壞半壞單位、低 4 factmap #25 系列慣例、低 5 習題用語、低 6 區公所「主要範圍」略去、低 7 維基地理節同寫神岡〕；golden 同北屯（一次 `test-search.js` 全過、不需 refresh）；`--check-images` 外埔 6 張全過；hero `taichung-waipu` low、初生＋`--force` 重生 2 次（額度用盡），目視閘見下；手填標題 0 條（外埔新 URL 全由腳本抓到，自動 6 條）；Drive 新子夾 `taichung-waipu`＝`1LgtuA1TwIeXUyQPbBAtoWsVpuBF-OykT`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，6 張逐檔比對通過）。計畫回填：§2-B 第 21 列旁註、§3 批次表批 13 列（外埔引大甲 ✓，紅隊 R10）、§2-A 大甲溪列補外埔在大安溪南岸、大甲溪北岸（R11）、§4-B 新增「外埔・河階崁、大甲東社位置與劉秀才屋」條（R12）、后里條末註外埔頁「后里台地」用法（R16）、§7 批 13 外埔實例（人口第 24、面積第 11、密度第 24、11 里 187 鄰 11,338 戶）。R13、R14 是他頁回改，只記下方欠帳，不改他頁母本。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b13/`；查核＝`_workspace/geo-tc-b13/waipu-check.md`、修正＝`waipu-fixes.md`、驗收＝`waipu-acceptance.md`、寫作回報＝`waipu-writer-report.md`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b13-waipu-20261121.md`。額度：prep 派工單（批級）0.17M＋prep 北屯 0.12／外埔 0.04＋寫作 Opus 北屯 0.22／外埔 0.09＋查核 0.077／0.127＋fresh 0.058／0.058（不含機械鏈、最後驗收與主對話）。
- 2026-11-22：**批 13 欠帳／給後頁**（北屯＋外埔；commit 前主對話移除 `.git/info/exclude` 四行）：①**〈大甲區〉`dajia.md` L109／L165 大甲東社單一說法待並陳外埔區公所中山里說**（外埔紅隊 R13，他頁回改未做）：L109 補「外埔區公所〈地理環境〉則記中山里（土名番社）為大甲東社所在」，L165 禁則改「大甲東社位置各家說法不同（大甲區公所馬鳴埔、外埔區公所中山里），寫成『大甲區公所註今馬鳴埔』」；②〈后里區〉L162、〈潭子區〉L177、〈清水區〉L170、〈太平區〉L168 等頁禁則欄「外埔未上線、不寫另見」，外埔上線後可改互指（外埔 fresh 驗收；行號改前先 `grep -n`）；〈神岡區〉`shengang.md` L91 不改（區公所原文如此），外埔頁寫「南臨神岡與清水」已標外埔區公所記（R14）；③**外埔圖③（高鐵看大安溪）只有 Commons 分類為外埔區、拍攝位置未查證**（title 已誠實標示），下次有座標圖可換；④**北屯兩處交 Opus 最後驗收判**（北屯 fresh 驗收低 3、4）：L100 簡報 1863 原字「鳩資合建」與正文「開始建廟」的詞差、〈自然地理〉L78「位在頭嵙山與土庫溪之間」由四至推得；⑤**北屯教學比 35.52% 貼線**（距 35% 僅 0.52 個百分點，非教學段再加約 72 字即跌破）：後續任何回改北屯要先壓字並重跑 `towns_status.py`；外埔 4,811 字、教學 36.73% 有餘裕；⑥外埔 fresh 驗收未改低項：低 6（L105／L134 區公所原句「主要範圍涵蓋六分及永豐兩里」略去「主要範圍」）、低 7（維基〈外埔區〉地理節同寫南臨神岡）、外埔黃宅 BOCH 13 表查無（上線後可另查是否歷史建築或已除名，正文維持不寫）。**給後頁**：南屯（批 14）寫「臺中三大聚落」兩版並陳或不寫（北屯頁未寫）；大安（批 14）寫大甲媽祖與外埔同為五十三庄之列，照〈外埔區〉一句、不重述路線，寫 921 前先查疾管署與 TREIF 兩表（外埔表上沒有列）；寫到「后里台地」只指〈盆地、台地與丘陵〉頁。
  **批 13 機械鏈備註**：①**hero 目視閘——北屯**（prompt 寫的｜圖上看到的｜符合／不符）：西側平坦盆地中低層密集街廓｜左半街廓密排、屋頂以灰白與橘瓦平頂為主｜符合；窄小溪流由北向南穿街區｜一條渠化窄溪縱貫左側街區、數座小橋｜符合；東側森林丘陵升成山稜｜右側整片綠樹丘陵、上方升成山稜｜符合；林間細長步道｜右側稜線有一條蜿蜒土徑｜符合；街區邊緣傳統閩南式廟宇（紅磚灰瓦單院落）｜紅磚灰瓦、單一院落的廟宇式建築，有圍牆與前埕｜符合；二層早期西式磚造洋樓｜二層紅磚洋樓、拱廊陽台｜符合；三合院｜紅磚灰瓦合院，畫成四面圍合的口字形、非三面｜近似、判可接受（母本只寫「合院」）。prompt 沒寫但圖上有：左上遠景低矮山脈與遠方平野農田、溪岸行道樹、數座橋、成排橘瓦屋頂、天空雲；皆可接受；無文字、無人像、無高樓、無機場軍事設施。零重生。**外埔**（初生＋`--force` 重生 2 次；初版與第二版暫存 scratchpad）：階梯狀河階台地、數層台階崖｜三版皆畫出 3–4 層台階崖｜符合；台階上稻田與小聚落｜三版皆有｜符合；北、南各一條寬闊礫石河床大河｜三版皆有，北側河在遠景、南側在前景｜符合；西側遠處低矮渾圓小山｜三版皆在左上（畫面左）｜符合；傳統閩南式紅磚合院多列橫屋｜三版皆有，第三版橫屋與正堂較清楚｜符合；**池塘半月形、無欄杆**｜第 1 版橢圓形池、外繞環形路；第 2 版（prompt 改寫 half-moon／semicircle）仍為橢圓、細石緣；第 3 版（改寫 D-shape，一邊平直靠屋、遠側弧形外凸）池形接近 D 形、無欄杆｜前兩版不符、第 3 版近似符合，留第 3 版。prompt 沒寫但圖上有：池邊低矮石緣（非欄杆）、田間小徑、橘瓦農舍與零星樹叢、遠景薄霧平野；皆可接受；無文字、無人像、無酒莊葡萄園、無鐵路、無廟。**生圖腳本不自行加詞**，只在 prompt 前加固定 `STYLE_PREFIX`、句尾補句號；外埔 `hero-prompts.yaml` 的池塘句因重生改寫過兩次（現行為「a pond shaped exactly like a half-moon (D-shape): its straight edge runs along the front of the house and only its far side bulges out in an arc」），與主對話派工時的 crescent-shaped 版本不同；②兩母本 `hero: false` 已刪，`towns_status.py` 不再出現「hero 暫時關閉」；③**`fetch_images.py` 北屯 #01（大坑風景區）連續 429**：腳本 urllib 內建退避 4 次後仍失敗、重跑 5 次等待約 4 分鐘皆同，同一 URL 用 `curl -sI` 回 200；改用一次性 wrapper（`~/MyWork/_workspace/geo-tc-b13/chain-curlfetch.py`：只把腳本的 `download()` 換成 curl，後續 sips／cwebp／manifest 沿用）補下，6 張齊；④Drive 上傳腳本兩區皆「逐檔比對通過」（各區 6 張圖＋hero 逐檔比對）、新子夾皆直接授權 writer；⑤`fetch_source_titles.py` 全掃再現批 2–12 教訓（+339／−306），已還原、**只合入本批兩區 URL 的 17 條**（自動 15＋手填 2），`git diff scripts/source-titles.yaml` 僅增 17 行、零刪除；全掃超過 180 秒前景上限、已放背景；⑥`test-search.js` 一次全過（23 項斷言區塊，含 golden 20 組）、`search-golden.json` 不動；⑦`build.py` 後 `site/pages/taichung-beitun.html`、`taichung-waipu.html` 皆生成、`taichung.html` 轄區列「25 / 29」；⑧`towns_status.py taichung --check-images` 北屯、外埔全過、總計 25／29；僅北區 #5、石岡 #1（既有頁）吃 Wikimedia 429、「完成」暫印 23／29，兩張 `curl -sI` 單獨重驗皆 200；⑨批 13 暫存在 `~/MyWork/_workspace/geo-tc-b13/`（`beitun-`／`waipu-`／`tmp-prep-`／`chain-` 前綴，另有 `PROGRESS.md`），最後驗收後主對話可整批 `trash`。**下一步＝主對話移除 `.git/info/exclude` 四行後 commit／push／CI／`verify_live_images.py`；批 13 整批 Opus 最後驗收另派。**
- 2026-11-22：**批 13 整批 Opus 最後驗收 NO-GO→修 1 字後 GO**（0.15M；報告＝`~/MyWork/_workspace/geo-tc-b13/final-acceptance.md`；頁面高 1／中 1／低 4，docs／scripts 低 5）。**高 1**：北屯 L89「區公所〈北屯區沿革〉記北屯清代在諸羅縣轄內」把康熙時段套成整個清代（同來源後文「光緒十三年…原屬彰化縣」、頁內 L93「彰化縣四張犁」），改「清初」（0 字差），四關都放行（查核 #23 判「時間層不同」）；其他已上線頁 grep「諸羅」無同型。**中 1**：北屯 hero 三合院畫成封閉四合院→prompt 補「U-shaped…open front (only three wings, no front wing)」，low `--force` 重生 1 次（額度內，新圖為三面合院前有矮牆）；Drive 同 fileId `files update` 換內容（`1rpiK6S-mclevhXp6m9bIKgw86WzkQMOF`，md5 f51135be… 對上；上傳腳本同名即跳過）。主對話另改：外埔禁則刪后里範本殘留「大甲溪鐵橋登錄在豐原區不計」（外埔 4,797 字／教學 36.8%）；外埔 hero prompt「Minnan-style」→「Hakka-style」（BOCH 記客家伙房形制；圖不重生，已達 2 次上限）；計畫 L124 補「（頁面不寫）」、L387 改「異寫姚德金與「實際開發者為其子」不寫（姚德心照寫）」、L137 補回「批 12 后里紅隊 R15」出處。九項主對話裁決全認可（北屯 921 市型 140 字、外埔 921 不寫、外埔圖③標未查證、factmap #25／#18、北屯 fresh 低 3／4 維持、塩川無單位維持〔要改系列一起改〕、教學比與 factmap 97→95、計畫回改無誤刪）。未改低項：北屯 676408 兩種稱呼與網址（系列統一，見附十四 C1）、外埔 L90「兩說界山不同」、L100。**批 14 派工單補 10 條＝final-acceptance.md C 節（附十四）**（首條：引〈沿革〉的隸屬時段不能擴成整個朝代）。
- 2026-11-22：**批 13 上線 25/29 驗證全綠**：commit 5f25e56＋cc1283f，CI run 44931867887 綠；北屯、外埔、臺中總頁 live 200（總頁轄區列 25 / 29、北屯「清初在諸羅縣」與外埔禁則刪句已上線）；`verify_live_images` 臺中新頁 0 異常（其餘 29 張既有「大小不符」漂移，非本批）；北屯重生 hero live md5 與本機相符。額度：批級派工單 0.167M＋prep 0.122／0.04＋寫作 Opus 0.216／0.092＋查核 0.077／0.127＋fresh 0.058／0.058＋機械鏈 0.053＋Opus 最後驗收 0.149＝約 1.16M（不含主對話）。**批 14（南屯・大安）等 David 說「繼續」才開**；派工單先補 final-acceptance C 節 10 條。
- 2026-11-24：**批 14 南屯 commit＝26/29**（頁＋hero 同一 commit；**4,885 字**／教學 36.23%／圖 6／源 18；`fact_gate --fetch`「✓ 機械閘通過：74 條全部指得到（sources 18 條）；--fetch 引文命中 58、無法取得 16」〔16＝「?」條，含民政局人口 xlsx、面積 xls 等，驗收端自取檔逐格核過〕；查核 Sonnet **高 0／中 2／低 7**〔紀錄＝`nantun-fixes.md`〕；fresh 驗收 Sonnet **GO（高 0／中 2／低 7）**〔中 2 主對話已追改；報告＝`nantun-acceptance.md`〕；golden：`test-search.js` 一次全過（23 項斷言區塊，含 golden 20 組），不需 `refresh-search-golden.js`、`search-golden.json` 不動；`--check-images` 南屯 6 張全過；hero `taichung-nantun` low、初生＋`--force` 重生 1 次（額度內），目視閘見下機械鏈備註；手填標題 0 條（南屯 4 條區公所頁由腳本自動抓到，標題各頁不同）；Drive 新子夾 `taichung-nantun`＝`1i2fZVGgvxre6q1AhNSM9eve7m_yG5Y3q`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，6 張＋hero 逐檔比對通過）。計畫回填：§2-B 第 7 列（R6 穿木屐躦鯪鯉已查：BOCH 5.1 民俗，2008-08-12 登錄、2018-12-03 依第 111 條重新登錄；頁面實際不寫三大聚落、黎明新村、張鎮庄）、§3 批次表批 14 列（R9：頁面實際互指〈大肚區〉〈霧峰區〉，〈中區〉只以區公所「今台中市中區」帶過）、§3 批 1 列 L164（R11：T5 早於…外埔／大安，T6、T7 不含外埔與大安）、§1 L46（R12：南屯區公所 HEAD 200）、§4-B 新增「南屯・犁頭店、張國與萬和宮年份、貓霧捒社族別與字形、文資與 921」條、§7 批 14 南屯實例（人口第 5、戶第 4、面積第 19、密度第 8、里 25 並列第 9、鄰 597 第 9；R10）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b14/`；查核＝`_workspace/geo-tc-b14/nantun-check.md`、修正＝`nantun-fixes.md`、驗收＝`nantun-acceptance.md`、寫作回報＝`nantun-writer-report.md`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b14-nantun-20261123.md`。額度：批級派工單 0.13M＋prep 南屯 0.05／大安 0.14＋寫作 Opus 南屯 0.09／大安 0.12＋查核 0.12／0.16＋fresh 0.04／0.12（不含機械鏈、最後驗收與主對話）。
- 2026-11-24：**批 14 大安 commit＝27/29**（頁＋hero 同一 commit；**4,871 字**／教學 35.41%（距 35% 只剩 0.41 個百分點，任何回改先壓字）／圖 6／源 25；`fact_gate --fetch`「✓ 機械閘通過：86 條全部指得到（sources 25 條）；--fetch 引文命中 71、無法取得 13」〔13＝民政局 API 與面積 xls 等，驗收端自取手驗〕；查核 Sonnet **高 0／中 1／低 7**〔紀錄＝`daan-fixes.md`〕；fresh 驗收 Sonnet **GO（高 0／中 1／低 7）**〔中 1 已追改；報告＝`daan-acceptance.md`〕；golden：同南屯（一次全過，golden 20 組不含「大安」、既有榜不變，`search-golden.json` 不動；2026-11-24 建站後實測 `geoSearchMatch`：「大安」「大安區」第一名 `taichung-daan`、第二名 `taipei-daan`，「臺中市大安區」只命中 `taichung-daan`；建站前紅隊 R13 記第一名為 `taipei-daan`，順序變動已回報主對話、未另改 golden）；`--check-images` 大安 6 張全過（另手動 `curl -sI` 抽驗時 #4、#5 遇 Wikimedia 429，間隔後單獨重驗皆 200）；hero `taichung-daan` low、初生、零重生，目視閘見下機械鏈備註；手填標題 0 條（大安 6 條區公所頁＋2 條維基頁由腳本自動抓到）；Drive 新子夾 `taichung-daan`＝`1v7OU8euN_rH8WsRbVqszTVTenjCCOcdw`（不是 `taipei-daan`），上傳腳本回報「直接授權（writer）」給 channel-deployer SA，6 張＋hero 逐檔比對通過）。計畫回填：§2-B 第 22 列（R5 港名來源改區公所〈歷史沿革〉〈昔日大安〉〈先民過往〉並陳、維基另記；R6 海水浴場維基兩頁 1928／1932 互斥；R7 沖積扇補區公所〈位置地形〉為一手；驗收：「大甲媽祖由大安港登岸」實為〈大甲區〉L115「相傳林永興經大安港定居」，照實改）、§3 批次表批 14 列（大安只引〈大甲區〉T5 一句）、§4-A 遶境鏈大安註「只一句五十三庄」、§1 L46（R12：大安 HEAD 逾時、GET `curl -sL -m 40` 200）、§4-B 新增「大安・大安港、沖積扇、海水浴場與同名區」條、§7 批 14 大安實例（人口第 27、戶第 27、面積第 21、密度第 25、里 12 第 25、鄰 110 第 28；R9、R10）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b14/`；查核＝`_workspace/geo-tc-b14/daan-check.md`、修正＝`daan-fixes.md`、驗收＝`daan-acceptance.md`、寫作回報＝`daan-writer-report.md`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b14-daan-20261123.md`。額度：批級派工單 0.13M＋prep 南屯 0.05／大安 0.14＋寫作 Opus 南屯 0.09／大安 0.12＋查核 0.12／0.16＋fresh 0.04／0.12（不含機械鏈、最後驗收與主對話）。
  **批 14 機械鏈備註**：①**hero 目視閘——南屯**（v1 未保留，只留 v2；prompt 寫的｜圖上看到的｜符合／不符；初版＋`--force` 重生 1 次，剩 1 次額度未用）：東側平坦盆地低中層密集街廓｜右半街廓密排、灰白平頂與橘瓦屋頂｜符合；街廓間窄溪（草岸）｜一條渠化窄溪縱貫街區、兩旁行道樹｜符合；西側台地東緣長而緩的草坡（初版畫成陡崖，改寫「長而緩的草坡、不是崖」後重生）｜第二版左側為一道整齊均勻的草坡升向台地、坡上田地與林木，坡度仍偏陡、不夠「長而緩」｜近似／仍偏陡（不是崖、無峭壁，留較接近的一張，交最後驗收判）；台地高緣低矮平頂眺望臺｜左上坡頂一座小型平頂亭式眺望臺｜符合；街區邊緣二層紅磚轉角街屋、二樓拱窗、轉角山牆平實巴洛克｜轉角二層紅磚樓、二樓拱窗、轉角山牆｜符合（BOCH〈南屯三角街〉建築特色欄：二層轉角、中央轉角山牆巴洛克花紋、兩側二樓紅磚牆開拱窗）。prompt 沒寫但圖上有：街邊行道樹與人行道、零星農舍、坡下田地、遠景平野薄霧；皆可接受；無文字、無人像、無高樓、無廟、無遠山（初版有遠景山稜與兩座橋，prompt 加「無遠山、無橋」後重生消失）。**大安**（初生、零重生）：西側沙灘與外海｜左側長沙灘、浪線與海｜符合；低矮混凝土海堤與灰色消波塊｜左側沿岸一條混凝土長堤與疊放的消波塊｜符合；海岸後方平坦潮埔上的矩形魚塭｜堤後成排矩形魚塭｜符合；中間稻田與蔬菜田拼塊、零星低矮農舍｜綠黃拼塊田與散布二至三層農舍｜符合；北緣一條寬闊沙質河道、南緣另一條，皆向西入海｜前景一條寬河道、遠景右側另一條河道｜符合；平坦地平線、無丘陵｜符合。prompt 沒寫但圖上有：田埂與小路、樹叢、薄雲；皆可接受；無文字、無人像、無都會森林公園、無廟、無船與港口建物、無風機；**圖與 `taipei-daan` 的都會森林公園內容無涉**。生圖 prompt 的 key 一律 `taichung-daan`、`taichung-nantun`，檔名 `site/img/hero/taichung-{nantun,daan}.webp`，未動 `taipei-daan`；②兩母本 `hero: false` 已刪，`towns_status.py` 不再出現「hero 暫時關閉」；③Drive 上傳腳本兩區皆「逐檔比對通過」（各區 6 張圖＋hero）、新子夾皆「直接授權（writer）」；④`fetch_source_titles.py` 全掃再現批 2–13 教訓（+352／−324 行），已還原、**只合入本批兩區 URL 的 12 條**（南屯 4＋大安 8，皆自動抓到、零手填），`git diff scripts/source-titles.yaml` 僅增 12 行、零刪除；全掃超過 120 秒前景上限、已放背景；⑤`test-search.js` 一次全過（23 項斷言區塊，含 golden 20 組）、`search-golden.json` 不動，未需列 `--new`；⑥`build.py` 後 `site/pages/taichung-nantun.html`、`taichung-daan.html` 皆生成、`taichung.html` 轄區列「27 / 29」、`site/pages/taipei-daan.html` 未被動到；⑦`towns_status.py taichung --check-images` 南屯、大安全過、總計 27／29；僅北屯（既有頁）#2 吃 Wikimedia 429、「完成」暫印 26／29，`curl -sI` 單獨重驗 200；⑧機械鏈暫存只在 session scratchpad、已 `trash`，`~/MyWork/_workspace/geo-tc-b14/` 沒有 `chain-` 檔；該夾其餘為寫作、查核、驗收報告（`nantun-`／`daan-`／`acc-`／`tmp-prep-` 前綴），最後驗收後主對話可整批 `trash`。**下一步＝主對話移除 `.git/info/exclude` 四行後 commit／push／CI／`verify_live_images.py`；批 14 整批 Opus 最後驗收另派。**
- 2026-11-24：**批 14 整批 Opus 最後驗收 NO-GO→修 4 字後 GO**（報告＝`~/MyWork/_workspace/geo-tc-b14/final-acceptance.md`；頁面高 2／中 2，大安無高中）。**高 1**：南屯 L120〈犁頭店穿木屐躦鯪鯉〉2008-08-12 是「登錄」不是「指定」（公告檔名「登錄公告」、文資法第 59 條）；**高 1b**：南屯 L31〈福蔭全臺〉匾 2020 年是「指定」不是「登錄」（公告表標題「一般古物指定公告表」），L85、L126〈開基媽像〉「登錄理由」→「指定理由」；四關都放行。計畫 L123 與上方南屯條同句改「2008-08-12 登錄、2018-12-03 依第 111 條重新登錄」。**中 1**：南屯 hero 台地東緣畫成陡堤，prompt 改「very long, very gentle incline…no embankment/steep bank/levee」low 重生第 2 次（額度用盡），新圖緩坡、眺望臺、紅磚轉角街屋皆符；Drive 同 fileId `10cMmgOzjaXAmk1C0wFRFazHI1I79BQrW` 覆寫、md5 ce42958d… 對上。**中 2**（站台層）：搜「臺北市大安區」只回 `taichung-daan`（全站同名區同型，如臺北市中山區只回基隆）→ `scripts/build.py` search kw 補「縣市＋區名」全名，golden 補三組（臺北市大安區、臺中市大安區、大安），既有 20 組零變動（commit 68aba02）。修正 commit 0e378be。主對話修正輪新增 `~/MyWork/_workspace/geo-tc-b14/factmap-renumber.py`（修前修後抽取項序列比對、舊答案搬到新編號、新項標 TODO），最後驗收抽驗對位正確，批 15 修正輪沿用。**批 15 派工單補 11 條＝final-acceptance.md C 節（附十五）**＋收官複查清單 6 組；烏日、大雅 1999 年屬臺中縣，921 走縣型句，不得抄南屯市型；全站「登錄為一般古物」另有 dongshi L19、bei L43、tanzi L13／L111、dadu L113 待收官逐筆對公告 PDF 標題；他頁回改（`taichung.md` L140、`waipu.md` L53、12 處「未上線或同批」禁則句）留收官。
- 2026-11-24：**批 14 上線 27/29 驗證全綠**：commit 5310d58＋0e378be＋68aba02，CI run 45219426103 綠；南屯、大安、臺中總頁 live 200（轄區列 27 / 29、南屯「2008 年 8 月 12 日登錄」已上線）；`verify_live_images` 2,196 張中 29 條「大小不符」皆既有頁漂移，臺中 0 條；南屯重生 hero live md5 與本機相符。**批 15（烏日・大雅，收官）等 David 說「繼續」才開**；派工單先補 final-acceptance C 節。
- 2026-11-28：**批 15 烏日 commit＝28/29**（頁＋hero 同一 commit；**4,841 字**／教學 36.5%／圖 7／源 22；`fact_gate --fetch`「✓ 機械閘通過：73 條全部指得到（sources 22 條）；--fetch 引文命中 49、無法取得 24」〔24＝民政局人口 SPA、面積 xls、走讀 PDF 等二進位或空殼，驗收端自取手驗〕；查核 Sonnet **高 0／中 0／低 6**〔紀錄＝`wuri-fixes.md`，修後 73 條〕；fresh 驗收 Sonnet **GO（高 0；查核低 6 項修正皆驗已生效，另列可選低 4 項不必改）**〔報告＝`wuri-acceptance.md`〕；golden：`test-search.js` 首跑只因新頁進榜失敗（「媽祖」榜 `taichung-wuri` 進第 5、`tainan-xiaying` 掉出前 10），`refresh-search-golden.js --new taichung-wuri taichung-daya` 兩頁一次列全＝「完全相同 21｜只是新頁進榜 2｜既有頁排序改變 0」→ `--write`（`search-golden.json` 3 行變動，23 組全綠）；`--check-images` 烏日 7 張：第一輪全過，第二輪 #3 遇 Wikimedia 429、單獨 `curl -sI` 重驗 200；hero `taichung-wuri` low，**初生＋`--force` 重生 1 次（共 2 次生成，剩 1 次額度未用）**，v1 另存 `~/MyWork/_workspace/geo-tc-b15/chain-wuri-hero-v1.webp`；目視閘仍有「台地末端短崖面」1 項不符（見機械鏈備註）；手填標題 5 條（維基 5 條：烏日區、高鐵台中站、新烏日車站、烏日啤酒廠、成功嶺；全掃時 429）、自動抓到 5 條區公所頁；Drive 新子夾 `taichung-wuri`＝`1DlYbVCreJb-bwCdsgjyIuoOpslk9bHBC`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，7 張＋hero 逐檔比對通過）。計畫回填：§1 L46（烏日區公所 HEAD 200、七頁 GET 200）、§3 批 15 列（實際互指）、§4-B 新增「烏日・四至與鄰區、高鐵、啤酒廠與成功嶺、文資與 921 組合 (c)」條（紅隊 R12：BOCH 6 筆、四至一致、921 (c)、大屯十八庄、河川與高程、676408）、§7 批 15 烏日實例（人口第 14、戶第 15、面積第 10、密度第 16、里 16 並列第 18、鄰 281 第 21）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b15/`；查核＝`~/MyWork/_workspace/geo-tc-b15/{wuri,daya}-check.md`、修正＝`{wuri,daya}-fixes.md`、驗收＝`{wuri,daya}-acceptance.md`、寫作回報＝`{wuri,daya}-writer-report.md`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b15-{wuri,daya}-20261127.md`。額度：批 15 兩區合計，見大雅條。
- 2026-11-28：**批 15 大雅 commit＝29/29，臺中鄉鎮頁全數完成**（頁＋hero 同一 commit；**4,931 字**／教學 35.5%（距 35% 只剩 0.5 個百分點，任何回改先壓字）／圖 7／源 34；`fact_gate --fetch`「✓ 機械閘通過：72 條全部指得到（sources 34 條）；--fetch 引文命中 49、無法取得 23」；查核 Sonnet **高 0／中 1／低 5**〔紀錄＝`daya-fixes.md`；中 1＝中科 2025-03-05 句「廢止範圍與其後處理，大事紀沒有寫」易被讀成大事紀完全沒記，已改具名並列同份大事紀 4/21、5/9 兩筆〕；fresh 驗收 Sonnet **GO（高 0／中 0／低 6）**〔報告＝`daya-acceptance.md`〕；golden：同烏日（兩頁一次列全，「水稻」榜 `taichung-daya` 進榜，既有頁排序改變 0）；`--check-images` 大雅 7 張全過；hero `taichung-daya` low、初生、零重生；目視閘有「台地頂緣岩層帶」1 項不符、未重生（見機械鏈備註）；手填標題 2 條（中科〈114 年 1 至 6 月大事紀〉PDF、臺中市政府「大雅公學校雙開奉安庫」指定公告 PDF〔圖像檔，目視標題〕）（區公所〈文化慶典〉頁的自動標題「臺中市大雅區公所-文化慶典-大雅區」維持原樣，與全站同名標題無關）、自動抓到 4 條區公所頁＋維基〈大雅區〉；Drive 新子夾 `taichung-daya`＝`1TIpQzrxU0_jHRmQZElleZdFs0_ayFefF`，上傳腳本回報「直接授權（writer）」給 channel-deployer SA，7 張＋hero 逐檔比對通過）。**上線後轄區列 29 / 29**：`build.py` 在 29 區全到齊時 `taichung.html` 的 `tn-count` 印「29」（`towns_nav_block` 只在未齊時才印「N / 29」），29 條 `tn-town` 連結皆在；`towns_status.py taichung` 印「總計：29／29 個鄉鎮頁完成」（不帶 `--check-images`）；帶 `--check-images` 兩次各有 2 頁被 Wikimedia 429 擋下而暫印 27／29（第一輪潭子 #1、霧峰 #6，第二輪潭子 #3、烏日 #3），四張 `curl -sI` 單獨重驗皆 200，大雅 7 張兩輪皆過。計畫回填：§1 L46（大雅區公所 HEAD 200、GET 200，R16）、§3 批 15 列（R14：補豐原入水口，BOCH 大雅 5 筆）、§4-B 中科條（R17：兩頁更新日改 2026/10/22、新增 ⑦ 大雅採用與〈西屯區〉L113 待回改兩項）、清泉崗條與豐原條各補一行大雅實例、§7 批 15 大雅實例（R16：人口第 12、戶第 13、面積第 18、密度第 13、里 15 第 22、鄰 359 第 14）。派工單＝`~/MyWork/_workspace/geo-tc-briefs/b15/`；查核＝`~/MyWork/_workspace/geo-tc-b15/{wuri,daya}-check.md`、修正＝`{wuri,daya}-fixes.md`、驗收＝`{wuri,daya}-acceptance.md`、寫作回報＝`{wuri,daya}-writer-report.md`；紅隊＝`~/MyWork/_workspace/geo-kh-reviews/taichung-redteam-b15-{wuri,daya}-20261127.md`。額度：約 1.22M＋機械鏈與最後驗收（待補）〔到機械鏈前 subagent 合計，明細：批級派工單 0.058、prep 0.159＋0.149、一般古物核 0.098、寫作 Opus 0.151＋0.109、查核 0.166＋0.138、fresh 0.060＋0.127〕。
  **批 15 機械鏈備註**：①**hero 目視閘——烏日**（v1＋v2；v1 存 `~/MyWork/_workspace/geo-tc-b15/chain-wuri-hero-v1.webp`）：南側寬河與礫石河床｜前景寬闊礫石河床與辮狀淺流｜符合；數條較窄支流從北、東匯入｜v2 北側與右側各一條窄河蜿蜒入大河｜符合（v1 僅一條，且遠景山稜過高）；長高架鐵路橋跨河床｜一座長直高架橋、等距素面混凝土橋墩、無列車｜符合；西北低緩台地末端、樹林覆蓋｜v1 畫成多峰的山稜（超出「低丘」）→ prompt 改「低、平頂、緩圓台地邊緣、無峰無稜線」後重生，v2 左上為平頂樹林台地、右端有一段短崖面（prompt 要求「無峰無稜線、低緩」，崖面偏陡）｜**仍不符（崖面）**，已重生 1 次、留較接近的 v2，不擋機械鏈，交最後驗收判（批 14 南屯同型處理）；平原低矮小鎮街廓與稻田｜前景與中景小鎮屋群與綠色稻田｜符合。prompt 沒寫但圖上有：橋上接觸網電桿、遠景極低矮平野山影、田間樹列；皆可接受；無文字、無人像、無啤酒廠、無煙囪、無軍營、無車站特寫。**大雅**（初生、零重生）：近景金黃小麥田與綠色稻田交錯｜前景大片金黃麥田、中景綠色水田｜符合；窄灌溉溪流蜿蜒、上有小型混凝土水門｜一條窄溪蜿蜒穿田、右下一座素面混凝土水門（上有欄杆式步道）｜符合；西側遠方低緩樹林台地東麓、西高東低｜左上一道樹林台地、坡面向東緩降，台地頂緣有數段岩層帶（prompt 寫「低緩」，岩層帶有崖面感）｜**不符（頂緣岩層帶）・未重生**：`upload_images_to_drive.py` 只傳「本機有、Drive 沒有」的檔，已上傳的 hero 不會被覆蓋，重生須手動換 Drive 檔；本鏈不動 Drive，交最後驗收／主對話裁；田間低矮農舍與小聚落｜多處瓦頂農舍聚落｜符合。prompt 沒寫但圖上有：右側遠景低矮山影、雲；皆可接受；無文字、無人像、無飛機機場、無廠房、無高樓。②兩母本 `hero: false` 已刪；③`fetch_source_titles.py` 全掃再現批 2–14 教訓（+362／−323 行），已還原，**只合入本批 URL 的 17 條**（自動 10＋手填 7），`git diff scripts/source-titles.yaml` 僅增 17 行、零刪除；④`taichung.html` 轄區計數＝「29」而非字面「29 / 29」，原因見大雅條；⑤`build.py` 後 `taichung-wuri.html`、`taichung-daya.html` 皆生成；⑥**Drive 新夾**兩區皆「直接授權（writer）」；⑦機械鏈暫存：`~/MyWork/_workspace/geo-tc-b15/` 只留 `chain-wuri-hero-v1.webp`（hero v1，不進 repo，最後驗收後可 `trash`）；其餘中繼檔在 session scratchpad、已清。**下一步＝主對話移除 `.git/info/exclude` 四行後 commit／push／CI／`verify_live_images.py`；批 15 整批 Opus 最後驗收另派。**
- 2026-11-28：**批 15 上線＝臺中 29/29 收官、驗證全綠**：commit 430f465＋最後驗收修正 c15b3ff，CI run 46050199932 綠；烏日、大雅兩頁與 hero live 200、大雅 live 含修正句「同頁另直述一個年份」；`taichung.html` 轄區列全到齊時 build.py 只印「29」（設計如此，不印「29 / 29」）；`verify_live_images` 臺中 0 異常（2,212 張中 29 條「大小不符」皆既有頁漂移，同批 1–14，open-item geo-live-local-webp-size-drift）。**Opus 最後驗收**（`~/MyWork/_workspace/geo-tc-b15/final-acceptance.md`）：NO-GO 高 1＝daya L105「和〈神岡區〉頁分層寫的年份不同」（派工單比較句照抄，區公所直述 1723 與神岡官方層、學界層一致）→改「同頁另直述一個年份，〈神岡區〉頁則分三層寫」；中 2＝兩張 hero 台地局部崖面→主對話接受不重生（烏日學田山實有崖面）。收官跨頁口徑 15 組只有 T8 因上句不一致、已修；收官回改（12 處白名單句、waipu 676408、taichung L120/L140、一般古物動詞）D3 逐處驗過正確。額度：subagent 合計約 1.39M（到機械鏈前 1.22M＋機械鏈 0.05＋最後驗收 0.118）。
  **臺中收官定點修**（收官後同日另一 commit）：waipu L92／L144「臺中市政府文化局〈歷史沿革〉」→「臺中市政府〈歷史沿革〉」；xitun L113、L127「臺中市議會專案報告」→「臺中市政府向市議會（的）專案報告」（教學 35.08%，不補 2025-03-05 句，見〈大雅區〉）；dongshi、heping 921 段首見補「衛生福利部疾病管制署（疾管署）」；zhong 圖 L43 圖說補「臺中市中區」。
  **臺中收官後欠帳（沒有批 16，需要時另開定點修）**：①fengyuan L134／L188 一般古物 4 件 vs BOCH distName 6 筆，待用 addresses 重篩判；②營林所臺中出張所 1927 句說話者 dongshi L114 標文資局、fengyuan L122 標文資處，擇一統一；③dongshi 一般古物「2013 年 2 月登錄」BOCH 只見 7-26 修正公告，原登錄月未覆核；④縣型 921 欄式各頁不一（四欄／三欄／一欄），裁定接受不改；⑤dong 921 段沒寫 TREIF 縮寫（全文未再用，不改）；⑥waipu L92 的 1950 名單未寫「10 月 21 日」；⑦一般古物以外的文資動詞全站未逐筆對 `documents`；⑧xitun L119「臺中市議會專案報告（2024 年 10 月）」水湳那份未核報告機關。
  **給下一縣市的教訓（批 15 最後驗收 C1、C2）**：①派工單裡凡「與某頁不同／相同」的比較句，查核必須開鄰頁原段逐項比對，不得以派工單為準（本批唯一的高就是這型，寫手照抄、查核與 fresh 都放行）；②台地類 hero prompt 一開始就加 "no cliffs, no exposed rock bands"，重生後 Drive 同名檔不會被上傳腳本覆蓋，要 `files update` 換內容（同批 8 沙鹿）。
  **接力**：照 §0-TC 開頭 2026-11-27 David 改的規則，收官後在 cmux 開新空白 session 打「台中區下一批」；該 session 會判定臺中已無下一批，改寫下一縣市排序草稿交 David 裁（下一縣市 David 尚未點名；尚無鄉鎮頁的縣市：彰化、嘉義市、嘉義縣、新竹市、新竹縣、金門、連江、苗栗、南投、澎湖、屏東、桃園、雲林）。
- 2026-11-28：**下一縣市＝桃園市（David 跳選項點名）**。排序草稿＝`docs/taoyuan-ordering-draft.md`（草稿、未拍板、不可發批）：§0 13 縣市候選表（本 session 原建議南投，草稿南投版留 git 4a9a635）；桃園 13 區 Y1–Y13 總論分派、2 session／7 批（批 4 復興單區）、逐區對帳、表六面積人口。**下一步＝升格成 `docs/taoyuan-writing-plan.md`（§4 口徑實查、§6、§7、紅隊、批 1 派工單），等 David 說**；接力到此停，不再開新 session。
---

## 0-TH. 主題頁怎麼寫（2026-09-09 立，第 20 張〈臺灣的國家公園〉實跑後定；下一張照此）

主題頁**不是鄉鎮頁**，別套 §0-TN 的規格：`towns_status.py` 不看它、字數與圖數的標準也不同。
規格正本＝`docs/CONTENT-SPEC.md`〈主題頁〉那節；派工單範本＝`~/MyWork/_workspace/geo-themes-np/brief-writer.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）
（寫作）與 `brief-check.md`（查核），兩份都是照臺南批的骨架改的，下一張直接複製改題目。

實跑出來的參數（19 張既有主題頁的實際落點，不是憑空定的）：
正文 **4,500–6,500 字**、教學特點 **33–36%**、圖 **3–4 張**（鄉鎮頁是 6–10，主題頁體例就是少）、
sources **20–32 條**、`regions` **4–10 條**。說書稿一樣是 3 段四欄槽位（build 後 `<li>` 9 個）。

流程與臺南批同：Opus 寫作 1 支 → 收稿閘（`fact_gate --fetch` ＋ build 後 `<li>` 數 ＋
`check-duplicate-titles.sh` ＋ 圖片 `curl` 200）→ fresh Sonnet 查核 1 支 → **修正主對話自己動手** →
hero（`hero-prompts.yaml` 補一條 key＝page id、`gen_hero_images.py --only <id>`，quality low）→
`fetch_images.py --only <id>` → `upload_images_to_drive.py <id> hero` → build → `test-search.js`
（新頁進榜就 `refresh-search-golden.js --new <id> --write`，它自己會擋掉「既有頁排序改變」的情況）
→ commit／push → CI → `verify_live_images.py`。

**這一輪最貴的教訓——fact_gate 過了不代表事實對**（它自己的 docstring 早就寫了，這是第一次被實際打臉）：
〈國家公園〉初稿寫「2011 年 11 月 12 日立法院三讀通過《國家公園法》修正案增設國家自然公園」，
逐字出自維基百科、閘 100% 命中；但全國法規資料庫沿革頁顯示該法自 1972 年公布後**只修正過一次**＝
民國 99-12-08。**法規的日期、條次、沿革一律開 `law.moj.gov.tw` 的 `LawHistory.aspx?pcode=…`，
不准只信維基**——同一頁其他條文本來就引了法規庫，交叉核對只差一次 fetch。
同型風險：機關改制日、公告日 vs 成立日、計畫面積的新舊值（台江 39,310 vs 40,731.31、
壽山 1,123 vs 1,131.19 都是「舊值不是錯值」）。

**進度**：主題頁 21 張（第 21 張見本節末）。〈一條線劃下去——臺灣的國家公園〉2026-09-09 上線
（commits ab00843 頁＋hero、91150e4 共管段補查；正文 6,237 字／教學 33.6%／圖 4／源 32；
`fact_gate --fetch` 88 條全數命中、「?」0；build 後 `<li>` 9；golden 在「原住民」「玉山」
「國家公園」三組新頁進榜、既有排序零改變已重定基準；CI 綠、頁 live 200、
`verify_live_images` 1,777 張中 29 條「大小不符」**全是既有頁的漂移**＝open-item
geo-live-local-webp-size-drift，本頁 4 內文圖＋hero 五張 live 200 且大小與本機一致）。
查核 agent 中途撞 session 額度中斷，M6 與面積複核由主對話自己補完。
欠帳一筆＝MyWork open item `geo-db-gushan-shoushan-area`（〈鼓山區〉壽山面積 1,123
vs 內政部 1,131.19，先裁「覆蓋還是並陳」再動）。

**第 21 張〈山與平原之間——臺灣的盆地、台地與丘陵〉2026-09-21 上線**（`theme-landforms`；緣起＝G5-1 D14–D15 五大地形
說書稿查不到盆地／台地／丘陵的成因與數字）。正文約 6,490 字／教學 33.6%／圖 4／源 30／regions 9；`fact_gate --fetch` 68 條
全指得到、「?」0。派工單在 `~/MyWork/_workspace/geo-themes-landforms/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）。查核帶出的處置與欠帳：
①〈臺灣的湧泉與地下水〉原把埔里盆地群寫成定論的「斷層陷落」，已改為「成因未定論、陷落為其中一說」並互指本頁；
②「內門丘陵」「斗六丘陵」查無權威條目，未寫；③欠帳（未動）＝〈臺中市〉臺中盆地「豐原 200／烏日 30 公尺」查無出處
（本頁採林朝棨 95／25 公尺）、`taiwan.md` 3:4:3 的來源標註對不上（應為臺師大地理系〈臺灣地形〉）、
CONTENT-SPEC 互指字面（「OO市頁」vs「〈OO市〉」）兩套並存待 David 定案。hero 生圖要用 `/opt/homebrew/bin/python3`。

**面積類主題頁的口徑**：以行政院國情簡介〈國家公園簡介〉（資料來源內政部）為單一基準，
陸域／海域／合計分開標；官方各版切分不一致時（東沙陸域有 178.57／176.85／168.97 三套）
只寫總數最安全，要寫切分就標是誰的數字。

## 0-P0. 管線 Phase 0 改制（2026-08-31 review 裁決；下一縣市開工照此發批）

高雄收官後 David 要求 review over-engineering（誘因：每寫幾區燒掉 weekly limit 15%）。
紅隊實測：每支寫作 agent 實際輸入約 48.5 萬字元，其中 57% 是 USED_IMAGES 圖片清單、
另有台帳與 30 篇說書稿提示同內容重讀兩遍、鄰區母本全文 7 檔。裁決＝**動輸入端，
一條品質規制都不放鬆**（完整裁決＝`~/MyWork/_workspace/geo-kh-reviews/geo-pipeline-review-20260831.md`）：

1. **圖片去重改腳本閘**：`towns_status.py` 每次跑都做跨頁 URL 重複比對（撞到＝未完成）；
   歷史共用豁免＝`docs/image-url-dup-baseline.txt`（8 條，只准縮不准長）。
   **派工單不再附 USED_IMAGES／used-images 檔，寫作 agent 一行已用 URL 都不讀。**
2. **台帳與說書稿提示，寫作 agent 兩份都不讀**（同內容各 3.8 萬字元）。台帳讀者＝派工端與查核端。
   > ⚠️ **本點後半段已作廢（2026-09-01，臺南批起）**：原文要求派工端跑
   > `scripts/dispatch_slices.py --sentences` 抽已用開場句／收尾句，照 §8-4 第 8 點
   > 「開場句與收尾約束句一起逐段指定」寫進派工單——這與 `docs/writing-brief-template.md`
   > **§E-0 第 2 點「18 文類家族體系、配置表、裝置台帳 append、逐段指定開場／收尾句：全部退場」
   > 直接衝突**（第二輪紅隊 Stage 2 抓到）。
   > **裁定：§E-0 優先**（家族體系退場是 David 2026-09-01 拍板）。臺南批起**不再跑
   > `--sentences`、不再逐段指定開場／收尾句**；`devices-used-*.txt` 凍結為歷史檔。
   > 高雄批以前（127 頁）的做法維持原樣、不回改。
   > 連帶：下方第 5 點「撤回的提案」裡「放掉逐段指定（與 §8-4 第 8 點當日實證相反）」那一條，
   > 對臺南批起同樣失效（它是舊制的守則）。
3. **鄰區必讀改切片**：派工端跑 `scripts/dispatch_slices.py --slices <slug…>` 把鄰區
   說書稿提示＋一句分工約束貼進派工單；寫作 agent 不讀鄰區母本全文。
4. **每 session 收官記額度消耗**：pipeline-state 記一行「本 session 用掉 weekly limit
   約 N%／寫作×N 查核×N 修正×N」——review 時發現全線零計量，只能靠 David 口述。
5. 撤回的提案（別再提）：一支連寫 3 區（與 2026-08-09「防漂移」拍板衝突）、
   台帳索引化（破壞查核 B 逐字比對）、5k 寫作卡（雙 SSOT）、放掉逐段指定（與
   §8-4 第 8 點當日實證相反）。
6. **三個架構題 David 已拍板（2026-09-01）**：
   ①說書稿「偶爾用」→ **改固定槽位模板、18 家族體系與裝置台帳退場、查核 B 瘦身 1 支**
   （新制全文＝writing-brief-template §E-0；舊 127 頁不回改）。
   ②撞題範圍收到**縣級**（同縣市＋相鄰縣市＋同名區）。
   ③**下一縣市＝臺南 37 區**；第一頁用 Sonnet 寫作做 A/B（機器閘＋fresh Opus 評審），
   過了 Sonnet 承擔更大寫作比例。

## 0-TN. 臺南批（37 區）固定流程（2026-09-02 立；批 2 起照此發批，取代 §0-KH 對臺南的適用）

規格正本＝`docs/tainan-writing-plan.md`（排批 §3、口徑 §4、人口面積 §7）＋`docs/writing-brief-template.md` §E-0 新制。
**§0-KH 是高雄批專用**；臺南批只沿用它兩件事：①每 session 最多 12 區；②步驟 6–7 的圖片鏈／hero／發布／verify 序列。
§0-KH 第 4 點的 used-images 重生檔、`devices-used-*.txt`、第 8 點的台帳 append **全部不適用**（§0-P0 第 1／2 點與 §E-0 第 2 點已作廢）。

1. **工作樹＝主 repo `~/MyWork/taiwan-geo-db` main，不用 worktree**（`geo-tn-wt`／`tn-towns` 於 2026-09-02 作廢刪除：它停在 b477eea，沒有新版 plan 與 `towns:` 37 條，照 §0-KH 進去跑會對臺南失明）。開工：`_scripts/dispatch-preflight.sh` → `towns_status.py tainan` → 紅隊關卡（§5）。
2. **派工單**＝`~/MyWork/_workspace/geo-tn-briefs/<批>/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0） 共同段＋每區一檔（批 2 範本 `b2/tn-b2-common.md`），內容＝模板 §A–C／§E-0／§F–K 指讀＋plan §1-A 深入探討＋§3-P-1 三條硬限制＋§4 通則與該區 §4-B 口徑逐字＋**§7 整節要點逐字（月份鎖 2026-07／面積 2025-09）**＋fact_gate 流程。**不附**題目清單、台帳、鄰區全文、used-images。同事件後頁（§4-A 四組）附該組第一頁定稿那段逐字。
3. **模型**＝Opus 寫作（一批 3 支平行、每支 1 區）；Sonnet 查核＋修正＋fresh 驗收（§3-P-2）。
4. **收稿閘（腳本，收稿當場跑）**：`towns_status.py tainan`（字數／教學比／速覽／圖 6–10 三欄／跨頁圖重複）＋`scripts/fact_gate.py <md> --map <slug>-factmap.txt`（寫作端交的對照表，必須 ✓）＋`bash scripts/check-duplicate-titles.sh`（豁免檔 `docs/title-dup-baseline.txt` 只准縮不准長）＋build 後該頁 `<blockquote>` 內 `<li>` 數＝段數×3。任一不過退回該支。
5. **查核（Sonnet，每頁 1 支）**：拿 factmap 逐條開來源驗真假（腳本只保證指得到，指得對是這一步）；段末收束句自己重數（≤2）；〈自然地理〉越層（§3-P-1 第三條）；撞題（§E-0 第 3 點）；AI 腔；§4-B 口徑逐字對。→ **修正＝主對話自己動手改，不派 agent**（David 2026-09-05 批 4 後拍板；理由＝批 4 只有 13 條低項、8 條要改，卻花掉一支 agent 300k：它得重讀三頁母本、三份查核報告、派工單再重跑機械閘，讀檔開銷遠大於改字本身。**例外＝整段重寫等級**，那才派 Opus）→ fresh 驗收（Sonnet，1 支／批）。
6. 圖片鏈→hero（**2026-09-07 David 授權：不必每批問，主對話直接生**；gpt-image-2、quality low）→ build → `node scripts/test-search.js` → `--check-images` → commit → push main → CI → `verify_live_images.py` 全綠才算上線（照 §0-KH 6–7）。
7. handoff：更新下方「進度斷點」＋plan §3-P-2 的額度對帳一行。

### 進度斷點（磁碟才是事實來源，這裡只放指標）
- 2026-10-17：**批 3 上線＝5/29 驗證全綠**。commit 32dfcb5＋最後驗收修正 ecca55c；CI run 39023324140 綠；和平頁與 hero live 200（L143「交國發會審查」已上線）、`taichung.html` 轄區列「5 / 29」；`verify_live_images.py` 2,022 張中 29 條「大小不符」全是既有頁漂移（同批 1、2，open-item geo-live-local-webp-size-drift），臺中 0 條。下一步＝批 4（大肚・西屯），派工單先補 `_workspace/geo-tc-b3/final-acceptance.md` C 節 15 條；停手等 David 說「繼續」。
- 2026-09-01：柳營（pilot）、後壁（批 1）上線＝2/37。後壁 hero 未生（欠帳）。
- 2026-09-02：**批 2 關廟・麻豆・中西上線＝5/37**（commit eea8d5a；三頁 4,846–4,866 字／教學 35.7–36.6%／各 9 圖／源 24–27；fact_gate --fetch 三頁 ✓；查核 高 1（關廟大潭埤 20 公頃是公園腹地非水體——閘抓不到的「範圍套錯」型，人抓的）／低 4；fresh 驗收 PASS；CI run 33578756496 綠、三頁 live 200、verify_live 新 27 圖全 200，全站 29 條「大小不符」全是既有頁的 live/本機 webp 漂移＝open-item geo-live-local-webp-size-drift，與本批無關）。同日前置：fact_gate.py 落地＋紅隊修正輪（`_workspace/geo-kh-reviews/tainan-redteam-b2-20260902.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0））、七處稽核修補、plan §2-A「蚊港半島」訂正為「蚊佳半島」、§4-B 補中西二二八口徑。hero 4 張（後壁、關廟、麻豆、中西）同日生圖上線（119a455，live 200 大小全對），臺南 5 頁 hero 齊。
- 2026-09-04：**批 3 玉井・西港・北上線＝8/37**（commit e10ef5c 三頁＋db835d1 hero 三張；三頁 4,842–4,898 字／教學 35.7–38.5%／圖 10・9・10／源 24・27・20；fact_gate --fetch 玉井 60 條命中 53〔7 條戴文鋒 PDF 二進位抓不到、查核端人工開檔核實全屬實〕、西港 81/81、北 69/69；查核 **三頁零內容硬錯**〔玉井 高1 是查核端字數誤算、已駁回；西港 中3／低2；北 中1／低4〕；fresh 驗收三頁全 GO；CI run 33890684358 綠、三頁 live 200、verify_live_images 1696 張中 29 條「大小不符」**全是既有頁的漂移**＝open-item geo-live-local-webp-size-drift、本批 29 內文圖＋3 hero 零問題）。
  - **本批唯一的高判是誤判，主對話駁回**：查核端說玉井正文只有 3,983–4,007 字、未達 4,600 下限並建議退回補字；字數的唯一口徑是 `towns_status.py` 的 `body_chars()`（所有 `##` 章節串起來去空白、**含〈說書稿切分提示〉**；§0-KH 第 4 點「字數以腳本口徑為準」），實測玉井 4,862、西港 4,898、北 4,842，全在區間內。查核端三種自算法都漏掉說書稿那一節，短算約 900 字；西港「微超上限 32 字」是同一誤判的反向版本。**兩條都寫進修正派工單擋掉**——照著改就會平白灌 900 字／砍 32 字。下批派工單沿用這段裁決文字。
  - **修正端反過來駁回查核端一條，而且它是對的**：西港「綠蘆筍」查核端判查無來源、疑似套用鄰區（將軍區），修正端翻出**原本就在 sources 清單內**的兩份官方頁（agron.tainan.gov.tw「西港⋯特產包括胡麻、紅蘿蔔、綠蘆筍」、fae.moa.gov.tw「綠蘆筍⋯主要分布地包括⋯臺南將軍、安定、西港」），fresh 驗收逐字覆核確認修正端正確。**教訓：查核端說「查無來源」之前要先把該頁 sources 清單掃過一遍。**
  - 派工單被寫作端更正 11 處（本批最有價值的產出）：**噍吧哖（Tapani）是大武壠語不是西拉雅語**、西拉雅族是明鄭時期自大目降遷入並把大武壠族群逼往內門／杉林／甲仙／六龜（派工單方向寫反）；**鄭罕池卒年 2018-06-01 不是 2016**；**西港刈香文資是兩層**（2008-06-27 市府公告地方文化資產／2009-02-17 文建會指定重要民俗）；刈香起算**三說**（1784 甲辰科／黃文博主張 1826 丙戌科慶安宮接辦／1847 首建王醮）；村庄數逐科變動（1988 年 78／1991 年 90／2012 壬辰科 96／內政部記 2009 年 98）；**派工單的「蘆筍天沒亮就採」套錯作物**（那是白蘆筍工序，主產區在彰化二林芳苑、雲林土庫、嘉義東石）；胡麻「300 公頃占全臺九成」與官方數字互斥故不採用；**臺南車站站體在東區**（北門路二段 4 號）、北區境內未設站；**大北門舊址在小東路與北門路二段交會處**（北區／東區界）不在臺南公園內；開元寺是**彌勒殿**不是彌陀殿、七弦竹非七絃竹；開元寺文資身分為國定古蹟。
  - **欠帳一筆（等 David 裁）**：plan §4-B 噍吧哖口徑 (b)「866 人中約四分之三改判無期徒刑」與戴文鋒依總督府文書的「死刑犯一律減刑一等改判無期徒刑（詔令前已處決 95 人）」相衝突。玉井頁已照派工單以「四分之三」為主、把戴文鋒說法並陳；查核端逐字覆核兩邊引文皆屬實、判定**兩說並陳站得住**，建議左鎮／楠西／南化沿用。**要不要把戴文鋒說法補進 plan §4-B 成為正式第二說，等 David 一句話**——這是全站口徑，一改後三頁跟著改。
  - 紅隊關卡紀錄＝`~/MyWork/_workspace/geo-kh-reviews/tainan-redteam-b3-20260904.md`（攻出六條成立、五條不成立）；派工單＝`~/MyWork/_workspace/geo-tn-briefs/b3/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（共同段＋三區段＋查核＋修正，修正單檔尾有字數誤判裁決）。
- 2026-09-05：**批 4 龍崎・新市・北門上線＝11/37**（commit 9d4cd67，三頁＋hero 三張同一 commit；龍崎 4,896 字／35.7%／圖 9／源 29、新市 4,886／36.4%／10／24、北門 4,932／35.8%／10／25；fact_gate --fetch 龍崎 84/86、新市 98/98、北門 89/91〔缺口皆政策禁打的 TCMB／opentix 同源〕；查核**三頁高 0 中 0**、低 13（修正 8／裁決不動 3／查核端誤判 2）；fresh 驗收三頁全 GO；站內檢索 golden 僅「紅樹林」一組北門進榜第 8、既有頁排序零改變已重定基準；`towns_status --check-images` 臺南 99 張全過）。
  - **本批最有價值的產出還是「派工單被寫作端更正」**（批 3 是 11 處，本批 12 處）：**新市境內無丘陵**（全新世沖積層，最高 26 公尺，派工單寫「新化丘陵西緣緩坡」是錯的）；**那拔林屬善化不屬新市**（新市境內是崩溝坑溪）；**新港社去向族系掛錯**（吉貝耍屬蕭壠社系統、頭社與六重溪屬大武壠系統，查得到的是 1768 黃教事件後入內門北部）；**北門停曬是三個年份**（2000 停產／2001 結束人工曬鹽／2002 臺鹽全面停曬＝七股的），派工單只寫 2002 等於把七股的年份掛到北門；**龍崎虎形山吊橋沒有「文昌／新光」這兩個名字**（區公所正本＝虎形山吊橋、紅色小吊橋）；**文衡殿的巨型雕像是超級英雄不是關公**；**自然地景是同日兩案**（保留區 149.0206＋地質公園 132.2058＝281.2264 公頃）；**環評法第 16 條之 2 於 2023-05-03 公布施行且溯及既往**（派工單止於 4/14 三讀）；南科面積、產值、遺址數、考古館開館年四組口徑分岔（詳 plan §4-B 新增兩條）。以上全部已回填 plan §4-B。
  - **紅隊補到 plan 的缺口一條**：§4-B 烏腳病條**原本沒有患者數／截肢數的口徑**（媒體圓整數字互斥），批 4 立紀律並回填；同條指定的國圖來源網址**已死**（連兩次 HTTP 500），已在 plan 劃掉改用檔案管理局＋臺大祕書室。
  - **流程改一條（David 2026-09-05 拍板）＝修正輪改主對話自己動手**，見上方步驟 5。誘因：本批修正 agent 只改 8 條低項卻花 300k，且中途撞 session 額度被切斷、以 SendMessage 從斷點續跑（未重派）。
  - 紅隊關卡紀錄＝`~/MyWork/_workspace/geo-kh-reviews/tainan-redteam-b4-20260905.md`（攻出十條成立、六條不成立）；派工單＝`~/MyWork/_workspace/geo-tn-briefs/b4/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）。
- 2026-09-06：**批 5 前半 白河上線＝12/37**（commit a829099，頁＋hero 同一 commit；4,899 字／35.3%／圖 10／源 35；fact_gate --fetch 67/67；查核高 0 中 0 低 2〔兩條主對話裁決不動：水庫 2026 維基測值不採、「涵蓋臺南與嘉義兩地」概括句〕；fresh 驗收 GO；golden「溫泉」「地震」兩組新頁進榜、既有排序零改變已重定基準；CI／verify_live 結果見本行末補記）。
  - **節奏變更（David 2026-09-06 拍板）＝批 5 兩區不平行、一區全鏈走完再做下一區**，額度考量；plan §3 批次與順序不變，只改並行度。當日只做白河即收工，**七股未動工**。
  - **本批最有價值的產出照舊是派工單被更正（7 處，查核與 fresh 逐條開來源核實全屬實）**：規模兩說＝6.3（氣象署）／6.1（中央社、民報），**查無 6.5**；**震央在白河以南（氣象署土壤液化資料庫寫「南化區附近」）、白河是災區不是震央**；「106 人」＝**死亡與失蹤共 106 人、臺南＋嘉義全震災合計**，白河一地分項傷亡查無官方統計標「待查證」；發震時間與深度氣象署自家兩頁互異（20:04／18 km vs 20:05／16.0 km）；建材用字「土埆造」且楠西、玉井地質較硬處反而 RC／加強磚造損壞較重（反例必帶）；六重溪族系＝市府原民會自稱「大武壠族」、市定「西拉雅族」頁未列六重溪、「五大夜祭」是並列非歸入，另有白水溪莊險潭公廨；白河水庫管理＝農田水利署嘉南管理處白河水庫分處、更新改善主辦＝水利署南區水資源分署。**plan §4-B 1964 地震條已整條改寫＋新立六重溪族系條、白河水庫兩機關條**；東山（批 9）派工單照 §4-A 第 2 條逐字貼 `baihe.md`〈人文地理〉1964 地震兩段。
  - 紅隊關卡紀錄＝`~/MyWork/_workspace/geo-kh-reviews/tainan-redteam-b5-20260906.md`（成立 5、不成立 4）；派工單＝`~/MyWork/_workspace/geo-tn-briefs/b5/`（共同段改單支序做版＋白河段＋查核單含七股 M 項）；查核／驗收報告＝`~/MyWork/_workspace/geo-tn-b5/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）。
  - **修正輪改主對話自裁（步驟 5 新制）第一次實跑：0 token**，單頁≈737k（寫作 394k＋查核 203k＋fresh 140k），對帳見 plan §3-P-2。
- 2026-09-07：**批 5 後半 七股上線＝13/37，TN-S1 12 區收官**（commit 9957a79，頁＋hero 同一 commit；4,899 字／教學 36.5%／圖 10／源 27；`fact_gate --fetch` 82/82、「?」0；查核 Sonnet **高 0 中 0 低 0**（閘沒抓到 2 條＝未登記進 factmap 的數字、人核屬實；誤放 0）；主對話只改定位速覽 AI 腔一句＋收 23 字（4,922→4,899）；fresh 驗收 GO，並補查到查核端漏找的兩條（「三個沙洲、二個出海口」＝src8 逐字；IUCN 2025-06-18 EN→VU）；golden 20 組零改變；`--check-images` 臺南 119 張過〔玉井 #4 批量 429 單獨重驗 200〕；CI run 34070118371 綠、頁與 hero live 200、`verify_live_images` 1750 張中 29 條「大小不符」**全是既有頁的漂移**＝open-item geo-live-local-webp-size-drift、七股 10 內文圖＋hero 零問題）。查核＝`_workspace/geo-tn-b5/qigu-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`qigu-acceptance.md`。
  - **13 處派工單更正已全數獨立核實並回填 plan §4-B「七股」條**（將軍批 8 派工單照該條貼：扇形鹽田在將軍、鹽場與光電場跨兩區）；待查證 4 條留在該條末尾。
  - **寫作端更正派工單／plan 共 13 處（本批最有價值的產出，全部要回填 plan §4-B）**：①「2002 年 5 月」查得到（檔案管理局＋觀光署逐字），月份照寫；②338 年起算＝1665 鄭經時期、陳永華任**諮議參軍**（維基「鄭成功將領…統領勇衛」與官方不符，不採）；③保護區正式名稱是「臺南市曾文溪口北岸黑面琵鷺**保護區**」，名稱中**沒有「野生動物」**，300 公頃；④重要棲息環境仍冠**臺南縣**、**634.4344** 公頃、公告 民國 91-10-14（農林字 0910031937），保護區公告是 91-11-01（府農林字 0910179659）——坊間「2002-10-15／634 公頃」是把台江國家公園 2009-10-15 混進來；⑤「臺灣最大潟湖」**有**權威來源（觀光署雲嘉南處逐字，2024-05-28），不必退保守；⑥潟湖 1,600／1,100 公頃**不是分歧**，是觀光署總面積 vs 六河局 2005 年縮減後水域面積，兩個都寫並標時點；⑦沙洲數目官方兩寫法（四道汕 vs 三沙洲兩出海口，新浮崙汕在潟湖本體之南）；⑧**七股鹽場跨七股與將軍兩區**、總佔地 2,800 餘公頃，且**不在台江國家公園範圍內**；⑨**扇形鹽田在將軍區青鯤鯓不在七股**（七股新鹽灘第一工區，1971-01 動工、1977 完成）——素材錨點照抄會掛錯區；⑩台南鹽田太陽光電場**跨七股與將軍交界**，214 公頃／150MW／2020-09-14 併聯；⑪黑面琵鷺**要換代**＝2026 普查（林業及自然保育署）全球 7,746／臺灣 4,719（約 61%）／**臺南 2,034**，市級頁「近兩千五百隻」是 2025 那組不可互換；另 IUCN 2025 年由 EN 降 VU；⑫濱南案收場＝2006-01-19 環保署公告結束環評、2006-11-09 內政部區委會退回（不是 1999 通過環評就結束）；⑬蚵棚正式分類＝**倒棚式（平掛式）／吊棚式／浮棚式**三種，**沒有「插枝」**（插竹式是 1959 舊法），北門的「平掛式」＝七股的倒棚式。
  - **待查證 6 條**：`tjnp.gov.tw` 全站維護中（派工單指定的潟湖來源不可用，已改觀光署雲嘉南處）｜濕地面積 2,997 公頃（觀光旅遊局 2025-02）vs 3,697 公頃（濕地保育資訊網 curl 回 0 bytes 無法覆核）｜鹽場總面積 2,800 餘 vs 2,700 多兩說｜台區／南鹽鹽田甲數兩說（未寫）｜國聖港燈塔改建年 1968／1970 同頁兩說（未寫）｜2023-11-24 連署 11,505 人與經發局 2023-07-30 停收 2 公頃以下案件（壓字數未進正文）。
  - **quota-wake 那一夜的教訓見 memory**：鬧鐘 23:50 準時響、額度也真的回來了，但 launchd 開不了 Terminal，整夜沒續跑；已改成 headless 為主。寫作 agent 是隔天早上以 SendMessage 從斷點續跑救回的（零重派、零重寫）。
- 2026-09-08：**批 6 左鎮上線＝14/37，TN-S2 起手**（頁＋hero 同一 commit；4,898 字／教學 36.5%／圖 10／源 31；`fact_gate --fetch` 70 條全部指得到、引文命中 63、「?」7 條皆民政局 .xls 二進位〔fresh 驗收端下載開檔逐儲存格補驗全屬實〕；查核 Sonnet **高 0 中 0 低 3**〔主對話改 1、裁決不動 2〕；fresh 驗收 GO，並把驗證深度從抽驗 3 張圖擴大到全數 10 張、對三條口徑硬紀律做排除性 grep 驗證；build 後 `<blockquote>` 內 `<li>` 9 個＝3 段×3 欄；golden 20 組零改變；`--check-images` 左鎮 10 張全過；**CI run 34144760736 綠、頁與 hero live 200、`verify_live_images` 1761 張中 29 條「大小不符」全是既有頁的漂移＝open-item geo-live-local-webp-size-drift、左鎮 10 內文圖＋hero 零問題**）。查核＝`_workspace/geo-tn-b6/zuozhen-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`zuozhen-acceptance.md`。
  - **David 2026-09-07 新增節奏規則**：**一區全鏈跑完就停手，不自動接下一區，等 David 明示「繼續」才動工**（2026-09-06 的「單區序做」再收一層）。本次即照此在左鎮收工。
  - **David 2026-09-07 授權：hero 生圖不必每批問**（原 §0-TN 步驟 6「生圖每批問 David」對本線解除；仍照 draw skill 硬規：gpt-image-2、quality low）。
  - **修正輪 3 條低項的處置（主對話自裁）**：①「三、四個」中文數字未轉阿拉伯數字——**不動**，全站既有頁有 5 處「三、四」、20 處「三個」、29 處「兩個」，模糊小數量用中文數字是既有體例，模板 §C 的目的是讓 fact_gate 看得到可查證數字，這是引自來源的模糊量。②破布子單一報導——**已改**，補上「自由時報」點名媒體（4,895→4,898 字）。③臺博館委託年份 2012／2014 兩說——**不動**，正文根本沒寫委託年份、只寫送驗與結果年份，沒有需要並陳的分歧（清大新聞稿自己也只寫「去年七月初」不給年份，佐證迴避寫法誠實）。
  - **寫作端更正派工單 13 處，查核與 fresh 逐條開一手來源覆核、13 條全部屬實**：①**「竹頭崎」不在左鎮**——它是南化區的傳統地域名（日治竹頭崎庄，1920 年改制大字、隸屬臺南州新化郡南化庄），左鎮有的是「竹頭崎**層**」（地層名）；**plan §2-B 第 10 列原文寫錯，已改，並在第 13 列南化加警語防批 8 撞名**。②左鎮 4,056 人＝37 區**第二**少、65 歲以上 34.76%＝**第二**高（兩項最高的都是龍崎 3,179 人／37.15%），「最」字差一位。③2015 定年＝臺博館委託清大人類學所邱鴻霖主持，送美國 Beta 分析公司，**同年再送澳洲國立大學盲測複驗**。④「左鎮人」相關化石共 13 件，2015 年**只取臭屈（AH006672≈3,000 年）與岡子林（AH006674≈250 年）各一件送驗**，不是全批重測。⑤化石園區＝菜寮化石館＋自然史教育館**兩館** 2017-02 起擴建為五館、與光榮國小共構，**不是五館整併**；「超過 4,600 件」是**館藏數**不是菜寮溪出土總數。⑥早坂中國犀出土露頭＝**二重溪層**（園區官網），與流域通稱的崎頂層是兩個層位。⑦菜寮溪源頭在**南化區分水山**、注入點在**山上區**，左鎮只是中游。⑧拔馬教會設教＝**1870 年 4 月**（PCT）；1871 年是湯姆生拍攝拔馬的年份，兩者常被混。⑨岡林教會＝**馬雅各佈道＋李順義捐地**（PCT 正本），李庥是巡視者、網路資料常誤植。⑩二寮「海拔 185 公尺」出自旅遊部落格、官方查不到，不採，只引官方「全台灣最低海拔」原話。⑪草山月世界「主要隸屬台南市左鎮區」（地景保育網），**308 高地是左鎮與高雄內門的分界，不是田寮**。⑫噍吧哖另查到「死亡 1,412／判刑 1,424」與各庄死亡數（岡仔林 69 人）——**依派工單一律不寫**，逐字掃描確認正文未出現。⑬左鎮 2023-02-25 已開統一超商，與龍崎頁那條口徑不同、屬兩件事，本頁不寫。
  - **非本批雜訊一則**：`--check-images` 批量跑時**白河 #1 回 429**、單獨重驗 200——與批 5 後半玉井 #4 同型的 Wikimedia 批量限流，不擋上線。
  - 紅隊關卡紀錄＝`~/MyWork/_workspace/geo-kh-reviews/tainan-redteam-b6-20260908.md`（成立 2、不成立 5）；派工單＝`~/MyWork/_workspace/geo-tn-briefs/b6/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（共同段單區序做版＋左鎮段＋查核單）。
- 2026-09-08：**批 6 鹽水上線＝15/37**（頁＋hero 同一 commit；4,860 字／教學 36.0%／圖 10／源 35；`fact_gate --fetch` 79 條全部指得到、**引文命中 79、「?」0 條**——臺南批第一頁零二進位缺口；查核 Sonnet **高 0 中 0 低 2**〔低 1 補來源、低 2 是「頁面未 build」流程狀態〕；fresh 驗收 GO；build 後 `<blockquote>` 內 `<li>` 9 個＝3 段×3 欄；`--check-images` 臺南 15 頁全過、零 429；**CI run 34164264131 綠、頁與 hero live 200、`verify_live_images` 1772 張中 29 條「大小不符」全是既有頁的漂移＝open-item geo-live-local-webp-size-drift、鹽水 10 內文圖＋hero 零問題**）。查核＝`_workspace/geo-tn-b6/yanshui-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`yanshui-acceptance.md`。
  - **檢索 golden 重定基準一組**：「老街」top-10 因橋南老街進榜第 8（既有頁相對順序零改變、旗山由第 10 掉出榜外），照既有慣例跑 `refresh-search-golden.js --new tainan-yanshui --write` 重定，`test-search.js` 回到全綠（23 項斷言、golden 20 組）。
  - **修正輪（主對話自裁）**：查核低 1＝「泉利打鐵舖李家自泉州渡海」在 34 條 sources 內查無逐字依據。**已補來源**（第 35 條 `tainan.gov.tw` n=13370&s=8748593，主對話自行 fetch 核實逐字含「泉利打鐵店的祖先自泉州來臺」「第六代李信賢」）——事實為真、缺的只是指得到的來源，補來源優於刪句。另移除寫作端留下的 `hero: false`（hero 已生）。
  - **字數對帳**：寫作端自報 4,883 是改稿前的舊讀數，查核端與主對話實測皆為 **4,860**（`towns_status.py --json` 的 `chars`）。
  - **紅隊四條成立項全部 PASS，且比要求更保守**：①蜂炮零參加指南句、零傷亡數字、零榜單措辭——**連來源自帶的榜單語都沒採用**（官方文資頁有「北天燈、南蜂炮」、蜂炮那張 Commons 圖的說明文字甚至寫著「世界第三大民俗慶典」）；②「第一大港」正文本體零出現，只寫「四大港之一」＋標未見官方界定；③港淤那段**主動守住邊界**——wiki 同段白紙黑字有「區域中心機能為新營所替代」這句更明確的論斷，正文有素材可用卻不採、只停在通車與設街的事實層級，把因果留給新營頁；④布袋線／五分車正文本體零出現。
  - **寫作端更正派工單 14 處，查核與 fresh 逐條開一手來源覆核全部屬實**，其中三條是**官方來源自己打架**、寫作端選對了處理：蜂炮那份文資公告同頁「登錄理由稱已近 300 年」vs「發展源流推測源起 1885 年」→兩說並陳；登錄機關欄位寫「臺南市政府」但內文寫 2008 年「縣定民俗」→只寫公告日期與文號不掛機關；鹽水區公所同一段先寫「新營至岸內」又寫「新營庄—鹽水港」→採兩獨立敘述一致的版本。另有：橋南老街不採維基「清光緒初年」（文化局計畫書只寫「鹽水最早的一條街道」）；武廟創建年 1668／1715 兩說無定論故不寫；炮城起始年維基 1974 vs 官方文資 1980，採官方；鹽水天主堂正式名為**鹽水天主聖神堂**；八角樓三年份（興建 1847／歷史建築 2003-05-27／古蹟 2009-05-11）；面積 **52.2455** 平方公里、13 里 **146** 鄰；人口 2026-07 **23,331**；岸內糖廠 1992-10-01 停產與區公所「1994 年停閉」是兩個事件。
  - **⚠ 派工單自己寫錯一處（主對話寫的）**：把月津港歸「急水溪水系」——官方未如此界定，區公所只寫「八掌溪與急水溪之沖積平原」，清代對外航運經**八掌溪**往布袋。已照官方措辭改。
  - **plan 已回改**：§2-B 第 32 列「倒風內海第一大港」→「四大港之一」，並註明這是未查證的極值宣稱、**四大港不排序、新營與下營沿用**（紅隊 A2 事先預測、實查證實）。
  - **給批 7／批 8 的對照段**：鹽水頁「港淤之後怎麼收縮」那一整段已由 fresh 驗收原文抄進 `yanshui-acceptance.md` §A3，新營與下營的派工單直接從那裡貼。
  - 紅隊關卡紀錄＝`~/MyWork/_workspace/geo-kh-reviews/tainan-redteam-b6b-20260908.md`（成立 4、不成立 4）；派工單＝`~/MyWork/_workspace/geo-tn-briefs/b6/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（共同段已改為鹽水版＋`tn-b6-yanshui.md`＋查核單）。
- 2026-09-16：**批 6 南區上線＝16/37，批 6 收官**（commit f103cda 頁＋hero；修正 commit 3d1b95b；4,885 字／教學 36.0%／圖 10／源 36；`fact_gate --fetch` 104/104、「?」0；查核 Sonnet 高 0 中 0 低 3；fresh 驗收 **NO-GO→修正→定點驗收 PASS**；golden 20 組零改變；`--check-images` 臺南全過；CI run 35108015017 綠、`verify_live_images` 1789 張中 29 條「大小不符」全是既有頁漂移、南區 10 圖＋hero 零問題；3d1b95b 的 CI run 35109917220 綠、live 頁已是兩說並陳版）。查核＝`_workspace/geo-tn-b6/nan-check.md`、驗收＝`nan-acceptance.md`、派工單＝`_workspace/geo-tn-briefs/b6/tn-b6-common-nan.md`＋`tn-b6-nan.md`、紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b6c-20260916.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 5、不成立 5）。
  - **流程事故兩件（主對話的錯，已記 memory）**：①fresh 驗收 agent 自行扇出約 10 支分工，其中一支 `rm -rf geo-tn-b6/*.txt` 掃掉鹽水、左鎮、南區的 factmap／facts（tracked 的 git 救回；南區 factmap 從查核 agent transcript 撈回，重跑閘 104/104）。②主對話用「報告檔存在＋agent 靜止」當完成訊號，讀到分工中途寫的「GO」就 commit＋push（f103cda 訊息寫「fresh 驗收 GO」是錯的），驗收本人回報 NO-GO：曬鹽段把檔案管理局「瀨口(今臺南市鹽埕)」與文化局「瀨口在七鯤鯓附近、洪水後北移今鹽埕」並列未標分歧 → 3d1b95b 改兩說並陳。**之後的派工單一律寫「不准派 subagent／fork、刪檔只准 trash 自己前綴、禁萬用字元」，判定只看 hand-back 訊息。**
  - **寫作端更正 7 處（查核逐條屬實）**：二仁溪出海口北岸在南區佛壇里（plan 原派給仁德，已改）；臺南航空站地址在南區機場路 775 號、機場跨南區與仁德；瀨口在今南區（位置兩說）；文化局瀨口頁把乾隆 15 年誤算為 1735（應 1750）；臺南飛行場 1937-05-30 完工（維基導言 1936 不採）；行政院 2020 核定函原文「評估侵淤成因以釐清權責機關」；茄萣頁「1993 年**全面**禁止廢五金進口」的「全面」在南區來源查無（公視 2008 只寫禁止、2014 記後來鬆綁）——**茄萣頁不回改（**David 2026-09-19 裁定：維持現狀、不追蹤**（別再列欠帳或開待辦問第二次））**。plan §4-B 已新增南區廢五金年份口徑與瀨口／瀨北場口徑。
- 2026-09-16：**批 7 楠西上線＝17/37**（頁＋hero 同一 commit；4,898 字／教學 35.7%／圖 9／源 29；`fact_gate --fetch` 82 條、命中 79、「?」3＝蓄水範圍圖 PDF，查核端下載開檔核實；查核 Sonnet 高 0 中 0 低 3〔主對話補集水區維基版本 1 條；不採「禁則欄點名莫拉克」，因 §4-B 裁決楠西公開頁連一句都不寫〕；fresh 驗收 **NO-GO→修正→定點驗收 PASS**；golden 20 組零改變；commit 4e3b5a9、CI run 35115899189 綠、頁 live 200、`verify_live_images` 1798 張中 29 條「大小不符」全是既有頁漂移、楠西 9 圖＋hero 零問題）。hero 第一版把曾文水庫畫成混凝土直牆（實為土石壩）重生一次。查核＝`_workspace/geo-tn-b7/nanxi-check.md`、驗收＝`nanxi-acceptance.md`、派工單＝`_workspace/geo-tn-briefs/b7/`、紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b7a-20260916.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 5、不成立 4）。
  - **NO-GO 那一條**：江家「2009 年登錄」原民會／維基／區公所三種寫法互斥，初稿只採原民會一說 → 改三說並陳。定點驗收另查得國家文化資產網實為兩筆同日（2009-07-16）登錄（聚落建築群＋宗祠歷史建築），已記 plan §4-B。
  - **plan 回改**：§2-A、§2-B 第 12 列曾文水庫改為四項分開（壩址跨大埔／楠西／東山交界、管理在楠西密枝里、蓄水範圍大埔＋楠西＋東山、集水區不含楠西）；plan 原句把庫區與集水區混寫。東山（批 9）沿用。
- 2026-09-17：**批 7 新營上線＝18/37**（頁＋hero 同一 commit；4,890 字／教學 35.5%／圖 9／源 35；`fact_gate --fetch` 75 條、命中 74、「?」0〔1 條互指〕；查核 Sonnet **高 0 中 0 低 0**；fresh 驗收 **一次 GO**〔低 3 不擋〕；golden 20 組零改變；`--check-images` 新營 9 張全過〔玉井 #9 批量 429、單獨重驗 200〕；commit 6c27d58、CI run 35243410739 綠、頁與 hero live 200、`verify_live_images` 1808 張中 29 條「大小不符」全是既有頁漂移＝open-item geo-live-local-webp-size-drift、新營 9 圖＋hero 零問題）。派工單＝`_workspace/geo-tn-briefs/b7/tn-b7-common-xinying.md`＋`tn-b7-xinying.md`＋`tn-b7-check-xinying.md`＋`tn-b7-accept-common.md`（fresh 驗收共同段，本批新立）；查核＝`_workspace/geo-tn-b7/xinying-check.md`、驗收＝`xinying-acceptance.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b7b-20260917.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 7、不成立 4）。David 2026-09-17 明示「台南再寫、再多寫兩個區，完成上線」＝本輪授權新營→安南兩區序做。
  - **流程改一條**：寫作共同段 §4 加「多來源互斥自掃」（回報附互斥並陳清單）、查核單加獨立項目 N「多來源互斥掃描 ≥12 件」、fresh 驗收共同段固定化（`tn-b7-accept-common.md`，互斥掃描 ≥10 件、判定只認 hand-back）。誘因＝南區、楠西連兩頁 fresh NO-GO 同一型。本頁起第一次試行即一次 GO。
  - **plan 主軸句站不住**：§2-A「新營＝鐵線橋港廢掉之後行政重心怎麼移到鐵路邊」查無來源支持此因果（兩地是區內南北兩處；唯一連結是維基〈鐵線里〉多因並列），已改 §2-A、§2-B 第 25 列；正文照時間軸各自敘述、不寫因果。
  - **寫作端更正與新立口徑**已回填 plan §4-B「新營・鹽水港製糖與縣治沿革」條（會社創設三說、株式會社 1907 才成立、岸內 1992／1994、縣治兩說、鐵線里 2018 併入五興里、通濟宮創建兩說與 1998 指定）。
  - **欠帳一筆（已結）**：**David 2026-09-19 裁定：維持現狀、不追蹤**（別再列欠帳或開待辦問第二次）。原記：〈鹽水區〉頁「1903 年…創設鹽水港製糖株式會社」「1992 年停產」有來源但只取一說／前半句，建議改並陳（例句見 plan §4-B 新營條）。改已上線頁、要收字數重跑閘，本輪未動。
- 2026-09-17：**批 7 安南上線＝19/37，批 7 收官**（頁＋hero 同一 commit；4,881 字／教學 35.6%／圖 8／源 31；`fact_gate --fetch` 105 條、命中 104、「?」0〔1 條互指〕；查核 Sonnet 高 1 中 2 低 3；fresh 驗收 **一次 GO**〔低 3 不擋〕；golden「媽祖」等 2 組新頁進榜、既有排序零改變已重定基準；`--check-images` 安南 8 張全過；commit e08e504、CI run 35251602760 綠、頁與 hero live 200、`verify_live_images` 1817 張中 29 條「大小不符」全是既有頁漂移＝open-item geo-live-local-webp-size-drift、安南 8 圖＋hero 零問題）。派工單＝`b7/tn-b7-common-annan.md`＋`tn-b7-annan.md`＋`tn-b7-check-annan.md`＋`tn-b7-accept-common.md`；查核＝`_workspace/geo-tn-b7/annan-check.md`、驗收＝`annan-acceptance.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b7c-20260917.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 8、不成立 4）。
  - **修正輪（主對話自裁）**：查核高 1＝天后宮一方「1871 年古廟遭沖毀、居民遷今天后宮東南重新結庄」只標《鹿耳門志》、沒標成廟方說法，與聖母廟「廟方官網自述」不對稱 → 改「廟方基金會出版的《鹿耳門志》並記」。裁決不改 2 條（fresh 覆核皆站得住）：①出海口序列只掛《鹿耳門志》——句首已標出版者、正文刻意剔除來源裡「沖毀古媽祖廟」子句只留河道事實；中立來源待補記 plan §4-B；②一審「中石化或經濟部賠償」的「或」是中央社報導原話。
  - **plan §4-B 臺鹼條整條改寫**（原條沒標 37.1 公頃範圍＝場址本體不含魚塭、**漏列 2018-11-28 最高法院三審**）；新立「安南・鹿耳門兩廟與曾文溪下游改道」條（顯宮里 2021-04-01 改名媽祖宮里、兩廟敘事一律標廟方說法、改道四次骨幹＝水利署、出海口序列待補中立來源、十六寮清單以區公所為準）。安平（批 9）、安定（批 12）照此。
  - 寫作端更正派工單 6 處（查核逐條屬實）：顯宮里已改名媽祖宮里；聖母廟門牌城安路 160 號；公親寮主體在安南、邊角跨西港新復里與七股竹橋里；維基〈安平出張所〉大正 11 年誤換算 1921；「青暝蛇」官方用「暝」；《鹿耳門志》支持西港頁 1911 年蚵殼港毀庄說（西港頁兩說不動）。
- 2026-09-18：**批 8 南化上線＝20/37**（頁＋hero 同一 commit；4,880 字／教學 35.6%／圖 7／源 33；`fact_gate --fetch` 92 條全部指得到、引文命中 89、無法取得 0〔3 條互指〕；查核 Sonnet **高 0 中 0 低 2**〔主對話改 2：集水區居民句補「關山里全里／玉山里一部分」、說書稿禁則「一句」改「一到兩句」〕；fresh 驗收 **一次 GO**；golden「颱風」等 2 組新頁進榜、既有排序零改變已重定基準；`--check-images` 南化 7 張全過〔安南 #3 批量 429、單獨重驗 200〕；CI／verify_live 結果見本行末補記）。David 2026-09-18 明示「做完下一批」＝本輪授權批 8 南化→下營→將軍三區序做。派工單＝`_workspace/geo-tn-briefs/b8/tn-b8-common-nanhua.md`＋`tn-b8-nanhua.md`＋`tn-b8-check-nanhua.md`＋`tn-b8-accept-common.md`；查核＝`_workspace/geo-tn-b8/nanhua-check.md`、驗收＝`nanhua-acceptance.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b8a-20260918.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 10、不成立 4）。額度：寫作 Opus 559k＋查核 208k＋fresh 185k ≈ 952k／頁（修正輪主對話自改 0 token）。**補記**：commit f104f9f、CI run 35363775992 綠（52 分）、頁與 hero live 200、`verify_live_images` 1825 張中 29 條「大小不符」全是既有頁漂移＝open-item geo-live-local-webp-size-drift、南化 7 圖＋hero 零問題。同 commit 修一個來源標題：`fetch_source_titles.py` 抓資料開放平台面積表 DirectDownload 時拿到「網站服務暫停公告」，11 個臺南頁的來源標題被換成維護頁字樣——`source-titles.yaml` 改手填正式名稱（腳本對已有標題不重抓）。
  - **寫作端更正派工單／plan 6 處（查核與 fresh 逐條屬實，已回填 plan §2-A、§2-B 第 13 列、§4-B 莫拉克條）**：①南化水庫 1994-07 起供應**臺南、高雄**民生用水（plan「供臺南」不完整），聯通管 2003-11-23 通水、57.7 公里；②「啟用年代待查證」已查到（1993-07-06 蓄水／1993-11 大壩完工／1994-07 正式供水，三源年份並陳）；③**管理機關＝台灣自來水公司第六區管理處**，不是南區水資源分署；④人口 7,502 是**第 4 少**（最少是龍崎）、65 歲以上 30.51% 第 6 高；⑤竹頭崎庄範圍＝今玉山里西大半部＋小崙里北部一角（維基），plan「今玉山里一帶」偏窄；⑥北寮庄範圍約今北寮里，牛港嶺確切里別查無。
  - **莫拉克一段守住裁決③**：只寫南化水庫淤積與濁度，四種計量對象分開標；停水範圍與天數查無官方紀錄，正文標待查證、不寫數字；小林村、全臺傷亡零出現。1964 地震與族群框架句寫作端為篇幅主動不寫。
- 2026-09-19：**批 8 下營上線＝21/37**（頁＋hero 同一 commit；4,863 字／教學 35.7%／圖 8／源 33；`fact_gate --fetch` 83 條全部指得到、引文命中 78、「?」5〔區公所鵝隻 PDF 3 條＋民政局 xls 2 條，查核端與 fresh 都下載開檔核實〕；查核 Sonnet **高 0 中 0 低 3**〔主對話全改：排水段補區公所同頁「北側」第三種寫法、刪 trfc.tw「六姓避稅申告」半句（查核端判無法覆核）、天后宮兩次重建分開寫〕；fresh 驗收 **一次 GO**；golden「媽祖」「日治時期」新頁進榜、既有排序零改變已重定基準；`--check-images` 下營 8 張全過〔左鎮 #4 批量 429、單獨重驗 200〕；CI／verify_live 結果見本行末補記）。派工單＝`b8/tn-b8-common-xiaying.md`＋`tn-b8-xiaying.md`＋`tn-b8-check-xiaying.md`；查核＝`_workspace/geo-tn-b8/xiaying-check.md`、驗收＝`xiaying-acceptance.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b8b-20260918.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 8、不成立 4）。額度：寫作 Opus 569k＋查核 231k＋fresh 181k ≈ 981k。**補記**：commit 9e0f931、CI run 35372100178 綠（48 分）、頁與 hero live 200、`verify_live_images` 1834 張中 29 條「大小不符」全是既有頁漂移、下營 8 圖＋hero 零問題。
  - **plan 主軸句又被推翻（與新營同型）**：「茅港尾港內陸化之後的農業庄」查無因果原話——茅港尾（茅營里）與下營市街（下營里）是區內兩地，下營本來就是鄭氏右武衛營盤起的農墾庄；已改 plan §2-A、§2-B 第 30 列。**港族三頁（新營、下營）的 plan 主軸句都是「港廢→某某」的推論句，佳里、學甲（批 11 以後）的主軸句派工前先當「待重查」處理。**
  - **寫作端更正派工單 6 處（查核與 fresh 逐條屬實）**：主軸因果不成立；「上帝廟將軍傳說」查無、「武承恩」是六姓公號；**蠶絲有官方來源**（《農政與農情》2003-07：1973 年成立蠶業生產專業區）；茅港尾街／塘／舖／保由《諸羅縣志》證實；區公所「本區既無鐵路」指縱貫線、糖鐵學甲線設下營站；「燻茶鵝發源地」屬極值宣稱不寫。
  - **流程教訓一條**：`trfc.tw` 回 301，查核端用不帶 `-L` 的 curl 只拿到轉址殼、誤判無法覆核，主對話照判刪句；fresh 用 `curl -sL` 確認那半句逐字為真（刪了不致錯，未回補）。將軍起的派工單、查核單、驗收共同段已寫「抓來源一律 `curl -sL`」。
- 2026-09-19：**批 8 將軍上線＝22/37，批 8 收官**（頁＋hero 同一 commit；4,836 字／教學 35.0%／圖 7／源 34；`fact_gate --fetch` 45 條全部指得到、命中 45、「?」0——**閘條數比前兩頁少一半，fresh 驗收把力氣放在無數字的事實句**；查核 Sonnet **高 0 中 0 低 1**〔主對話補農糧署南區分署「紅蘿蔔故鄉」並陳〕；fresh 驗收 **一次 GO**；golden「漁港」「紅樹林」新頁進榜、既有排序零改變已重定基準；`--check-images` 將軍 7 張全過〔南化 #4、新營 #0 批量 429、單獨重驗 200〕；CI／verify_live 結果見本行末補記）。派工單＝`b8/tn-b8-common-jiangjun.md`＋`tn-b8-jiangjun.md`＋`tn-b8-check-jiangjun.md`；查核＝`_workspace/geo-tn-b8/jiangjun-check.md`、驗收＝`jiangjun-acceptance.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b8c-20260918.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 8、不成立 3）。額度：寫作 Opus 507k＋查核 226k＋fresh 190k ≈ 923k。**補記**：commit 78aee89、CI run 35378885793 綠（51 分）、頁與 hero live 200、`verify_live_images` 1842 張中 29 條「大小不符」全是既有頁漂移＋1 條新市 hero 當下 503（單獨重打 200，暫時性）、將軍 7 圖＋hero 零問題。
  - **寫作端更正派工單／plan 7 處（查核與 fresh 逐條屬實，已回填 plan §2-B 第 22 列、§4-B 七股⑨）**：①**「胡麻產區」查無官方支持**，將軍招牌作物是胡蘿蔔（區公所「胡蘿蔔之鄉」／農糧署「紅蘿蔔故鄉」）、牛蒡、綠蘆筍；②plan 七股⑨「1971-01 動工、1977 完成」是維基對第一、二工區合計的寫法，觀光署與區公所記扇形鹽田 1975 開闢——三說並陳；③「青鯤鯓鹽田」是第二工區、在**七股區西寮里**，將軍境內的是第一工區扇形鹽田（鯤鯓里）；④將軍漁港（原中心漁港，2001-10-25 啟用）與青山漁港（1956 啟用）是兩座港；⑤上白礁的頭前寮在學甲；⑥農會網站「漚汪社」在《諸羅縣志》原文作「歐汪社」；⑦維基〈馬沙溝〉把「北門嶼→馬沙溝六里」誤植為馬沙溝到青鯤身，正文不寫里程。
  - **扇形鹽田停曬年留待查證（主對話裁決不補）**：fresh 驗收指台灣濕地保護聯盟頁有「2002年結束最後一次收鹽」一句，但該頁主體是青鯤鯓鹽田（七股西寮里），那句的主語不能確定涵蓋扇形鹽田；正文維持「待查證」、禁則欄維持「不得借七股 2002」。倒風內海歸屬仍查無權威界定，正文未寫。
  - **暫存檔紀律兩次走樣**（查核端 `rm -rf /tmp/jj`、驗收端把暫存建在 `/tmp/jjacc`）——都只動它自己建的 /tmp 目錄、repo 與 `_workspace` 零損，但違反「只准 trash、只准建在 `_workspace`」；下批派工單把禁 `rm -rf` 與暫存路徑寫進限制首行。
- **批 8 收官（南化・下營・將軍，2026-09-18～19 同一 session 序做）**：三頁 fresh 驗收都一次 GO、查核高 0 中 0；額度合計 ≈ 2.86M（寫作 1.64M＋查核 0.66M＋fresh 0.56M）。紅隊三份＝`tainan-redteam-b8a/b8b/b8c-20260918.md`。
- 下一批＝**批 10 剩仁德・永康**（**2026-09-21 大內已上線＝26/37**，見本節最末條；以下為 09-20 停手當時的狀態，大內部分已過期。批 9 東山・官田・安平已於 2026-09-20 全數上線＝臺南 25/37。**批 10 狀態（2026-09-20 David 中途喊停）**：①大內紅隊＋派工單完整＝`_workspace/geo-tn-briefs/b10/{tn-b10-common-danei,tn-b10-danei,tn-b10-check-danei,tn-b10-accept-common}.md`＋`_workspace/geo-kh-reviews/tainan-redteam-b10a-20260920.md`（成立 25、不成立 5、plan 回改 R1–R10 尚未做，清單在紅隊報告末節與 `_workspace/geo-tn-b9/PROGRESS.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0））；大內 Opus 寫作被中途 TaskStop，寫到一半的稿已從 content/ 搬到 `_workspace/geo-tn-b10/danei-draft-halfway.md`（**半成品、不可上線**；抓來源的暫存文字檔也留在同夾 `danei-txt-*.txt` 可省重抓，要嘛整份重讀再收、要嘛重派）；②仁德紅隊＋派工單 prep 被中途 TaskStop，只留暫存 `_workspace/geo-tn-b10/tmp-prep-rende/`，派工單與紅隊報告都**還沒寫**，重做；③永康 prep 未派；完整接手單＝`_governance/handoff/done/2026-09-20-tainan-towns-batch9-10.md`。下列為批 9 原文）：**批 9 東山・官田・安平**（東山＝1964 地震第二頁，照 §4-A 第 2 條逐字貼 `baihe.md` 1964 兩段；東山頁的龍眼乾焙灶工序是 plan 派給它的，南化頁只提一句；官田＝烏山頭水庫正面寫、早於六甲；安平頁**不寫**臺鹼、瀨口、鹽埕〔分屬安南與南區；2026-09-20 批 9 紅隊訂正，原寫「口徑照 §4-B 南區／安南條」〕，詳 plan §2-B 第 5 列與 §4-B「安平・…」兩條）。**節奏照舊：一次一區，等 David 明示才動工。** 開工照 §0-TN 步驟 1；共同段從 `b8/tn-b8-common-jiangjun.md` 改風險條；查核單用 `b8/mkcheck.py`（以南化查核單為底，通用段字串替換、本頁專屬段整段換；範例 spec＝`b8/check_jiangjun.py`，腳本內來源路徑寫死南化單，照用即可）生成，或從 `b8/tn-b8-check-jiangjun.md` 手改；fresh 驗收沿用 `b8/tn-b8-accept-common.md`（路徑 b8 改 b9）。
  - **舊欠帳兩筆已結**：〈鹽水區〉頁會社創設年與岸內 1992／1994、茄萣頁「全面禁止」——**David 2026-09-19 裁定：維持現狀、不追蹤**（別再列欠帳或開待辦問第二次）。
- 2026-09-20：**批 9 東山上線＝23/37**（頁＋hero 同一 commit；4,895 字／教學 35.7%／圖 7／源 36；`fact_gate --fetch` 65 條全部指得到、命中 64、「?」1＝曾文蓄水範圍圖 PDF〔查核與 fresh 開檔核實〕；查核 Sonnet **高 2 中 6 低 14**〔主對話全數處理：高 2＝探究 5 把文資處 1832 誤歸區公所、迎佛祖「範圍兩說」把建廟庄民誤當遶境範圍；中＝木棉花兩說漏區公所〈里介紹〉、「一種果子過活」與里介紹矛盾、咖啡「大多 500–800 公尺」無來源、登錄機關文化部 vs 文建會、急水溪匯集方向反、圖說誤引〕；fresh 驗收 **一次 GO**〔高 0；中 5 已改：起迎時刻三說互斥、七里的「等」、作業語「抓取時回 404」外洩、1946 歸屬、引文漏「灌溉」〕；golden「地震」新頁進榜、既有排序零改變已重定基準；`--check-images` 臺南 204 張全過〔北區 #6 批量 429、單獨重驗 200〕；commit 965b988、CI run 35461305775 綠（約 50 分）、頁與 hero live 200、`verify_live_images` 1850 張中 29 條「大小不符」全是既有頁漂移＝open-item geo-live-local-webp-size-drift、東山 7 圖＋hero 零問題）。David 2026-09-19 明示「臺南下一批三個區做完」＝本輪授權批 9 東山→官田→安平三區序做。派工單＝`_workspace/geo-tn-briefs/b9/tn-b9-common-dongshan.md`＋`tn-b9-dongshan.md`＋`tn-b9-check-dongshan.md`＋`tn-b9-accept-common.md`；查核＝`_workspace/geo-tn-b9/dongshan-check.md`、驗收＝`dongshan-acceptance.md`、主對話修正清單＝`dongshan-fixlist.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b9a-20260919.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 14、不成立 5，含 Stage 2 裁決）。額度：紅隊＋派工單 Opus 314k／寫作 Opus 607k／查核 Sonnet 352k／fresh Sonnet 366k ≈ 1.64M。
  - **plan 回填（同 commit）**：§2-B 第 28 列改寫（土窯龍眼、咖啡、兩項國家重要民俗；原「焙灶寮」「1964 一句互指」有誤）、§2-A 立烏山嶺隧道／東口堰／西口堰／烏山頭水庫本體分工、§4-B 新增「2025-01-21 楠西地震」「大凍山脈」「東山・土窯龍眼、咖啡與兩項國家重要民俗」三條、§4-B 族系條補洪雅族哆囉嘓社一層、1964「兩段」訂正為三段、§7 面積註記（民政局 115.7 表現已含土地面積欄）。〈楠西區〉頁沒寫 0121 地震，照「已發出去的版本不追改」只在 plan 旁註。
  - **流程備忘（給官田、安平）**：修正輪把字數從 5,242 壓回 4,895——壓字數先刪跨區面積與公頃數字；改稿後 facts 條目會重編，factmap 要用（類型,詞）對映重排、不能原檔沿用；**新增 sources 一律附在清單末端**，插在中間會讓 factmap 編號全錯位；派工單的 `mkcheck.py` 不能用（寫死南化來源＋全域替換），查核單手改。資料開放平台與統計網 2026-09-18～20 停機（永華市政大樓變壓器工程），面積以民政局 115.7 表＋區公所交叉。
  - **官田接手**：派工單已備＝`b9/tn-b9-common-guantian.md`＋`tn-b9-guantian.md`＋`tn-b9-check-guantian.md`（驗收共同段沿用 `tn-b9-accept-common.md`，slug 換 guantian）；紅隊 `_workspace/geo-kh-reviews/tainan-redteam-b9b-20260919.md`（成立 21、不成立 5、回改 10）；東山刪掉、官田可用的資料在 `_workspace/geo-tn-b9/dongshan-writer-report.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）。
- 2026-09-20：**批 9 官田上線＝24/37**（頁＋hero 同一 commit；4,894 字／教學 36.0%／圖 7／源 25；`fact_gate --fetch` 81 條全部指得到、命中 66、「?」14＝民政局 .xls 與文資處 PDF〔查核端與 fresh 都下載開檔核實〕；查核 Sonnet **高 1 中 7 低 15**〔主對話全數處理：高＝sources 內維基〈烏山頭水庫〉諸元與水利署互異（集水面積、滿水位面積、灌溉給水、總蓄水量）→ 刪未用來源、正文只採水利署並標「2023 年測」；中＝六甲斷層 10 公里一說無出處、「水田一年換兩種作物」丟掉「大部分農民」、「這場夜祭」指涉懸空、地名鏈「番子田→官佃區→隆田」與來源不合、五年級題把「臺鐵運人、糖鐵運甘蔗」寫成事實、深水淺水月數無資料可算、說書稿禁則缺 1964 與八田死亡敘述紀律〕；fresh 驗收 **一次 GO**〔高 0；中 5 已改：水庫集水區 77.61 與官田溪流域 66.66 並列待查證、說書稿禁則口徑補齊、夜祭句刪、菱角三組標範圍、李芳林說法標 2025 年而非「在菱角節」〕；golden 零改變；`--check-images` 臺南 211 張全過〔左鎮 #1、關廟 #0 批量 429、單獨重驗 200〕；commit 2200155、CI run 35469845328 綠（約 45 分）、頁與 hero live 200、`verify_live_images` 1858 張中 29 條「大小不符」全是既有頁漂移＝open-item geo-live-local-webp-size-drift、官田 7 圖＋hero 零問題）。派工單＝`b9/tn-b9-common-guantian.md`＋`tn-b9-guantian.md`＋`tn-b9-check-guantian.md`；查核＝`_workspace/geo-tn-b9/guantian-check.md`、驗收＝`guantian-acceptance.md`、修正清單＝`guantian-fixlist.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b9b-20260919.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 21、不成立 5、回改 10）。額度：紅隊＋派工單 Opus 435k／寫作 Opus 602k／查核 Sonnet 483k／fresh Sonnet 459k ≈ 1.98M。
  - **plan 回填（同 commit）**：§2-B 第 17 列改寫（番仔田不是西拉雅四社之一、水庫本體跨六甲與官田、官田無糖廠、園區地址不指定）、§2-A 官田語氣統一、第 29 列六甲補「水庫兩區交界」同一句、§4-A 1964 組補列官田、§4-B 新增「官田・烏山頭水庫與八田與一」「官田・菱角與水雉」「官田・隆田四鐵與番子田」三條（含里數 10／11 成因＝東西庄里 2018 合併、2026-04-30 拆回）。〈臺南市〉頁與 `themes/irrigation.md` 的「約十五萬公頃」「八千公里」「世界僅存」與水利署／市府口徑不符，照「已發出去的版本不追改」只旁註。
  - **寫作端更正派工單／來源 10 處（查核逐條屬實）**：面積不是「防爬挑戰頁」而是資料開放平台停機（改以民政局 115.7 表土地面積欄 70.7953）；市級頁「世界僅存」與維基原文不符（原文「台灣唯一…目前僅存之半水力沖淤式土石壩」）；**隆田車站設站機關區公所寫錯**（維基引總督府告示：1902-04-20 臺灣總督府設乘降場，區公所寫「台糖公司設置」，正文不寫）；民政局兩期表里數不同（東西庄里合併／拆回）；官田溪發源於烏山嶺（標高 572 公尺）；葫蘆埤古稱番子橋埤／五社（課）埤、1714 年起的築埤沿革（正文只寫舊名）；東西庄「口琴橋」＝嘉南大圳麻豆支線渡槽橋（字數未寫）；市府兩篇新聞週年對不上（不寫週年數）；「13 個里」是第三方過時資料。
  - **流程備忘**：本批第二次驗證「改稿後 facts 條目重編、factmap 要用（類型,詞）對映重排，且**來源編號要一起平移**（刪中間 sources 時舊 24–26→22–24）」；重排腳本＝先解析舊 factmap 的「編號＋空白＋來源＋引文」欄位（不是 tab），對不到的新列手補；補完務必重跑閘看到「✓」才算數（第一次只重排了列號、沒平移來源，閘當場抓到 `sources [25]`）。
- 2026-09-20：**批 9 安平上線＝25/37，批 9 收官（東山・官田・安平）**（頁＋hero 同一 commit；4,890 字／教學 35.3%／圖 7／源 27；`fact_gate --fetch` 78 條全部指得到、命中 75、「?」3＝stats 人口／密度／面積時點〔民政局 .xls，查核與 fresh 開檔逐格對全對〕；查核 Sonnet **高 2 中 11 低 16**〔主對話全數處理：高＝蚵灰窯把區公所「臺南地區燒蚵灰十七世紀荷蘭時期有紀載」誤寫成安平蚵灰窯「起源」並與文化局擺成兩說（所指不同）、靈濟殿「運河拆兩間廟／三間廟各取一字」與區公所原文不合（北極殿因馬路、「靈」取自神明伍府恩主公）；中＝舊古蹟名與 2004／2007 年份錯連、二鯤鯓砲臺首見未介紹、拆城磚先後只採旅遊網未並陳文化局「清兵破壞熱蘭遮堡建億載金城」、四至用字、鹽務場四區未對應所在區、作業語進正文、教學題「不臨海處」與三鯤鯓＝漁光島矛盾、六個口語擬人段首、段末收束句 3 句、水深相減混計量對象、「13 個里分兩邊」來源沒說〕；fresh 驗收 **一次 GO**〔高 0；中 5 已改：「第五、六段」→第五段、廟後先行詞、「僅區公所一源」過度斷言、說書稿錨點同步 H1；面積兩個數字（〈轄區介紹〉11.413745／民政局 11.0663）中 4 未補進正文——字數帳不夠，以民政局表為準已記 plan §7〕；golden「國家公園」新頁進榜、既有排序零改變已重定基準；`--check-images` 臺南 218 張全過〔新營 #1 批量 429、單獨重驗 200〕；commit 2bfaa65、CI run 35479256159 綠（約 45 分）、頁與 hero live 200、`verify_live_images` 1866 張中 29 條「大小不符」全是既有頁漂移＝open-item geo-live-local-webp-size-drift、安平 7 圖＋hero 零問題）。派工單＝`b9/tn-b9-common-anping.md`＋`tn-b9-anping.md`＋`tn-b9-check-anping.md`；查核＝`_workspace/geo-tn-b9/anping-check.md`、驗收＝`anping-acceptance.md`、修正清單＝`anping-fixlist.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b9c-20260920.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（成立 22、不成立 5、回改 12）。額度：紅隊＋派工單 Opus 451k／寫作 Opus 692k／查核 Sonnet 448k／fresh Sonnet 439k ≈ 2.03M。
  - **plan 回填（同 commit）**：§2-B 第 5 列改寫（六處被證偽：主軸句是推論句、「臺南港區」非官方用語、運河官方名「臺南運河」1926 年、境內查無鹽田、六角頭查無官方清單且「門楣」無來源、不寫臺鹼瀨口鹽埕）、§4-B 新增「安平・熱蘭遮城與安平古堡的名稱與年代層」「安平・安平港與臺南運河」兩條、§4-B 南區／安平・瀨口條末補「安平不寫鹽田年份與安平工業區」、§4-A 1964 組補記大內（批 10）與「安平 0 筆」、§7 補「區公所與民政局面積不一致以民政局為準」與平台連三批防爬。〈臺南市〉頁的「熱蘭遮城」與國定古蹟現名「熱蘭遮堡遺構」不一致，照「已發出去的版本不追改」只旁註。
  - **寫作端更正派工單 10 處（查核逐條核實，寫作端自報三處小誤不影響母本）**：開港年有第三個官方出處（區公所〈東興洋行〉1864）；栗山俊一遺址圖 1935／1936（一為挖掘年、一為復原圖繪製年，未必互斥）；旅遊網「六段疑似」同頁另有「外堡尚有五段殘蹟」且第五段自註「推測似非台灣城殘蹟」；旅遊網記 1623 提督雷爾生建「竹岩」；「建成 100 週年」文化局同頁自己出現兩次；港務公司逐年表已更新到 2026-09-15；臺鹽日式宿舍頁用字「獲准在安平成立」；妙壽宮「囝仔宮」名稱由來與創建年（乾隆 20 年，站內無互斥）；資料開放平台兩端點皆回防爬 HTML；nchdb assets 端點回 404 SPA 殼。
  - **批 9 三區收官備忘**：連三頁的說書稿素材錨點都只有 1 條（規格 3–5），字數帳不夠——批 10 派工單已寫「寫到 4,750–4,820 字就停」與「禁則欄不准為壓字數而刪」；三頁 fresh 驗收都一次 GO、查核都高 ≥1（東山高 2、官田高 1、安平高 2），主要型態＝「以為 A 來源沒寫、其實另一頁寫了」「兩句講的不是同一件事卻擺成兩說」。
- 2026-09-21：**批 10 大內上線＝26/37**（頁＋hero 同一 commit；4,897 字／教學 35.2%／圖 8／源 24；`fact_gate --fetch` 51 條全部指得到、命中 50、「?」0〔1 條互指〕；查核 Sonnet **高 1 中 0 低 3**〔主對話全數處理：高＝逐時程自稱「只取觀光署那套」卻夾帶內政部「婦女牽成圈邊唱邊跳」→ 刪；低＝說書稿禁則欄第 1、2 段沒把派工單指定口徑搬齊→ 補齊並把第 1 段素材錨點補到 3 條，再刪八處無事實內容的連接語壓回上限〕；fresh 驗收 **一次 GO**〔建議 3：尪姨歸屬改標內政部（已改）、白旗傳說「口述傳說／據傳」字樣提醒因字數未補、餘裕只剩 3 字〕；沿用 2026-09-20 已做好的紅隊 b10a 與派工單，未重派 prep）。額度 ≈ 1.16M（寫作 Opus 0.65M／查核 0.30M／fresh 0.20M）。仁德、永康未動。
  - **plan 回填（同 commit）**：§2-B 第 34 列改寫（R1 兩大夜祭證偽、R4 走馬瀨非河段名、R5 酪梨產地、R9 不寫番仔田夜祭與埤仔腳公廨歸屬、R10 玉井左鎮不回改只旁註）；§4-B 新立「大內・頭社太祖夜祭與頭社公廨」「大內・曾文溪分段與走馬瀨」「大內・酪梨」「大內・0121 旁註」四條（R2、R3、R5、R7）；R6、R8 前一輪已補。
  - **寫作端更正派工單 14 處**（查核核實）：曾文溪在大內是**三種**官方分段寫法（〈風景名勝〉另寫上游）；台 84 線區公所只列頭社、大匏崙兩處交流道；新查出第 9 組互斥＝文資類別名稱（內政部 vs 維基）；民政局表已有 115.8 分頁（依鎖月未改）；農糧署 919.77 的年度可定為 114 年。
  - **試驗：Jev（TypeSafe 判斷小模型）當查核前初篩——不採用**（David 2026-09-21 指定試一區）。做法＝每條 factmap 取「正文整句＋引文前後文」問「寫作者有沒有曲解來源」。結果：46 條標 20 條（8 秒、US$0.002），**查核端逐條開來源核對＝0 條成立、20 條全誤報**；查核端抓到的唯一高項是無數字的敘述句，機械閘不抽、Jev 也看不到；查核 token（0.30M）與批 8–9 同量級，沒有變快變省。結構原因＝它只看得到「一句配一段引文」，這條線的真錯都在「別的來源怎麼說／無數字斷言／來源歸屬」。腳本未入 repo；依據與回測數字＝`~/MyWork/_governance/refs/jev-typesafe-eval-2026-09-21.md`。**別再試第二次。**
- 2026-09-25：**批 10 仁德上線＝27/37**（David 2026-09-24「仁德、永康兩區做完就停」；頁＋hero 同一 commit；4,793 字／教學 35.6%／圖 9／源 29；`fact_gate --fetch` 90 條全部指得到、命中 89、無法取得 0〔1 條互指〕；查核 Sonnet **高 0 中 0 低 3**〔主對話全數處理：舊公路橋、二空防空碉堡「文資類別待查證」→ 區公所〈歷史建築〉頁「類別／級別」欄位逐字「歷史建築」（紅隊與寫作端都漏看結構化欄位）；圖 #2 圖說補「橋跨仁德與高雄市湖內」〕；fresh 驗收 **一次 GO**（高 0、低 0）；golden 新頁進榜 1、既有排序零改變已重定基準；`--check-images` 臺南全過〔玉井 #6 批量 429、單獨重驗 200〕）。派工單＝`b10/tn-b10-{common,check}-rende.md`＋`tn-b10-rende.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b10b-20260924.md`（成立 24、不成立 6、回改 10）；查核＝`_workspace/geo-tn-b10/rende-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`rende-acceptance.md`。額度：紅隊＋派工單 Opus 0.46M／寫作 Opus 0.41M／查核 Sonnet 0.30M／fresh Sonnet 0.21M ≈ 1.38M。
  - **plan 回填（同 commit）**：§2-B 第 14 列補 R1／R7／R9；§4-B 新立「仁德・二仁溪仁德段與排水」「仁德・仁德糖廠與十鼓」「仁德・萬年縣治三說」「仁德・地名與行政沿革」「仁德・保安車站與兩座二層行溪舊橋」五條；§7 補仁德實例（戶政所網域、DirectDownload CSV、鄰數 302／303 所指不同）。另先改永康兩條（紅隊 b10c R3：§4-A 1964 組永康＝六筆；R4：維冠條出處 117、受傷 104、二審撤銷改判、不得寫法規因維冠而訂），因寫作端會讀 plan 原文。
  - **寫作端更正派工單 11 處**（查核抽驗 3 條屬實）：維基〈二仁溪〉其實有一句把溪名接到二層行聚落；鄰數 302／303 是戶籍 vs 行政區域資料；仁德滯洪池由水利署研擬；維基〈仁德區〉1940 併庄段自相矛盾；維基〈萬年州〉1731 是文賢里整個改隸；水利局 2024「已無嚴重淹水」首列地點在永康。
  - **仁德 CI／verify_live 補記**：CI run 36026805914 綠（約 50 分）；頁與 hero live 200；`verify_live_images` 仁德 9 圖＋hero 零問題，其餘只剩既有頁「大小不符」漂移（open-item geo-live-local-webp-size-drift）。
- 2026-09-25：**批 10 永康上線＝28/37，批 10 收官（大內・仁德・永康）；David 指示「兩區做完就停」——歸仁（批 11 起）等 David 明示**（頁＋hero 同一 commit；4,829 字／教學 35.0%／圖 8／源 30；`fact_gate --fetch` 80 條全部指得到、命中 80、無法取得 0；查核 Sonnet **高 0 中 1 低 1**〔中＝維冠段「監造建築師『始終未至』工地」接在倒塌原因清單後、讀來像倒塌原因——判決列為監造過失事實（缺失因而未被發現），主對話拆句改寫；低＝保寧宮「林三益墾殖」第三套開闢敘事，字數與教學比貼上限、不補〕；fresh 驗收 **一次 GO**（高 0、中 0；維冠禁區 grep 全 0、1964 永康六筆、民政局表獨立重下核對）；golden 新頁進榜 1、既有排序零改變；`--check-images` 臺南全過〔南區 #7、玉井 #1、下營 #1 批量 429，單獨重驗 200〕）。派工單＝`b10/tn-b10-{common,check}-yongkang.md`＋`tn-b10-yongkang.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b10c-20260924.md`（成立 27、不成立 6、回改 11）；查核＝`_workspace/geo-tn-b10/yongkang-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`yongkang-acceptance.md`。額度：紅隊＋派工單 Opus 0.54M／寫作 Opus 0.39M／查核 Sonnet 0.31M／fresh Sonnet 0.23M ≈ 1.47M。
  - **plan 回填（同 commit）**：§2-B 第 7 列補 R1／R2、第 14 列補 R11（永康糖廠分工）；§4-A 新立 **0206 美濃地震組＝永康→新化／歸仁**（R5）；§4-B 新立「永康・洲仔尾與鹽行」「永康・三崁店糖廠與諸羅樹蛙」「永康・維冠金龍大樓判決的因果層次」三條（R6–R8＋查核中項）；§7 補永康實例（R9）。R3／R4 前一 commit 已改。R10（〈新市區〉頁崩溝坑溪 vs 地政所「鹽水溪」）照「已發出去的版本不追改」只記於此、不回改。
  - **寫作端更正派工單 7 處**（查核與 fresh 核實）：取消隔戶牆在判決屬「倒塌後加劇」一組、非軟弱底層成因；被告身分精確為建商負責人、設計部經理、結構技師、2 名建築師；最高法院只有 4 名上訴人；遷葬 1699 是區公所四頁；「尚存小湖」說不只一頁；仁德頁正文無「車崁」（只在禁則欄）；「始終未至」是過失事實非倒塌原因。清單外新查到未寫：〈故鄉情〉記 1964 震央「關仔嶺附近嶺頭山」與〈白河區〉口徑衝突；1946 新化地震日期兩說。
  - **永康 CI／verify_live 補記**：CI run 36034234394 綠（約 53 分）；頁與 hero live 200；`verify_live_images` 永康 8 圖＋hero 零問題。
- 2026-09-25：**批 11 六甲上線＝29/37**（David 2026-09-25「台南下一批，三區完成」＝批 11 六甲→善化→學甲序做、三區上線即停；頁＋hero 同一 commit；4,808 字／教學 35.1%／圖 6／源 36；`fact_gate --fetch` 78 條全部指得到、命中 61、「?」17＝民政局 xls 6、經濟部 F0017 PDF 10、TCMB 1〔查核端逐條開檔核實為真〕；查核 Sonnet **高 0 中 0 低 3**〔主對話：低①圖 1 落羽松自己的 TCMB 條目 id=292696 補進 sources 末端；低②plan R1 同 commit 回填；低③「另一段寫『可追溯至荷蘭時期』」以並陳框架呈現區公所自身前後不一，不改〕；fresh 驗收 **一次 GO**（高 0；低＝分工表「新營一句（方位）」未落地，不補）；golden 零改變；`--check-images` 臺南全過〔左鎮 #7、七股 #9 批量 429，單獨重驗 200〕；F0017 PDF 標題手填）。派工單＝`b11/tn-b11-{common,check}-liujia.md`＋`tn-b11-liujia.md`、驗收共同段 `b11/tn-b11-accept-common.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b11a-20260925.md`（成立 26、不成立 7、回改 10）；查核＝`_workspace/geo-tn-b11/liujia-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`liujia-acceptance.md`。額度：紅隊＋派工單 Opus 0.52M／寫作 Opus 0.40M／查核 Sonnet 0.31M／fresh Sonnet 0.25M ≈ 1.48M。
  - **plan 回填（R2／R3／R5 寫作前已改，其餘同 commit）**：§2-B 第 29 列 R1（赤土→黏土）、R2（牧場 1972／酪農主場）、R3（龍湖巖在水庫西側，第 17 列同註）、R8（菁埔埤、火鶴花）、R10（「甲」互指路竹）；§4-A 1964 組補六甲兩筆明細與善化、學甲 0 筆（R7）；§4-B 東山條六甲斷層子項更新（R5：四數所指不同、2025-10 起不分類）；§4-B 新立「六甲・赤山龍湖巖」「六甲・林鳳營三義」（R4、R6）；§7 補六甲實例（R9）。
  - **寫作端更正派工單 7 處**（查核核實）：區公所工序原文有「4.陰乾。」＝六步；原字「煙囟」；菁埔埤接林鳳營支線無來源；菁埔埤開埤年第三說＝文化局 TCMB「乾隆44年」；「防疫隔離林」文化局 TCMB 也寫；味全 2020 晟順條在 `<script>` 內 fact_gate 取不到、正文不寫；〈七甲里〉「亦由開墾耕地面積而來」未寫。查核清單外新發現：F0017 計畫書內部記六甲斷層「第二類」、與地質百科「暫列第一類」矛盾（正文只寫現行口徑，不受影響）。
  - **六甲 CI／verify_live 補記**：CI run 36081452536 綠；頁與 hero live 200；`verify_live_images` 六甲 6 圖＋hero 零問題，其餘只剩既有頁「大小不符」漂移（open-item geo-live-local-webp-size-drift）。
- 2026-09-25：**批 11 善化上線＝30/37**（頁＋hero 同一 commit；4,813 字／教學 35.1%／圖 7／源 33；`fact_gate --fetch` 91 條全部指得到、命中 80、「?」11＝翁佳音 PDF 5、民政局 xls 6〔查核與 fresh 開檔核實〕；查核 Sonnet **高 0 中 0 低 3**〔主對話三項都不改：慶安宮 1704 只標維基——區公所「康熙四十三年時，為諸羅地區的文、武廟所在」主詞不同、不算同說第二佐證；圖 4「1942 拆毀／1947 重建」對應句在〈五年級即用〉；龍湖巖分靈互指〈六甲區〉可選〕；fresh 驗收 **一次 GO**（高 0、中 0；人口增幅 +23.98% 37 區最高獨立重算相符）；golden 新頁進榜 1、既有排序零改變已重定基準；`--check-images` 臺南全過〔北 #4、南化 #0、將軍 #1、鹽水 #2 批量 429，單獨重驗 200〕；翁佳音 PDF 與民政局現住人口 xls 標題手填）。派工單＝`b11/tn-b11-{common,check}-shanhua.md`＋`tn-b11-shanhua.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b11b-20260925.md`（成立 20、不成立 6、回改 13）；查核＝`_workspace/geo-tn-b11/shanhua-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`shanhua-acceptance.md`。額度：紅隊＋派工單 Opus 0.50M／寫作 Opus 0.42M／查核 Sonnet 0.31M／fresh Sonnet 0.20M ≈ 1.43M。
  - **plan 回填（R1／R2／R3／R5 寫作前已改，其餘同 commit）**：§2-B 第 14 列補善化＝仍在製糖（R4）、第 33 列補寫作端更正、第 37 列安定補「本社」措辭與直加弄小部分屬善化、犁頭標社（R1、R11）；§4-A 1964 組旁註補 1927／1930 兩震善化筆數且全站無總論頁（R9）；§4-B 新立「善化・善化糖廠」「善化・胡麻」「善化・牛墟」「善化・慶安宮與沈光文」四條（R3、R4、R6–R8）；§7 補善化實例（R12）。R10（〈𦰡拔林〉維基記在新化，本檔 2026-09-05 批 4「那拔林屬善化不屬新市」一句待查證，新化頁寫作時照維基核）、R13（1629 事件維基 6 月 63 人 vs 已上線〈麻豆區〉7-13、52 人，已發出版本不追改；善化頁只互指不給數字）只記於此。
  - **寫作端更正派工單 7 處**（查核核實）：翁佳音本人結論 1662；臺糖只寫 1909-10 改稱、承繼只有維基；區公所〈慶安宮〉也有康熙四十三年、且外觀完成年自相矛盾；開放平台面積 CSV 當天取得到；氣象署 1927 善化 4 筆＝糖廠 3＋鐵道橋下 1、1930 一筆在「善化至曾文溪鐵道旁道路」；「至歿」「終其生於善化教習蕃人」在區公所〈轄區知名人物〉（未引）；區公所〈善化糖廠〉民國 35 年改稱灣裡廠。
  - **善化 CI／verify_live 補記**：CI run 36086468833 綠；頁 live 200、臺南總頁已掛；`verify_live_images` 善化零問題，其餘只剩既有「大小不符」漂移。
- 2026-09-25：**批 11 學甲上線＝31/37，批 11 收官（六甲・善化・學甲；David 指示三區上線即停，不接批 12）**。⚠ **事故**：並行 session 的收工 commit 1eb7da6（wrap-up 2026-09-25-003）把學甲**未查核**的母本＋build 產物誤帶進 repo 並推上線（CI 36088317432 綠，無圖無 hero）；原主對話 session 同時意外關閉，學甲查核隨之中斷。接手 session 未 revert（revert 也要一輪 CI），重派查核→修→fresh→hero／圖鏈，以本 commit 覆蓋。4,834 字／教學 35.4%／圖 8／源 34；`fact_gate --fetch` 81 條全部指得到、命中 76、「?」5＝民政局 xls〔查核 xlrd 逐格核實〕；查核 Sonnet **高 0 中 0 低 1**〔探究題 2「圈出內政部句子裡的相傳」——內政部 i=80 登陸原句無「相傳」，改「圈出正文替登陸日說加註的相傳」；此改使 factmap 位移 1 號，已刪舊 #45 重排〕；fresh 驗收 **一次 GO**（高 0；低＝L114「內政部記…（屬相傳）」括註易被讀成內政部原字，沿用全站加註手法不改）；golden 零改變；`--check-images` 臺南全過〔南區 #6 批量 429，單獨重驗 200〕；行政院公報 PDF 標題手填。plan 回填：R1／R2／R3／R5／R7 寫作前已改（併入 1eb7da6），本 commit 補 §4-B「學甲・上白礁、慈濟宮與葉王交趾陶」「學甲・虱目魚與蜀葵」（R4、R8）、§7 學甲實例（R9）、北門烏腳病條旁註（R6）、安南十六寮撞名旁註（R10）、第 22 列將軍金興宮白礁亭旁註（R11）。紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b11c-20260925.md`（成立 27、不成立 6、回改 11）；查核＝`_workspace/geo-tn-b11/xuejia-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`xuejia-acceptance.md`。額度：紅隊＋派工單 Opus 0.60M／寫作 Opus 0.43M／查核 Sonnet 0.38M／fresh Sonnet 0.24M ≈ 1.65M。
  - **學甲 CI／verify_live 補記**：CI run 36096125490 部署 job 完成；頁、hero live 200，新版探究題已上線；`verify_live_images` 學甲零問題（其餘 29 張既有「大小不符」漂移，非本批）。
- 2026-09-26：**批 12 山上 commit（本機，未 push）＝32/37**（David 2026-09-26「台南剩下的六區做完，做完一起 CI」→ 額度確認後選「先跑批 12 三區」＝山上→安定→東序做、**三區各自 commit、最後一次 push＋CI＋verify_live**，批 13 等 David 再說；頁＋hero 同一 commit；4,792 字／教學 35.4%／圖 7／源 32；`fact_gate --fetch` 78 條全部指得到、命中 71、「?」7＝民政局 xls 5、土木學會論文 PDF 2〔查核與 fresh 開檔核實〕；查核 Sonnet **高 0 中 0 低 0**；fresh 驗收 **一次 GO**（圖 1 Commons EXIF 座標偏 19 km、分類屬水道博物館，不動）；golden 零改變；`--check-images` 臺南全過〔仁德 #7 批量 429，單獨重驗 200〕；民政局 xls 與土木學會論文 PDF 標題手填）。plan 回填：R1／R2／R3／R5 寫作前已改，本 commit 補 §4-A 1964 組山上 0 筆（R4）、§4-B「山上・原臺南水道」「山上・鳳梨與木瓜」（R6、R7，含 R10／R11 旁註）、族系條旁註（R8）、§7 山上實例（R9）。派工單＝`b12/tn-b12-{common,check}-shanshang.md`＋`tn-b12-shanshang.md`、驗收共同段 `b12/tn-b12-accept-common.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b12a-20260926.md`（成立 34、不成立 7、回改 11）；查核＝`_workspace/geo-tn-b12/shanshang-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`shanshang-acceptance.md`。額度：紅隊＋派工單 Opus 0.51M／寫作 Opus 0.33M／查核 Sonnet 0.34M／fresh Sonnet 0.21M ≈ 1.39M。
- 2026-09-26：**批 12 安定 commit（本機，未 push）＝33/37**（頁＋hero 同一 commit；4,820 字／教學 35.2%／圖 7／源 25；`fact_gate --fetch` 72 條全部指得到、命中 53、「?」19＝《安定鄉志》掃描 PDF 6〔factmap 行尾標頁面影像〕、民政局 xls 11、臺南縣政府公告掃描 PDF 2〔查核與 fresh 開檔／看影像核實〕；查核 Sonnet **高 0 中 0 低 2**〔主對話都不改：①第三筆登錄民俗「安定保安宮直加弄香」（2017-12-11）本頁未寫，正文「兩筆」限蘇厝兩廟、不構成錯誤，回填 plan §4-B；②鄉志同頁扛／推拉內部互斥未註記〕；fresh 驗收 **一次 GO**（低③說書稿禁則欄段 2／3 各省 1–2 句，正文已涵蓋）；golden 新頁進榜 1（「漁港」第 9）、既有排序零改變已重定基準；`--check-images` 臺南全過〔左鎮 #9、學甲 #1、鹽水 #8 批量 429，單獨重驗 200〕；鄉志 4 章 PDF、文資局 5.1.json、兩份縣府公告 PDF 標題手填）。plan 回填：第 133 列 R1／R2／R3／R5 寫作前已改（R2 引文「小杉板」依查核更正為「小舢板」），本 commit 補 §4-B「安定・蘇厝兩廟王醮與直加弄香」「安定・直加弄三港與地名沿革」（R4、R9）、第 116 列西港旁註（R6、R11）、§4-A 1964／0206 組旁註（R7；東區 b12c R4 同列）、第 402 行出海口序列實測旁註（R10）、§7 安定實例（R8）；另東區 R1／R2／R10 已先改第 98 列（併本 commit）。派工單＝`b12/tn-b12-{common,check}-anding.md`＋`tn-b12-anding.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b12b-20260926.md`（成立 24、不成立 7、回改 11）；查核＝`_workspace/geo-tn-b12/anding-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`anding-acceptance.md`。額度：紅隊＋派工單 Opus 0.56M／寫作 Opus 0.45M／查核 Sonnet 0.38M／fresh Sonnet 0.25M ≈ 1.64M。
- 2026-09-26：**批 12 東區 commit＝34/37，批 12 收官（山上・安定・東；三區一次 push＋CI，見下條補記）；批 13（新化・歸仁・佳里＋§4-A 第三條收官複查）等 David 明示**（頁＋hero 同一 commit；4,828 字／教學 35.4%／圖 9／源 34；`fact_gate --fetch` 68 條全部指得到、命中 42、「?」24＝內政部公報 PDF、地政局成果表 PDF、水利局竹溪 PDF、民政局 xls〔查核與 fresh 開影像／檔核實〕；查核 Sonnet **高 0 中 0 低 0**；fresh 驗收 **GO＋中 1**〔L116 區公所「趨向臺南市東南方」指 1946 年舊臺南市、與 L106 維基「位於臺南市西南部」（今全市）同用「臺南市」未註範圍——主對話在引號外補「當時範圍小得多的」，未動區公所原句〕；golden 零改變；`--check-images` 臺南全過〔北 #6、仁德 #6、新營 #8、鹽水 #8 批量 429，單獨重驗 200〕；文化部 2023 公告 PDF、文資局 1.1.json、內政部公報 PDF、地政局成果表 PDF、水利局竹溪 PDF 標題手填）。plan 回填：第 98 列 R1／R2／R10、§4-A 東區 0 筆（R4）寫作前已改，本 commit 補 §4-B「東區・臺灣府城城門及城垣殘蹟（東區四件）」（R5，含 R3〈中西區〉「殘跡／2020-12」旁註不追改）「東區・步兵第二聯隊營舍與成大校區分屬」（R6）「東區／南區・竹溪與東區三條溪的源頭」（R7）「東區・重劃與眷村」（R8）、§7 東區實例（R9、R10）。派工單＝`b12/tn-b12-{common,check}-dong.md`＋`tn-b12-dong.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b12c-20260926.md`（成立 26、不成立 7、回改 10）；查核＝`_workspace/geo-tn-b12/dong-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`dong-acceptance.md`。額度：紅隊＋派工單 Opus 0.58M／寫作 Opus 0.40M／查核 Sonnet 0.31M／fresh Sonnet 0.20M ≈ 1.49M；批 12 三區合計 ≈ 4.5M。
- 2026-09-27：**批 13 新化 commit＝35/37（批 13 第一區；三區 commit 後一次 push＋CI）**（頁＋hero 同一 commit；4,821 字／教學 35.1%／圖 7／源 29；`fact_gate --fetch` 84 條全部指得到、命中 75、「?」9＝民政局 xls 7、NCDR PDF 2〔查核與 fresh 開檔核實〕；查核 Sonnet **高 0 中 0 低 2**〔L113 京城銀行「2017-10-05 動工」「外觀融入鳳凰樹意象」未補，字數取捨、writer 已揭露；L101「半倒及損壞 2,084 棟」未入 factmap，機械閘不要求、非缺失〕；fresh 驗收 **GO**（主對話修正輪覆核 A「半倒2,084棟」、B「動工日與鳳凰樹意象」兩項皆 PASS、不擋；`hero: false` 為暫時狀態、上線鏈已拿掉）；golden 新頁進榜 2（「地震」「老街」）、既有 18 組排序零改變；`--check-images` 臺南全過〔永康 #7、西港 #5、新營 #7、鹽水 #4 批量 429，單獨重驗 200〕；文資局 1.2.json、NCDR《0206地震災情彙整與實地調查報告》PDF、氣象署 0206report-map.htm（頁面 `<title>` 誤植「0401台東地震」，改採頁內 DC.Title／內文標題「0206美濃地震等震度圖」）標題手填）。plan 回填：第 105 列 R1／R3／R5（旁註）與 R6（§4-B「新化・1946 新化地震」）寫作前已改，本 commit 補 §4-B「新化・虎頭埤新化神社遺構」（R2，含派工單引文誤植訂正）「新化・新化林場」（R4）「新化・0206 京城銀行大樓與行政統計校正」（寫作端 xinhua-writer-report 更正②③④⑤⑥⑦：樓層數三說出處章節訂正、傾斜角度兩源非自由時報單源、里數並列第 13 非第 15、液化庫「東勢里」今無此里名、大目降支廳設置年存疑不斷言、文資局清單外四筆）、§7 新化實例。派工單＝`b13/tn-b13-{common,check}-xinhua.md`＋`tn-b13-xinhua.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b13a-20260926.md`（成立 15、不成立 2、回改 R1–R6）；查核＝`_workspace/geo-tn-b13/xinhua-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`xinhua-acceptance.md`。額度：紅隊＋派工單 Sonnet 0.51M／寫作 Opus 0.35M／查核 Sonnet 0.25M／fresh Sonnet 0.20M／上線鏈 Sonnet（不寫）。
- 2026-09-27：**批 13 佳里 commit＝36/37（批 13 第二區；三區 commit 後一次 push＋CI）**（頁＋hero 同一 commit；4,874 字／教學 34.8%／圖 9／源 28；`fact_gate --fetch` 103 條全部指得到、命中 103、「?」0；查核 Sonnet **高 0 中 0 低 3**〔L122 鹽分地帶作家六人正文只完整處理二人、其餘僅一句或全未提及；文資局金唐殿與原佳里郵便局「1920／1933升格佳里街」內部矛盾未揭露；維基〈佳里區〉資訊框「4公尺」與同條目本文其實另寫「5.5公尺」的內部矛盾未揭露——三項皆未產生錯誤陳述，主對話回改輪已補楊順明、黃勁連、林佛兒各一句描述〕；fresh 驗收 **GO**（低 5 項——黃勁連仍缺描述語、林芳年仍無個人資料、boch 金唐殿／郵便局年份矛盾、維基資訊框／本文海拔矛盾、factmap#22 來源標註過寬〔標註過寬但正文本身只標「文資局記」、未誤植〕——逐項覆核判定「不擋」）；golden 全部通過（23 項斷言區塊，含 20 組），零改變、未進榜；`--check-images` 臺南全過〔佳里 9/9；善化 #0 批量 429，單獨重驗 200〕；本區 28 條 sources 全數已有標題、免手填〔`fetch_source_titles.py` 本次失敗清單 76 條皆屬他區〕；hero 生成前補裝 `.venv` 缺的 `openai` 套件〔2.37.0，與全域 python3 版本一致，環境缺口非本頁專屬〕）。plan 回填：第 115 列 R1／R2 寫作前已改，本 commit 補 §4-B「佳里・金唐殿與震興宮的工藝、公告與文資統計」（R1，含 A2／A7／A13／A14）「佳里・佳里糖廠（蕭壠糖廠）沿革與蕭壠文化園區」（R2，含 A11／A12）「佳里・鹽分地帶作家生卒年與吳新榮籍貫」（寫作端 jiali-writer-report 更正⑤⑥⑦）、§7 佳里實例（R3）；R4（北頭洋可選項）母本已以一句帶過（區公所〈本區簡介〉最高點 17 公尺沙丘），不另立條。派工單＝`b13/tn-b13-{common,check}-jiali.md`＋`tn-b13-jiali.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b13b-20260926.md`（成立 15、不成立 2、回改 R1–R4）；查核＝`_workspace/geo-tn-b13/jiali-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`jiali-acceptance.md`。額度：紅隊＋派工單 Sonnet 0.42M／寫作 Opus 0.35M／查核 Sonnet 0.28M／fresh Sonnet 0.21M ≈ 1.26M。
- 2026-09-27：**批 13 歸仁 commit＝37/37，臺南鄉鎮頁全數完成（批 13 第三區；三區 commit 後一次 push＋CI；整批 Opus 最後驗收與 §4-A 第三條複查另記）**（頁＋hero 同一 commit；4,851 字／教學 34.9%／圖 6／源 19；`fact_gate --fetch` 85 條全部指得到、命中 59、「?」26＝民政局 xls 2（115.7、99-12）、NCDR《0206地震災情彙整與實地調查報告》PDF、經發局 2021 科學城簡報 PDF〔查核與 fresh 皆開檔／`xlrd`／`pdftotext -layout` 核實，26 條全數屬實、0 條錯誤〕；查核 Sonnet **高 0 中 0 低 2**〔L2 寫作端回報「速覽147字」與 `lede_chars`106 算法不同、皆 <150 不影響判定；L87 仁壽宮「5角頭6村」句壓縮易誤讀但內容不算錯，建議下修〕；fresh 驗收**第一輪 NO-GO**（主對話依查核 L87 建議修正輪把語意改錯——「第1角紅瓦厝」被寫成單獨「涵蓋六里」的主詞，等於宣稱一角頭＝六里，與文資局原文「五角頭合計含括六里」不符，判 H1 高項擋件）→ 修正後**重驗 GO**（H1 覆核與一手來源逐字相符；機械閘、factmap、多來源互斥掃描、段末句、AI 腔、越層分工、圖片、說書稿槽位其餘 8 項全數 PASS 不受影響）；golden 全部通過（23 項斷言區塊、含 20 組），零改變、未進榜；`--check-images` 臺南**37/37 全過、收官**〔官田 #0、鹽水 #8 批量 429，單獨 `curl -sI` 重驗皆 200〕；本區 19 條 sources 全數已有標題、免手填〔`fetch_source_titles.py` 本次失敗清單 77 條皆屬他區〕）。plan 回填：第 8 列（§2-B）R1／R3／R4 與 §4-B「歸仁・0206 地震死亡與幸福大樓」（R2）寫作前已改（未重複），本 commit 補 §7 歸仁實例（R5：站別三網域 `gueiren.tainan.gov.tw`／`web.tainan.gov.tw/gueiren/`〔戶政兼管關廟、龍崎〕／`grland.tainan.gov.tw`；stats 55.7913／71,196／約1,276.11 三方一致；37 區自排人口10、面積由大到小16、密度11、戶數10、里數21與白河並列**第7**〔寫作端更正原「第8」誤算〕、鄰數8；99-12→115-07 自算+8.17%）、新立 §4-B「歸仁・仁壽宮民俗清單、南關線三大廟與沙崙／高鐵考證補述」（guiren-writer-report「更正派工單」9 條中②③④⑤⑥⑧：文資局清單外民俗與歷史建築各筆、文化部「南關線三大廟」正名、仁壽宮建醮第5科2015與「原應」十二年一科實際間隔、登錄公告原件抬頭＝臺南縣政府98.10.8府文資字第0980242426號、沙崙農場一手＝自由時報2008-07-13、高鐵站體完工2003-04-22、歸仁跨鹽水溪／二仁溪兩水系、科學城2016-10-27行政院第3520次會議）。派工單＝`b13/tn-b13-{common,check}-guiren.md`＋`tn-b13-guiren.md`＋`tn-b13-chain-common.md`；紅隊＝`_workspace/geo-kh-reviews/tainan-redteam-b13c-20260926.md`（成立 9、不成立 0、回改 R1–R5）；查核＝`_workspace/geo-tn-b13/guiren-check.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）、驗收＝`guiren-acceptance.md`（含第一輪 NO-GO 與重驗 GO 兩段）。額度：紅隊＋派工單 Sonnet 0.41M／寫作 Opus 0.34M／查核 Sonnet 0.26M／fresh Sonnet 0.21M（含重驗）。
- 2026-09-27：**批 13 收官＝臺南 37/37 全數完成；整批 Opus 最後驗收 GO＋plan §4-A 第三條跨頁口徑複查完成**（David 2026-09-26 指定模型分派：寫手 Opus；prep、查核、fresh、機械鏈 Sonnet；整批最後驗收 Opus 一支＝`_workspace/geo-tn-b13/final-acceptance.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0），0.31M）。A：三頁新抽驗 48 條（避開 Sonnet 抽過的）0 錯、高 0 中 0 低 5〔主對話處理：歸仁 L80「下游段舊名見〈仁德區〉」改「另一個舊名」（仁德頁只寫全溪舊名）；plan §4-B 永康條「不寫全市總數」旁註已被 R4／歸仁條取代；其餘不改：新化 L146 神社時間軸 1927＝臺灣十二勝未在正文交代、佳里 L111 震興宮共祀文資局另記雷府大將、歸仁「中游至中下游」已標待查證〕。B（§4-A 第三條，七組並排讀）：噍吧哖、1964 白河地震、烏腳病、0206、二仁溪、1946 新化地震、倒風內海／西港刈香——**批 13 三頁與各組總論不合＝0 件**。**舊頁只記錄、不回改（已發出去的版本不追改）**：①〈新市區〉L117 1964 只寫日期、未寫地震名、未互指〈白河區〉；②〈麻豆區〉與〈下營區〉寫的淤塞河名不同（曾文溪／八掌溪）；③北門烏腳病兩處＝b11c R6 已記；④「文資局 2009 年登錄」（歸仁 L88、佳里 L115、安定、東）實際 2009 公告機關＝臺南縣政府，站內慣例沿用。批 13 三區一次 push＋CI（結果見下條）。額度：批 13 三區合計 ≈ 5.2M（prep Sonnet 1.34／寫作 Opus 1.04／查核 Sonnet 0.79／fresh Sonnet 0.63／機械鏈 Sonnet ≈0.7／最後驗收 Opus 0.31）＋主對話。

## 0-KH. 高雄批總計畫（高雄批專用；臺南批見 §0-TN）（2026-08-09 立；動工前先讀這節）

**David 拍板的節奏（2026-08-09）**：38 區分 4 個 session 做——**每個 session 最多 12 區
（4 批×3 支寫作輪替）；12 區全鏈走完（查核→修正→圖片鏈→hero→發布→verify 全綠）
就寫 handoff、換新 session 續做**。理由＝防長 session 漂移：context 一長，規格執行會走樣，
臺東 16 區單 session 已在邊緣。寫作一批 3 支（在 David 2026-08-06「一次最多 4 支」上限內）。

### Session 切分
| Session | 批次 | 內容 |
|---|---|---|
| KH-S1 | 高雄一～四 | 12 區 ✅ 2026-08-09 收官 |
| KH-S2 | 高雄五～八 | 12 區 ✅ 2026-08-18 收官（24/38） |
| KH-S3 | 高雄九～十二 | 12 區 |
| KH-S4 | 高雄十三＋收官 | 末 2 區＋縣頁 towns: 全列＋NotebookLM 歸檔（先問 David）＋worktree/分支清理 |

38 區逐區主軸與批次分組＝`writing-brief-template.md` §D 高雄節（分組原則：同批 3 區
地理性質異質——平行寫作讀不到彼此的稿；莫拉克敏感頁分散到不同批）。

### 每個 session 的固定流程（KH-S2 起照抄，不要重新發明）
1. 開工：`~/MyWork/_scripts/dispatch-preflight.sh ~/MyWork/taiwan-geo-db` →
   在 **worktree 內**跑 `towns_status.py kaohsiung`（縣頁 `towns:` 38 條已於 KH-S1 先行加入，
   盤點從第一天就量得到 N/38）→ git fetch 確認前 session 已推 main → 讀本節＋§6／§6b 坑單。
2. **紅隊關卡（§5）每 session 動工前重跑**，攻不動才發批。
3. worktree `_workspace/geo-kh-wt`（分支 kh-towns）續用；不存在就從 origin/kh-towns 重開。
   **本批全鏈（寫作、圖片鏈、build、發布前驗證）一律在 worktree 內跑**——§8 的
   `cd ~/MyWork/taiwan-geo-db` 對高雄批一律讀作 `cd ~/MyWork/taiwan-geo-db/_workspace/geo-kh-wt`。
   `check-search-core-sync` 需要 sibling：`_workspace/taiwan-arts-db` symlink（KH-S1 已建；
   不在就重建，**它不在時該腳本靜默 exit 0＝fail-open，等於守衛沒跑**）。
4. 每批 3 支 Opus 寫作（派工單＝模板全文＋§D 該區行＋used-images 重生檔＋
   `docs/devices-used-kaohsiung.txt`）；**收稿閘＝跑 towns_status 後由主對話逐項對照批規格線
   人工核數字**——腳本只硬擋下限（≥2,500 字／教學 ≥33%／圖 6–10 三欄），**4,500–5,200 上限、
   35%、速覽 ≤150 它不擋只顯示**，超線退回該支自修（字數以腳本口徑為準，agent 自量低估約 20%）。
   過閘才 commit 進 kh-towns，一批一 commit（斷點保險）。
5. 4 批收齊（12 區）→ 查核 A（事實，Sonnet；**敏感頁必須逐字比對 `content/themes/typhoon.md`
   莫拉克段的傷亡數字口徑**，placenames/migration 等主題頁高雄段一併對）＋
   查核 B（文風/撞題，Sonnet，**拆兩支各 6 頁**——單支讀 6 萬字對 200 個裝置會自己漂移）→
   修正（Sonnet；重寫等級才升 Opus）→ 複驗。
6. 圖片鏈照 §8 序列跑（在 worktree 內）→ 本 session 12 張 hero（Sonnet 從各頁定位速覽起草
   prompt、append `hero-prompts.yaml` → `gen_hero_images.py` 用**系統 python3**、low、並發 2、
   逐張目檢地標與地質狀態）。**生圖授權：David 2026-08-09 已為高雄整條線授權
   （gpt-image-2 嚴格 low），後續 session 沿用、不必重問。**
7. 發布：git fetch → rebase main → build 零錯誤 → `node scripts/test-search.js`
   （golden `refresh --new` 純新頁白名單、既有排序零改變；縣頁只在 KH-S1 因加 `towns:` 進一次
   白名單，之後不再動縣頁）→ `towns_status.py --check-images`（批量 429＝假陽性單獨重驗）→
   commit → push kh-towns:main → CI（28–30 分是常態，別誤判卡死）→
   `verify_live_images.py` 全綠才算上線。
8. handoff：更新本節「進度斷點」（完成區、commit hash、verify 數字、欠帳、下一批批號）＋
   本 session 36 個新說書裝置 append 進 `docs/devices-used-kaohsiung.txt`（持久化，/tmp 會被清）＋
   **隱性狀態清單逐項確認**（worktree 路徑與分支、arts-db symlink、devices txt、
   hero-prompts.yaml 累積狀態、scratchpad 內會被清掉的檔）→ commit push → 收 session。

### 驗收標準（開跑前立，2026-08-09）
- 正例：每批收稿當場 towns_status 全過（4,500–5,200 字腳本口徑、教學特點 ≥35%、
  定位速覽 ≤150、圖 6–10 且 url/license/author 三欄齊、sources 實查）。
- 反例：寫作 agent 灌水或 YAML 壞＝該批收稿閘當場抓，不留到批末；圖漏上 Drive＝
  `verify_live_images.py` 逐張 200 抓（**CI 綠不算上線**）。
- 抽驗：每 session fresh-context 查核 A/B＋檢索 golden 零回歸＋live 全綠。

### 高雄批特有紀律
- **敏感頁（莫拉克傷亡）＝5 支 A 級**：那瑪夏、六龜、甲仙、桃源、杉林（大愛園區）——比照
  花蓮光復慣例：只寫多來源交叉查證過的事實、保守表述、標明資料時點、寧缺勿錯。
  分散在不同批**循序寫**（寫完驗完一支才動下一支）；每支後寫的派工單必附
  `content/themes/typhoon.md` 莫拉克段＋已完成的前面莫拉克頁當口徑對照；
  **KH-S4 收官加一道五頁莫拉克口徑一致性複查（Sonnet 小支）**。
- **三個市中心小區（前金／新興／苓雅）主軸必須切開**，§D 明寫分界，不然會寫成三篇一樣的。
- 市級頁三裝置（馬卡道少年種竹／高雄港口白／美濃反水庫青年）＋五探究題不准重用（模板 §E 高雄節）。
- **說書裝置文類由派工端統一指定**（38 區×3 裝置配置表＝模板 §D 高雄節附表）；
  擬人地形／物件口白全站已飽和，本批一支都不准用。
- 人口＝高雄市民政局戶籍人口統計月報表1，**取當時最新可得月、照實標**（2026-08 實查只到
  115-03；⚠ 該站錯誤參數也回 HTTP 200、內容是「資料有誤」，要開檔驗月份字串）。
  縣頁加總鎖死**不承諾**（跨 session 月份會漂，照花蓮前例「各頁自標年月」）。
- 小區（前金／新興／鹽埕等）**寫不滿寧取 4,500 下緣、禁灌水**——腳本抓得到砍、抓不到灌，
  灌水是本批規格的預設失敗方向。
- WebSearch 每 session 有 200 次共用上限（§6b 實證）：派工單明講省著用、優先 WebFetch
  直打官方 URL 與 API；查核 A 排最後、最吃搜尋，前段就要省。
- 圖片量能（228–380 張新圖、38 個新 Drive 子夾）是全批唯一沒有前例的規模——
  **第一批＝小樣校準**：三區收稿時把「湊滿 6 張合規授權圖」的實際難度回報進度斷點，
  湊不滿回報缺口、不硬塞爛圖。

### 紅隊 Stage 2 裁決（2026-08-09，Stage 1 全文見 session 紀錄）
成立並已修入本節：towns_status 對高雄失明（→縣頁 `towns:` 38 條 KH-S1 先行加入）；
腳本不擋上限（→收稿閘改「腳本跑數字＋主對話人工核線」）；模板高雄節不存在（→併入後才准發批）；
計畫未版控（→本節與模板同 commit 進 kh-towns 並推 origin）；check-search-core-sync 在 worktree
fail-open（→重建 `_workspace/taiwan-arts-db` symlink）；§8 與 worktree 矛盾（→全鏈在 worktree 跑）；
`_workspace/` 未進 .gitignore（→補一行）；主題頁撞題無檢查（→查核 A 對 typhoon/placenames/
migration；敏感頁口徑逐字比對）；查核 B 單支過載（→拆兩支各 6 頁）；裝置台帳三套不互通
（→模板 §E 指向兩份 devices txt）；handoff 漏隱性狀態（→步驟 8 清單）。
不成立（一行理由）：改 5 頁分區制／拆兩條線＝範圍是 David 拍板的產品決策（38 區、今晨明示）；
發布壓成一次＝跨 session 積壓未驗證產出違反假收斂守衛，且 CI/golden 成本在 towns: 一次加齊後
大半消失；「12 區治不了漂移」＝節奏已拍板，主對話另以「查核報告讀檔不讀全文」自律。

### 進度斷點（每 session 收官更新；**磁碟才是事實來源**，這裡只放指標）

**2026-08-31 KH-S4 收官——高雄 38/38 全席上線（David 指定「剩下 8 區，一次兩篇、分四批跑完，最後一起上傳」；08-30 21:45 開工、08-31 06:5x 收）**

- **8/8 全鏈上線**：批一 f05f8e8（鳳山、桃源🅰）→ 批二 5f32cdf（岡山、林園🅱）→ 批三 8e6b9a2（鳥松、阿蓮）→ 批四 89c32b8（仁武、杉林🅰）→ 查核 A／B1／B2／**五頁莫拉克口徑一致性複查** → 修正輪 16 條＋fresh 複驗 PASS c5b0e95 → 圖鏈＋8 hero 收官 f45b637 → push main → CI 33339955552 → verify_live。
  八頁腳本口徑 5,182–5,190 字、教學 35.10–36.34%、速覽（Python len）107–145、圖 71 張全 Commons、AI 腔 0。
- **批次分組由主對話重排**（⚠ 後人若再遇到「2 支/批」的指示要注意）：§0-KH 原定的 3 支/批分組直接拆成 2 支/批會讓**鳥松{F08,F16,F02} 與 杉林{F12,F13,F08} 同批撞 F08**。重排為 批一 鳳山＋桃源🅰／批二 岡山＋林園🅱／批三 鳥松＋阿蓮／批四 仁武＋杉林🅰，四對經逐格比對全無家族交集；兩支 A 級拉到最遠的批一與批四（A 級須循序）；岡山排在鳥松／阿蓮之前、鳳山排在林園之前（後頁派工單要求逐字讀前頁再避撞）。
- 查核結果：**A 高1中1低2**——唯一「高」不在本批，是**既有頁 `dashu.md`／`daliao.md` 仍寫「1950 年代再築澄清湖」**（本批鳥松已用官方檔案推翻），三頁水的分工一度自相矛盾，修正輪已改為「2003 年才接上民生用水這一棒」。其餘 13 條必查逐條通過。
  **B1 高4中3低2／B2 高3中3低2**；**莫拉克五頁口徑一致性複查通過**（鬆緊排序 六龜→那瑪夏→桃源→甲仙→杉林，**最鬆的是 KH-S1 的六龜、不是本批**；杉林禁令清單五頁最長，符合「後寫只准更緊」；五頁傷亡數字 grep 全乾淨；甲仙、桃源指向杉林的永久屋政策總論確認非空指標）。
- **本 session 最重要的方法學發現（已寫進 §8-4 第 8 點）**：派工單依 §8-4 第 7 點**逐段指定了「AI 提示」的開場句**——**這一招有效**（查核 B2：「四頁 12 段 AI 提示的開場句已完全差異化」；仁武 F03 是飽和家族錨點與鷹架句雙雙換新的範例；仁武那支甚至**自己抓到三段收尾句與已上線六頁逐字重疊並自行改寫**）。**但只指定開場、沒指定收尾約束句，七條「高」幾乎全部從收尾漏出來**。→ **後續派工單一律「開場句與收尾約束句一起逐段指定」，並明列該家族已用過的收尾說法逐條封死。只堵開場等於只堵一半。**
- **派工 SSOT 已回寫**（template §D＋writing-plan §一 兩檔 byte-identical、diff 驗過；另 §六 pingtung 條目）：林園「高屏溪出海口**左岸**」應為右岸（§209「林園、大寮、大樹只寫左岸」同錯，一併改）｜鳥松澄清湖完整年代鏈（1940 工業給水廠→1954 改名大貝湖→2003 高級淨水場）＋湖水非本地集水｜阿蓮絲瓜查無依據、第一大農產是芭樂、二仁溪在阿蓮是中下游轉折非上游｜岡山超峰寺等四寺行政區在**阿蓮**、阿公店水庫核定年官方兩說、更新工程防洪達標而容量與排砂率未達標、崗山之眼在小崗山｜仁武**捷運前提不成立**（紅線與黃線截至 2026-08 皆不進入仁武、台鐵高鐵不設站）、鳳梨查無依據改甘蔗（臺灣製糖仁武農場＋1916–1920 觀音湖水庫）｜杉林芭樂蜜棗查無依據改「瓜果之鄉」、面積採年報 104.0036（區公所網頁 124.09 誤植，124.03 是甲仙的）｜桃源梅蘭＝拉芙蘭舊名、區公所網域 tauyuan、大關山隧道東口屬臺東｜鳳山曹公圳精確年代、舊圳頭跨大樹大寮交界、**鳳山丘陵不在鳳山區境內**、黃埔新村改文化局措辭。
- 圖鏈：71 張內容圖 fetch 零失敗 → Drive 8 新子夾（SA 直接授權 writer、逐檔比對過）→ manifest 1,449 筆；source-titles 已補。
  **hero 8 張：5 張一次過、3 張一修**——鳳山 v1 生成**江南水鄉**（烏篷船／垂柳／拱橋／灰瓦合院）、桃源 v1 生成**喜馬拉雅**（白色平頂梯田聚落＋雪峰）、岡山 v1 把大崗山（實際 312 m）畫成**巨型斷崖方山**＋山腳大水庫。v2 三張皆過。
  ⚠ **hero prompt 新教訓**：同一座大崗山，**阿蓮頁寫「遠景低矮方山」一次就對，岡山頁寫「rising abruptly straight out of the level plain」就把山撐成巨物**——地標尺度要用「只佔畫面一小部分／不高／不壯觀」這類**相對量詞**寫死，光說「flat-topped」不夠。另 v2 有效的寫法是**逐項列出禁項**（no boats or sampans／no snow／not a towering mesa）。
- build 169 頁零錯誤（+8）；check-search-core-sync 與 arts-db 一致；golden `refresh --new` 8 純新頁進榜 7 組、**既有頁排序改變 0**、test-search 23 區塊全綠；check-images 僅鼓山 #5、甲仙 #0 批量 429，單獨重驗皆 200＝既知假陽性（皆既有頁）。
- **本 session 操作教訓**：
  ① **worktree 內沒有 `.venv`**——所有 python 腳本要用主 repo 那支 `/Users/Dave/MyWork/taiwan-geo-db/.venv/bin/python3`（派工單共同段已寫）。
  ② **額度切斷兩次**（22:40 批一兩支、05:10 批四兩支），全部 **SendMessage 同一支續跑、零重派**；批四被切時兩份母本其實已寫完，切在最後自驗與回報那一步。
  ③ 新增 `~/MyWork/_scripts/quota-wake.sh` **死人開關**（David 當次要求）：arm／heartbeat／disarm，launchd 一次性任務，fire 前先探額度、沒恢復就照真實 reset 時間重排，喚醒＝`claude --resume` 同段對話。**長產線開跑前先 arm、每個里程碑 heartbeat、收官 disarm**；多條線並行要用 `--label` 分開（本 session 用 `com.david.quota-wake.geo-kh`，與 YouTube 線的預設 label 並存不衝突）。
  ④ **凍死看門狗會把「被額度切斷」誤報成凍死**——jsonl 靜默的形狀兩者相同。看門狗要先讀 quota-wake 狀態再決定要不要叫；另完成的 agent 要即時移出 active 清單，否則一路誤報。
  ⑤ 主對話用 `grep` 定位待修行時**輸出被 `cut -c1-180` 截斷，漏看了 `daliao.md` 第 104 行也有同一句**，派工單因此寫錯「104 行不用動」；修正 agent 照指示先讀檔才發現並一併改掉（否則同頁會出現 1950／2003 兩種說法）。**定位待修位置不要用截斷過的 grep 輸出。**
- devices 台帳：本 session 24 段已 append（`docs/devices-used-kaohsiung.txt`，30 節 90 段 → **38 節 114 段**）。
- **高雄批到此全部結案。下一個縣市等 David 點名。** KH-S4 收官欠帳見下節。
- 隱性狀態：worktree `_workspace/geo-kh-wt`@kh-towns 與 main 同指；arts-db symlink 在；hero-prompts.yaml 高雄 38 條（鳳山／桃源／岡山為 v2 改版 prompt）；四份查核報告＋複驗報告在主 repo `_workspace/geo-kh-reviews/`（`checkA-KH-S4.md`／`checkB1-KH-S4.md`／`checkB2-KH-S4.md`／`morakot-consistency-KH-S4.md`／`recheck-KH-S4.md`）；派工單全套在 MyWork `_workspace/geo-kh-reviews/kh-s4-briefs/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（不進 git，收官後可刪）。

### KH-S4 收官欠帳（高雄批結案時仍留著的）
- **已上線舊稿的鷹架句重複**：本輪只改本批 8 頁，被判高的字串仍存活於六龜、甲仙、旗山、旗津、大樹、苓雅、湖內等已上線頁（F03／F07／F08／F09／F13／F15／F16 各家族）。要不要回頭統一改，等 David 裁。
- **莫拉克複查的三條中度**：六龜段1「大規模土石災害」與自身禁令有輕微字面張力；六龜開場鷹架句與那瑪夏近乎逐字；兩者皆 KH-S1 舊稿。
- **文風殘留**：仁武「早上送出去、傍晚接回來」、杉林「搬得過來／搬不過來」兩處軟性排比（複驗判低、不擋事）。
- ~~**全站互指總掃描**~~ ✅ 2026-08-31 完成（commit 16eaa94／推上 e408572）。兩支 sonnet 只讀掃描，報告在 MyWork
  `_workspace/geo-kh-reviews/final-crossref-A.md`（高雄 38＋主題頁 19＋全臺頁）與 `-B.md`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（其餘 21 縣市 110 檔）。
  全站 **355 處互指、零死鏈**，但抓到 **11 處斷頭互指**（目標頁存在、卻沒有被宣稱的那段內容）並全數修好：
  新興 2＋苓雅 2（商業重心鹽埕→大港埔→三多，市級頁零命中）、土城 1（瑞芳無煤山礦災）、信義 1（大同頁無蔣渭水遷葬段）、
  大同 1（市級頁講的是晚 50 年的頂下郊拚）、基隆中山 1（萬里頁自己轉指金山）、安樂 1＋暖暖 1（仁愛頁自認獅球嶺戰事在市頁）、
  宜蘭縣頁 1（「二結到五結照數字排」牴觸五結頁「結＝拓墾組織名」，另修「五結子頁」訛字）。
  **教訓**：這 11 處全是關鍵字掃不出來的型態——目標頁常有同名關鍵詞落在不相關段落，**關鍵字命中 ≠ 內容對得上**，必須讀全文比對。
- ~~**全站 placenames 簡稱統一**~~ ✅ 2026-08-31 完成，且範圍比原記載大：實際做的是**全站 19 個主題頁的簡稱統一**（55 處／34 檔）。
  關鍵發現＝站上本來就有官方簡稱 SSOT——各主題頁 frontmatter 的 **`chip_label:`**（19 頁全有，build.py 已拿它注入縣市頁 chips）。
  規則定為「正名全文或 chip_label 全文＋書名號〈〉」，placenames 五種變體全部收斂為 **〈臺灣的地名〉**（不是 KH-S3 暫定的〈地名裡的臺灣〉——
  那個名字既非 name 也非 chip_label）。⚠️ `springs.md` 的 chip_label 是「臺灣的湧泉與地下水」、**不等於 name 後半**（少「湖泊」），
  以 chip_label 為準、不要自己從 name 推。規則與此坑已寫進 `docs/CONTENT-SPEC.md` 末節，日後寫頁的人照它做。
- ~~**worktree／分支清理**~~ ✅ 2026-08-31 完成：確認 `kh-towns ⊂ origin/main`、工作區零變動後移除 `_workspace/geo-kh-wt`，
  本地與遠端 `kh-towns` 皆已刪。`_workspace/taiwan-arts-db` symlink 保留未動。
- ~~**NotebookLM 補檔**~~ ✅ 2026-08-31 完成（David 說「全做」）：走既有筆記本「認識臺灣——人文與自然地理資料庫」
  （id `37a7a74d-20a4-45f8-9cab-f3bed5cf3aa6`，**不另開新本**），補進 46 筆＝高雄 38＋基隆 7＋宜蘭縣頁，
  **123 → 169 來源＝站上頁數，零重複零遺漏**。另有 7 頁（臺北松山／大同／信義、新北土城／五股／中和、花蓮吉安）因本次互指修正而變動，
  一律**先傳新版、確認成功才刪舊版**，版號仍留 V1（同一頁的更正，不是新版本內容）。命名沿用站上慣例：縣市頁「高雄市-V1.md」、
  鄉鎮區頁「高雄·鳳山區-V1.md」、主題頁用正名全文。上傳用 `nlm source add --file`（CLI 迴圈比逐次 MCP 呼叫省得多）；
  ⚠️ CLI 成功回傳的欄位是 `source_id` 不是 `id`，用 `id` 判斷成敗會把成功誤判成失敗（本次踩過，最後靠重列來源比對才算數）。

**2026-08-27 KH-S3 前半全鏈收官（30/38 上線；David 指定「今晚 6 區、三篇三篇做」，08-26 22:50 開工、08-27 03:15 收）**

- **6/6 全鏈上線**：批九 e6cb7c7（前金、旗山、田寮）→ 批十 935230e（小港🅱、內門、湖內）→ 查核 A／查核 B → 修正輪＋fresh 複驗 → 圖鏈＋6 hero → 收官 commit 27db682 → push main →
  CI **32995820817 success（45m18s）** → **verify_live 1538/1539，唯一 1 張（img/yilan/02.webp）503 單獨重驗三次皆 200＝CDN 暫時抖，實質全綠** → 六頁 live HTTP 200、hero 逐頁引用到位。
  六頁腳本口徑 5,176–5,189 字、教學 35.4–36.6%、速覽（Python len 去空白）121–145、圖 57 張全 Commons＋1 張 TCMB、AI 腔 0。
- **本半 session 的批號**：KH-S3 只做了**前兩批**（批九、批十）。**下一 session ＝ KH-S3 後半：批十一 鳳山／桃源🅰／鳥松 → 批十二 仁武／岡山／林園**，再接 KH-S4（批十三 杉林🅰／阿蓮＋收官）。
- 查核結果：**A 高 0／中 2／低 2＝六頁零事實錯誤**（14 條必查 12 條站得住）；**B 高 3／中 4／低 2，結構層全通過**——
  **田寮 F11 ↔ 內門 F11 逐句對讀判「不可互換」**（場景／題材線／收尾裝置三層全異）、跨批回頭撞四對（F17／F09／F03／F02）內容場景層面未撞、18 格家族與 §8-3 完全吻合零自選、探究題 30 題無重出、五年級小標 33 則互不重複。
  **B 的高 3 全是同一件事：鷹架句跨頁逐字複製**（F03 收尾句／F16 骨架／小港 F09、F13 把 §8-1 分界條款原文嵌回提示）——**與 KH-S2 完全相同的系統性問題，即使派工單已明文禁止仍然再犯**。
- **修正輪 12 條全落地，但 fresh 複驗抓到殘留**（與 KH-S2 同樣的形狀）：第 1 條 FAIL——前金 F03 收尾句與已上線鹽埕前 20 字仍逐字相同，主對話手改；同時主對話另外發現**前金 F09 也有「沒有主持人，也沒有發言順序」＝分界條款原文**（查核 B 只點名小港、沒查前金），一併手改。改完六頁掃分界條款用詞零命中。修正輪並把小港從 5,199 撐到 **5,240 超線**，SendMessage 退回自修至 5,185。
- 既有頁修正：**燕巢頁地質公園「約 146 公頃」→ 149.95 公頃**（農業局官方，另有中央社／UDN／自由時報一致；全檔僅動 1 行）；**前金拿掉指向〈苓雅區〉頁的斷頭互指**（苓雅母本未提該教堂；苓雅頁未動）；旗山／田寮／小港三頁 placenames 簡稱統一為〈地名裡的臺灣〉。
- **派工 SSOT 待回寫（template §D＋writing-plan §一／§八）**——本批查出的派工單事實錯誤，形狀一律是「聽起來很順但沒依據」：
  ① **前金：玫瑰聖母聖殿主教座堂門牌在苓雅區五福三路 151 號，不在前金**（五福三路即兩區界線、教堂在南側；1859 購地時屬「前金靠海區域」、俗名仍稱前金天主堂）。
  ② **湖內：「皮革與加工業聚落」查無依據**——經發局 113 年統計通報皮革業家數前列為大寮、岡山、仁武，湖內在「其他」，工廠登記僅單一家；可查證者＝日治番茄罐頭（柑仔蜜會社）→戰後鳳梨罐頭＋區公所所列養鴨與鴨蛋加工（醃鴨、皮蛋）＋九層糕、雙糕潤。
  ③ **小港：鳳鼻頭考古遺址不在小港**——正式名「鳳鼻頭（中坑門）考古遺址」，在**林園區中門里**；小港有的是鳳鳴里的鳳鼻頭聚落與漁港。
  ④ **旗山：F17 原指定「蕉價高峰期沒做成的擴建」查無「真實計畫＋真實中止原因」**（旗尾線延伸／糖廠擴建／青果社設施／國道十號東延全查過），依授權於 F17 內換題材為 1974–1982 街道拓寬只做一半。旗山區公所「約 4 萬人」經查核 A 判為**無日期粗估值**，一律採民政局。
  ⑤ **田寮：「地下水偏鹹」查無官方或學術數據**（可寫者＝泥岩含鹽、塘水含鹽）；「麻竹筍」查無品種依據只寫竹筍；**馬頭山官方歸屬內門**（景觀區分布 燕巢 3／田寮 5／內門 2，馬頭山 15.33 公頃、內門另有尪仔上天 6.86 公頃；山體在內門、田寮、旗山三區交界）。
  ⑥ **§8-3 表註記錯誤：模板寫「F05 已用於甲仙」有誤，甲仙那段是 F01**；F05 實際已用＝橋頭／前鎮／旗津／美濃。
  ⑦ 內門：朱一貴起事地點兩說並列（鴨母寮在今光興里／維基把四月十九日召集千餘壯丁記在今田寮一帶）；「全臺最多陣頭」不採斷言（內政部「至少 30 陣以上」vs 文化記憶庫／報導「近 60 陣」）；羅漢門語源查無定論。
- 圖鏈：57 張內容圖 fetch 零失敗 → Drive 6 新子夾（SA 直接授權 writer、逐檔比對過）→ manifest 1378 筆；source-titles +119。hero 6 張（5 一次過、**前金一修**——v1 把愛河畫成一路到地平線的筆直運河＋圓頂殖民建築，v2 改長緩彎＋林蔭河岸＋無圓頂無紀念性建築）已上 Drive hero/、母本 hero:true。
  ⚠ **小港 #4 收稿時是 Wikimedia 原檔 URL 形式**（§6 坑），主對話轉為 `/thumb/.../1280px-`；註記：**原生寬度 791px 的 thumb 回 400，1280px 回 200**（Wikimedia 對 JPG 允許放大），所以一律用 1280px 不要用原生寬。
- build 161 頁零錯誤（+6）；golden `refresh --new` 六頁純新頁進榜 3 組、**既有頁排序改變 0**、test-search 23 區塊全綠；check-images 前金 #3 與美濃 #2 批量 429 單獨重驗皆 200（既知假陽性）。
- **本 session 操作教訓**：
  ① **hero 生圖不能用 `/usr/bin/python3`**（無 openai 模組，ModuleNotFoundError）——實際要用 **`/opt/homebrew/bin/python3`**；§0-KH 步驟 6 寫的「系統 python3」指的是這一支，下批照這個路徑跑。
  ② **`towns_status.py` 的速覽口徑是純漢字數（`_CJK_RE`），查核 B 用的是 Python `len()` 去空白**，兩者差約 15–25%；KH-S2 退頁用的是後者。**派工單一律寫明 `len()` 口徑**，否則寫作 agent 自量會過、查核輪才被退（本批田寮就這樣退了一次：CJK 132 過、len 161 超）。
  ③ 修正輪**改鷹架句必定推高字數**（小港 5,199→5,240 超線）——派工單要寫「每改完一頁重量一次」，並預留 ~15 字餘裕。
  ④ **fresh 複驗一定要跑，而且不能只驗查核報告點名的頁**——本批查核 B 只點名小港有分界條款原文，主對話覆查發現前金同病。複驗派工單應寫「同一類問題掃全部六頁」。
- devices 台帳：本 session 18 段已 append（`docs/devices-used-kaohsiung.txt`，24 節 72 段 → 30 節 90 段）。
- 隱性狀態：worktree `_workspace/geo-kh-wt`@kh-towns 與 main 同指；arts-db symlink 在（在主 repo `_workspace/` 下＝worktree 的 `SELF_DIR/..`，守衛是活的）；hero-prompts.yaml 高雄 30 條（前金為 v2 改版 prompt）；查核報告在主 repo `_workspace/geo-kh-reviews/checkA-KH-S3.md`／`checkB-KH-S3.md`；派工單全套在 MyWork `_workspace/geo-kh-reviews/kh-s3-briefs/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（共同段＋6 區單＋查核 A/B 單＋修正單＋session notes，不進 git，KH-S4 收官後可刪）。

### KH-S4 收官欠帳（本 session 新增）
- **全站互指總掃描**（38 區寫完後）：確認每一句「見〈XX〉頁」都指向已存在且真的持有該內容的頁面。本批田寮／小港有 4 處前向指涉（岡山、林園、鳥松、杉林）尚未寫成——已確認**是純文字指涉、非 markdown 連結，build.py 不自動連結區名，不會產生死鏈**。
- **全站 placenames 主題頁簡稱統一**：現有 6 種變體（〈地名裡的臺灣〉×3、〈臺灣的地名〉、〈地名裡的臺灣史〉、〈地名密碼〉、〈地名〉），實際 `name:` 為「地名裡的祖先——臺灣的地名」。本批三頁已先統一為〈地名裡的臺灣〉。
- **F16／F03／F13 三家族的鷹架句已全站飽和**：後續派工單要**逐頁指定差異化的提示開場**，不能只指定錨點方向——這是連兩個 session 重犯同一問題的根因。

**2026-08-18 KH-S2 全鏈收官（24/38 上線；2026-08-17 19:20 開工、跨兩次額度 reset、08-18 收）**

- **24/38 全鏈上線**：批五 8b068fa（楠梓、路竹、旗津）→ 批六 5eeef2d（苓雅、大社、永安）→ 批七 ae423bb（三民、美濃、茄萣）
  → 批八 54ddeac（左營、甲仙🅰、大寮）→ 查核 A／B1／B2 → 修正輪＋fresh 複驗 → 圖鏈＋12 hero fa2572f → push main →
  CI 32083377923 success（41m） → **verify_live 1476/1476 全綠**。12 頁腳本口徑 5,158–5,199 字、教學 35.6–37.4%、速覽（Python len）133–149、
  圖 114 張全 Commons、AI 腔 0。
- 查核結果：A **零事實錯誤**（甲仙 A 級逐字比對 typhoon／那瑪夏／六龜／光復全達標，零傷亡數字；四 B 級合格；抽驗年代數字
  全數相符）。B 高 6／中 8／低 4 全裁決落地：五頁速覽超 150（苓雅 170 最嚴重）縮回；**F04／F13／F17／F03／F16／F09／F08 的
  「AI 提示」鷹架句跨頁逐字複製＝本 session 最大系統性問題**（第一輪修完 fresh 複驗仍抓到 F04／F03 兩處殘留，主對話手改）；
  三民五年級小標撞新興改名；大社國字年份；路竹票數保守化。A 的唯一「中」（茄萣↔永安興達電廠分工方向）裁決不改頁面
  （現況即派工意圖：永安只寫 LNG、茄萣寫機組年代事實並標明廠址在永安）。
- **派工 SSOT 已回寫**（template §D＋writing-plan §一／§8-3／§8-4 兩檔 byte-identical）：路竹「一甲二甲三甲」鏈不存在／
  月眉池在湖內／春秋祭只查到秋祭；大寮「大泉」在大樹；甲仙「日光小林」在杉林（**杉林批十三派工單已標**）；永安興達電廠廠址；
  楠梓年代三說；左營「潟湖」無據；美濃「美濃圳」查無、水出西側入旗山溪；三民車站非遷回原址；旗津第二港口 1967-10／1975-06；
  大社觀音山砂岩非火山；苓雅市議會不在苓雅。**KH-S3 派工前先讀 §8-4 第 6 點**（F16 全站已用 5 次、F13 8 次，
  換錨點方向或減量；鷹架句禁貼分界條款原文）。
- 圖鏈：114 內容圖 fetch 零失敗→Drive 12 新子夾（SA 直接授權、逐檔比對過）→manifest 1321 筆；hero 12 張一次成功、
  目檢 11 過、左營一修（v1 蓮池潭畫成橢圓蓄水池→v2 近景城牆被馬路切斷＋荷葉長湖＋龜山雙峰）；已上 Drive hero/、母本
  `hero: true`（沿 KH-S1 慣例）。source-titles +226（3 條 curl 逾時留裸 URL）。build 155 頁零錯誤；golden `--new` 12 純新頁
  進榜 4 組、既有排序零改變、test-search 23 區塊全綠；check-images 三張批量 429（三民 #7 原檔 URL、橋頭 #1、六龜 #3）
  單獨重驗皆 200＝假陽性。
- **本 session 操作教訓**：①Agent tool 給的 `tasks/<id>.output` 是 124 byte 存根，看門狗要盯
  `~/.claude/projects/-Users-Dave-MyWork/<session>/subagents/agent-<id>.jsonl`（本 session 誤報一次）；②寫作 agent 被
  5 小時額度切斷兩次（批六 22:10、批八 03:10）——**同 session 內 SendMessage 那支即可從中斷處續跑、context 全保留**，
  三支×兩批全部救回、零重派；③修正輪改寫鷹架句會把正文撐超 5,200，派工單要明講上限含說書稿；④派工單預寫成磁碟檔
  （`~/MyWork/_workspace/geo-kh-reviews/kh-s2-briefs/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0））＋共同段抽出來，一批只要換 USED_IMAGES 路徑就能發，值得沿用；
  ⑤MyWork `_logs/work-sessions/` 序號會與並行 session 撞號（003 被 YT session 覆寫、改登 004），寫接續檔前先 `ls`。
- devices 台帳：本 session 36 段已 append（`docs/devices-used-kaohsiung.txt` 共 24 節 72 段）。
- **下一 session＝KH-S3（高雄九～十二，12 區）**：批九 前金/旗山/田寮 → 批十 小港/內門/湖內 → 批十一 鳳山/桃源🅰/鳥松 →
  批十二 仁武/岡山/林園，照「每個 session 的固定流程」1–8；桃源 A 級派工單附 typhoon.md 莫拉克段＋那瑪夏、六龜、甲仙三頁段 1
  當口徑對照；小港／林園 B 級。**派工單做法照 kh-s2-briefs 那套**（共同段＋每區一檔）——KH-S3 開工先把該夾 copy 一份改名。
- 隱性狀態：worktree `_workspace/geo-kh-wt`@kh-towns 與 main 同指（本 handoff commit 後再推一次）；arts-db symlink 在；
  hero-prompts.yaml 高雄 24 條；三份 KH-S2 查核報告在主 repo `_workspace/geo-kh-reviews/checkA/B1/B2-KH-S2.md`
  （KH-S3 派工可參考）；kh-s2-briefs/ 在 MyWork `_workspace/geo-kh-reviews/`（原在 MyWork 工作區，2026-10-30 已清；救回見 MyWork commit 4fddfaf0）（不進 git，KH-S4 收官後可刪）。

**2026-08-09 KH-S1 全鏈收官（12/38 上線；同日兩個 session 完成，本段由後半 session 收）**

- **12/38 全鏈上線**：批一批二（前半 session）＋批三 8fafa2c（前鎮、大樹、茂林）＋批四 eba5423
  （新興、彌陀、六龜🅰）→ 查核 A/B1/B2 → 修正輪 1489ec7（fresh 複驗三輪收斂全 PASS）→
  圖鏈＋12 hero d743dfd → push main → CI 31311842685 success（32m）→ **verify_live 1349/1350
  ＋新興 03 一張 503 單獨重驗 200（CDN 暫時抖）＝全綠**。12 頁腳本口徑 5186–5200 字、
  教學 35.8–39.9%、圖 108 張全 Commons。
- 查核結果：A **零事實錯誤**（抽驗 13 條全符；那瑪夏/六龜 A 級、鹽埕 B 級紀律全達標）；
  B 高3中9低7 全裁決落地——**F13「兩張圖對看」骨架判撞**，鼓山段1（「一個洞得到名字」）
  /鹽埕段3（「瀨南街名字存續」）已重寫換錨，台帳同步＋判撞註記。
- 派工 SSOT 回填（4e3dfa7，模板＋writing-plan 兩檔同步）：前鎮「世界第一加工出口區」改兩說並陳
  （香農 1959）；茂林改「切斷型環流丘」錨點（坪林互指）；**楠梓設立年代文獻分歧（批五動工前重查）**；
  **大寮伏流水始於 1942 高雄水道第五次擴建（批八要寫成延續非創舉）**。
- 市級頁錯字 辖域→轄域（bd5ed9d）——Kitesurf 雲端瀏覽器 markdown 抽取抓到；全站簡體掃描僅此一處。
- **live 驗收新路徑（David 2026-08-09 拍板）**：公開頁頁面層驗收改走 `~/MyWork/_scripts/kitesurf.sh`
  （markdown 驗文字＋截圖驗版面含手機視口），SOP 已入 docs/DEPLOY.md（ab9adb2）；
  verify_live_images.py 圖鏈硬閘不變。
- 跨頁備忘（本 session 新增；沿用前半 session 的楠梓台積電/岡山紅線/里編組三條）：
  **中央公園在前金區**（「中央公園商圈」之名在新興）；**高雄車站本體在三民區**（新興只寫站前側）；
  扇平（林試所）在六龜側＝六龜研究中心，茂林/六龜兩頁現況查核 A 已核無誤；
  民政局表1 最新可得月三次覆查仍＝115-03；
  前鎮 images #2 為原檔 URL 形式（Chienchen_River.jpg），批量 check-images 對它穩定 429＝既知假陽性。
- devices 台帳：12 區 36 段全入冊（docs/devices-used-kaohsiung.txt，含兩段重寫版）。
- **下一 session＝KH-S2（高雄五～八，12 區）**：批五 楠梓/路竹/旗津 → 批六 苓雅/大社/永安 →
  批七 三民/美濃/茄萣 → 批八 左營/甲仙🅰/大寮，照「每個 session 的固定流程」1–8；
  **甲仙 A 級**派工單附 typhoon.md 莫拉克段＋那瑪夏、六龜兩頁當口徑對照（口徑逐批收緊）。
- 隱性狀態清單：worktree `_workspace/geo-kh-wt`@kh-towns（已 rebase main、與 origin 一致，
  kh-towns 與 main 同指 d743dfd）；arts-db symlink 在；hero-prompts.yaml 高雄 12 條已入
  （鹽埕為改版 prompt）；used-images 清單在 scratchpad 會被清、用模板 §G 重生；
  三份查核報告在主 repo `_workspace/geo-kh-reviews/`（KH-S2 派工可參考，KH-S4 收官後可刪）。

## 0-Z. 臺東 16/16 全席上線（2026-08-08 收官；驗收已完成，剩清理）

**收工前最後一刻補記：CI run 31246307074 已 success（30m25s，常態時長）；
`verify_live_images.py` 於含臺東樹（east-towns＝main 2aac797）跑出 **1230/1230 全綠**——
臺東 16 頁正式上線，全站鄉鎮頁 89/89。下一個 session 只剩下面「要做的」§3 起的清理與欠帳。**

### 已完成（全在 commit 2aac797，已推上 origin/main）
16/16 母本（9 前批＋卑南/太麻里/金峰/大武/達仁/綠島/蘭嶼 7 支 Opus 三三批完成）→
查核 A（3 高全修：縣頁池上斷層觀察點錦園→**大坡國小**、海端 4,310／鹿野 6,983 升 115-07，
16 鄉加總＝縣頁 207,747 算術鎖死；南迴通車年 1992→1991）＋查核 B（六頁減脂 6,225–6,489→≤5,200、
「逐項列舉收攏」骨架 9 撞改寫 4、六頁教學特點開場去模板化）→ 圖片鏈（fetch／Drive 上傳逐檔比對過／
source titles）→ 16 hero（10 一次過、5 一修、**綠島三修**——「像動物的岩石」prompt 會生出雕像臉，
第三版整個拿掉擬像描述改畫朝日溫泉圓池才過；已上 Drive hero/、旗標全拆）→ golden 重定基準
（16 新頁進榜、縣頁因「地震儀」修正句入 --new 白名單、既有排序零改變、test-search 23 區塊全綠）→
check-images 15/16＋鹿野 #7 批量 429 單獨重驗 200（假陽性）→ rebase → **push main（a86a34c..2aac797）**。

### 下一個 session 要做的（照序）
1. `gh run list` 看 run 31246307074（2026-08-08 07:30Z 起，收工時跑到 27 分仍 in_progress——
   **這個 repo 的部署本來就要 28–30 分鐘**，前兩次成功 run 分別 27m51s／29m45s，別誤判成卡死）。
   若失敗：先看是暫時抖還是 undici（見 memory cloud-class-5a 前例），重跑即可，內容都在 main 上。
2. CI 綠後 `.venv/bin/python3 scripts/verify_live_images.py` 全綠才算上線（預期 +16 hero＋約 150 內容圖）。
3. 清理：`git worktree remove _workspace/geo-east-wt`＋`_workspace/geo-pub`、刪 east-towns／
   east-hualien-publish 分支（本地＋origin）、`_workspace/geo-east-reviews/`（兩份花蓮＋兩份臺東查核報告、
   dup-20260808 重複寫作件——查核 A 已用畢可刪）。
4. 縣頁欠帳（等 David）：taitung.md 文風「不是A而是B」×3、定位速覽 212 字超 150——都是舊稿既有，與
   基隆縣頁同病；davices 檔已含基隆節。臺東批查核 B 確認臺東頁與基隆裝置零撞。
5. NotebookLM「認識臺灣」補花蓮 13＋臺東 16（94→123），先問 David。
6. 臺東收官後下一縣市等 David 點名。

### 本批新坑（一行版）
寫作 agent 自量字數與 towns_status 口徑差 ~20%（自報 5,200＝腳本 6,300），派工單的字數上限
要明講「以 towns_status 口徑為準」；「像動物的岩石」類 prompt 直說擬像必出雕像臉，改寫景不寫像。

## 0-0. 基隆 7/7 全席收官（2026-08-06 完成）

**一句話**：**基隆 7/7 上線**——中正、信義、仁愛、中山、安樂、暖暖、七堵一批做完
（含 7 張情境 hero 同批生成，全站鄉鎮頁 60/60）。流程照 §4 SOP：紅隊→模板補洞
（臺北收官批 12 裝置＋基隆縣頁 3 裝置入 §E、基隆分工表入 §D）→7 支 Opus 平行寫作
（心跳＋看門狗，零凍死；看門狗誤報 3 次，教訓：**盯稿檔 mtime 才是誠實訊號，
transcript symlink 與已完工 agent 的心跳都會假死**）→查核 A（Sonnet，抓 2 高：主普壇
在中正非信義、信義人口 52,339→52,299 離群）＋查核 B（Sonnet，抓 1 高：仁愛/中正/安樂
「兩張地圖」裝置骨架三撞→保留中正、改寫另兩頁）→修正輪→圖片鏈 65 圖上 Drive（新建
7 子夾直接授權 SA）→golden「純新頁進榜 4 組、既有排序零改變」重定基準。
縣頁 stats 已同批升 2026-07 基期（358,287，七區加總精確吻合）。

寫作 agent 更正派工單 §D 的錯（下一批引以為戒，錯的形狀仍是「聽起來很順」）：
獅球嶺隧道南北口都在**安樂**非仁愛；大武崙溪**背海南流入基隆河**非入海灣；五堵六堵
主體在**七堵區內**非汐止；臺鐵五堵站站址在汐止保長坑；深澳線運煤對象是瑞芳深澳電廠
非八斗子北火；仙洞巖離海主因＝築港填地、抬升說證據不足；太平青鳥 2025-10 已歇業。

### 本批新欠帳（等 David）
9. 縣頁 keelung.md 文風禁令 2 命中（「不是 A，而是 B」×1、「從來不」×1）——舊稿既有，
   要不要回修等 David（其他縣市舊縣頁可能同病）。
10. 暖暖淨水場文化景觀登錄年份 2007（台水）vs 2020（區公所）兩說並陳，待官方文資網覆核。
11. 六堵「臺灣第一個工業區」僅維基＋文化記憶庫層級，無一級文獻，正文已保守。
12. 查核 B 低嚴重度觀察未修：七頁教學特點開場句式模板化（「這一區最適合教…」）；
    中正正文 5,256 字微超 5,200 上限（施工前既有，修正輪已淨降 27 字，容忍）。

## 0-A. 斷點交接：花蓮收官、臺東 7/16 定稿（2026-08-06 午，session 收單）

**下一個 session 從這裡接。進來第一件事照舊：跑 `towns_status.py taitung` 盤點磁碟，不要信下面的數字。**

### 臺東現況（2026-08-06 12:55 收單時）
- **9 區定稿、已過寫作自檢、有 §K 回報、已 commit 到 `origin/east-towns` 分支（7ab89d2）**：
  池上、關山、海端、鹿野、延平、長濱、成功、東河、臺東市（id `taitung-taitung`，檔名 `taitung-city.md`）。
  **未查核、未跑圖片鏈、未發布。零草稿懸案。** 派工單被查出的錯已由各頁修正（三仙台非火山岩頸、
  鹿野村是臺東製糖私營移民村非官營、內本鹿 1933 遷村在先 1941 事件在後等——細節見各支 §K 回報精神已入正文）。
  東河支自報一項紀律瑕疵：批次驗 sources 時誤將 tcmb.culture.tw 兩條納入 curl（回應正常、無凍結；
  授權欄位全程只走本機索引）——TCMB 禁令仍然有效，下批照守。
- **7 區完全未派**：卑南、太麻里、金峰、大武、達仁、綠島、蘭嶼。
- **David 拍板的節奏：寫作 agent 一次最多 4 支輪替**（一次 13 支被打回），一支收稿即補位一支。

### 續做清單（照序）
1. 在 worktree `_workspace/geo-east-wt`（分支 east-towns，已 rebase 到 374f2f0 後的 main）續派剩餘各區，
   派工單樣式照本批（模板 §D 臺東列＋兩份黑名單）。黑名單已持久化：
   **裝置黑名單＝repo `docs/devices-used-east.txt`**（/tmp 那份會被清）；
   已用圖片清單用模板 §G 程式碼即時重生。
2. 全縣收齊 → 查核 A（事實）＋查核 B（文風/撞題）各一支 → 修正一支。**既知修正清單**：
   ①海端 stats 是維基層級（2026-06）→ 用民政處 RRRP03320（115-07）補正（池上/延平/臺東市支都成功下載過，
   走 taitung.gov.tw 主站；部分 agent 對民政處子網域 NXDOMAIN）；
   ②鹿野 stats 同（2026-06 內政部→115-07 民政處）；
   ③長濱「臺灣最古老」措辭之文資局公告原文（nchdb 20060501000007）未能覆核，查核輪再試。
3. 圖片鏈照 §8（fetch --only 全部 16 個 taitung-* id → upload Drive → source titles）。
   ⚠ 原檔 URL 一律轉 /thumb/1280px（花蓮批 6 張踩過，修法＝母本與 manifest 鍵一起改）。
4. hero 16 張：prompt 照花蓮批做法派 Sonnet 從各頁定位速覽起草、append 進 hero-prompts.yaml；
   gen_hero_images.py 用系統 python3、low、並發 2；逐張目檢（地標與地質狀態）。
   生圖授權：David 2026-08-06 已為「花蓮＋臺東收官」整條線授權（嚴格 low），臺東沿用、不必重問。
5. 發布走隔離 worktree 模式（本批花蓮用 `_workspace/geo-pub`，分支 east-hualien-publish）：
   發布前 git fetch 看有無其他 session 推過 main → rebase → 乾淨 build（別把未定稿母本掃進
   pages-index/sitemap，這是開 worktree 的原因）→ golden `refresh --new` 白名單 →
   `towns_status.py taitung --check-images`（批量 429＝假陽性，單獨重驗；連 `check-search-core-sync`
   需要 sibling：`_workspace/taiwan-arts-db` symlink 已建）→ commit → push <branch>:main → CI →
   `verify_live_images.py` 全綠才算完。
6. 全部收完的清理：`git worktree remove` 兩個 worktree（geo-east-wt、geo-pub）＋刪 east-towns/
   east-hualien-publish 分支；`_workspace/geo-east-reviews/` 兩份花蓮查核報告收走或刪；
   縣頁 taitung.md 的 towns: 16 條已在（花蓮批一併 commit）。
7. 結案後：NotebookLM「認識臺灣」筆記本補花蓮 13＋臺東 16（94→123 來源，檔名帶縣名慣例），先問 David。

## 0-A(舊). 花蓮 13/13 全席收官（2026-08-06，與基隆同日）＋臺東進行中

**一句話**：**花蓮 13/13 上線**（commit 374f2f0，CI 綠、verify_live_images 1061/1061 全綠），
全站鄉鎮頁 73/73。同日稍早基隆 7/7 由另一 session 收官（603c0f8）。
**臺東 16 鄉鎮進行中**（同 session、worktree `_workspace/geo-east-wt`，分支 east-towns；
發布用第二 worktree `_workspace/geo-pub`，分支 east-hualien-publish——臺東收官後兩個 worktree 都要 `git worktree remove` 清掉）。

花蓮批做完的事：紅隊關卡攻出三條（同 checkout 雙 session 互踩→改 worktree 隔離；批量一次 13 支
→David 拍板改 4 支一批輪替；光復堰塞湖敏感頁特別紀律）；查核 A（38 對 1 錯 4 未定）＋查核 B
（高 2 中 1）→修正六件落檔；13 hero 全數目檢（豐濱一修：棋盤格假石磚）；6 張原檔 URL 轉 thumb
鐵則形式並同步 manifest 鍵；golden 重定基準（11 組純新頁進榜、既有排序零改變）。

### 本批新增的坑與紀律（看門狗三代教訓，續做必讀）
- **task .output 檔是 symlink**：`stat` 不加 `-L` 量到連結本身（大小恆 124、mtime 不動）——
  mtime 與 size 兩種活性判準都會因此全面誤報。正解＝`stat -L` 追真檔。
  （原 `/tmp/geo-hb/size-watch.sh` 是當批 scratchpad 暫存檔、已隨系統清除，別再去找；
  同型腳本另存 `~/MyWork/_scripts/agent-size-watch.sh`，惟該檔未入版控、去留待 David 裁決，
  引用前先確認它還在。要用的是上面那條 `stat -L` 紀律，不是特定腳本。）
- **心跳檔判準的兩種誤報**：①復活的 agent 還沒寫新心跳、被停機前舊時間戳觸發（重掛前先 touch）；
  ②完工 agent 心跳自然停止（每次收稿後重掛看門狗換名單）。
- **長自檢段（寫完稿後的字數自檢）可 20 分鐘不打心跳**——判死前先 tail transcript 內部 timestamp。
- **查核 A 的來源要分層**：搜尋引擎 AI 摘要不可信（吉安 19 名隘勇被它誤報成 18，PDF 原文覆核 19 正確）。
- 民政處網域 DNS 對部分 agent NXDOMAIN（鹿野、海端撞過）——臺東人口統計 PDF（RRRP03320）
  池上／延平支成功下載過，走 taitung.gov.tw 主站路徑。

### 花蓮批新欠帳（等 David）
9. 縣頁 hualien.md stats 是 2026-05（311,399），13 鄉鎮頁全是 2026-07（合計 311,067）——
   照「各頁自標年月不回頭統一」未動；要不要把縣頁 stats 更到 2026-07 等 David。
10. 臺東海端頁人口是維基層級（2026-06）、鹿野頁 2026-06 內政部——臺東查核輪要用 RRRP03320
   PDF 補到 2026-07 官方層級（已記入臺東修正清單）。

## 0-B(前). 臺北 12/12 全席收官（2026-08-05 完成，dispatch 2026-08-05-003）

**一句話**：**臺北 12/12 上線**——收官批大同、中正、大安、信義 4 區
（commit df0978b，CI 綠、verify_live_images 850/850 全綠），全站鄉鎮頁 53/53。
臺北段結案；NotebookLM 歸檔已補（2026-08-05：新北 29＋臺北 12 共 41 筆上傳
「認識臺灣」筆記本，來源 53→94，讀回全齊）。

**下一個縣市：基隆市（David 2026-08-05 點名，尚未動工、別自行開跑）**。7 個行政區
（中正、七堵、暖暖、仁愛、中山、安樂、信義）——一批做得完，動工前照 §4 SOP
（紅隊關卡必經）＋§7 派工模板；注意基隆自己的縣市頁已寫過雨港/丘陵港灣論點，
只准往更細一層下錨；「信義區」「中正區」「中山區」與臺北同名，檢索 golden 與
page id 命名（keelung- 前綴）要留意撞名。

收官批做完的事：紅隊 Stage1+2（孤兒題材收：文協/二二八/白恐/鐵道部/臺北車站/華山/
五分埔/富陽）；查核 A 12 處修正全落檔（含瑠公圳誤植改霧裡薛圳第二支線、臺北高校
1926 遷古亭町、刪幣原坦無據句、兵工廠 1976 更名二〇六廠、六張犁外省籍比例改
報導者原文 58%）；查核 B 兩輪全過；hero 4 張＋內容圖 39 張上 Drive（北門碉堡式、
101 竹節各一修）；search golden 2 組新頁進榜、既有頁排序零改變。

### 本批新欠帳（等 David）
6. 民生社區計畫人口 45,000/55,000/70,000 各方不一（松山頁已並陳），需 1964 原始計畫文件。
7. 中正「幼年人口比例最高」待官方統計覆核（正文已改保守「居全市前列」）。
8. 兵工廠遷廠三峽/大溪兩維基條目互相矛盾（正文已採「多數指向三峽」）。

## 0-B. 上一段落（2026-08-05 晚場：臺北第二批收官）

**一句話（2026-08-05 晚）**：**臺北 8/12 上線**——第二批士林、內湖、南港、松山
（commit 7bde1c2，CI 綠、verify_live_images 807/807），全站鄉鎮頁 49/49。
臺北剩 4 區＝**大同、中正、大安、信義**，正好收官批；動工前必讀模板 §D「臺北二」列
與 §E 全部裝置黑名單（市頁 3＋批一 12＋批二 12——批二的 12 個裝置還沒補進 §E，
**下一批動工前先補**）。第二批紅隊攻出且已證實的坑，收官批直接適用：
- **信義區資產歸屬**：松山菸廠／五分埔／四獸山／台北 101／大巨蛋全在信義區——批二已把
  它們當「反例」用過（songshan.md），信義自己寫的時候注意別跟松山頁的反例段重講。
- **「唸誦史料文本」文類已趨飽和**（士林公文、內湖帳簿、南港照片指認、松山致詞稿），
  收官批的說書裝置優先換別的文類（查核 B 2026-08-05 觀察）。
- 大同與萬華共扛「艋舺→大稻埕」鏈的另一半；中正＝城內（市頁已寫三市街與府城，
  只准往更細一層下錨）；大安、中正的自然地理最薄，適用 David「人文多一點」指示
  （自然可短、教學特點 ≥35% 與字數上限不動）。
- 民生社區「計畫容納人口」45,000／55,000／70,000 各方記載不一（松山頁已並陳），
  需 1964 原始都市計畫文件才能定案——有人翻到就順手回修松山頁。

**一句話（2026-08-05 早）**：臺北第一批 4/12 上線（中山、文山、北投、萬華，commit eb20223，
CI 綠、verify_live_images 765/765）。派工模板已補臺北批分工表與
taipei.md 裝置黑名單（郁永河／同安商人／盆地口白＋五探究題不准重用）；hero 8 張已生
（文山湖、北投煙、南港海、松山古橋各一修，教訓同大屯山三修：具體地標與地質狀態要目檢）。

### 臺北批新增欠帳（等 David 拍板才動）
4. **「一府二鹿三艋舺」市頁措辭**：wanhua.md 查證＝清代文獻查無此語（維基文庫清代方志
   「艋舺」190+ 處、「一府二鹿」0 命中；吳子光《一肚皮集》說無法覆核；最早印刷紀錄
   1930 劉克明《臺灣今古談》作「一府二鹿三艋」）。wanhua.md 已照證據等級寫「後人追述」，
   但 `taipei.md` 正文與龍山寺圖說仍當清代既成事實引用——要不要改，等 David。
   不改則與 xinzhuang.md「一府二鹿三新莊查證教案」證據標準不一致。
5. 貴子坑禁採「確切年份」查不到官方公文（1977 災變後下令有據、「1978」無據，
   四篇已改保守表述）；劍潭《臺灣志略》1732 任職年 vs 1738 成書年混用（低）。

**一句話（2026-07-29）**：**新北 29/29 全席**——收官批 7 區（深坑、石碇、坪林、
雙溪＝山區；三芝、石門、萬里＝北海岸）於 2026-07-29 凌晨上線（commit 6a542cc，
CI 綠、`verify_live_images.py` 720/721，唯一一筆為既有頁暫時連線重置、單獨重驗 200）。
同輪補齊 **13 張情境 hero**（第三批 6 區＋本批 7 區，gpt-image-2 low、上 Drive hero/、
旗標全拆）。查核 A/B 修 6 高 21 中；golden 更新 5 組（純新頁進榜、既有頁排序零改變，
`refresh-search-golden.js --new` 白名單驗證）。順手修 xindian.md 一句
（北勢溪源流在雙溪，非坪林——查核 A 三來源裁決）。

### 欠帳（等 David 拍板才動）
1. **土城說書稿#1**：「隨車員工作日誌」與新店「工地日誌」同族，備選「行車檢查簿」
   已擬好，等 David 一句話（不換也能活）。
2. **tamsui 說書稿「紅毛城自己的口白」與市級頁裝置逐字同族**（第一批遺留，
   查核 B 本輪點名）——要不要換裝置等 David。
3. **面積來源全批不一致**：民政局 29 區面積表 vs 區公所／維基（貢寮 99.97 vs 101.79、
   瑞芳 70.73 vs 72.23、石碇採 144.35 非表值 141.92…）。新頁已在頁內註明歧異；
   要不要全站統一等 David。

### 下一步（等 David 指示才動工）
新北完結。下一個縣市由 David 點名（依既定決策「一個一個看能不能完成」）。
動工照 §4 SOP（紅隊關卡必經）＋§7 派工模板；查核照本輪模式（寫作與查核分開派、
修正另派、一批收齊才 commit）。

### 本輪新增的坑與紀律（新進的必讀）
- `gen_hero_images.py` **要用系統 `python3` 跑，不能用 repo 的 `.venv`**（venv 沒裝
  openai 模組，會 ModuleNotFoundError；2026-07-29 實踩）。
- **heartbeat 檔看門狗實戰通過**：agent 每步 append 一行到 /tmp/geo-hb/{slug}.log，
  `agent-liveness-watch.sh 20 300 <max> <hb 檔們>`；本輪 12 支 agent 零凍死。
  唯一告警是「已完工 agent 的心跳自然停止」造成的誤報——**agent 完工就把它的
  心跳檔從看門狗清單拿掉（rm 檔案重掛）**，並且告警後先驗屍（看稿檔 mtime）再定死因。
- `towns_status.py --check-images` 全站掃描時 Wikimedia thumb URL 也會被暫時 429
  （批量 HEAD 觸發限流）——單獨重測 200 即非死鏈；live 出圖走 Drive，不受影響。
- 派工單必含**外部站活性紀律**與 **TCMB 線上站禁令**（§6b 凍死驗屍＋模板 §F/§G）。
- Wikimedia 圖片 URL 一律用 `/thumb/.../1280px-` 形式，原檔 URL 會被 429（§6）。
- 民政局人口表**115 年 5 月的坪林列有誤**（多 851 人、里鄰數與前後月不符）——
  引人口資料時避開該月坪林列（坪林頁已改用 115-06）。

## 1. 目標

站上原本只有宜蘭縣的 12 個鄉鎮市有專屬頁面，其餘 21 個縣市都只有一頁概論。
要做的是把鄉鎮級頁面逐縣市補齊，並在每個縣市概論頁的標題附近長出轄區連結列。

- **第一批（2026-07-27 完成）**：新北 8 區——淡水、瑞芳、平溪、烏來、林口、金山、三峽、板橋
  ＋補上宜蘭縣概論頁。
- **第二批（2026-07-28 完成 8／8）**：中和、新莊、新店、汐止、八里、鶯歌、貢寮、三重。
- 之後：新北剩下 13 區 → 其他縣市，一個一個看能不能完成（David 2026-07-27 定調）。
  剩下的 13 區＝永和、蘆洲、五股、泰山、樹林、土城、深坑、石碇、坪林、
  三芝、石門、萬里、雙溪。

## 2. 既定決策（David 已拍板，續做的人不要重問）

| 項目 | 決定 | 日期 |
|---|---|---|
| 每批做幾區 | 8 區（29 區一次做不完；第二批同樣 8 區） | 2026-07-27 |
| 哪 8 區 | **地形教科書優先**：淡水、瑞芳、平溪、烏來、林口、金山、三峽、板橋。一區負責一種地形，8 篇合起來是一套完整的地形課，呼應新北市概論頁自己的「地形寶庫」論點 | 2026-07-27 |
| 圖片深度 | 實景授權圖做完整（下載→webp→上 Drive→寫 manifest）；**AI 情境 hero 留下一輪** | 2026-07-27 |
| 連結列位置 | 縣市頁 `.page-header` 內，**導言（lede）與數據卡（stats）之間** | 2026-07-27 |
| 宜蘭縣 | 補一份縣級概論母本（`content/yilan/_county.md`，id `yilan`）——12 個鄉鎮頁早就寫完了，唯獨缺這個縣自己的整體視野 | 2026-07-27 |

## 3. 機制（build.py 這次新增的東西）

### 3a. 轄區連結列：`towns:` frontmatter
縣市概論母本加 `towns:`，列出轄下鄉鎮頁的 id，**順序即渲染順序**（照地理走，不照筆劃）。

```yaml
towns:
  - new-taipei-banqiao
  - new-taipei-sanchong
  # …
```

`towns_nav_block()` 只渲染「這次 build 真的產出了頁」的項——**還沒寫的鄉鎮不會出現，
所以永遠不會有死連結**，可以放心分批補。計數誠實標成「8 / 29」。
被略過的項會在 build 輸出印一行 `· {縣市} 的轄區「{id}」尚無母本，連結列略過`，
不讓「少了幾個區」變成沒人看得見的事。

這招是抄首頁 `YILAN_TOWNS.filter(ready)` 的既有做法，兩邊語意一致。

### 3b. `hero: false`——暫時關掉情境圖
`docs/DESIGN-SPEC.md` §6 規定 hero `<img>` **無條件輸出**，缺圖必然被
`verify_live_images.py` 抓到，用意是杜絕靜默缺圖。這條規則是對的，不要拿掉。

但新頁的 AI 情境圖還沒生，若照舊無條件輸出，會得到一批破圖，而且
`verify_live_images.py` 會全紅——那等於把整條部署驗收護欄關掉，比破圖更糟。

折衷：母本可寫 `hero: false`，該頁就不輸出 hero `<figure>`。
**預設（沒寫這欄）行為完全不變**，只有明確標記的頁才例外。

> ⚠️ **生完該頁的 hero 圖之後，一定要把母本裡的 `hero: false` 拿掉**，否則圖生了也不會顯示。
> `towns_status.py` 會把還開著這個旗標的頁標出來提醒。

### 3c. 「回上一層」浮標改成通則
原本寫死「county 是宜蘭縣 → 回首頁地圖」，因為當時宜蘭沒有縣頁。
現在改成：**有所屬縣市頁就回縣市頁**（`county_pages` 由 build 第一遍掃出來，
判準是 `fm.county == fm.name`）。副作用是既有 12 個宜蘭鄉鎮頁的上一層，
從「首頁宜蘭地圖」變成「宜蘭縣概論頁」——這是刻意的，新北各區走同一條路徑。

### 3d. 首頁宜蘭卡片
有了縣頁之後，首頁那張 `county-card--towns` 的縣名本身變成可點的連結（進縣概論頁），
12 個鄉鎮 chip 照舊。沒有縣頁時自動退回原本的純標題，不會壞。

## 4. 續做 SOP

1. `cd ~/MyWork/taiwan-geo-db && .venv/bin/python3 scripts/towns_status.py` — 看卡在哪。
2. 讀本檔第 2 節（既定決策）與第 6 節（會咬人的坑）。
3. **跑紅隊關卡**（見第 5 節）——這是必經的，不是形式。
4. 派 subagent 補缺的母本。派工模板見第 7 節，逐字用，不要自己重寫一份鬆的。
5. 母本齊了 → 圖片鏈（第 8 節）→ build → 驗收 → commit + push → 驗 live。

## 5. 紅隊關卡（必經，不准跳過）

David 2026-07-23 立、07-24 制度化：**計劃核可後、第一個實作動作前**，
逐字執行下面這段，攻自己的方案。大架構＝**每個階段動工前都要再跑一次**，
不是只在開頭跑。攻得動→改計劃；攻不動→記一行「攻擊不成立的理由」。

> Make the strongest case that this approach is wrong.
>
> Identify:
> - hidden assumptions
> - failure modes
> - unnecessary complexity
> - scalability or maintenance problems
> - simpler alternatives
>
> Do not defend the current approach.
> Try to convince me not to use it.

**第二批動工前又跑了一次，攻出兩條成立的**（證明每階段都要重跑不是形式）：
① 在第一批的獨立驗收回來之前就派第二批，等於把還沒驗證的模板複製八份——
   改成等驗收報告回來、把它的發現寫進派工模板才發。事後證明這個等待是對的：
   驗收抓到的篇幅失控與教學特點被稀釋，直接改寫了第二批的規格。
② 第二批要開始寫盆地裡的密集市區（三重、新莊、中和），那裡的〈自然地理〉是一片平的，
   第一批那套「戲劇性地形」模板會寫不出東西——改成逐區給不同的破題法。

**⚠️ 派工單本身也會錯，而且錯得很像真的。** 第二批 8 支 agent 更正了我 5 處：
草嶺古道不是入蘭「唯一」陸路（淡蘭古道有三路，更早走嶐嶺）／十三行博物館官方措詞是
「確定擁有煉鐵技術的史前居民**之一**」沒有「唯一」／員山子分洪道在瑞芳不在汐止／
三峽河運中斷主因是 1923 桃園大圳不是石門水庫／新店溪河階的階數與高度差在文獻上查不到
（真正被登錄國家級地景的是「新店曲流」）。
五次的形狀一樣：**派工單寫的是「聽起來很順、很好教」的版本，查證出來的是
「有文獻依據但比較麻煩」的版本。** 派工模板裡「派工單也可能是錯的，以你查到的
官方資料為準並回報」這條，是這一批最有價值的一句，不要拿掉。
（另一個實例：新莊那支查出「一府二鹿三新莊」**查無清代文獻依據**，維基為此版本引用的
唯一來源是新莊區衛生所網頁；照原派工單寫下去就是把地方傳說當史實教給五年級。）

2026-07-27 第一批攻出來、已回頭改進計劃的三條，記在這裡免得下一批又踩：

1. **缺 hero 會讓 `verify_live_images.py` 全紅**，等於關掉部署護欄 → 加 `hero: false` 旗標（§3b）。
2. **圖片授權不能讓寫作 agent 憑印象填**。這是對外公開站，CC BY 要求正確標示作者。
   → 派工模板強制實際打 Wikimedia API 讀 `extmetadata`、TCMB 走本機索引；
   拿不到授權的圖直接不收。`towns_status.py` 會逐張檢查 `url/license/author` 三欄。
3. **宜蘭縣頁不是「純新增」**。加了之後首頁那張卡片要能點進去，否則它是個孤兒頁；
   12 個鄉鎮頁的「上一層」也應該跟著改指縣頁 → §3c、§3d 一起做掉。

## 6. 會咬人的坑

- **`--check-images` 對 Wikimedia「原檔 URL」會穩定回 429**（無 `/thumb/` 路徑的
  `upload.wikimedia.org/wikipedia/commons/X/XX/...` 形式；Wikimedia 對非瀏覽器抓原檔
  強力限流，間隔 3 秒也擋）。這不是死鏈——live 站的圖從 Drive 出、不吃外部 URL。
  舊宜蘭頁有 10 張原檔 URL 長期如此（大同 7、南澳 3），新頁一律用 `/thumb/.../1280px-`
  形式就不會遇到（2026-07-28 實測）。

- **新 Drive 子夾一定要共用給 `channel-deployer@waldorfcreatorhubdatabase.iam.gserviceaccount.com`**，
  否則 CI 拉圖 403，`pull_images.py` fail-fast 中止 → **整站部署掛掉，不只新頁**。
  （`drive-manifest.yaml` 的註解自己就寫了這件事。）
- `site/img/manifest.json` 的鍵是**原始 URL**，一個 URL 只存一份實體檔，落在第一個引用它的
  page 夾裡。所以**新頁的 Drive 子夾檔數會少於它引用的圖數**（重複引用既有圖時），
  驗收時別誤判成漏傳。manifest.json 是唯一權威，不要靠目錄推斷。
- `build.py` 的 `resolve_src()` 在 manifest 查不到 URL 時**只印警告、退回原始外部 URL**，
  不會 fail。圖全掉了 CI 照樣綠。擋這件事的只有 `verify_live_images.py`，別拿掉也別忽略它。
- `scripts/fetch_images.py` **只能在本機 macOS 跑**（依賴 `sips` 與 homebrew `cwebp`），
  CI 不跑，也**不能派給 subagent 平行做**——這段是序列的，時間要算進去。
- `content/**/*.md` 新增 `sources:` 之後要重跑
  `.venv/bin/python3 scripts/fetch_source_titles.py`，否則頁尾來源顯示的是裸 URL。

## 6b. 併發與時序（2026-07-27 第一批踩了兩次的坑）

- **agent 還在跑的時候不要 commit 它的產物。** 寫作 agent 會在寫完檔之後繼續縮字、精修，
  它最終版跟中途稿差很多。第一批就是因為中途 commit，導致**獨立驗收報告有一半在驗過期版本**
  （量到 3 篇教學特點不足，最終版其實都過了），白白多繞一圈。
  **一批全部收齊、跑完閘門，再一次 commit。**
- **平行寫作 agent 的暫存檔要各自命名。** 第一批有兩支同時用 scratchpad 的 `fm.yaml`，
  互相覆寫，其中一支差點把別區的 frontmatter 接到自己的正文上（它自己發現並復原）。
  派工模板已加這條。
- **一次最多 20 支 subagent**（`CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`）。超過會直接被擋，
  要分梯次發，**發完一定要檢查有沒有哪幾支根本沒發出去**——第二批第一次發 8 支只出去 3 支。
- **背景 agent 沒消息不等於還在跑——死因已查明（2026-07-28 法醫驗屍）。**
  第二批兩支（三重、事實查核）與 07-28 早上三支（查核 A/B、三重重派）共五支全是
  同一死法：**WebFetch 打到掛站的 tcmb.culture.tw，部分請求「不回應也不逾時」，
  整支 agent 卡在永不結束的工具回合裡**——零錯誤、零通知，transcript 尾端特徵是
  最後一個事件停在 `stop=tool_use` 的懸空呼叫（前兩支當時誤診為「跨夜額度中斷」，
  純屬猜測、未驗屍）。三條鐵律：
  ① 派工單必含外部站活性紀律與 TCMB 線上站禁令（writing-brief-template.md §F／§G）。
  ② 派出後立刻掛看門狗：
    `~/MyWork/_scripts/agent-liveness-watch.sh 20 300 120 <transcript 檔們>`
    （靜止 20 分鐘即告警退出，主對話會收到通知）。
  ③ 凍死的 agent **用 SendMessage ping 叫不醒**（訊息要等下一個工具回合送達，而回合
    永遠不會結束）；唯一救法＝**先 TaskStop 再 SendMessage**——會從 transcript 復活、
    context 全保留、從中斷處續跑。07-28 三支都這樣救回，幾十萬 tokens 沒白燒。
- **一個 session 的 WebSearch 有額度上限（200 次）**。第二批後段幾支 agent 全部撞到，
  改用 WebFetch 直打 URL＋Wikipedia/Commons API＋本機 TCMB 索引完成，來源品質沒有降低，
  但要知道有這回事（`CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION`）。
- 資料年月會隨時間漂移：新北市民政局的表每月更新，第一批取 2026-05，晚一點寫的就只拿得到
  2026-06。**每頁自己標明資料年月即可，不必回頭統一**——標錯年月比不同年月更糟。

## 7. 派工模板（寫一篇鄉鎮母本）

**正本＝`docs/writing-brief-template.md`**（共同規範：篇幅比例、文風禁令、數字格式、
地形分工表、圖片與授權、事實紀律、併發安全、回報格式）。派工時讓 agent
**第一步就完整讀那份檔**，派工單本身只寫「哪一區、主軸是什麼、要避開哪一篇鄰區」。
這樣派工單短、規範集中一處，改一次全批生效。

一支 agent 寫一篇，不要一支包多篇（品質會掉）。每支必須拿到：

- 必讀：`docs/CONTENT-SPEC.md`（權威規範）＋一篇宜蘭母本當**體例標竿**
  （挑性質最接近的：山地原民鄉→`nanao.md`／溫泉鄉→`jiaoxi.md`／老街市鎮→`luodong.md`／
  港市興衰→`toucheng.md`／行政中心城→`yilan.md`）＋該縣市概論母本（避免重複與衝突）。
- 產出路徑、`id`／`name`／`county`／`type`、`hero: false`。
- **這一篇的主軸**：在整組裡負責哪一種地形／哪一條因果鏈。這段要具體寫出來，
  不然 8 篇會寫成 8 篇一樣的東西。
- **正文 4,700–5,500 字**（宜蘭 12 篇均值 5,100，不能明顯短於它）；教學特點佔 1/3 以上。
- 事實紀律：禁止幻覺、`sources` 逐條實際查證過的 URL、人口面積引官方並標年月、
  查不到寫「待查證」。
- 圖片紀律：Wikimedia 打 API 讀 `extmetadata` 取 `LicenseShortName`/`Artist`；
  TCMB 跑 `python3 ~/MyWork/david-workspace/teacheros/setup/scripts/tcmb-search.py --search "地名"`；
  每張 `curl -sI` 驗 200；拿不到授權的圖不收。
- 語氣：教師備課用、5–9 年級通識、段落敘事體、禁地方誌流水帳。
  **禁 AI 腔**——不用「不是 A 而是 B」「與其說…不如說」「不僅是…更是」這類對立翻轉句式。
- 邊界：只寫那一個檔；不動 build.py／index.html／任何既有母本；不下載圖片；不 build；不 commit。
- **YAML 值裡有冒號、`#`、引號、開頭是 `-` 或數字時一律用雙引號包起來**。實測撞過
  `author: Minchi Chen（Flickr: minchi_chen）`——全形括號裡那個半形冒號讓整份 frontmatter
  解析失敗，`fetch_images.py` 直接掛掉。派工時就講，比事後修划算。

## 8. 圖片鏈（母本齊了之後，主對話序列做）

```bash
cd ~/MyWork/taiwan-geo-db

# 0. 先驗 YAML——寫作 agent 產出的 frontmatter 真的會壞（見 §7 最後一條），
#    壞了 fetch_images 會直接掛掉，早點知道比較好
.venv/bin/python3 scripts/towns_status.py

# 1. 抓圖。**一定要加 --only 指定這批的 page id**：site/img/*/ 被 gitignore 擋著、
#    本機是空的，不加過濾會把既有 400+ 張全部重下一遍（每張間隔 1.5 秒）
.venv/bin/python3 scripts/fetch_images.py --only new-taipei-xxx new-taipei-yyy

# 2. 上傳 Drive。冪等可重跑；會逐檔比對 Drive 實際內容，並查新夾的權限
.venv/bin/python3 scripts/upload_images_to_drive.py --dry-run     # 先看要傳什麼
.venv/bin/python3 scripts/upload_images_to_drive.py new-taipei-xxx new-taipei-yyy

# 3. 其餘
.venv/bin/python3 scripts/fetch_source_titles.py   # 補頁尾來源的中文標題
.venv/bin/python3 scripts/build.py                 # 零錯誤才算過
node scripts/test-search.js                        # 檢索 golden 零回歸
.venv/bin/python3 scripts/towns_status.py --check-images   # 逐張連線驗，收稿最後一關
git add -u && git commit && git push               # ⚠️ 圖片一張都不進 repo，pre-commit hook 會擋
.venv/bin/python3 scripts/verify_live_images.py    # CI 綠不等於圖在，這支全綠才算部署成功
```

**為什麼上傳要獨立一支腳本**：`fetch_images.py` 只把圖抓到本機並寫 manifest，
上傳是另一段、而且**忘了就會靜默壞掉**——CI 從 Drive 拉不到該圖，`build.py` 的
`resolve_src()` 查不到只印警告就退回原始外部 URL，CI 照樣綠、頁面照樣產出。
擋得住的只有 `verify_live_images.py`。

## 9. 完成定義（DoD，逐頁）

一個鄉鎮頁算完成，要同時滿足（`towns_status.py` 就是照這個判的）：

- [ ] 母本存在，四個必要章節齊（定位速覽／自然地理／人文地理／教學特點）
- [ ] 正文 ≥2,500 字（目標 4,700–5,500）
- [ ] `images` ≥6 張，**每張都有 url + license + author**
- [ ] `sources` ≥1 條，且都是實際查證過的 URL
- [ ] `site/pages/{id}.html` 已產出
- [ ] hero 情境圖已生 **或** 母本明確標 `hero: false`
- [ ] live 站上圖片逐張 200（`verify_live_images.py` 綠）
