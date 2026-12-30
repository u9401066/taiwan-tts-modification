# 修正與架構完善藍圖（BLUEPRINT）

版本：v1（2026-12-30）
定位：本檔是「具體怎麼修、架構怎麼補完整」的施工圖。依據鏈：
LITERATURE（文獻）→ RESEARCH-SURVEY（廣收調查）→ CONVERGENCE
（57 結論、12 衝突、11 調整）→ 本檔（分期施工＋驗收）。
ARCHITECTURE.md 是設計憲法，本檔是工程排程；兩者衝突時先修憲法再施工。

治理原則（收斂 A+B+F 鏈，不可違反）：
目標是感知梯度、錯誤分異讀/捲舌雙軌、韻律獨立成層、
自動指標只排序不裁決、觸發是語境現象。
自動化修已知問題，人類裁決新規則與門檻。

---

## 1. 現況盤點

### 1.1 模組完成度

| 模組 | 檔案 | 狀態 | 完成度 | 證據 |
|---|---|---|---|---|
| 知識層 詞庫 | lexicon.json（26 條） | 運作中 | 雙軌欄位已補（P1 落地），覆蓋小 | selftest 一致性+雙軌檢查 |
| 知識層 規則 | rules.json / dict.json / cases.json | 運作中 | 三處資料並存，權威邊界模糊（見缺陷 D7） | A–O 裁決結構化 |
| 分析層 文本 | analyze.py | 運作中 | 最長匹配+風險分+顯著性分流（P1 落地）；無分詞/讀音/位置距邊界 | selftest 12 項 |
| 分析層 快速檢查 | check.py | 運作中 | 硬編碼 FLAGGED 與 lexicon 重複且已漂移（D6） | — |
| 決策層 改寫 | rewrite.py | 運作中 | 只套 auto_apply；無 IR、無密度上限檢查、無降級路徑 | selftest |
| 執行層 迴圈 | loop.py | 控制器完成 | mock 驗證；停止條件未實作三級用途（P0 僅文件） | mock 三停止原因 |
| 執行層 合成 | （無 adapter） | 未實作 | agent 自備 synth 注入；無能力表 | VERIFICATION 缺口 2 |
| 分析層 音訊 | audit.py v0 | 原型 | 整段 CoG 單指標、硬門檻 4700/5100、無三級標記 | 排序實測 E10 |
| 學習層 校正 | calibrate.py | 機制完成 | 單指標區間；樣本不足警告正確 | selftest |
| 學習層 回歸 | selftest.py | 運作中 | 12 項（一致性、顯著性、雙軌） | 全過 |
| 安裝 | install.py + manifest | 已驗證 | 本體實裝；無引擎體檢探針、分層承諾未寫入 | VERIFICATION |
| 探針 | probes/context-probe-v1.json v1.1 | 全量跑完 | 232 次；控制句污染已知（C8） | probe-full 報告 |
| 文件 | docs/ 13 份 | 大致齊 | 追溯表過期、假設未標記、§6 未對齊（C12） | CONVERGENCE |

自主等級：A1 已達成；A2 原型 v0（整段）；A3 未達成（缺 adapter+
逐音節 audit+停止條件實作）；A4 遠期。

### 1.2 已知缺陷清單

對照 CONVERGENCE 11 項調整（F1–F3、P0-1..3、P1-4..6、P2-7..8）
與 VERIFICATION 六缺口，逐項標狀態：

