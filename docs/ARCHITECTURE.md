# 架構設計：從文獻基礎到自主處理套件

版本：v0.1（2026-12-30）
定位：給 Muse 等 AI agent 使用的自主套件。輸入一段中文台詞，套件自行分析、
改寫、合成、審查、修正，落入台灣自然梯度才交付；人類只在「新規則裁決」
與「門檻校準」兩個關卡介入。

設計順序不可顛倒：**文獻基礎 → 可量測的分析變項 → 決策規則 → 自主迴圈**。
沒有文獻或試聽證據支撐的指標，不進自主決策，只進實驗紀錄。

## 1. 文獻基礎如何決定架構

完整文獻整理見 [LITERATURE.md](LITERATURE.md)。每條文獻結論都必須落到
一個可量測變項與一個模組責任，否則只是裝飾：

| 文獻結論 | 量測變項 | 負責模組 |
|---|---|---|
| 台灣捲舌是梯度近合流，非消失；說話者分合流／中間／對比三群 | 目標區間（兩端都要擋：太捲、太台灣國語），不是單一門檻 | audit、loop |
| CoG 頻譜重心是學界標準量測；台灣捲舌 CoG 高於北京 | 逐音節摩擦 CoG、平翹 ΔCoG | audit |
| 合流受韻母環境制約：[a] 前易合流，舌尖韻 [ɨ]、[o] 較保留 | 韻母類別（apical / a / o / u / 其他） | text-analysis、probe |
| 正式／朗讀語域放大對比；口語、自發語音合流較多 | 語域標記（正式複合詞 vs 日常口語）、句式口語化程度 | rewrite |
| 過度矯正存在：平舌字被捲回去（hypercorrection） | 非捲舌字（x/q/s 類）的摩擦時長與重音異常 | audit |
| 聽者感知不只靠 CoG，也靠時長、F2 過渡、重音等輔助線索 | 摩擦時長、音節時長比、能量、F0 | audit |
| r 弱化、兒化消失是台灣腔的一部分 | r 音節 F3、兒化詞清單 | text-analysis、audit |
| 華語韻律可逐字控制（音高／時長／能量／停頓），對齊是前提 | 逐字對齊邊界、停頓位置、重音位置 | synth、audit |

本專案實測與文獻的對照（2026-12-30）：觸發集中在少數詞（踏實、下去）
加重音節奏、孤立探針量不出觸發、摩擦時長可能是穩指標——三者都指向
「語境與韻律」而非「詞的固定屬性」，架構因此以**逐音節語境分析**為核心，
不做靜態黑名單了事。

## 2. 分層架構

```
┌─ L4 學習層 learn ─────────────────────────────────────────────┐
│ 人工裁決寫回 / 門檻校準 / 規則升降級 / 回歸測試 / 聲線漂移重驗   │
├─ L3 執行層 loop + synth ──────────────────────────────────────┤
│ 迴圈控制（上限、停止條件）/ 後端 adapter / 候選生成與挑選        │
├─ L2 決策層 rewrite ───────────────────────────────────────────┤
│ 風險評分 / 改寫規劃（避開＞保留＞平替）/ 語意與台灣慣用約束       │
├─ L1 分析層 analyze ───────────────────────────────────────────┤
│ 文本分析（分詞、讀音、韻母環境、位置、語域）                    │
│ 音訊分析（對齊、CoG、時長、重音、r 的 F3、ASR 初篩）           │
├─ L0 知識層 knowledge ─────────────────────────────────────────┤
│ 文獻結論 / rules.json / dict.json / cases.json / 校準檔案       │
└───────────────────────────────────────────────────────────────┘
```

依賴方向只有向下：上層可讀下層，下層不知道上層存在。
synth adapter 是唯一碰外部 TTS 的地方；換後端只換 adapter 與校準檔案。

## 3. 模組介面（資料契約）

所有模組間傳遞 JSON，可序列化、可存檔重播、可被其他 agent 檢查。
音檔本身不進 repo，契約中只留本機路徑與 hash。

### 3.1 text-analysis → ScriptAnalysis
```json
{
  "text": "原始台詞",
  "syllables": [
    {"char": "踏", "pinyin": "ta4", "initial": "t", "final_class": "a",
     "position": "word_initial", "word": "踏實", "register": "formal_compound"}
  ],
  "retroflex_syllables": ["實"],
  "density_per_100": 31.6,
  "known_triggers": [{"word": "踏實", "rule": "R22", "action": "改安穩"}],
  "reading_differences": [{"word": "研究", "tw": "yan2 jiu4", "replace": "言舊"}]
}
```

