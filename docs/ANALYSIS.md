# 分析分工：程式、LLM、人類各做什麼

核心原則：**工具程式只能做程式碼化的事。** 語意分析不是程式的工作，
是 LLM 的工作；聽感裁決不是任何模型的工作，是人類的工作。
三者邊界劃清楚，套件才自主得起來又不亂來。

## 分工表

| 工作 | 程式（確定性） | LLM（語意） | 人類（裁決） |
|---|---|---|---|
| 詞庫匹配、密度、被拒偵測 | ✓ analyze.py | | |
| 風險評分（文獻變項加權） | ✓ 可解釋分數 | | |
| 固定搭配自動改寫 | ✓ rewrite.py | | |
| 改用詞是否台灣慣用、語意保留 | | ✓ | |
| 新改法候選產生 | | ✓ 提案 | ✓ 試聽定案 |
| CoG／摩擦時長／重音量測 | ✓ audit.py | | |
| 逐字對齊、逐音節評分 | ✓（v1） | | |
| 迴圈控制、停止條件、trace | ✓ loop.py | | |
| 門檻校正計算 | ✓ calibrate.py | | ✓ 提供標籤 |
| 新規則升 verified | | | ✓ 唯一權限 |
| 發布、merge、刪規則 | | | ✓ 唯一權限 |

## 文獻如何變成程式（不是語意分析）

每篇文獻在本套件只貢獻「可程式化的變項」，不貢獻語意判斷：

| 文獻 | 程式化變項 | 落點 |
|---|---|---|
| 近合流三群（Lu & Lee-Kim 2019） | 目標區間、兩端判定 | calibrate.py、loop 停止條件 |
| CoG 量測（Chiu et al. 2020） | 逐音節 CoG、ΔCoG | audit.py |
| 韻母環境（Chiu et al. 2020） | final_class 特徵與加權 | lexicon.json、analyze.py |
| 語域效應（Lin & Wang 2024 等） | register 特徵、探針設計 | lexicon.json、probe |
| 過度矯正（台大論文 ERP） | watch 類條目、非捲舌字時長異常 | lexicon.json、audit v1 |
| 感知多線索（Du 海報） | 多線索綜合分數權重 | audit v1、calibrate.py |
| 韻律逐字控制（An et al. 2026 preprint） | 對齊邊界、重音/停頓量測 | audit v1、rewrite 斷句 |

語意層（這句話台灣人會不會這樣講、改了意思變沒變）沒有文獻能程式化，
也不假裝能：它由 LLM 在迴圈中判斷、由人類試聽背書，判斷結果
結構化寫回詞庫，之後同類情況程式就能直接執行——這就是學習迴圈。

## 改善與校正機制（完整迴圈）

```
台詞 → analyze（程式標風險） → rewrite（程式改固定搭配）
     → LLM 改語意型命中 → synth → audit（程式量測）
     → 落入梯度？交付 : 已知改法自動修正（≤3 次）
     → 無已知改法：LLM 提案 + 試聽檔 → 人類一句裁決
     → 裁決寫回 lexicon/cases/checker → calibrate 更新 profile
     → selftest 回歸（被拒 pattern 不得重現）
```

- 改善靠證據累積，不靠調參數猜測：每次裁決都變成結構化條目。
- 校正按 backend/voice/speed 分 profile；樣本不足或區間重疊時
  calibrate.py 明說不可靠，迴圈降級為「問人」而不是硬交付。
- 聲線更新（backend 換模型）視為新 profile，舊門檻自動失效重校。
