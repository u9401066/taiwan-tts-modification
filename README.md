# Taiwan TTS Modification

**台灣腔 TTS 修改**是一個給 AI agent 使用的插件，讓主流 TTS（Meta、OpenAI 等）說出自然的台灣腔華語，而不是字正腔圓的北京腔，也不是刻意的台灣國語。

Taiwan Mandarin retroflex weakening is a gradient near-merger: the contrast shrinks but does not disappear. Our listening tests and measurements so far suggest that the mainland accent in mainstream TTS concentrates in a small set of trigger words and stress patterns, rather than uniform retroflexion across every syllable. This project turns that pattern into structured rules, a pre-synthesis checker, an audio audit prototype, plus a context-probe corpus, per-segment synthesis pipeline, and XAB listening loop that other agents and TTS backends can reuse.

> Status: v0.5.2 (2026-12-31). Rewrite/check/analyze (heteronym table + TN layer), per-segment synthesis pipeline, backend adapters with IR degradation, loop controller, and XAB listening write-back are implemented and selftested. Per-syllable forced alignment (MFA), g2pW/ASR screening, and Common Voice calibration are not yet integrated. Human listening remains the final authority; no threshold in this repo is a universal constant.

## 目前定案的 pattern（O 版）

1. **避開改用詞優先**：有台灣慣用講法可避開的觸發詞，先改用詞，不硬換平舌字。
2. **實詞保留輕微捲舌**：知道、吃、這樣、日記等可保留；台灣感靠台灣用詞、句式與降低捲舌詞密度。
3. **平替字只救急**：專有名詞、數字、術語避不開時才考慮；每句最多一個、禁止疊用、必須試聽驗證。

校準句（O 版，人工試聽定案）：

> 今天，今晚。我知道，今天從早忙到晚。今早吃完早餐，就忙個不停。有點累，不過心裡很安穩，我很喜歡這樣的一天。我第一次寫日記，我想把這份用心，慢慢留下來。

同一段原稿的捲舌字密度約 31.6/100 字，O 版約 6.7/100 字（舊手寫字表數字；2026-12-31 起改 Unihan 注音字表 2,047 字，密度整體上修，舊數字不可與新表直接比較）。密度只是輔助指標：觸發字與重音位置比總量更重要。

## 模組

- **rewrite 改寫**（可用）：`skill/taiwan-tts-rewrite/` 內的 `rules.json`、`dict.json`、`cases.json` 與合成前檢查器 `check.py`。
- **synth 合成**（adapter 已實作）：可換後端 profile 與 IR 降級（標註＞真詞＞同音限異讀＞prompt＞保留）；合成由 agent 用自己環境的 TTS 注入，本 repo 不綁合成器、不內建聲線，範例模板見 docs/INSTALL.md。
- **audit 捲舌審查**：`audit.py` 逐音節能量切分＋`segment_audit.py` 逐段 audit/合成/拼接，CoG 只排序、離群擋交付、裁決人工；MFA 強制對齊未安裝。門檻必須按 backend、聲線與語速分別校準。
- **loop 自主改進**（已實作）：改寫 → 合成 → 審查 → 修正重合成，停止條件為已知清零＋離群通過＋顯著性未觸發，不讀絕對分數。
- **learn 學習**（流程已定）：每次人工試聽裁決寫回規則與回歸案例；被拒規則保留不刪，避免重犯。

## 一鍵安裝（給 agent）

使用者只要說「安裝這個 skill：https://github.com/u9401066/taiwan-tts-modification」，
agent 自行 clone、跑 `python3 install.py`（自動偵測 skills 目錄、安裝後跑
selftest 驗證），不把指令丟回給使用者。細節見 [docs/INSTALL.md](docs/INSTALL.md)。

## Quick start

合成中文台詞前，先跑檢查器：

```bash
python3 skill/taiwan-tts-rewrite/check.py "今天，今晚。我知道，今天從早忙到晚。今早吃完早餐，就忙個不停。"
```

檢查器會標出已知要改用詞的觸發詞、已試聽被拒的平替字，以及捲舌字密度。改到無已知問題再合成；合成後仍建議試聽，觸發與否是語境現象，不是詞的固定屬性。

整段 audit 原型（需要 `ffmpeg` 與 `numpy`）：

```bash
python3 skill/taiwan-tts-rewrite/audit.py path/to/audio.mp3
```

2026-12-30 同文實測（同一 Meta TTS 聲線）：字正腔圓版 4340 Hz、K 版 4736 Hz、O 定案版 5280 Hz、全平版 5633 Hz，排序與人工聽感一致。換 backend 後必須重新校準，不能直接套用這些數字。

## 文件

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)：文獻→分析變項→決策→自主迴圈的完整架構與資料契約
- [docs/INSTALL.md](docs/INSTALL.md)：一鍵安裝流程與裝完立刻有的效果
- [docs/LEXICON.md](docs/LEXICON.md)：詞庫分層、欄位、匹配與擴充管線
- [docs/ANALYSIS.md](docs/ANALYSIS.md)：程式／LLM／人類分工，文獻如何變成程式變項
- [docs/PROBE-DESIGN.md](docs/PROBE-DESIGN.md) 與 [probes/](probes/context-probe-v1.json)：語境探針因子設計與 24 詞語料
- [docs/VERIFICATION.md](docs/VERIFICATION.md)：需求追溯、已知缺口與 pilot 驗證結果
- [docs/PLAN.md](docs/PLAN.md)：問題定義、資料源與授權邊界、管線與里程碑
- [docs/MODULES.md](docs/MODULES.md)：五模組架構、audit 原理與 adapter 介面草案
- [docs/BLUEPRINT.md](docs/BLUEPRINT.md)：修正與架構完善施工圖（P1/P2/P3）
- [docs/GENERALIZATION.md](docs/GENERALIZATION.md)：跨引擎泛化測試與輸入能力矩陣
- [docs/LISTENING.md](docs/LISTENING.md)：XAB 試聽協定；[docs/REGRESSION.md](docs/REGRESSION.md)：迴歸集
- [docs/NOVEL-MINING.md](docs/NOVEL-MINING.md)／[docs/HETERONYM-MINING.md](docs/HETERONYM-MINING.md)：語料與異讀挖掘（統計）
- [docs/AUDIT-ALIGNMENT.md](docs/AUDIT-ALIGNMENT.md)：逐音節對齊選型評估
- [docs/LITERATURE.md](docs/LITERATURE.md)：文獻基礎（近合流、CoG、韻母環境、語域、過度矯正、感知多線索）與實測對照
- [docs/probe-2026-12-30.md](docs/probe-2026-12-30.md)：24 詞探針批次——孤立探針量不出觸發字，下一步改語境探針
- [AGENTS.md](AGENTS.md)：給協作 agent（Claude / Codex / OpenAI / Muse 等）的接手規範

## 邊界

- 改寫修的是讀音與觸發詞，修不了聲線本身的韻律；期待管理見 SKILL.md。
- 本 repo 只放文字規則、程式與量測紀錄，不含任何 TTS 合成音檔；試聽案例只保留台詞與裁決。
- 教育部辭典等 CC BY-ND / CC BY-SA 資料不改作混入；管線採「下載 script + 本機萃取差異」的保守路線，見 PLAN.md。
- 規則的 `verified` 代表經人工試聽接受（目前為單一聽者、單一聲線校準），不是跨聲線、跨後端的保證。

## License

Apache-2.0. See [LICENSE](LICENSE).
