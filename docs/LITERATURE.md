# 文獻基礎：台灣華語捲舌與 TTS 分析

版本：v0.2（2026-12-30）
用途：本專案每個量測指標與設計決策的文獻依據。區分三種證據等級：
**文獻結論**（同儕審查或學位論文）、**本專案實測**、**待驗證假設**。
架構對照見 [ARCHITECTURE.md](ARCHITECTURE.md) §1。

## 1. 核心結論

### 1.1 近合流，不是消失（文獻結論）
台灣華語的平翹舌對比是梯度「近合流」：對比縮小但未中和。說話者可分
合流／中間／對比三群，中間群約一半詞保留對比、一半合流；合流群平翹
ΔCoG 約 1,465 Hz、對比群約 2,957 Hz，且合流群仍有小而一致的頻譜差異，
顯示底層表徵仍區分兩類音（Lu & Lee-Kim 2019）。
→ 設計含義：目標是梯度區間，audit 兩端都要擋；全平是過度修正，不是目標。

### 1.2 CoG 是標準量測，但不是唯一線索（文獻結論）
摩擦音頻譜重心（center of gravity）是區分噝音的可靠譜矩：平舌 CoG 高、
捲舌低；台灣捲舌 CoG 高於北京（發音位置前移），平翹 ΔCoG 小於北京
（Chiu et al. 2020，超音波舌位＋CoG；其引 Chang 2012：台灣 [ʂ] 約
6,224 Hz、北京約 5,161 Hz）。但同一研究也指出：調音合流不完全反映在
CoG 上，說話者可能用輔助調音姿勢維持聲學對比。
→ 設計含義：CoG 是 audit 主指標，但必須搭配時長、重音等輔助線索；
單一門檻必然誤判。

### 1.3 韻母環境制約合流（文獻結論）
[s–ʂ] 合流分三型：完全合流、不合流、語境依存合流（僅在 [a] 前合流）；
舌尖韻 [ɨ] 與 [o] 前較保留對比（Chiu et al. 2020）。
→ 設計含義：觸發風險預測要看韻母類別；含 shi 舌尖韻的詞（實、事、市、師）
是高風險群，本專案探針的摩擦幀數排序與此一致（實測，見 probe 紀錄）。

### 1.4 語域與正式程度放大對比（文獻結論＋實測）
朗讀／正式語域的平翹對比強於口語；自發語音研究中對比仍可由 CoG 區分，
但變異大（Lin & Wang 2024，自發語音 2,256 tokens）。
本專案實測：孤立引用式朗讀（「{詞}，{詞}。」）讓 24 詞有 22 個擠進偏捲區，
量不出流暢句中的觸發字。
→ 設計含義：TTS 朗讀腔本身偏正式；短句、口語化句式是降捲手段；
探針必須嵌流暢載體句，不能孤立朗讀。

### 1.5 過度矯正：平舌字被捲回去（文獻結論＋實測）
去捲舌化（/tʂ, tʂʰ, ʂ/ → [ts, tsʰ, s]）是高頻變異，過度矯正
（/ts, tsʰ, s/ → [tʂ, tʂʰ, ʂ]）是低頻變異；聽者對兩者的處理成本不同，
且合流組聽者仍能區分平翹（台大碩士論文，ERP 實驗，42 名母語者）。
本專案實測：「下去」無捲舌聲母卻被聽成捲，摩擦幀數異常高（31 幀）。
→ 設計含義：audit 不能只查捲舌字；非捲舌字的摩擦時長與重音異常也要標。

### 1.6 感知是多線索的（文獻結論）
合流與未合流聽者的感知邊界不同；未合流者更依賴 CoG 以外線索
（如母音 F2 過渡）（Du，感知實驗海報）。ERP 研究亦顯示變異體的
詞彙觸接成本受出現頻率調節。
→ 設計含義：retroflex_score 應是多線索綜合分數，權重以人工裁決校準；
「聽起來捲」不等於 CoG 低。

### 1.7 r 弱化與兒化（文獻整理）
台灣華語 r（[ʐ]）弱化為 [z] 或 [l]，兒化 [ɚ] 弱化為 [ə]；新派捲舌
讀法近英文 ch/sh（tʃ/tʃʰ/ʃ）。平翹不清普遍存在於各族群、連新聞主播
都有，不被視為台灣國語標記。
→ 設計含義：r 音節與 zh/ch/sh 分開評分（看 F3）；兒化詞列入避開清單；
目標是降到自然梯度，不是消滅捲舌。

### 1.8 華語韻律的逐字控制與對齊（文獻結論，preprint）
華語 TTS 的韻律（音高、時長、能量、停頓）可逐字標記與控制，
前提是可靠的強制對齊（MFA／WhisperX 類工具）；整句風格提示
無法指定單一音節的重音位置（An et al. 2026，arXiv preprint，審查中）。
→ 設計含義：audit 逐字版先解決對齊；重音問題（「晚」的強調）
靠斷句與改用詞處理，是 rewrite 的責任，不只是 audit 的標記。

