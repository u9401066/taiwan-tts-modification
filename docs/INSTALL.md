# 一鍵安裝：給 Muse 與其他 agent

## 使用者只要說一句話

> 安裝這個 skill：https://github.com/u9401066/taiwan-tts-modification

agent 應自行完成以下步驟，不把指令丟回給使用者：

1. 取得 repo（clone 或下載），先讀 `manifest.json` 與 `AGENTS.md`。
2. 跑 `python3 install.py --dry-run` 確認目標與檔案清單。
3. 跑 `python3 install.py`（自動偵測 skills 目錄，如 Muse 的
   custom-skills 目錄）。已存在舊版時先告知使用者，
   經同意加 `--force`（會自動備份舊版）。
4. 安裝器自動跑 `selftest.py`；全過才回報安裝完成，並說明之後
   合成中文台詞前會先跑 checker。
5. 不執行來路不明的遠端 script（不 curl | sh）；安裝內容只有
   skill 目錄的文字與 Python 程式，可逐檔檢查。

## 裝完立刻有什麼效果（A1，分層承諾）

效果分兩層，承諾範圍不同，不可混稱「裝完就台灣腔」：

**文字層（開箱即有，跨引擎大致成立）**

- 合成前 checker 擋已知觸發詞與被拒 pattern（清單讀
  lexicon.json，不靠 agent 記憶）。
- `rewrite.py` 自動套用已驗證固定搭配，語意型改法列給 LLM
  判斷、不代改；顯著性分流（短台詞嚴格、長文本放寬語境觸發詞）。
- `analyze.py` 給每個命中可解釋的風險分數與依據（文獻變項／試聽證據）。
- `loop.py` 迴圈控制器：agent 注入自己的 synth/audit 函式即可閉迴圈，
  上限 3 次、無已知改法停下來問人；交付判定不讀絕對分數。
- `calibrate.py` 由人工裁決算 backend 專屬目標區間，樣本不足會警告。

**profile 層（引擎專屬，verified 不跨引擎繼承）**

- 觸發清單、CoG 門檻、delta 幅度、異讀替換、重複次數都是
  特定引擎／聲線的校準結論。跨引擎泛化測試（GENERALIZATION.md，
  三引擎 180 次）實證：改寫效益逐引擎縮減至反向，台灣訓練引擎
  上異讀替換甚至是 no-op（原字與替換音檔相同）。把校準引擎的
  verified 直接套到新引擎，可能過度改寫或誤判。
- 因此新引擎接入流程固定：先跑泛化矩陣（約 60 次合成：改版
  對照、探針 medial＋control、異讀原字 vs 替換、句尾／句中
  對照）建 profile（含 input_capabilities、deterministic、
  native_taiwan_reading 等欄位，見 ARCHITECTURE §3.3），
  再決定啟用哪些軌與門檻；引擎專屬條目在新 profile 下先降級
  pending，經該引擎試聽裁決才升 verified。
- 安裝後自動引擎體檢探針尚在規劃（BLUEPRINT P3）；目前矩陣
  由 agent 依 GENERALIZATION.md 手動執行，不宣稱已自動化。

## 合成介面（裝完怎麼合成）

本 skill 不綁合成器、不內建聲線。agent 用自己環境已有的 TTS
工具合成，voice 用自己環境的校準聲線（placeholder
`<your-voice>`）。範例模板：
`<your-tts-cli> speak --voice <your-voice> --language zh --speed 93 --output seg01.mp3 --text-stdin`
段速梯度：基準 93／過渡 91／高風險 90／極高風險 88，
相鄰段差 ≤3（見 SKILL.md 第 5 步）。audit 需要 `ffmpeg`
與 `numpy`，install.py 會檢查並警告缺項（缺了文字層仍可用，
audit/拼接不可用）。

## 手動安裝（人類）

```bash
git clone https://github.com/u9401066/taiwan-tts-modification
cd taiwan-tts-modification
python3 install.py            # 或 --target <你的 skills 目錄>
```

## 更新與移除

- 更新：重新取得 repo 後 `python3 install.py --force`（舊版自動備份）。
- 移除：刪掉 skills 目錄下的 `taiwan-tts-rewrite/` 即可，無其他殘留。
- 使用者本地校準（overlay 詞庫、profiles）不放在 skill 目錄內，
  更新不會覆蓋；設計見 [LEXICON.md](LEXICON.md)。
