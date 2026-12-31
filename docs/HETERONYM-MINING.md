# 異讀挖掘管線（HETERONYM-MINING）

對應 BLUEPRINT §3.5（P1-4）與缺陷 D10（異讀軌僅 3 條 pending：
研究／垃圾／星期）。工具：`tools/mine_heteronyms.py`（本機執行）。
本文件說明使用方式、授權邊界、script 驗證結果與候選定案銜接。

## 為什麼先挖異讀

廣收調查結論：感知顯著性最高的是離散異讀（垃圾類讀錯音），
不是捲舌程度；詞庫雙軌中異讀軌優先（RESEARCH-SURVEY、CONVERGENCE）。
異讀是「讀音對/錯」的離散問題，辭典差異可程式化初篩；
但引擎實際讀法仍須試聽裁決——辭典差異只是候選證據，
不保證目標引擎讀錯，也不保證同音替換後讀對
（跨引擎更不繼承：luroufan 已正規化台灣讀音、替換為 no-op，
見 GENERALIZATION.md）。

## 授權邊界（保守路線，不做法務宣稱）

| 資料 | 授權 | 本專案處理 |
|---|---|---|
| 教育部《重編國語辭典修訂本》《國語辭典簡編本》 | CC BY-ND 3.0 TW | 使用者本機下載萃取；辭典原文與全量差異表**不進 repo**（ND 不得改作） |
| CC-CEDICT | CC BY-SA 4.0 | 隔離本機存放；SA 相同方式分享與 repo 授權混用有風險，只取統計 |
| pypinyin 詞表 | MIT（以其 repo 為準） | 本機匯出使用；不把其詞表複製進 repo |
| COCT 詞頻 | 授權未明 | 只線上查詢或改用小說語料詞頻（NOVEL-MINING.md），不下載全量進 repo |

repo 只提交：script 本身、統計數字、經試聽裁決的自撰條目。
`candidates.json` 產出留本機；script 結尾會印提醒，
`--download` 只印授權警告與手動步驟，**不自動抓任何辭典**
（不自動抓 CC BY-ND / CC BY-SA 全量）。

## 使用方式

1. 本機準備兩表（CSV 或 JSON，欄位 `word` + `zhuyin` 或 `pinyin`）：
   - 台灣表：教育部辭典下載檔（xlsx 先在本機轉 CSV，保留詞目與注音欄）。
   - 大陸表：pypinyin 本機匯出或 CC-CEDICT 本機轉表（詞目與拼音欄）。
   - 多音讀音以 `/ ; | 、` 分隔；注音聲調符號 ˊˇˋ˙ = 2/3/4/5 聲，
     無符號 = 1 聲；拼音支援聲調數字與聲調符號，ü 可寫 v 或 u:。
2. 可選詞頻表（`word,count`）：COCT 線上查得的抽樣、
   或 `tools/mine_novel.py` 的小說語料詞頻（真實使用率排序）。
3. 執行：

```bash
python3 tools/mine_heteronyms.py \
  --tw ~/local/tw_readings.csv --cn ~/local/cn_readings.csv \
  --tw-source "教育部《重編國語辭典》本機下載" --tw-license "CC BY-ND 3.0 TW" \
  --cn-source "pypinyin 詞表本機匯出"        --cn-license "MIT" \
  --freq ~/local/freq.csv \
  --lexicon skill/taiwan-tts-rewrite/lexicon.json \
  --out ~/local/candidates.json --top 200
```

