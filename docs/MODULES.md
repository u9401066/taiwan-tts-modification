# 台灣腔 TTS 模組化架構（2026-12-31 依 skill 目錄實際檔案更新）

模組都在 `skill/taiwan-tts-rewrite/`；程式權威是 lexicon.json
（現 36 條：verified 22、pending 14，異讀軌 5），rules.json 為
證據敘事層，dict.json 已標 superseded。selftest 現 34+ 項
（以輸出為準）。

## 模組清單與狀態
1. **analyze.py**（已運作）：程式化文本分析——詞庫最長匹配、捲舌字
   盤點與密度、韻母/語域/位置特徵、風險評分、被拒 pattern 偵測；
   v0.5.0 加異讀表 142 條候選命中標記（pending，不自動套用）。
   語意判斷交 LLM，程式不代改。
2. **rewrite.py**（已運作）：只自動套用 auto_apply 的已驗證固定搭配，
   其餘列 needs_llm；輸出 RewritePlan＋IR（目標讀音中間表示，
   依 profile 能力表降級）。
3. **check.py**（已運作）：合成前必跑的快速檢查，標記由 lexicon
   產生（不另維護清單）；pending 另列提醒，trigger_contextual
   長文本放寬、異讀軌不放寬。
4. **loop.py**（已運作）：自主迴圈控制器（狀態機），合成與審查由
   外部注入；三級停止條件（已知清零＋離群通過＋顯著性未觸發），
   已知觸發無自動改法類交人工。
5. **audit.py**（已運作，過渡版）：逐音節四指標（能量切分粗對齊，
   非 MFA 音素級）；整段 CoG 只作相對排序，裁決欄位永遠 null。
6. **segment_audit.py**（已運作，v0.4.0）：逐段切段（每段上限約
   40 字）＋逐段 audit＋注入式逐段合成（局部語速、單段重做）；
   v0.5.0 加 segment 語速關卡。
7. **adapters.py**（已實作，雙後端）：synth adapter 與 backend
   profile（能力表 input_capabilities）＋IR 降級（degrade_ir）；
   執行層唯一出口，其他模組不 import 特定後端，合成本身由
   agent 注入。介面：台詞進、SynthResult 出，voice/speed/language
   顯式傳入並記錄（校準單位）。
8. **calibrate.py**（已運作）：由人工裁決標籤算 backend/voice
   目標區間；樣本不足或區間重疊明說不可靠。換 backend/voice/speed
   重新校正。
9. **selftest.py**（已運作）：安裝後自我驗證，現 34+ 項（一致性、
   顯著性、雙軌、loop 三關、adapter、逐段管線等），全過 exit 0。
10. **tn.py**（v0.5.0 原型）：文字正規化層，analyze/rewrite 前處理
    數字、日期、單位等唸法正規化；原型階段，覆蓋不宣稱完整，
    產出仍走雙軌判定與試聽權威。

learn（裁決寫回 lexicon/cases/文件＋門檻校準）是流程而非單一模組：
裁決當回合寫回三處並跑 selftest，見 AGENTS.md 工作流程。

## audit 原理
- zh/ch/sh 與 z/c/s 的差別在摩擦音頻譜：捲舌能量偏低頻、平舌偏高頻。
- v0 整段指標實測（2026-12-30 同文，同一 Meta TTS 聲線）：字正腔圓 4340Hz、K 4736、
  O 定案 5280、L 全平 5633。排序與人工聽感一致，O 落在目標區。
  門檻須按 backend 分別校準（例：luroufan 約 3000Hz 是其音色特性，不是捲舌警報）。
- v1 逐音節（audit.py 能量切分過渡版已實作）：已知台詞文字切音節，
  MFA 音素級對齊為正解待 spike；
  每個 zh/ch/sh/r 音節算摩擦重心與時長，給 0-1 捲舌分數，標出超標字。
- v2 校準：用 A-O 十五版使用者裁決當標籤，定門檻（太捲/可接受/太台灣國語是兩端都要擋）。
- 備選：預訓練音素辨識模型（wav2vec2/MMS）直接輸出 IPA，偵測 ʈʂ/ʂ/ɻ；
  較重、需下載模型，v1 頻譜法先行驗證。

## 自主改進迴圈
台詞 -> rewrite -> synth -> audit 逐字分數
  -> 超標字查避開清單改寫（無清單則依規則提候選）-> 重合成（上限 3 次）
  -> 全段分數落入 O 區間才交付；新觸發字自動提案入 rules（pending，等使用者裁決轉 verified）

## 待推敲
- 對齊工具選型（能量切分過渡中；MFA 安裝 spike 待裁決，whisper 字級時間戳為備選）
- r 音（日/認）與 zh/ch/sh 分開評分：r 看 F3 降低
- 門檻校準需要更多使用者裁決樣本（每晚日記就是累積場）