### 3.2 rewrite → RewritePlan
```json
{
  "original": "…", "rewritten": "…",
  "edits": [{"span": "踏實", "to": "安穩", "strategy": "avoid", "rule": "R22"}],
  "constraints_checked": ["taiwan_idiomatic", "semantic_preserved",
                          "flat_substitutes_max_1", "no_rejected_patterns"]
}
```
策略順序固定：`avoid`（改用詞）＞ `keep`（保留輕微捲舌）＞ `flat`（平替救急）。
任何 edit 都必須能指出依據的 rule id；無依據的改寫不准進自主迴圈。

### 3.3 synth adapter → SynthResult
```python
def synthesize(text: str, *, backend: str, voice: str, speed: float,
               language: str = "zh-TW") -> SynthResult
# SynthResult: {audio_path, audio_hash, backend, voice, speed, text, created_at}
```
後端候選：`meta_tts` / `openai_tts` / `bluemagpie` / `luroufan`。
每次合成的 backend/voice/speed 必須記錄——它們是校準單位，缺一不可重現。

adapter 實作狀態（2026-12-31 更新）：adapters.py 已實作雙後端
profile＋能力表＋IR 降級（degrade_ir），loop 仍以注入函式接收
合成（adapter 不綁特定後端 SDK），selftest 覆蓋 meta 降級替換、
luroufan 異讀 no-op 不繼承、profile 能力表完整與注入合成回
SynthResult。adapter 必須宣告能力表
`input_capabilities`（由弱到強，見 GENERALIZATION.md）：純文字／
文字＋語速音高參數／SSML 停頓標記／注音拼音音素標註／自然語言
prompt／參考音訊。profile 必備欄位：`engine_id`、`voice_id`、
`version`、`date`、`deterministic`、`native_taiwan_reading`、
`cog_baseline`、`delta_scale`、`repeats_needed`、
`prosody_baseline`、`verified_scope`、`input_capabilities`。
IR（目標讀音序列，BLUEPRINT §2.7）依能力表降級：注音／SSML
標註 ＞ 真詞避開 ＞ 同音替換（限異讀軌、密度上限）＞ prompt
輔助 ＞ 保留；找不到等價手段明標無法轉化，不假裝等價。
LoopTrace 記錄降級路徑與引擎版本。新引擎先跑泛化矩陣建
profile，不得繼承其他引擎的 verified（實證見 GENERALIZATION）。

### 3.4 audit → AuditReport（逐音節）
```json
{
  "overall_cog_hz": 5280, "verdict": "in_taiwan_gradient",
  "syllables": [
    {"char": "實", "cog_hz": 4600, "frication_ms": 180,
     "duration_ratio": 1.3, "energy_db": -12.1, "retroflex_score": 0.82,
     "flag": "over_retroflex"}
  ],
  "stress_flags": [{"char": "晚", "reason": "duration+energy 突出"}],
  "calibration_profile": "meta_tts/<voice>/speed95"
}
```
`retroflex_score` 是 0–1 綜合分數（CoG＋摩擦時長＋重音，權重由裁決案例校準），
不是單一 CoG 門檻。r 音節另看 F3，不與 zh/ch/sh 混算。

### 3.5 loop → LoopTrace
```json
{
  "iterations": [
    {"n": 1, "text": "…", "audit_verdict": "over_retroflex",
     "flags": ["踏實"], "action": "avoid:踏實→安穩"}
  ],
  "stop_reason": "in_gradient | max_iterations | needs_human",
  "final": {"text": "…", "audio_hash": "…"}
}
```

### 3.6 learn → Verdict / CalibrationProfile
人工裁決一律結構化存檔：聽了哪一版、哪個字有問題、裁決原意、日期。
CalibrationProfile 以 `backend/voice/speed` 為 key，存目標區間、
指標權重、觸發清單版本、校準樣本數。換聲線＝新 profile，不繼承舊門檻。

## 4. 自主迴圈狀態機

```
台詞 → text-analysis → 風險評分 → rewrite → synth → audit
  ├─ 落入台灣梯度 → 交付（附 LoopTrace）
  ├─ 超標且有已知改法 → 套用改寫 → 回到 synth（上限 3 次）
  ├─ 超標但無已知改法 → 產生候選改法（pending）→ 交人工試聽裁決
  └─ 太平（台灣國語端）→ 還原被平替/過度避開的詞 → 回到 synth
```