| # | 缺陷 | 來源 | 狀態 |
|---|---|---|---|
| D1 | 認真詞庫與裁決不一致 | C12-1 | ✅ 已修（keep）+一致性檢查 |
| D2 | audit 無三級用途標記、loop 停止讀絕對分數 | P0-2 | 文件已定，程式未實作 → P1 |
| D3 | 顯著性未進資料契約（充實 context_condition 文字版） | P0-3/C12-3 | ✅ P1 落地（結構化+analyze 分流） |
| D4 | 詞庫無 track/zhuyin/來源欄位 | P1-4 | ✅ P1 落地骨架；voice/version 待填（不洩聲線代號，見 §6 裁決 4） |
| D5 | 探針控制句污染、目標詞近邊界 | P1-5/C8 | 未修 → P1 探針 v2 |
| D6 | check.py FLAGGED 硬編碼與 lexicon 漂移（認真/事情仍列改用詞，與裁決矛盾） | 本盤點新發現 | 未修 → P1（改讀 lexicon 或退役） |
| D7 | rules/dict/lexicon 三權威並存，SKILL.md 散文亦漂移（認真→用心仍在避開清單） | C12 | 未修 → P1 文件同步 |
| D8 | audit 逐音節未實作（整段 delta 結構限制） | P1-6/缺口1 | 未修 → P2（選型見 §3.4） |
| D9 | synth adapter 未實作、無能力表 | P2-7/缺口2 | 未修 → P2 |
| D10 | 詞庫覆蓋小、異讀軌僅 3 條 pending | 缺口3/C3 | 未修 → P1 挖掘管線 |
| D11 | 校準樣本不足、單聽者單聲線 | 缺口4/5 | 結構限制，靠累積+第二聽者欄位預留 |
| D12 | VERIFICATION 追溯表過期（19 條/1 樣本/探針進行中）、LITERATURE 假設 4 已否證未標、ARCHITECTURE §6 未對齊 | C12-5/6/7 | 未修 → P1 文件同步 |
| D13 | 雖然 pending 長期懸置（量測最不像觸發、無裁決） | C12-2 | 排入下批試聽 |
| D14 | 老師 avoid 無 replacement，迴圈行為未明文分類 | C12-4 | 文件明說「已知觸發無自動改法」類 → P1 |
| D15 | 無稽核日誌、無迴歸集（eval 句集） | 調查採用項 | 未修 → P2 |
| D16 | 安裝無引擎體檢、分層承諾未明文 | F3/C7 | 未修 → P1 |

---

## 2. 目標架構

五層不變（知識/分析/決策/執行/學習，依賴向下、adapter 唯一出口）。
以下逐層規格只寫「補完整」的部分，既有設計見 ARCHITECTURE.md。

### 2.1 L0 知識層

- **lexicon.json 為唯一程式權威**；rules.json 降為證據敘事層
  （規則沿革與裁決原意），dict.json 併入 lexicon 後退役（P2，
  需遷移檢查）；SKILL.md 散文只寫流程不複述清單，杜絕漂移（D6/D7）。
- 詞庫四層不變：core（repo）/ backend profile / user overlay
  （不進 repo）/ candidate inbox（pending）。
- 條目 schema 見 §2.6。

### 2.2 L1 分析層

文本分析（analyze.py 目標輸出 = ScriptAnalysis，§2.6）：
分詞（最長匹配詞庫優先，未命中以字元 n-gram 盤點）、讀音標註
（異讀軌查表、g2pW 補洞為 P3 選配）、韻母/語域/位置特徵、
salience_context、被拒偵測、密度。
音訊分析（audit.py v1 目標）：逐音節四指標（CoG、摩擦時長、
輕聲相對時長/強度、邊界音節/停頓比）+ r 的 F3 + 離群檢查，
輸出 AuditReport 三級標記（§2.6）。整段 CoG 保留為同文本
相對比較工具，標 measurement_type 不混用（C1）。

### 2.3 L2 決策層

rewrite 依序：異讀軌必修（不放寬）→ 捲舌軌依顯著性分流
（短台詞嚴格、長文本放寬 trigger_contextual）→ 密度上限檢查
（標記一句≤3 詞 S9、平替≤1）→ IR 降級（§2.7）。
語意約束（台灣慣用、語意保留）交 LLM，程式只標 needs_llm。

### 2.4 L3 執行層

loop 停止條件（P0-2 實作）：交付 = 已知問題清零 AND 離群檢查
通過 AND 顯著性未觸發；分數只排序。synth adapter 能力表
（注音標註/SSML phoneme/prompt/僅文字）決定 IR 降級路徑，
LoopTrace 記錄降級路徑與引擎版本。

### 2.5 L4 學習層

裁決寫回三處（lexicon/cases/文件）+ selftest 一致性檢查；
裁決紀錄加聽者背景/場合欄位（第二聽者預留，L10/L16）；
calibrate 按 profile 累積，樣本不足降級問人；
稽核日誌 append-only（§3.7）。

### 2.6 資料契約完整 schema

