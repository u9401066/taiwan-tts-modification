# Changelog

## 0.5.3 (2026-12-31)

- XAB 第二批試聽裁決寫回（👍＝台灣腔，盲聽解盲）：蝸牛原字勝
  （瓜牛 rejected）、傍晚改詞黃昏勝、那裡兩版皆可 keep、露出原字勝；
  明天/繞原版勝 keep（合併載體 caveat）；希爾薇/句尾這件事降速 88
  版勝，降速處理 verified；場/期族未作答 pending 保留。
  lexicon 新增 LX037–LX040，verified 32→40、pending 4→0；
  異讀表四詞同步 verified。cases xab_verdicts 新增 7 條。
  selftest 42 項全過（repo 與安裝版）。

## 0.5.2 (2026-12-31)

- 冷啟動驗收卡點修正：SKILL/INSTALL 加合成介面範例模板
  （voice placeholder，agent 用自己環境的 TTS，不寫真聲線代號）；
  段速梯度寫死基準 93/過渡 91/高風險 90/極高 88、相鄰差 ≤3。
- check.py 納入異讀表警示：verified 異讀未替換算問題、
  pending 只警示不擋；垃圾車依垃圾 LX014 對齊 verified（勒色車）。
- install.py 依賴檢查：缺 ffmpeg/numpy 警告不擋安裝。
- README Status/模組狀態同步 v0.5.2、密度註明舊表不可比；
  補齊 LICENSE（Apache-2.0 全文）。
- analyze reasons 依 status 區分已驗證/待試聽措辭。

## 0.5.1 (2026-12-31)

- XAB 首批試聽裁決寫回（2026-12-31，👍＝台灣腔，盲聽解盲）：
  垃圾→勒色、星期→星奇替換升 verified（auto_apply 仍 false）；
  研究原字勝出保留、言舊替換標 rejected；雖然兩版皆可
  acceptable_slight keep；風很大/到市場/長竹竿改法升 verified
  （合併載體 caveat）；吹熄/城外/脖子原版勝出、頸子+降速88
  處理束 rejected，與小說語境證據並存定 trigger_contextual/watch；
  場/期族未作答 pending。lexicon verified 22→32、pending 14→4。
  cases.json 新增 xab_verdicts（Verdict schema：listener/protocol/
  exposed_chars/anchors/comparison）。
  selftest 40 項全過（repo 與安裝版）。

## 0.5.0 (2026-12-31)

- analyze 接異讀對照表（heteronym-table.csv 隨 skill 封裝，143 條）：
  輸出 heteronym_hits（台/陸注音、差異類型、替換候選、輕聲方向），
  pending 只標記不改寫（action=mark_only），不影響 verdict。
- TN 層原型（skill tn.py＋tools/tn.py CLI）：數字串/日期/星期/金額/
  百分比偵測，輸出台灣唸法候選（逐位＋整數雙候選、注音），
  全標 needs_listening 不臆測裁決；analyze 輸出 tn_hits。
- segment_audit 語速關卡：每段秒/字與 speed_anomaly flag
  （偏離中位數 >40% 或超出絕對範圍），只標記不擋管線。
- lexicon source 補 annotation_method/context_template，verified 鍵
  定義為（引擎+版本+voice+標註方式+脈絡模板）；既有 verified 全屬
  informal_audition 明標。輕聲雙向標記入異讀表（tw_full_cn_light 8 條、
  tw_light_cn_full 1 條脖子，引擎讀法與辭典讀法區別註明）。
- 文件漂移全清：VERIFICATION/REGRESSION/AGENTS/ARCHITECTURE/
  LISTENING/MODULES 數字與清單更新至現況（lexicon 36 條、異讀表
  143 條、比較已移出、adapter 已實作）。selftest 39 項。
- 未做（列待辦）：MFA 安裝、g2pW 權重、ASR 回辨、Common Voice
  下載、XAB 首跑、探針 v2 重測、降速盲聽。

## 0.4.1 (2026-12-31)

- 試聽新 pattern 入庫（lexicon LX034–LX036，pending）：吹熄（吹為
  ㄔ 聲母原字表漏抓）、城外（ㄞ 韻尾捲化加捲尾）、脖子（子尾
  台灣輕聲 ㄗ˙、引擎唸本調 ㄗˋ，輕聲差異雙向）。

- 文獻驗證整理（docs/LITERATURE.md 第 5 節）：2026-12-31 深度研究
  廣收，八條假設 verdict 表（H1/H5/H7 支持、其餘部分支持/修正），
  標來源與證據強度（index/verified live、自報數字不可跨系統比）。
  目標調整：H1 人設語域選擇、H3 優先序注音＞改寫＞平替、H4 改述
  可修性、H5 輕聲詞項清單化、H6 降速須盲聽 A/B、H8 verified 鍵
  定義（引擎+版本+voice+標註方式+脈絡模板）。值得做的實驗前五
  列入 AGENTS.md 待辦。

- 異讀差異詞庫表格（docs/HETERONYM-TABLE.md＋docs/heteronym-table.csv，
  142 條）：萌典 dict-revised（CC BY-ND，本機萃取）× CC-CEDICT
  （CC BY-SA，本機萃取）兩表對齊 62,067 詞、異讀 3,807，
  篩高頻多字詞 132 條＋已入庫 5 條＋輕聲補列 5 條，全 pending
  待 XAB 試聽（東西 verified 除外）。查證修正：比較兩岸同讀，
  移出異讀候選。詞頻為本機小說語料子集統計，限制見表格文件。

- analyze/check 捲舌聲母字表系統化產生（tools/gen_retro_table.py）：
  來源 Unicode Unihan Database（Unicode License）kMandarin 聲母
  zh/ch/sh/r＋ㄦ 韻 er、具 kBigFive 編碼，只萃取字表不提交原文。
  RETRO 2,047 字（舊手寫表約 90 字，漏吹/燭/燒等，誤含踏/雖）；
  APICAL 342、R_INITIAL 240、NASAL_FINAL 380 同源產生。check.py
  改 import analyze.RETRO 單一權威。限制：kMandarin 單一最常用
  讀音，多音字次要捲舌讀音不收，兩岸差異字詞庫裁決優先。
  小說段落重掃密度 9.9→15.1/100 字、句尾捲舌 11→17 處。
  selftest 34 項。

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