停止條件與安全閥（三級用途，P0-2；實作狀態：loop.py 三級停止
條件已實作，交付判定不讀絕對分數）：
- audit 指標三級：離群擋（相對倍數離群才擋交付）、排序
  （delta/CoG 只排試聽與修正順序）、裁決（只有人工試聽，
  AuditReport 裁決欄位永遠 null）。量測須標 `measurement_type`
  （同文本 delta／跨句絕對／逐音節），不可混用門檻。
- 交付判定＝已知問題清零 AND 離群檢查通過 AND 顯著性未觸發；
  雙軌分開：異讀軌清零才交付、不因長文本放寬，捲舌軌依顯著性
  分流（trigger_contextual 長文本可保留）。
- 上限 3 次重合成；仍不過就交人工，不無限迴圈、不默默交付超標品。
- 新觸發字、新改法一律 `pending`；自主迴圈可以「提案」，不能「驗證自己」。
- **已知觸發、無自動改法類**（例：老師，trigger/verified 但
  replacement 為空）：與未知觸發區分——已知它會捲、但沒有經
  試聽驗證的固定改法。迴圈行為：不自動套用、不平替、不默默
  交付；標 needs_llm 依語境提案改法（提案 pending），或停下來
  交人工裁決。短台詞嚴格處理，長文本亦不自動放寬（非
  trigger_contextual）。
- 逐次合成不穩定是普遍現象、非觸發指標（LITERATURE 假設 4
  已否證）；隨機引擎多次合成取中位數，deterministic 引擎不需重複。
- 語意約束優先於腔調：改寫改變意思或不是台灣慣用講法，一律退回。

## 5. 自主程度分級（交付標準）

| 等級 | 能力 | 人類介入 | 狀態 |
|---|---|---|---|
| A0 | 人工改寫、人工試聽 | 全程 | 已超越 |
| A1 | checker 擋已知問題（rules/dict） | 試聽裁決 | **已達成** |
| A2 | audit 逐字標出哪裡捲、捲多少 | 看標記裁決 | 原型 v0（整段）→ v1 逐字 |
| A3 | 閉迴圈自動修正已知觸發，落入梯度才交付 | 只裁決新規則 | 目標 |
| A4 | 跨後端自動校準、新詞風險預測 | 抽查 | 遠期 |

A3 是本套件的定義性目標；A4 需要探針語料累積到能做風險預測才談。

## 6. 分析方法：探針語料設計

孤立探針已證明無效（見 probe-2026-12-30.md）。語境探針採因子設計，
每個因子都有文獻或實測依據。v1 全量（232 次）已完成，v2 語料
見 probes/context-probe-v2.json，設計修正依據 CONVERGENCE
C2/C8、L11、L14 與 PROBE-DESIGN 修正節：

- **聲母**：zh / ch / sh / r，對照 z / c / s 與 x / q（過度矯正檢查）
- **韻母環境**：舌尖韻 [ɨ]、[a]、[o]、[u]、其他（文獻：制約合流）
- **位置與邊界避開**：目標詞在句中，且避開句尾邊界兩音節
  （邊界拉長涵蓋末兩音節，污染量測；L14）；句尾位置效應另以
  專門實驗量（CONVERGENCE 實驗六），不混入主探針。
- **同段無平翹對立**：同一段不放平翹對立詞（促發會放大對比，L11）。
- **語域／文體因子**：正式複合詞 vs 日常口語詞；文體（日常口語
  vs 公告體）列因子欄位，公告體對照屬實驗五，不混入 v2 基線。
- **配對控制**：每詞 3 個控制詞（自然共現挑選：同句法位置、
  日常搭配、盡量無捲舌／平舌聲母），delta＝目標中位數－3 個
  控制中位數的中位數；每控制句帶 control 正常帶旗標欄位，
  控制 CoG 落在正常帶外時 delta 標不可信、換控制詞重測
  （v1 假陰性／假陽性主因是控制句污染，C8）。
- **重複次數依 deterministic**：隨機引擎 medial 5 次、control
  各 3 次取中位數；deterministic 引擎各 1 次（泛化測試實證
  其逐次變異為 0）。
- **後端變項**：backend × voice × speed，每組合一份校準檔案；
  delta 與門檻不跨引擎共用。

指標組合（CoG＋摩擦時長＋重音）以人工裁決為標籤校準，
報告 precision / recall（抓觸發字）與排序相關（分數 vs 聽感），
不只報平均數。delta 只排試聽順序、永不自動標籤；試聽採 XAB
成對比較＋固定錨點＋標露餡字（LISTENING.md）。探針結果寫回
知識層，成為新詞風險預測的訓練資料。

## 7. Muse agent 使用方式（套件形態）