ScriptAnalysis（analyze 輸出，P1 已部分落地）：
```json
{"text": "…",
 "salience_context": {"char_count": 0, "length_class": "short|long",
   "retroflex_relaxed": false, "heteronym_relaxed": false,
   "register": "daily|formal|announcement",
   "cue_cluster_count": 0},
 "hits": [{"word": "充實", "span": [0,2], "track": "retroflex|heteronym",
   "strategy": "avoid|keep|watch|reading_substitute",
   "label": "trigger_contextual|null", "status": "verified|pending|rejected",
   "replacement": "…|null", "auto_apply": false,
   "risk": 0.0, "reasons": ["…"], "needs_llm": true,
   "salience_relaxed": false,
   "dist_to_boundary_syllables": 0}],
 "rejected_patterns": [], "retroflex_chars": [],
 "density_per_100": 0.0, "max_risk": 0.0,
 "verdict": "clean|review|needs_rewrite|blocked_rejected"}
```
verdict 判定：blocked_rejected > needs_rewrite（任一未放寬 hit
risk≥0.5 或異讀軌命中）> review（有 hit）> clean。

RewritePlan：
```json
{"original": "…", "rewritten": "…",
 "ir": [{"span": [0,2], "word": "研究", "zhuyin_target": "ㄧㄢˊ ㄐㄧㄡˋ",
         "degraded_to": "annotation|true_word|homophone|prompt|keep"}],
 "edits": [{"from": "…", "to": "…", "strategy": "avoid", "by": "program|llm",
            "rule": "R22", "track": "retroflex"}],
 "needs_llm": [{"word": "…", "suggestion": "…", "risk": 0.0, "reasons": []}],
 "constraints_checked": ["taiwan_idiomatic", "semantic_preserved",
   "flat_substitutes_max_1", "annotation_density_max_3",
   "no_rejected_patterns", "heteronym_cleared"],
 "density_before": 0.0, "density_after": 0.0}
```

SynthResult：
```json
{"audio_path": "本機路徑（不進 repo）", "audio_sha256": "…",
 "backend": "meta_tts", "voice": "profile 內代號", "speed": 95,
 "language": "zh", "text": "實際送合成文字", "ir_degradation": "homophone",
 "created_at": "ISO8601"}
```

AuditReport（三級用途 P0-2）：
```json
{"measurement_type": "same_text_delta|cross_sentence_absolute|per_syllable",
 "metric_tier": {"outlier_block": {"passed": true, "ratio": 1.0},
                 "ranking": {"score": 0.0, "rank_basis": "delta"},
                 "verdict": null},
 "overall_cog_hz": 5280,
 "syllables": [{"char": "實", "span_ms": [0,0], "cog_hz": 0,
   "frication_ms": 0, "duration_ratio": 1.0, "energy_db": 0.0,
   "neutral_tone_ratio": null, "boundary_ratio": null,
   "r_f3_hz": null, "flag": "over_retroflex|neutral_weakened|boundary|none"}],
 "calibration_profile": "backend/voice/speed",
 "note": "裁決欄位永遠 null：verified 升版只有人工試聽"}
```

LoopTrace：
```json
{"iterations": [{"n": 1, "text": "…", "edits": [], "synth": {},
   "audit_summary": {"outlier_passed": true, "flags": []},
   "action": "avoid:踏實→安穩"}],
 "stop_reason": "delivered|blocked_rejected|needs_human|needs_llm_rewrite|max_iterations",
 "final": {"text": "…", "audio_sha256": "…"}}
```

Verdict（人工裁決，學習層）：
```json
{"word": "老師", "text": "載體句", "label": "trigger",
 "verdict_text": "師非常明顯捲舌", "listener": "primary",
 "context": "probe_listening", "date": "2026-12-30",
 "engine": "meta_tts", "voice_profile": "…", "speed": 95,
 "protocol": "xab_anchor|free_listening"}
```

