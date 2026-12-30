# AGENTS.md — 協作 agent 接手規範

本 repo 由多個 AI agent 與人類維護者協作。接手前先讀 README.md、docs/MODULES.md 與
skill/taiwan-tts-rewrite/SKILL.md；規則的權威來源是 rules.json，散文只是說明。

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
5. **門檻按 backend 分別校準。** CoG 門檻、觸發字清單都綁聲線與合成器；
   rules 中 backend 特有的條目要標明 backend，不得把單一聲線的數字寫成通則。
6. **替換須聲母、韻母核、聲調三者吻合。** 找不到乾淨替換就改用詞避開，不要硬替。
   避開用詞本身必須是台灣慣用講法。

## 資料與授權紀律

- 不提交 TTS 合成音檔（條款出處未明）；試聽證據只留台詞、版本代號與裁決文字。
- 不提交個人資料、帳號、私人台詞或本機路徑。
- CC BY-ND / CC BY-SA 資料（教育部辭典等）不改作混入 repo；
  只放自有規則與產生 script，資料由使用者本機下載萃取（見 docs/PLAN.md）。
- 引用文獻與外部專案時附來源連結與授權，區分「文獻結論」與「本專案實測」。

## 工作流程

1. 改規則前先跑回歸：`python3 skill/taiwan-tts-rewrite/check.py "<O 版校準句>"`
   必須無已知問題；被拒 pattern（四情、可四、聰辭、利記、早桑等）不得重新出現。
2. 每次人工試聽裁決，當回合寫回三處：rules.json（附證據：版本、裁決原意）、
   cases.json（新案例）、check.py 的 FLAGGED / REJECTED。只寫散文不算留下來。
3. synth adapter 介面：台詞進、音檔出，參數（voice / speed / language）顯式傳入；
   rewrite / audit / loop / learn 不得 import 特定後端。
4. 提交前檢查：JSON 可解析、check.py 對 O 版與原稿的輸出符合預期、
   無音檔與個人資料、CHANGELOG.md 有對應條目。
5. 在 branch 上工作並開 PR 說明證據與影響；merge 與公開發布由維護者裁決，
   agent 不自行 merge。

## 目前待辦（依序）

1. 語境探針重跑 24 詞（載體句固定），以人工裁決校準「重心＋摩擦時長＋重音」指標組合。
2. audit v1：逐字對齊（whisper 字級時間戳或 forced alignment）後逐音節評分、標出超標字；
   r 音與 zh/ch/sh 分開評分。
3. synth adapter 介面定版，至少接兩個後端驗證「換後端不改其他模組」。
4. loop 原型：audit 超標 → 查避開清單改寫 → 重合成（上限 3 次）→ 仍不過才交人工試聽。
