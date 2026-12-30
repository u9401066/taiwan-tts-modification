# Taiwan TTS Modification — 專案規劃

版本：v0.1 規劃稿（2026-12-30）
定位：不是新 TTS 模型，而是 **Agent plugin**：讓 AI agent 在呼叫主流 TTS 前，
自動把台詞改寫成「該聲線會唸出台灣讀音」的輸入文字，並附查詢、審查、驗證、入庫流程。
合成層做可換後端的 adapter（Meta TTS / OpenAI TTS / BlueMagpie / luroufan），
rewrite / audit / loop / learn 不綁合成器；觸發字與門檻按 backend 分別校準。

## 0. 問題定義與已知證據

- Meta TTS 聲線完整、音色語調佳，但中文讀音偏大陸腔（星期 xīngqī、垃圾 lājī、研究 yánjiū）。
- 同音字改寫實測有效：垃圾→勒色、星期→星奇、研究→言舊（台灣 yánjiù，聲調必須吻合，
  言究 yánjiū 是錯的）。改寫救得了「讀音」，救不了聲線本身的捲舌/兒化/句調。
- luroufan-tts（Apache-2.0、3.33MiB 離線）讀音台灣但機械音重；BlueMagpie-TTS v2
  （Apache-2.0、台灣國語+台語）為備選引擎。兩者都不取代 Meta 聲線完整度。
- 既有同類專案皆非 Meta 專用：greateyin/fishaudio-tts（Agent Skill+台灣字典，綁 Fish
  Audio 音素標籤，Meta 不吃）、jt-live-whisper（教育部辭典+g2pW+試聽，188 句疑似念錯
  119→26 處）、ai-muninn lexicon（80 條，結論：只有試聽能判定）。

## 1. 資料源盤點（授權與取得）

| 資料源 | 內容 | 授權 | 取得 | 用途/注意 |
|---|---|---|---|---|
| 教育部《重編國語辭典修訂本》《簡編本》 | 台灣權威讀音（注音/拼音）、15 萬詞條 | CC BY-ND 3.0 TW（可重製散布含商用，**禁止改作**，須標示） | 教育部國語辭典公眾授權網下載 xlsx；**禁止爬站/API 連結** | 台灣讀音真相來源。ND 意味不能改作後散布辭典內容本身；本專案只萃取「詞→讀音」事實對照並標示出處，散布前需再確認 ND 邊界，必要時只散布差異表+產生 script，讓使用者自行下載原資料 |
| 萌典 moedict（g0v） | 教育部辭典的 JSON 化、API `moedict.tw/uni/<字>` | 資料整理 CC0（g0v/moedict-data）；底層辭典仍 CC BY-ND | GitHub g0v/moedict-data / API 查詢 | 開發期查詢方便；正式管線以官方下載為準，避免依賴第三方 API |
| 《兩岸常用詞典》/兩岸差異用詞 | 兩岸讀音/用詞差異 | 紙本有著作權；教育部簡編本附錄「兩岸常用詞語對照表」由中華文化總會授權提供 | 附錄線上查閱；fishaudio-tts 的 build_zh_tw_dict.py 以《兩岸詞典.csv》自建字典 | 差異候選種子；不可整包複製散布，只取差異事實並標示 |
| g2pW（GitYCC/g2pW） | 多音字消歧（BERT，台灣辭典讀音） | Apache-2.0（程式+權重） | GitHub / PyPI g2pw / HF ONNX | 上下文判讀多音字；注意其讀音跟隨台灣辭典，正合本專案 |
| fishaudio-tts 字典 | zh-custom.json 台灣精選詞、zh-polyphones.json | 專案授權待逐檔確認（引用 phrase-pinyin-data/jieba） | GitHub greateyin/fishaudio-tts | 種子詞表參考（垃圾 le4 se4、研究 yan2 jiu4、企業 qi4 ye4…），入庫前逐條試聽驗證，不整包搬 |
| BlueMagpie tables | g2p_lexicon/g2p_words/pronunciation_memo/zh2tw.json | Apache-2.0（第三方：MFA 辭典 CC BY 4.0、台語辭典 CC BY-ND 3.0 TW 未修改檔） | GitHub OpenFormosa/BlueMagpie-TTS-v2、HF（權重需申請表） | 台灣讀音表交叉驗證；注意 CC BY-ND 檔案不可改作散布 |
| luroufan-yomi | 台灣音節/聲調/斷句預測前端、OOV 表、高頻詞覆寫 | Apache-2.0（語料 Common Voice zh-TW CC0） | GitHub Jakevin/luroufan-tts | 斷句與讀音預測參考；模型太新（2026-12-30 建立），pin 版本 |
| 大陸讀音基準 | pypinyin / phrase-pinyin-data / CC-CEDICT | MIT / CC BY-SA 4.0（CC-CEDICT 部分） | PyPI/GitHub | 與台灣讀音對照萃取差異；CC BY-SA 檔案若散布改作須同授權，隔離存放 |
| 教育部《臺灣台語常用詞辭典》 | 台語讀音/腔調差異 | 開放資料（原檔 CC BY-ND 3.0 TW） | 教育部網站 | 未來台語台詞擴充，v1 不做 |