詞庫條目 schema（P1 已落地骨架）：
```json
{"id": "LX013", "word": "研究", "track": "heteronym|retroflex",
 "strategy": "reading_substitute", "replacement": "言舊",
 "zhuyin_target": "ㄧㄢˊ ㄐㄧㄡˋ", "reading_tw": "yan2 jiu4",
 "reading_source": "dictionary|daily|listening",
 "auto_apply": false, "status": "pending",
 "label": null, "initial": "y", "final_class": "iu",
 "register": "daily", "rule": null,
 "context_condition": {"type": "salience", "short_text": "avoid",
   "long_text": "keep", "long_text_min_chars": 200},
 "source": {"engine": "meta_tts", "voice": null, "version": null,
            "date": "2026-12-30"},
 "evidence": "必填"}
```
規則：heteronym 必附 zhuyin_target；verified 必附 source 全欄位
（voice/version 補齊前標 profile 代號，不寫聲線原始代號進 repo）；
context_condition 結構化後程式才可分流，文字版不算數。

### 2.7 IR 讀音中間表示

IR = 目標讀音序列（詞級注音目標形 + 策略標記），backend 無關。
降級順序（依 adapter 能力表）：注音/SSML 標註 > 真詞避開 >
同音替換（限異讀軌、密度上限、整句試聽）> prompt 輔助 > 保留。
同一詞庫在不同 backend 產出不同降級形，LoopTrace 記錄路徑（P2-7）。

---

## 3. 修正計畫分期

### P1（立即～短期，不需新裁決者已落地）

| # | 項目 | 改哪個檔 | 怎麼改 | 驗收 | 依賴/風險 |
|---|---|---|---|---|---|
| P1-0 ✅ | 詞庫雙軌欄位 | lexicon.json | 全條目 track/source/reading_source，異讀 3 條 zhuyin_target，充實 context_condition 結構化 | selftest 雙軌檢查過 | voice/version 留 null 待裁決 4 |
| P1-0 ✅ | 顯著性分流 | analyze.py | salience_context 輸出；trigger_contextual 長文本（≥200 字）risk 封頂 0.3、needs_llm 解除；異讀不放寬 | selftest 3 新檢查過 | 門檻 200 待實驗四校準 |
| P1-1 | check.py 退役或改讀 lexicon | check.py、SKILL.md | FLAGGED 改由 lexicon 產生（avoid+verified），或標 deprecated 指向 analyze | 認真/事情不再被 check 誤標；selftest 加 check 一致性 | 低風險；二選一見裁決 5 |
| P1-2 | 文件同步包 | VERIFICATION、LITERATURE、ARCHITECTURE §6、SKILL.md、INSTALL | 追溯表更新（26 條/多裁決/探針全量完成）；假設 4 標已否證、假設 1 標部分驗證；§6 對齊配對控制+邊界避開；SKILL 移除認真避開敘述、加老師類別說明；INSTALL 加分層承諾 | 文件間無矛盾敘述（grep 認真/19 條） | 純文件 |
| P1-3 | loop 停止條件實作 | loop.py、selftest | audit 介面改三級：outlier_block 擋交付、ranking 只排序、flags 已知改法才自動修；交付判定不讀絕對分數 | mock 測試：分數差但離群過+已知清零→交付；離群不過→不交付 | 介面變更，agent 注入函式需同步文件 |
| P1-4 | 異讀挖掘管線 script | 新增 tools/mine_heteronyms.py（規格 §3.5） | 本機下載辭典→差異萃取→詞頻排序→candidates.json pending | 產出候選清單含來源標示；repo 無辭典原文 | 授權邊界；需使用者本機下載 |
| P1-5 | 探針 v2 語料 | probes/context-probe-v2.json | 目標詞避邊界兩音節、同段無平翹對立、每詞 3 控制詞（COCT 共現挑選）、control 正常帶旗標、文體因子 | 已知組假陰性重測消失或可解釋（實驗一） | 合成批次需排程；COCT 授權未明只線上查 |
| P1-6 | XAB 試聽協定文件 | docs/LISTENING.md | 成對比較+固定錨點（O 版/字正腔圓）+標露餡字；裁決紀錄格式=Verdict schema | 下批試聽（雖然+異讀種子）照協定跑 | 需使用者試聽時間 |

### P2（中期，audit 與 adapter 為核心）

