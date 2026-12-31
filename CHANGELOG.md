# Changelog

## Unreleased

## 0.4.0 (2026-12-31)

- 逐段管線（segment_audit.py）：切段→逐段合成（局部語速）→逐段
  audit→拼接，flag 段只重做該段；拼接縫經試聽確認不明顯，定為
  正式路線（docs/ARCHITECTURE.md 第 12 節、SKILL.md 流程更新）。
  手段順序：改寫避開優先、降速第二（句尾捲舌段 82–88）、可疊加。
- analyze 風險因子：句尾捲舌 clause_final_retroflex（舌尖韻加權）、
  ㄢ/ㄤ 鼻韻尾 nasal_final、ㄖ 聲母 r_initial；修捲舌字元表誤含
  「如果/然後」整詞 bug。audit.py DP beam 剪枝（長文本 >2 分鐘→約 5 秒）。
- 試聽新 pattern 入庫（lexicon LX027–LX033）：東西時長比（東太短
  亦感知輕聲化，東希 verified）、去市場連讀重音（改到市場）、
  風摩擦重音感知捲舌（風特別大→風很大）、ㄖ 音類易重捲（繞/爾）、
  ㄢ 韻放大捲感（長桿子）、句尾事加捲尾音且降速可消除（這件事）。
  除東西外皆 pending，待 A/B 試聽裁決。selftest 33 項全過。

- Blueprint P1/P2 construction (2026-12-30): check.py reads lexicon
  (認真/事情 drift fixed); loop three-tier stop condition + append-only
  audit log; per-syllable energy audit (MFA feasibility in
  docs/AUDIT-ALIGNMENT.md); synth adapters with input_capabilities and
  IR degradation (meta_tts/luroufan); rewrite IR + constraints;
  dict.json superseded, lexicon sole authority, source.voice profile
  alias; docs sync (VERIFICATION/LITERATURE/ARCHITECTURE/SKILL/INSTALL/
  AGENTS), probe v2 corpus, LISTENING XAB protocol, REGRESSION set;
  tools/mine_heteronyms.py + tools/mine_novel.py with NOVEL-MINING
  candidates (statistics only, no source text); tools/engine_probe.py
  new-engine onboarding plan. selftest expanded to 28 checks.
  Deferred: probe v2 synthesis, XAB first batch, MFA install spike,
  real-dictionary mining run (needs local download).

- Cross-engine generalization test (docs/GENERALIZATION.md):
  process/concepts generalize, numbers/entries do not; verified
  never inherits across engines. Engine input-capability matrix
  and insight-transfer rules added; more engines in backlog.

- Blueprint (docs/BLUEPRINT.md): current-state audit D1-D16, target
  architecture schemas, P1/P2/P3 fix plan with acceptance criteria.
  P1 landed: lexicon dual-track fields (heteronym/retroflex),
  analyze salience_context with long-text retroflex relaxation,
  selftest expanded to 12 checks.

- Convergence analysis (57 conclusions, 12 conflicts) and P0 fixes:
  lexicon/verdict consistency selftest, audit three-tier use and
  stop condition, salience model in data contract, prosody split.

- Research survey (projects, papers, web/corpus sources) and design
  adoption: heteronym/retroflex dual track, reading IR, prosody
  metrics (neutral tone, boundary), paired-comparison listening.

- Full context probe (232 syntheses, paired controls) results and
  listening verdicts: 老師 trigger; 時間/認真/中國/處理 acceptable;
  delta ranks candidates but never auto-labels; prosody layer noted.

- 一鍵安裝：install.py（偵測 skills 目錄、備份舊版、安裝後 selftest）、
  manifest.json、docs/INSTALL.md。
- 詞庫：lexicon.json（19 條分層設計）+ docs/LEXICON.md；
  程式化工具 analyze.py／rewrite.py／loop.py／calibrate.py／selftest.py。
- docs/ANALYSIS.md：程式／LLM／人類分工與改善校正迴圈。
- docs/ARCHITECTURE.md：五層架構、模組資料契約、自主迴圈狀態機、
  自主程度分級（A1 已達成、A3 為目標）、語境探針因子設計。
- docs/LITERATURE.md v0.2：文獻結論逐條對照量測變項與設計含義，
  區分文獻／實測／待驗證假設，補自發語音、感知、韻律控制來源。

## First public package (2026-12-30)

- README（中英介紹、O 版 pattern、quick start）、AGENTS.md 協作規範。
- docs：PLAN（資料源與授權邊界）、MODULES（五模組與 adapter 草案）、
  LITERATURE（捲舌近合流文獻）、probe-2026-12-30（24 詞探針與結論）。
- skill/taiwan-tts-rewrite：SKILL.md、rules.json v1.0.0（22 條，含被拒與取代紀錄）、
  dict.json、cases.json（原版至 O 版試聽裁決）、check.py、audit.py 原型 v0。
- 已知未完成：語境探針、audit 逐字評分、synth adapter 實作、loop 原型。
