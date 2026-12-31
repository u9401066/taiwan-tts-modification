# 迴歸集設計

版本：v1（2026-12-30）
目的：改規則、詞庫或程式後，固定句集的判定不退化。迴歸集分
三組自家資產，外部句集授權確認後才接入。selftest 現 34+ 項
（v0.5.0 整合後會再增加，項數以 selftest 輸出為準），已覆蓋
一致性、顯著性、雙軌、loop 三關、adapter 與逐段管線；本迴歸集
組一／組二的 analyze/check 判定全自動斷言仍待擴充，擴充前
本檔是驗收規格，不宣稱已自動化全覆蓋。

## 組一：自家校準句（cases.json）

同一段校準台詞的歷代版本，台詞與裁決以 cases.json 為準：

| 句 | 預期判定 |
|---|---|
| O 版（定案） | check 無已知問題、analyze verdict=clean 或 review（無未放寬高風險命中） |
| 原稿 | 被擋：analyze verdict=needs_rewrite（觸發詞命中） |
| 含被拒 pattern 的版本（全平替等） | verdict=blocked_rejected，被拒 pattern 不得重現 |
| 含被拒用詞的版本 | 標記 needs_llm 或 needs_rewrite，不自動放行 |

## 組二：探針已知組（probes/context-probe-v2.json medial 句）

已知標籤詞的 medial 句，驗 analyze 分流不誤殺、不漏擋：

| 類 | 詞 | 預期 |
|---|---|---|
| trigger_avoid（auto_apply） | 早上／晚上／可是 | 命中且 rewrite 自動套用固定搭配 |
| trigger_unstable | 踏實 | 命中 needs_llm（避開），不保留 |
| trigger（無自動改法） | 老師 | 命中 needs_llm／交人工，不自動套用、不平替 |
| trigger_watch | 下去 | 命中監看，不自動改寫 |
| trigger_contextual | 充實 | 短文本命中避開；併入 ≥200 字長文本時放寬（risk 封頂、不 needs_llm） |
| acceptable_slight（keep） | 開始／事情／學生／時間／認真／中國／處理 | 不得被標 needs_rewrite、不得自動改寫（認真誤標為此組回歸案例） |
| acceptable（keep） | 知道／這樣／日記／吃飯 | 不擋 |
| pending／unknown | 雖然／真的／城市／認識／支持／市場 | 只標記待裁決，不作通過／失敗斷言 |
| watch_prosody | 明天（詞庫條目，非探針詞） | 標記監看，不擋 |

異讀軌（研究／垃圾／星期／脖子 pending，東西 verified）：命中須標
異讀軌且不因長文本放寬；未升 verified 前不自動套用同音替換。
異讀表 143 條候選（HETERONYM-TABLE.md）未入 lexicon 前不作迴歸斷言；
比較兩岸同讀已移出候選，不得再列異讀種子。

## 組三：固定錨點句集

XAB 試聽與量測排序的固定對照（LISTENING.md），同引擎同聲線
同語速合成，換引擎重建：

- 目標錨點：O 版校準段（普遍可接受梯度）。
- 過捲錨點：原稿校準段（字正腔圓端）。
- 過平錨點：全平版（台灣國語端，台詞見 cases.json 對應版本
  與 rules.json 證據）。
- 預期整段 CoG 排序（同文本相對比較，校準引擎）：過捲錨點
  最低、O 版居中、過平錨點最高；排序翻轉即量測或引擎漂移警報，
  須重校準，不自動改門檻。數字不跨引擎共用（GENERALIZATION）。

## 外部句集（授權確認後接入）

- BlueMagpie 公開 eval 句集：**僅在逐檔確認授權相容後**接入
  作迴歸集擴充；確認前不複製其句子進 repo、不以其句子作
  驗收斷言。本檔不收錄該句集任何句子。
- Common Voice zh-TW（CC0）：作真人對照分布校準 audit 百分位
  （BLUEPRINT P2-1），屬校準資料而非迴歸斷言；使用時附來源。

## 執行與維護

1. 改 lexicon／analyze／rewrite／check 後跑 selftest；
   selftest 擴充完成後，組一與組二判定全自動斷言。
2. 新裁決寫回時同步加迴歸案例（cases.json）；標籤變更須
   更新組二預期表，selftest 一致性檢查擋 lexicon 與 cases 矛盾。
3. 迴歸失敗先查是規則漂移還是引擎漂移：錨點排序翻轉指向
   引擎漂移，單詞判定翻轉指向詞庫／程式變更。
4. 音檔不進 repo；迴歸證據留台詞、判定與裁決文字。