```
taiwan-tts-modification/
  skill/taiwan-tts-rewrite/   # agent 入口：SKILL.md + rules/dict/cases + check/audit
  docs/                       # 文獻、架構、模組、探針紀錄
  （規劃）src/ analyze / rewrite / synth / audit / loop / learn
  （規劃）profiles/ 各 backend 校準檔案
  （規劃）probes/ 語境探針語料與量測結果（文字與數字，無音檔）
```

agent 工作流（寫進 SKILL.md，agent 不靠記憶）：
1. 合成中文台詞前必跑 checker；有已知問題先改寫。
2. 合成後跑 audit；超標依迴圈規則自動修正，上限 3 次。
3. 遇到新觸發或無已知改法（含已知觸發無自動改法類，如老師）：
   產出候選與試聽檔，問人類一句裁決，當回合把裁決寫回三處：
   lexicon.json（唯一程式權威）／cases.json／文件；check.py
   改讀 lexicon，不再另維護清單。rules.json 為證據敘事層。
4. 交付時附 LoopTrace 摘要：改了什麼、依據哪條規則、audit 分數。
5. 不可逆動作（發布、merge、刪規則）一律先問人類。

## 8. 里程碑與驗收

1. **文獻基礎定版**：LITERATURE.md 每條結論有來源、有量測變項對照。
   驗收：架構每個指標都能指回文獻或實測證據。
2. **語境探針 v1/v2**：v1 全量 232 次已完成（delta 排序成立、
   控制句污染已知）；v2 語料已備，待合成重測假陰性是否消失。
   驗收：已知組排序與裁決一致、不誤殺 acceptable_slight 詞。
3. **audit v1 逐字版**：對齊＋逐音節評分。驗收：標記位置與人工指出一致。
4. **adapter 雙後端**：同一迴圈跑兩個 backend，證明換後端只換 profile。
5. **loop A3 原型**：已知觸發全自動修正交付；新觸發正確停下來問人。
6. **套件封裝**：src 模組化、profiles、probes 目錄、SKILL.md 更新到 A3 流程。

## 9. 風險與邊界

- 單一聽者校準是目前最大限制：`verified` 是「這位聽者＋這條聲線」的結論，
  不是台灣人普遍聽感；擴大聽者前，文件必須明說。
- CoG 受錄音頻寬與 vocoder 影響，跨 backend 數字不可比（luroufan 假警報）。
- 改寫修不了聲線韻律；重音問題只能靠斷句、改用詞間接處理。
- 合成音檔不進 repo；量測可重現性靠文字、參數與 hash，不靠音檔散布。

## 10. 廣收調查納入（2026-12-30，見 RESEARCH-SURVEY.md）

1. **文字端決定讀音**：成功專案（BlueMagpie v2、BreezyVoice、PrimeTTS、
   Guā-hâng）收斂於「文字端決定讀音、聲學模型只管音色」。目標讀音序列
   做成 backend 無關中間表示（IR），再降級成注音／拼音標記或同音字；
   synth adapter 預留注音提示欄位，改寫與標註兩路線共用詞庫。
2. **異讀／捲舌雙軌**：感知顯著性最高的是離散異讀（垃圾類一聽即知），
   不是捲舌程度。詞庫分異讀軌（對錯，優先）與捲舌軌（程度微調）；
   異讀候選由辭典差異本機挖掘，授權邊界同 PLAN.md。
3. **韻律維度獨立評分**：輕聲在台灣是第五調非弱化（Huang 2018），
   audit 新增輕聲相對時長／強度指標；句尾拉長台灣編碼與大陸相反
   （強邊界→音節更短＋停頓更長，涵蓋末兩音節），探針目標詞避開
   邊界兩音節，控制句以口語詞頻共現挑選（COCT）。
4. **試聽協定**：CER 已飽和且換評審翻轉、MOS 不可跨批次比；改成對
   比較＋固定錨點＋標出露餡字（XAB 改良版），直接產觸發字級裁決。
5. **verified 不跨引擎繼承**：詞庫條目必填引擎／聲音／版本／日期；
   同音替換有韻律成本（外部盲聽實證），維持 O 版順序。
6. **稽核日誌**：append-only 記錄原文／替換後／觸發規則／音檔 SHA；
   BlueMagpie 公開 eval 句集作迴歸集，Common Voice zh-TW（CC0）作
   真人對照分布。

## 11. 收斂調整 P0（2026-12-30，見 CONVERGENCE.md）

