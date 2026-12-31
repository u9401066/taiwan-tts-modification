# AGENTS.md — 協作 agent 接手規範

本 repo 由多個 AI agent 與人類維護者協作。接手前先讀 README.md、docs/MODULES.md 與
skill/taiwan-tts-rewrite/SKILL.md 與 docs/BLUEPRINT.md；程式權威是
skill/taiwan-tts-rewrite/lexicon.json（rules.json 為證據敘事層），散文只是說明，
不得複述詞彙清單（會漂移）。

## 核心原則（不要推翻，除非有新的試聽證據）

1. **先抓 pattern，再量化、自動化。** 觸發字是語境現象，不是詞的固定屬性；
   孤立引用式探針（「{詞}，{詞}。」）已證明量不出觸發字（見 docs/probe-2026-12-30.md）。
   新探針必須把目標詞嵌在流暢載體句中、固定位置與重音，只換目標詞。
2. **O 版改寫順序**：避開改用詞優先 → 實詞保留輕微捲舌 → 平替字只救急
   （每句最多一個、禁止疊用、須試聽）。全平是台灣國語刻板印象，不是目標。
3. **人工試聽是最終權威。** audit 分數、ASR 回辨、密度都只是初篩；
   沒有人工裁決的規則只能標 `pending`，不得自行升 `verified`。
4. **被拒規則保留不刪。** 刪了下次會重犯。規則被後續裁決取代時，
   標 `superseded_by` 指向新規則，不要默默改寫歷史證據。
5. **門檻按 backend 分別校準，verified 不跨引擎繼承。** CoG 門檻、觸發字清單
   都綁聲線與合成器（泛化測試實證，見 docs/GENERALIZATION.md）；新引擎先跑
   矩陣建 profile 再決定啟用範圍，不得把單一聲線的數字寫成通則。
6. **雙軌與顯著性。** 異讀軌（對錯、優先、不因長文本放寬）與捲舌軌（程度、
   依顯著性分流）分開判定；audit 指標三級用途（離群擋／排序／人工裁決），
   交付判定不讀絕對分數。已知觸發無自動改法類（如老師）不自動套用、不平替、
   不默默交付，提案 pending 或交人工。
7. **替換須聲母、韻母核、聲調三者吻合。** 找不到乾淨替換就改用詞避開，不要硬替。
   避開用詞本身必須是台灣慣用講法。

## 資料與授權紀律

- 不提交 TTS 合成音檔（條款出處未明）；試聽證據只留台詞、版本代號與裁決文字。
- 不提交個人資料、帳號、私人台詞或本機路徑。
- CC BY-ND / CC BY-SA 資料（教育部辭典等）不改作混入 repo；
  只放自有規則與產生 script，資料由使用者本機下載萃取（見 docs/PLAN.md）。
- 引用文獻與外部專案時附來源連結與授權，區分「文獻結論」與「本專案實測」。

## 工作流程

1. 改規則前先跑回歸：`python3 skill/taiwan-tts-rewrite/check.py "<O 版校準句>"`
   必須無已知問題；lexicon 的 rejected_patterns / rejected_wording 不得重新出現。
   check.py 讀 lexicon 產生標記，不另維護清單。
2. 每次人工試聽裁決，當回合寫回三處：lexicon.json（label/strategy/status 附
   證據：裁決原意、日期、引擎）、cases.json（新案例）、相關文件。只寫散文
   不算留下來。寫回後跑 selftest.py（含 lexicon 與 cases 一致性檢查）。
   試聽採 XAB 協定（docs/LISTENING.md）。
3. synth adapter 介面：台詞進、音檔出，參數（voice / speed / language）顯式傳入；
   rewrite / audit / loop / learn 不得 import 特定後端。
4. 提交前檢查：JSON 可解析、check.py 對 O 版與原稿的輸出符合預期、
   無音檔與個人資料、CHANGELOG.md 有對應條目。
5. 在 branch 上工作並開 PR 說明證據與影響；merge 與公開發布由維護者裁決，
   agent 不自行 merge。

## 目前待辦（依 BLUEPRINT.md 分期）

已完成：P1 文件同步/check 改讀 lexicon/loop 三級停止/異讀挖掘
script/探針 v2 語料/XAB 協定；P2 逐音節能量 audit/adapter 雙後端
+IR 降級/稽核日誌/迴歸集/小說挖掘/dict 退役標記；P3 引擎體檢
探針計畫工具；v0.4.0 逐段管線（segment_audit）+局部語速+analyze
風險因子（句尾捲舌/鼻韻尾/ㄖ聲母）+lexicon LX027–LX033；
真辭典異讀挖掘已實跑（異讀表 143 條，docs/HETERONYM-TABLE.md，
比較兩岸同讀已移出候選）。lexicon 現 36 條（verified 22、
pending 14，異讀軌 5）。selftest 34+ 項（以輸出為準）。

1. XAB 首跑：曝光序研究/垃圾/星期/異讀表前 20/場期族，照
   docs/LISTENING.md 寫回裁決；雖然與 LX028–LX033 pending 條目
   A/B（風很大/到市場/繞/長桿子/這件事）併入。
2. 探針 v2 合成重測 + control 正常帶校準（排程合成）。
3. MFA 安裝 spike（docs/AUDIT-ALIGNMENT.md，待維護者裁決同意）→
   audit 逐音節正解；r 音 F3。
4. g2pW／ASR 回辨初篩／Common Voice zh-TW 真人對照分布校準
   （授權與接入方式確認後）。
5. 句尾降速盲聽 A/B 與場期族（場/期聲調差整族）試聽，
   裁決寫回 lexicon/cases/文件。
6. P3：風險預測模型、第二聽者、台語擴充（依累積量再定）。
7. 文獻驗證實驗（2026-12-31 深度研究，見 docs/LITERATURE.md 第 5 節，
   依價值排序）：(1) 顯著性排序 XAB（異讀錯 vs 強捲 vs 大陸輕聲
   vs 兒化，同句四版本標記差異字，裁決 H4）；(2) 句尾降速盲聽
   A/B（捲舌字句尾 × 降速 0/-10/-20% × 句尾助詞，裁決 H6 降速
   方向，防反效果）；(3) 人設目標三檔（全平/輕捲/中捲 × 日常/
   教學文本 CMOS，定 H1 目標）；(4) 平替 vs 改寫 vs 注音標註
   雙評（韻律自然度＋讀音正確，裁決 H3）；(5) 觸發矩陣（同一
   捲舌字 × 位置/長度/標點/語域，CoG＋盲聽，驗 H2 是否集中）。
