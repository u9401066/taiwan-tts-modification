---
name: taiwan-tts-rewrite
description: 台灣腔 TTS 台詞前處理：合成中文語音前查詞庫、改用詞避開觸發字、跑檢查器，試聽裁決寫回詞庫。
---

# taiwan-tts-rewrite

讓主流 TTS 說出自然台灣腔華語的台詞前處理。目標是台灣華語捲舌弱化的
「近合流」梯度中間：不是字正腔圓，也不是全平的台灣國語；門檻以
「普遍可接受」為準，不以「完全聽不出」為準。

本檔只寫流程，不複述詞彙清單——清單以同目錄 `lexicon.json` 為唯一
程式權威（`rules.json` 是證據敘事層，`cases.json` 是試聽回歸案例）。
清單寫進散文必然漂移，流程中需要具體條目時一律讀 lexicon。

## 流程（每次中文 TTS 合成前必跑，不靠記憶）

1. 讀 `lexicon.json`。分工：程式做確定性分析與固定搭配改寫，
   LLM 做語意判斷（台灣慣用、語意保留），人類做試聽裁決。
   詞庫分雙軌：異讀軌（讀音對錯，優先、不因長文本放寬）與
   捲舌軌（程度微調，依感知顯著性分流）。
2. 跑 `python3 analyze.py "台詞"` 看風險標記與 `salience_context`，
   再跑 `python3 rewrite.py "台詞"`：程式只自動套用 lexicon 中
   `auto_apply` 的已驗證固定搭配，`needs_llm` 項目由你判斷，
   程式不代改。`check.py` 是快速版檢查，讀 lexicon 產生標記
   （與 analyze 同一權威，不另維護清單）。密度只是參考，
   觸發字與重音比密度更重要，密度低不保證沒觸發。
3. 改寫順序（O 版定案，具體條目查 lexicon 的 strategy/label）：
   - **避開改用詞優先**（strategy=avoid）：改用台灣慣用講法，
     避開用詞本身不是台灣慣用就退回重想，不硬換。
   - **保留輕微捲舌**（strategy=keep，含 acceptable_slight）：
     已裁決普遍可接受的詞保留原字，不避開、不平替；靠刪減其他
     捲舌詞降密度。acceptable_slight 是裁決結論，程式與 LLM
     都不得自行改寫這類詞。
   - **語境觸發分流**（label=trigger_contextual）：依
     lexicon 的 `context_condition` 與文本長度分流，短台詞
     避開、長文本可保留；異讀軌不適用此放寬。
   - **已知觸發、無自動改法類**（label=trigger 且 replacement
     為空，例：老師）：已知會捲但無經試聽驗證的固定改法。
     不自動套用、不平替、不默默交付；由 LLM 依語境提案改法
     （提案標 pending），或停下來交人類裁決。
   - **監看類**（strategy=watch / label=watch_prosody）：保留
     原字但標記，合成後 audit 與試聽時特別留意韻律／重音。
   - **平替字只救急**：專有名詞、數字、術語避不開且保留太捲時
     才用；每句最多一個、禁止疊用（疊用＝台灣國語刻板印象），
     須試聽驗證。lexicon 的 `rejected_patterns` 與
     `rejected_wording` 永遠不得重現。
4. 未命中詞：先分軌。異讀疑慮查台灣讀音來源（辭典→日常覆寫→
   試聽，試聽定案壓過辭典），找聲母、韻母核、聲調三者吻合的
   同音字；三者不全吻合就改用詞避開，不要硬替。同音替換限
   異讀軌、受密度上限約束、須整句試聽（讀音＋韻律雙驗），
   未經試聽只能標 pending。
5. 合成與降級：依目標引擎 adapter 的 `input_capabilities`
   決定 IR（目標讀音）降級路徑：注音／SSML 標註 ＞ 真詞避開 ＞
   同音替換（限異讀）＞ prompt 輔助 ＞ 保留；找不到等價手段
   明標無法轉化。純文字引擎走改用詞／同音替換／標點斷句。
   verified 不跨引擎繼承：換引擎先跑泛化矩陣建 profile，
   引擎專屬條目降級 pending 待重驗（見 repo docs/INSTALL.md、
   docs/GENERALIZATION.md）。
6. 合成後跑 `audit.py`，依 `loop.py` 迴圈修正（上限 3 次）。
   audit 指標三級用途：離群擋交付、排序（delta/CoG 只排順序）、
   裁決永遠人工試聽——交付判定是「已知問題清零＋離群通過＋
   顯著性未觸發」，不讀絕對分數。無已知改法或離群不過，
   停下來問人類，不默默交付。門檻以 `calibrate.py` 按
   backend/voice/speed 校正，樣本不足時降級問人。
7. 試聽裁決採 XAB 協定（repo docs/LISTENING.md）：成對比較＋
   固定錨點＋標出露餡字，不用絕對量尺跨批次比。人工每次回饋
   當回合寫回三處：`lexicon.json`（label/strategy/status 附
   證據）、`cases.json`（新案例）、相關文件；check 讀 lexicon
   自動同步，不手改清單。接受才標 verified；被拒標 rejected
   並保留；被取代標 superseded。寫回後重跑 `selftest.py` 回歸
   （含 lexicon 與 cases 一致性檢查）。

## 已知 pattern（單一聲線校準，換後端須重驗）

- 大陸腔集中在少數觸發字與重音節奏，非全面捲舌；改寫範圍寧小勿大。
- 觸發是語境現象（位置、重音、語域、文本長度），不是詞的固定
  屬性；孤立朗讀量不出觸發，探針須嵌流暢句（docs/PROBE-DESIGN.md）。
- 無捲舌聲母的詞也可能被聽成捲（摩擦時長與重音製造捲舌感），
  非捲舌聲母也可能帶口音（韻律層）；audit 分開評，不混算。
- 逐次合成不穩定是普遍現象、不是觸發指標；隨機引擎多次合成
  取中位數，deterministic 引擎不需重複。
- 書面正式複合詞硬平舌化像刻意台灣國語；這類詞依 lexicon
  裁決分流（避開／保留／語境分流），不平替。

## 邊界

- 改寫修讀音與觸發詞，修不了聲線本身的韻律與句調。
- 規則目前以單一聽者、單一聲線校準；換 backend／聲線後，
  觸發清單與 audit 門檻都要重新校準，不得直接套用。
- 不散布合成音檔；證據只留台詞與裁決。
