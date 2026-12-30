# 詞庫設計

詞庫是套件的知識核心。原則：**程式只執行有證據的條目，語意判斷交 LLM，
新條目經人工試聽才升 verified。**

## 分層（由下而上覆蓋，衝突時上層贏）

| 層 | 位置 | 內容 | 進 repo？ |
|---|---|---|---|
| core | `skill/.../lexicon.json` | 已驗證觸發/保留/被拒、pending 讀音差異 | 是 |
| backend profile | `profiles/<backend>-<voice>-<speed>.json` | 該聲線專屬觸發與門檻 | 數字可進，音檔不進 |
| user overlay | 使用者本機（skill 目錄外） | 個人聽感校準、私人詞彙 | 否 |
| candidate inbox | `candidates.json` | agent 提案的新觸發/新改法 | 是（標 pending） |

更新 skill 只覆蓋 core，不碰 overlay 與 profiles。

## 條目欄位

```json
{"id": "LX006", "word": "心裡很踏實", "strategy": "avoid",
 "replacement": "心裡很安穩", "auto_apply": true, "status": "verified",
 "initial": "sh", "final_class": "apical", "register": "formal_compound",
 "rule": "R22", "evidence": "踏實逐次合成不穩定，2026-12-30 試聽 N/O"}
```

- `strategy`：`avoid` 改用詞／`keep` 保留輕微捲舌／`watch` 過度矯正監看／
  `reading_substitute` 兩岸讀音同音替換／`flat` 平替（僅救急，core 目前無 verified）
- `auto_apply`：只有固定搭配、語意不變的 verified 條目可為 true；
  依語境的改法一律 false，程式標記、LLM 判斷
- `final_class` / `register`：文獻變項（韻母環境、語域），供風險評分
- `status`：`verified`（人工試聽）／`pending`／`rejected`（保留不刪）／
  `superseded`（附 superseded_by）
- `evidence`：必填。沒有證據的條目不進 core，只能進 candidate inbox

## 匹配與衝突規則

1. 最長匹配優先、命中區間鎖定（「心裡很踏實」贏過「踏實」）。
2. 詞為單位，禁止單字 key（多音字陷阱）；數字/日期另走規則。
3. overlay > profile > core；同層衝突以 status 高者贏
   （verified > pending），仍衝突則標記交人工，不默默選邊。
4. 被拒 pattern 全域封鎖，任何層都不能覆蓋解除，只能人工裁決後改 status。

## 擴充管線（大規模化）

1. 差異萃取：教育部辭典台灣讀音 × 大陸讀音表 → 讀音差異候選（pending）。
   授權邊界見 PLAN.md：CC BY-ND 資料不改作混入，本機下載萃取。
2. 風險預篩：以韻母類別＋語域＋詞頻排序候選，先試聽高風險高頻詞。
3. 批次試聽：候選嵌載體句合成，人工裁決 → verified/rejected 寫回。
4. 迴圈回饋：loop 中 audit 標出的新觸發自動進 candidate inbox，
   附量測數據；人工裁決後才進 core。

## 雙軌與條目欄位補充（2026-12-30 調查納入）

- 條目加 `track`：`heteronym`（異讀，對錯優先）或 `retroflex`
  （捲舌程度）；異讀條目附注音目標形 `zhuyin_target`，供 IR 降級。
- 條目必填來源欄位：`engine`、`voice`、`version`、`date`；
  verified 只對該引擎＋聲音成立，不跨引擎繼承。
- 挖掘流程借 ai-muninn 差異標記與相對倍數離群檢查、jt-live-whisper
  五層讀音決策順序與「只標與模型預設不同處」。