授權原則：專案本體 Apache-2.0；CC BY-ND/CC BY-SA 資料不改作混入，
以「下載 script + 差異萃取」方式讓使用者在本機產生，repo 只放自有字典與程式。

## 2. 管線設計

```
[1 差異萃取] 台灣讀音表(教育部) × 大陸讀音表(pypinyin/CC-CEDICT)
   → 詞級差異候選（讀音不同才入列），依詞頻排序
[2 替換候選] 對每個差異詞，找聲調完全吻合的同音字串（台灣讀音為目標音）
   → 優先常用字、避免語意干擾字、避免 Meta 本身會誤讀的多音字
   → 無同音字者標記 unfixable（靠斷句/速度緩解或接受）
[3 合成] Meta TTS 以目標聲線合成測試句（詞嵌入自然句子，非孤立詞）
[4 驗證] ASR 回辨（台灣腔 ASR 如 BreezeASR/Whisper zh-TW）比對目標讀音
   + 人工試聽裁決（最終權威，ASR 只做初篩；聲調錯誤 ASR 會自動修正，不可全信）
[5 入庫] status: candidate → asr-pass → verified（人工）/ rejected
   每條記錄：詞、台灣讀音、大陸讀音、替換、聲線、速度、試聽檔 hash、裁決日期
```

輔助規則層（非字典）：輕聲還原（東西/朋友/謝謝靠斷句逼本調）、兒化去除、
數字/日期唸法、一/不變調、三聲連讀、標點斷句密度、速度建議（95 為目前基準）。

## 3. Agent Plugin 封裝

```
taiwan-tts-rewrite/
  SKILL.md          # agent 操作手冊：何時查、怎麼改、怎麼驗證、何時問人
  dict.json         # 已驗證字典（詞為單位、最長匹配）
  rules.md          # 輕聲/兒化/斷句/速度規則
  scripts/rewrite.py  # 自動轉換：輸入台詞 → 輸出改寫後文字+命中報告
  scripts/verify.py   # 批次合成試聽+ASR 回辨，產出裁決清單
  data/             # 差異候選（未驗證，不進正式字典）
```

Agent 工作流：寫台詞 → rewrite.py 套字典 → 未命中且疑似兩岸差異詞 →
查教育部讀音 → 產生同音候選 → 合成試聽 → 使用者裁決 → 入庫。
原則：未驗證不入正式字典；多音字以詞為 key，禁止單字 key（曾/嗆類陷阱）；
最長匹配優先、命中區間鎖定。

## 4. 版本維護

- 本地累積、整包一次發布，避免零碎提交；公開 repo 以 branch + PR 協作，
  merge 由維護者裁決。
- 語意化版本：dict 資料版號與程式版號分開（dict-2026.12.30 / v0.2.0）。
- 每版附 CHANGELOG：新增/修正/淘汰條目數、驗證方式、試聽證據。
- 字典條目淘汰機制：Meta 聲線更新後重驗，rejected 保留紀錄不刪。

## 5. 里程碑

- M0（已完成，2026-12-30）：skill 骨架、rules.json v1.0.0（O 版 pattern 定案）、
  check.py、audit.py 原型 v0、24 詞孤立探針（結論：觸發是語境現象）。
- M1：語境探針（載體句固定、目標詞嵌入）重跑，校準重心＋摩擦時長＋重音指標組合。
- M2：audit v1 逐字對齊評分；synth adapter 介面定版並接兩個後端驗證。
- M3：loop 原型（超標自動改寫重合成）；差異萃取 script + 高頻詞候選批次試聽。
- M4（選配）：台語擴充、更多後端對照。

## 6. 風險與邊界

- 改寫只修讀音，不修腔調韻律；期待管理寫進 SKILL.md。
- Meta TTS 條款出處未明（CREDITS 欠帳），公開散布合成音檔前需確認；
  本 plugin 只散布文字改寫規則，不含 Meta 音檔，風險較低。
- CC BY-ND 資料邊界：散布前法務確認，預設採「script 本機產生」保守路線。
- 同音字可能改變 Meta 語意理解而影響語調，逐條試聽不可省。
