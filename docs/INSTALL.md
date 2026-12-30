# 一鍵安裝：給 Muse 與其他 agent

## 使用者只要說一句話

> 安裝這個 skill：https://github.com/u9401066/taiwan-tts-modification

agent 應自行完成以下步驟，不把指令丟回給使用者：

1. 取得 repo（clone 或下載），先讀 `manifest.json` 與 `AGENTS.md`。
2. 跑 `python3 install.py --dry-run` 確認目標與檔案清單。
3. 跑 `python3 install.py`（自動偵測 skills 目錄；Muse 為
   `~/workspace/custom-skills/`）。已存在舊版時先告知使用者，
   經同意加 `--force`（會自動備份舊版）。
4. 安裝器自動跑 `selftest.py`；全過才回報安裝完成，並說明之後
   合成中文台詞前會先跑 checker。
5. 不執行來路不明的遠端 script（不 curl | sh）；安裝內容只有
   skill 目錄的文字與 Python 程式，可逐檔檢查。

## 裝完立刻有什麼效果（A1，顯著且可驗證）

- 合成前 checker 擋已知觸發詞（早上／晚上／可是／踏實／下去…）
  與被拒平替（四情／可四／資道…），不再靠 agent 記憶。
- `rewrite.py` 自動套用已驗證固定搭配（今早／今晚／不過／忙個不停／
  心裡很安穩），語意型改法列給 LLM 判斷、不代改。
- `analyze.py` 給每個命中可解釋的風險分數與依據（文獻變項／試聽證據）。
- `loop.py` 迴圈控制器：agent 注入自己的 synth/audit 函式即可閉迴圈，
  上限 3 次、無已知改法停下來問人。
- `calibrate.py` 由人工裁決算 backend 專屬目標區間，樣本不足會警告。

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