| # | 項目 | 規格 | 驗收 | 依賴/風險 |
|---|---|---|---|---|
| P2-1 | audit v1 逐音節 | 選型見 §3.4；四指標+離群倍數；Common Voice zh-TW 真人百分位校準 | 標記位置與人工一致；時間/早上逐音節判定與裁決一致 | MFA 安裝體積/授權；對齊誤差敏感度 |
| P2-2 | synth adapter+能力表 | §2.4/2.7；雙後端（meta_tts + 一個可程式呼叫者） | 同詞庫兩後端降級形不同、LoopTrace 可查 | 第二後端選型見裁決 2 |
| P2-3 | IR 進 RewritePlan | §2.7 降級順序+密度上限約束檢查 | constraints_checked 全列 | 依 P2-2 |
| P2-4 | 稽核日誌 | append-only JSONL：原文/改寫/規則/音檔 SHA/引擎版本/裁決；本機存放、統計可進 repo | 任一交付可重播 | 隱私：台詞可能私人，日誌不進 repo |
| P2-5 | 迴歸集 | BlueMagpie eval 句集（授權確認後）+自家校準句+探針已知組；selftest 擴充跑迴歸集 analyze | 改規則後迴歸集 verdict 不退化 | eval 句集授權逐檔確認 |
| P2-6 | 小說語料挖掘 | §3.6 管線：詞頻+語境抽樣+顯著性實驗四 | 候選清單照真實詞頻排序；原文不進 repo | 公開 repo 讀取；統計紀律 |
| P2-7 | dict.json 併入退役 | 條目遷移 lexicon+遷移檢查 | 單一權威 | 依 P1-1 |

### P3（長期/選配）

- g2pW 多音字消歧接入 analyze（Apache-2.0，權重體積評估）。
- 風險預測模型（韻母+位置+語域+詞頻→觸發機率，A4 前置；需探針+裁決累積量）。
- 第二聽者校準與聽者分群 profile（L10/L16）。
- 台語台詞擴充（教育部台語辭典，授權同 ND 路線）。
- 引擎體檢探針自動化（安裝後 15 異讀+捲舌詞決定啟用範圍，C7）。
- prompt 路線 adapter（LLM-TTS 支援時，C4 實驗二後決定）。

### 3.4 audit 逐音節選型比較

| 方案 | 精度 | 成本 | 授權/體積 | 判定 |
|---|---|---|---|---|
| MFA（Montreal Forced Aligner）華語模型 | 邊界誤差約 15.6 ms（L19）、音素級 | 安裝重（conda/模型下載） | MIT 工具+模型授權需確認 | **推薦正解**：摩擦邊界需音素級 |
| WhisperX | 詞級非音素級 | 中（GPU 佳） | BSD/模型 | 只作粗定位與 ASR 初篩，不作摩擦邊界 |
| 能量/頻譜切分（自研） | 摩擦段可切、音節邊界粗 | 低、零依賴 | 自有 | 過渡：先做摩擦段 CoG/時長，不宣稱逐字 |
| wav2vec2/MMS 音素辨識 | 直接 IPA 偵測 ʂ/ɻ | 重、需下載 | 模型授權逐一確認 | 備選，v1 不做 |

推薦路徑：能量切分過渡（P2-1a，解摩擦時長）→ MFA 正解
（P2-1b，逐音節四指標）+ 邊界敏感度分析（±20 ms 擾動看判定
是否翻轉）+ 人工小批校準摩擦邊界。
輕聲指標：輕聲音節時長/前字時長比、強度差（第五調預期接近 1，
大陸式弱化明顯 <1；門檻以 Common Voice 真人分布百分位定）。
邊界指標：末音節時長/句中同類音節比、停頓時長；台灣強邊界
預期音節比低、停頓長（L14），與輕聲指標分開報告（C5）。

### 3.5 異讀挖掘管線規格（P1-4）

```
tools/mine_heteronyms.py（本機執行，repo 只放 script）
輸入：使用者本機下載的教育部辭典 xlsx（CC BY-ND，不進 repo）
     + 大陸讀音表（pypinyin MIT / CC-CEDICT 隔離存放）
步驟：1 詞級對齊兩讀音表 → 差異候選（注音不同才入列）
     2 依詞頻排序（COCT 線上查詢或小說語料詞頻，§3.6）
     3 同音替換候選產生（三吻合檢查：聲母/韻母核/聲調）
     4 輸出 candidates.json（pending、附來源層級與授權標示）
紀律：repo 只提交 script+統計+自撰 verified 條目；辭典原文、
      差異表全量不進 repo（ND/SA 邊界，S12）
驗收：候選前 50 高頻詞人工抽查讀音正確率；批次試聽 XAB 定案
```