## 2. 本專案實測（2026-12-30，單一聲線、單一聽者）

- O 版 pattern 定案：避開改用詞優先、實詞保留輕微捲舌、平替只救急；
  全平版被裁決為台灣國語刻板印象（與 §1.1 近合流一致）。
- 整段 CoG 排序與聽感一致：字正腔圓 4,340 Hz、K 版 4,736、
  O 版 5,280、全平 5,633。注意：整段值遠低於文獻逐音節值，
  因為整段平均含母音與其他摩擦音——**不可與文獻數字直接比較**，
  逐音節版才有可比性。
- 大陸腔集中在少數觸發字（踏實、下去）加重音節奏，非全面捲舌；
  字正腔圓版其實只有踏實捲、其餘是「晚」的重音強調。
- 「踏實」逐次合成不穩定：同字一次可接受、一次捲。避開比賭運氣可靠。
- 摩擦時長（幀數）排序與舌尖韻假設一致；是否比 CoG 更穩，待語境探針驗證。
- 跨 backend 門檻不可共用：luroufan 整段約 3,000 Hz 是音色／頻寬特性，
  不是捲舌警報。

## 3. 假設驗證狀態（2026-12-30 更新，依據 CONVERGENCE.md C12-7）

1. **部分驗證**：摩擦時長＋重音＋CoG 的組合分數，對觸發字的
   precision/recall 優於單一 CoG。證據：全量探針（232 次）顯示
   配對控制 delta 比絕對整段 CoG 更能分開已知組（踏實／充實落
   最負區），但 delta 仍受控制句污染、整段摩擦幀數被載體句污染
   不成立（CONVERGENCE E3–E5、E7、C1–C2）。組合分數的逐音節版
   （CoG＋摩擦時長＋重音，audit v1）尚未實作，precision/recall
   未量測，故僅部分驗證，不宣稱成立。
2. **待驗證**：韻母類別＋位置＋語域可預測新詞觸發風險，不必逐詞試聽。
   （舌尖韻高風險已有裁決命中：老師、充實；風險預測模型屬 P3，
   需探針＋裁決累積量。）
3. **待驗證**：正式複合詞在 TTS 中被放大捲舌的程度，大於日常口語詞
   （語域效應的 TTS 版）。（CONVERGENCE 實驗五：公告體 vs 口語體
   載體句對照，尚未執行；文獻內部 L4 vs L11 方向衝突見 C10。）
4. **已否證**：逐次合成不穩定性本身是觸發指標、不穩定的詞應自動
   改避開。證據：pilot 與全量探針顯示逐次不穩定是普遍現象而非
   觸發專屬——可接受詞日記 3 次範圍 1,012 Hz 大於觸發詞踏實
   356 Hz，全量多詞範圍逾 1,600 Hz（VERIFICATION pilot 結果、
   CONVERGENCE E6）。不穩定性的正確用途是量測方法要求（多次
   合成取中位數、隨機引擎才需要，見 GENERALIZATION），不是
   逐詞觸發判定；踏實改避開的依據是試聽裁決（U4），不是變異量本身。

## 4. 來源

- Chiu, Wei, Noguchi & Yamane (2020). Sibilant fricative merging in
  Taiwan Mandarin: tongue postures using ultrasound imaging.
  *Language and Speech* 63(4), 877–897. https://pmc.ncbi.nlm.nih.gov/articles/PMC7891883/
- Lu & Lee-Kim (2019). Enhancement of sibilant contrasts in near merger
  during word processing by Min-Mandarin bi-dialectal speakers.
  HISPhonCog 2019. https://site.hanyang.ac.kr/documents/10980062/13048521/HISPhonCog2019_P08_Lu_Lee-Kim.pdf
- Lin & Wang (2024). Exploring sibilant merge patterns for speaker
  profiling in Taiwan. PACLIC 2024. https://aclanthology.org/2024.paclic-1.114.pdf
- 字典音總是完勝嗎？——從腦波實驗看台灣華語噝音變異之表徵（台大碩士論文）。
  https://tdr.lib.ntu.edu.tw/jspui/handle/123456789/90002?mode=simple
- Du, B. Acoustic distance effect on the perception of sibilant mergers
  between retroflexes and alveolars in Taiwan Mandarin（海報）。
  https://commoncore.hku.hk/wp-content/uploads/2023/08/Poster-Baichen-Du.pdf
- An et al. (2026). Character-Level Prosody Control for Mandarin Speech
  Synthesis（arXiv:2610.29123，preprint，審查中）。
  https://arxiv.org/abs/2610.29123
- 臺灣國語（維基百科）：捲舌轉齒齦對照、新派讀法。
  https://zh.wikipedia.org/wiki/%E8%87%BA%E7%81%A3%E5%9C%8B%E8%AA%9E
