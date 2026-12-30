# 台灣腔 TTS 模組化架構（2026-12-30 討論稿）

## 模組切分
1. **rewrite**（已運作）：rules.json + dict.json + check.py，合成前改用詞避開、密度把關。
2. **synth**（介面草案，待實作）：可換後端的 adapter，統一介面「台詞進、音檔出」。
   後端候選：meta_tts / openai_tts / bluemagpie / luroufan。其他模組不 import 特定後端，
   讓不同 agent 與合成器都能接。介面草案：

   ```python
   def synthesize(text: str, *, backend: str, voice: str, speed: float,
                  language: str = "zh-TW") -> bytes:  # 回傳音檔 bytes
       ...
   ```

   每次合成記錄 backend / voice / speed，audit 門檻與觸發清單以此為校準單位。
3. **audit 捲舌審查**（原型 v0）：聽合成結果，逐字標出哪裡捲、捲多少。
4. **loop 自主改進**：audit 標記 -> 查避開清單改寫 -> 重合成 -> 再 audit，上限 N 次；仍不過才交使用者試聽。
5. **learn**：使用者每次裁決寫回 rules/cases/check，audit 門檻用裁決案例校準。

## audit 原理
- zh/ch/sh 與 z/c/s 的差別在摩擦音頻譜：捲舌能量偏低頻、平舌偏高頻。
- v0 整段指標實測（2026-12-30 同文，同一 Meta TTS 聲線）：字正腔圓 4340Hz、K 4736、
  O 定案 5280、L 全平 5633。排序與人工聽感一致，O 落在目標區。
  門檻須按 backend 分別校準（例：luroufan 約 3000Hz 是其音色特性，不是捲舌警報）。
- v1 逐字：已知台詞文字，用 forced alignment（或 whisper 字級時間戳）切音節，
  每個 zh/ch/sh/r 音節算摩擦重心與時長，給 0-1 捲舌分數，標出超標字。
- v2 校準：用 A-O 十五版使用者裁決當標籤，定門檻（太捲/可接受/太台灣國語是兩端都要擋）。
- 備選：預訓練音素辨識模型（wav2vec2/MMS）直接輸出 IPA，偵測 ʈʂ/ʂ/ɻ；
  較重、需下載模型，v1 頻譜法先行驗證。

## 自主改進迴圈
台詞 -> rewrite -> synth -> audit 逐字分數
  -> 超標字查避開清單改寫（無清單則依規則提候選）-> 重合成（上限 3 次）
  -> 全段分數落入 O 區間才交付；新觸發字自動提案入 rules（pending，等使用者裁決轉 verified）

## 待推敲
- 對齊工具選型（whisper 字級時間戳 vs MFA vs 能量切分）
- r 音（日/認）與 zh/ch/sh 分開評分：r 看 F3 降低
- 門檻校準需要更多使用者裁決樣本（每晚日記就是累積場）