### 3.6 小說語料挖掘管線（P2-6）

來源：公開 repo muse-dragon-pet-adventure-saga 的 src/content/
（story 27 章約 1.3 MB + roads/quests/narration/folk）。
管線：拉取 JSON → 抽中文文本（本機）→ 詞頻統計（捲舌詞/
異讀候選照真實出現率排序）→ 語境抽樣（候選詞原句嵌探針）→
顯著性實驗四（同詞短句 vs 200 字段落成對試聽）。
紀律：原文不複製進本 repo，只進統計與候選詞；抽樣句試聽
音檔不進 repo。

---

## 4. 里程碑與驗收總表

| 里程碑 | 內容 | 驗收 | 對應 |
|---|---|---|---|
| M-P1a ✅ | 雙軌欄位+顯著性分流 | selftest 12 項全過、安裝版同步 | P1-0 |
| M-P1b ✅ | 文件同步+check 退役+loop 停止實作 | 無矛盾敘述；mock 停止測試 | P1-1/2/3、D2/D6/D7/D12 |
| M-P1c ◐ script 完成，XAB 待試聽 | 異讀候選清單+XAB 首批試聽（雖然+3 種子） | 候選前 50 抽查；裁決寫回 | P1-4/6、D10/D13 |
| M-P1d ◐ 語料完成，合成待排程 | 探針 v2+實驗一/三/六同批 | 假陰性消失或 delta 退役判定 | P1-5、C2/C8 |
| M-P2a ◐ 能量版完成，MFA 待 spike | audit 逐音節（能量→MFA） | 時間/早上判定與裁決一致 | P2-1、缺口 1 |
| M-P2b ✅ | adapter 雙後端+IR 降級 | 同詞庫兩降級形、Trace 可查 | P2-2/3、缺口 2 |
| M-P2c ◐ 控制器完成，真 audit 門檻待校準 | A3 閉迴圈原型 | 已知觸發全自動修正交付；新觸發停下來問人 | ARCHITECTURE 里程碑 5 |
| M-P2d ✅ | 稽核日誌+迴歸集+小說挖掘 | 交付可重播；候選照詞頻 | P2-4/5/6 |
| M-P3 | 風險預測/第二聽者/台語 | 依累積量再定 | P3 |

## 5. 風險與邊界（不假裝）

- 單聽者單聲線：verified 是決策權威非普遍聽感；擴聽者前文件明說。
- 長文本門檻 200 字為暫定值，實驗四校準前顯著性放寬只用於
  trigger_contextual 已裁決詞，不推廣到一般捲舌詞。
- MFA/模型授權與體積未實測；P2-1 開工前先做安裝 spike。
- 辭典授權邊界採保守路線（script 本機產生），不做法務宣稱。
- 合成音檔不進 repo；量測可重現靠文字+參數+hash。

## 6. 待使用者裁決事項（收斂五項；2026-12-30 施工裁決結果）

施工結果：1 文件同步與挖掘並行完成；2 第二後端 luroufan 已驗證介面；3 MFA 只做評估（AUDIT-ALIGNMENT），安裝 spike 待裁決；4 source.voice 用 profile 別名 meta-voice-a；5 check.py 改讀 lexicon 保留。


1. **P1 施工順序**：文件同步包（P1-1/2）先行，或異讀挖掘（P1-4）先行？
   建議：文件同步先（半天內、消除誤標風險），挖掘隨後。
2. **第二後端選型**（P2-2）：BlueMagpie（台灣讀音、權重需申請）/
   luroufan（離線小、機械音）/ OpenAI TTS（API、prompt 路線）。
   建議：luroufan 先驗證 adapter 介面（零申請），BlueMagpie 並行申請。
3. **audit 選型確認**（P2-1）：能量切分過渡→MFA 正解，是否同意
   安裝 MFA（體積與環境成本）？不同意則長期停在摩擦段級。
4. **source.voice/version 填法**：聲線代號不進 repo 的前提下，
   用 profile 別名（如 meta-voice-a）或留 null 只記 engine+date？
   建議：profile 別名，校準檔案本機對照。
5. **check.py 去留**：改讀 lexicon 保留快速檢查，或退役只留 analyze？
   建議：改讀 lexicon（agent 已習慣合成前跑 check）。