4. 處理邏輯（script 內建）：
   - 詞級對齊：兩表交集才比對，單邊詞只計數（`tw_only`/`cn_only`）。
   - 正規化：注音→拼音音節序列（內建對照表，含空韻 ㄕ=shi、
     零聲母 ㄧㄢ=yan、j/q/x 後 ü 寫 u 等拼寫慣例），
     與拼音表同格式後比對；任一讀音相同即排除（多音詞保守處理）。
   - 差異分類：`tone_only` / `initial_only` / `final_only` /
     `mixed` / `syllable_count_mismatch`。
   - 排序：有詞頻依詞頻降序（同頻以差異型態權重 tie-break）；
     無詞頻依差異顯著性權重（mixed > 聲母/韻母 > 僅聲調），
     並在 metadata 明標 `sorted_by`，不假裝有詞頻依據。
   - 同音替換候選：以台灣表自身建同音索引，找與目標台灣讀音
     逐音節完全相同的其他詞，逐音節跑三吻合檢查
     （聲母／韻母核／聲調，AGENTS.md 原則 6），
     並排除 lexicon 被拒 pattern。找不到就留空——
     寧缺勿硬替，改走改用詞避開或注音標註（IR 降級，BLUEPRINT §2.7）。
   - 既有詞庫詞自動跳過（`skipped_in_lexicon`），避免重複候選。
5. 輸出 `candidates.json`：metadata（來源/授權/排序依據）、
   stats（對齊數、同讀數、異讀數、單邊數、跳過數、有同音候選數）、
   candidates（每條 `status: pending`、`track: heteronym`、
   台灣/大陸讀音、差異型態、詞頻、名次、同音候選含三吻合明細、
   `source`/`license` 欄位、`evidence: dictionary_diff_only`）。

## Script 驗證結果（2026-12-30）

內建合成假資料 self-check（不含真辭典資料）：

```bash
python3 tools/mine_heteronyms.py --self-check
# self-check: 15/15 passed
```

假資料設計：7 詞台灣表 × 7 詞大陸表，涵蓋同讀排除、
注音 vs 拼音正規化等價排除（ㄅㄧㄥˇ ㄘˊ = bing3 ci2）、
僅聲調差、混合差、詞庫跳過、詞頻排序（戊>乙>丁）、
同音候選產生與三吻合、注音空韻（ㄕˋ=shi4）、
拼音聲調符號（yán=yan2）、三吻合抓聲調/韻母核不合。
統計：aligned=6、same=2、diff=4、skipped_in_lexicon=1、
with_homophone=1，皆符合預期。

**已實跑（2026-12-31）**：萌典 dict-revised（CC BY-ND）×
CC-CEDICT（CC BY-SA）本機萃取對齊 62,067 詞、異讀 3,807，
篩選成 docs/HETERONYM-TABLE.md（142 條，全 pending）。
驗收標準仍為候選前 50 高頻詞人工抽查讀音正確率
（BLUEPRINT §3.5），抽查前不得宣稱候選品質。
已知限制：注音無空白切分靠聲調符號/聲母起點貪婪切分，
一聲連寫（如 ㄧㄢㄐㄧㄡ 無聲調符號）可能切錯——
輸入建議音節間加空白；多音詞任一讀相同即排除，
可能漏掉「常用讀不同、冷僻讀相同」的詞，抽查時留意。

## 候選產出 → XAB 定案銜接

1. 候選前 50 人工抽查：讀音標示是否正確、是否台灣日常用詞
   （辭典讀音 ≠ 日常讀音時以日常為準，`reading_source` 標 daily）。
2. 批次 XAB 試聽（BLUEPRINT P1-6 協定：成對比較＋固定錨點）：
   原詞 vs 同音替換（或標註形）嵌同一載體句，聽者標露餡字。
   異讀軌不放寬（長文本也不放寬，analyze 顯著性分流只放寬捲舌軌）。
3. 裁決寫回三處（lexicon／cases／文件）：verified 條目須附
   `zhuyin_target`、`reading_tw`、`source` 全欄位與證據；
   引擎本來就讀對者標 keep 並記錄（避免日後重挖重聽）；
   同音替換被拒者進 `rejected_patterns` 保留不刪。
4. 每引擎獨立裁決：新引擎先跑泛化矩陣（GENERALIZATION.md），
   候選清單可共用排序，verified 不跨引擎繼承。