1. **資料一致性（P0-1）**：selftest 檢查 lexicon 標籤與 cases 試聽裁決
   不矛盾；裁決寫回當回合跑 selftest。認真事件（裁決可接受但詞庫
   一度仍 avoid，現已修正為 keep/acceptable_slight）為此檢查的回歸案例。
2. **audit 三級用途（P0-2）**：離群擋（相對倍數離群才擋交付）、
   排序（delta/CoG 只排試聽順序）、裁決（只有人工試聽）。迴圈停止
   條件改為「已知問題清零＋離群通過＋顯著性未觸發」，不讀絕對分數。
3. **顯著性模型進資料契約（P0-3）**：ScriptAnalysis 加
   `salience_context`（文本長度、語域、位置）；lexicon
   `context_condition` 結構化（trigger_contextual 依長度×語域分流）；
   異讀軌不因長文本放寬。
4. **韻律拆二指標**（修正第 10 節）：輕聲相對時長／強度（第五調）
   與邊界音節／停頓比，分開評分，不再合稱「句尾拉長」。
5. **雙軌停止分開**：異讀軌清零才交付；捲舌軌依顯著性分流。
   verified 分層承諾：一鍵安裝保證流程與已知規則，引擎專屬條目
   標明適用範圍。

## 12. 逐段管線與局部語速（v0.4.0，2026-12-31 試聽定案）

整段 audit 對長文本失效（538 字整段逐音節切分：語音段與子句數不符、
對齊不可靠、flag 大量假候選、耗時逾 2 分鐘）。正式路線改為逐段：

- **切段**（`segment_audit.split_segments`）：段落→子句（標點保留段尾）→
  過短合併→超長硬切（上限約 40 字），每段附 index 與原文 char span。
  段是子句級、不是詞級；只在標點處切，拼接點藏在自然停頓裡。
- **逐段合成**（`segment_synth`，注入式 `synth_fn(text, speed)`）：
  每段獨立音檔、對齊精確；逐段 audit 後 ffmpeg concat。拼接縫經
  人工試聽確認不明顯（2026-12-31，含故意拉大的 95→82 速度差）。
  flag 段用 `redo` 只重做該段（改寫或調速），其餘段不動。
- **對舊整段音檔**（`audit_segments`）：VAD 範圍內依字數比例粗對齊，
  只能排試聽優先序、不能定位裁決；定位須逐段合成或 MFA。
- **局部語速**：純文字引擎無 SSML 局部參數，逐段指定 speed 即局部
  語速。手段順序：**改寫避開優先、降速第二、可疊加**。降速不只
  拉長音節，還鬆開重音與摩擦、消除句尾捲尾音（實測 speed 82）。
  句尾捲舌／高風險段降速 82–88，其餘維持基準速，速度差建議 ≤10；
  代價是該段聽感較鄭重，只用於問題段。
- **analyze 風險因子**（確定性標記，不裁決）：句尾捲舌
  `clause_final_retroflex`（子句末捲舌字，舌尖韻事/是/實/十/日/師等
  `apical=true` 風險更高，邊界拉長加捲尾音）、ㄢ/ㄤ 鼻韻尾
  `nasal_final`（韻尾拉長放大捲感，與真人合流方向相反，引擎專屬）、
  ㄖ 聲母 `r_initial`（r 音類本聲線易重捲，量測看 F3 非 CoG）。
  流程：analyze 標風險段→改寫或降速→逐段 audit 複查→人工試聽裁決。
- audit.py DP 加 beam 剪枝（狀態限期望位置 ±60 幀），長文本整段
  audit 由 >2 分鐘降至約 5 秒，逐段 audit 約 2.6 秒（538 字實測）。

## 12. v0.5.0 新增（2026-12-31）

- **analyze 異讀表命中**：analyze 除 lexicon 36 條（verified 22、
  pending 14，異讀軌 5）外，另對異讀表 142 條候選
  （docs/HETERONYM-TABLE.md／heteronym-table.csv）做命中標記；
  候選全 pending，未經 XAB 試聽不自動套用、不升 verified。
  比較經查證兩岸同讀，不在候選內。
- **TN 層原型**：文字正規化（text normalization）層原型，
  在 analyze/rewrite 前處理數字、日期、單位等唸法正規化，
  產出仍走雙軌判定與試聽權威；原型階段不宣稱覆蓋完整。
- **segment 語速關卡**：segment_audit 逐段管線加語速關卡——
  逐段 speed 指定與單段重做（redo）之外，交付前檢查各段語速
  落在校準範圍，超界段重合成或交人工；語速是校準單位的一部分，
  換語速不繼承原門檻（原則 5）。
