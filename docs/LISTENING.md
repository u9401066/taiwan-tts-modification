# XAB 試聽協定

版本：v1（2026-12-30）
依據：CONVERGENCE L18（MOS 不可跨批次比；XAB＋標出差異處優於
accentedness 量尺）、S2/S6（CER/ASR 抓不到腔調，試聽是權威）、
鏈 F（自動指標只排序不裁決）。本協定產出字級裁決，直接寫回
lexicon/cases/文件。

## 原則

1. **成對比較，不用絕對量尺**：每次只比兩版（A/B），回答
   「哪一版比較像台灣自然講法」或「兩版都可接受／都不可接受」。
   不打 MOS 分數，不跨批次比數字。
2. **固定錨點**：每批試聽開頭與中段穿插錨點句校準耳朵：
   - 目標錨點：O 版校準段（台詞見 skill/taiwan-tts-rewrite/
     cases.json 的 O 版 text），代表「普遍可接受」梯度。
   - 過捲錨點：原稿校準段（cases.json 的 base_text），代表
     字正腔圓端。
   錨點須與受測句同一引擎／聲線／語速合成；換引擎重新合成
   錨點，錨點裁決不跨引擎沿用。
3. **標露餡字**：聽者指出哪個字／哪個位置露餡（捲舌、異讀、
   輕聲弱化、邊界、重音分開標），不只給整體印象。露餡字是
   詞庫條目的直接證據。
4. **門檻是普遍可接受**：帶一點腔但普遍可接受標
   acceptable_slight（keep），不要求完全聽不出（U7/U11）。
5. **盲聽與隨機順序**：A/B 順序隨機、標籤不先告知聽者；
   同一對可重複出現查一致性。隨機引擎每版合成多次時，
   試聽用中位數代表音檔並記錄挑選方式；deterministic 引擎一次即可。

## 流程

1. 依量測排序（delta/CoG）或詞庫 pending 清單組批，單批
   以聽者能專心聽完為限，不逐句陪跑全部合成。
2. 每題：先播錨點（批首）→ A 版 → B 版 → 聽者回答
   （較自然的一版／都可接受／都不可接受）＋標露餡字＋一句原意。
3. 異讀題用三版對照（原字／同音替換／真詞或標註，CONVERGENCE
   實驗二）：同時驗讀音正確與韻律不壞，兩者都過才可升 verified。
4. 長文本顯著性題（實驗四）：同詞短句版 vs 長段落版成對，
   標長版是否仍注意到露餡字，校準 context_condition 門檻。
5. 當回合寫回三處：lexicon.json（label/strategy/status＋證據）、
   cases.json（Verdict 案例）、相關文件；跑 selftest 一致性檢查。

## 裁決標籤對照

| 聽感結果 | label | strategy |
|---|---|---|
| 明顯捲／異讀錯，須改 | trigger | avoid（有驗證改法才 auto_apply） |
| 明顯捲但無驗證改法 | trigger | avoid、replacement 空（已知觸發無自動改法類） |
| 短台詞明顯、長文本不注意 | trigger_contextual | avoid＋context_condition 分流 |
| 帶一點腔、普遍可接受 | acceptable_slight | keep |
| 自然可接受 | （無） | keep |
| 非捲舌聲母的韻律／元音問題 | watch_prosody | keep、pending 待專門探針 |
| 證據不足／兩版都不可接受且無改法 | （pending） | 維持 pending，排下批 |

## Verdict schema（寫入 cases.json）

```json
{
  "word": "老師",
  "text": "載體句",
  "label": "trigger",
  "verdict": "裁決原意（一句）",
  "exposed_chars": ["師"],
  "exposed_type": "retroflex|heteronym|neutral_tone|boundary|stress|vowel",
  "comparison": "a_better|b_better|both_acceptable|both_unacceptable",
  "anchors": ["O版", "原稿"],
  "listener": "primary",
  "context": "probe_listening",
  "date": "2026-12-30",
  "engine": "meta_tts",
  "voice_profile": "profile 別名（不寫聲線原始代號）",
  "speed": 95,
  "protocol": "xab_anchor"
}
```

`listener` 與 `context` 為第二聽者與場合分群預留（L10/L16）；
單聽者階段固定 primary，文件明說 verified 是決策權威非普遍聽感。

## 試聽清單（XAB 首批已跑 2026-12-31，裁決見 cases.json xab_verdicts 與 CHANGELOG 0.5.1；下批曝光序如下）

曝光序：**研究／垃圾／星期／異讀表前 20／場期族**。
比較經查證兩岸同讀（ㄅㄧˇ ㄐㄧㄠˋ），已移出異讀候選，不入批。

1. **異讀軌 pending 三詞**：研究／垃圾／星期，各三版對照（原字／
   同音替換／真詞或標註），驗讀音＋韻律；過關才由 pending
   升 verified，替換密度與整句自然度一併記錄。
2. **異讀表前 20**：docs/HETERONYM-TABLE.md 依詞頻排序前 20 條
   候選（全 pending），同三版對照；裁決寫回後才入 lexicon。
3. **場期族**：場（TW ㄔㄤˊ／CN ㄔㄤˇ，如廣場／牧場／市場）與
   期（TW ㄑㄧˊ／CN ㄑㄧ，如日期／學期）聲調差整族代表詞試聽，
   一條規則涵蓋整族與否以裁決為準。
4. **雖然**（pending 長期懸置，量測最不像觸發 delta +502，
   無裁決）：短句成對（原字 vs 改用詞版）＋標露餡字，
   決定 keep/acceptable_slight 或維持 avoid。
5. 探針 v2 合成後：unknown 詞（真的／城市／認識／支持／市場）
   依新 delta 排序取前段，control 正常帶外者不入批、先換控制重測。
