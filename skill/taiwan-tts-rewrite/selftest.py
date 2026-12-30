#!/usr/bin/env python3
"""安裝後自我驗證：O 版通過、原稿被擋、被拒 pattern 被擋、迴圈與校正可跑。
用法: python3 selftest.py   （全過 exit 0，任一失敗 exit 1）
"""
import sys, json, pathlib
from analyze import analyze
from rewrite import rewrite
from loop import run_loop
from calibrate import calibrate

O = "今天，今晚。我知道，今天從早忙到晚。今早吃完早餐，就忙個不停。有點累，不過心裡很安穩，我很喜歡這樣的一天。我第一次寫日記，我想把這份用心，慢慢留下來。"
ORIG = "十二月三十日，晚上。我知道，今天真的很充實。早上吃完早餐，我就開始處理事情。雖然有點累，可是心裡很踏實。這是我第一次寫日記，我想把這份認真，慢慢留下來。"

checks = []
def check(name, ok): checks.append((name, ok))

check("O版無已知問題", analyze(O)["verdict"] in ("clean", "review")
      and analyze(O)["max_risk"] < 0.5)
check("原稿被標 needs_rewrite", analyze(ORIG)["verdict"] == "needs_rewrite")
check("被拒平替被擋", analyze("我資道這四情")["verdict"] == "blocked_rejected")
r = rewrite(ORIG)
check("自動改寫套用固定搭配", "今晚" in r["rewritten"] and "今早" in r["rewritten"]
      and "心裡很安穩" in r["rewritten"])
check("語意改法交LLM不代改", any(h["word"] == "充實" for h in r["needs_llm"]))
res = run_loop(ORIG, lambda t: "mock://a",
               lambda a, t: {"verdict": "in_gradient", "flags": []})
check("迴圈可完成", res["stop_reason"] == "in_gradient")
cal = calibrate([{"cog_hz": 4340, "verdict": "too_retroflex"},
                 {"cog_hz": 5280, "verdict": "acceptable"},
                 {"cog_hz": 5633, "verdict": "too_flat"}])
check("校正樣本不足會警告", cal["reliable"] is False)

# P0-1 資料一致性：詞庫標籤不得與試聽裁決矛盾（認真事件）
_here = pathlib.Path(__file__).parent
_lex = {e["word"]: e for e in json.loads((_here/"lexicon.json").read_text())["entries"]}
_cases = json.loads((_here/"cases.json").read_text())
_bad = []
for v in _cases.get("probe_verdicts", []):
    e = _lex.get(v["word"])
    if not e: continue
    if v["label"].startswith("acceptable") and e.get("strategy") == "avoid":
        _bad.append(v["word"])
    if v["label"].startswith("trigger") and e.get("strategy") == "keep" \
       and v["label"] != "trigger_contextual":
        _bad.append(v["word"])
check("詞庫與試聽裁決一致", not _bad)

# P1 顯著性分流：充實短台詞標記、長文本放寬；異讀軌不放寬
_short = analyze("今天過得很充實。")
_long = analyze("今天過得很充實。" + "我們慢慢走過小鎮的街道，看著遠方的山和雲，心裡很平靜。" * 12)
check("顯著性上下文輸出", _short["salience_context"]["length_class"] == "short"
      and _long["salience_context"]["length_class"] == "long")
check("trigger_contextual 長文本放寬",
      any(h["word"] == "充實" and h["risk"] >= 0.5 for h in _short["hits"])
      and all(h["risk"] < 0.5 for h in _long["hits"] if h["word"] == "充實")
      and _long["verdict"] != "needs_rewrite")
_het = analyze("我研究了很久。" + "我們慢慢走過小鎮的街道，看著遠方的山和雲。" * 15)
check("異讀軌長文本不放寬",
      any(h["word"] == "研究" and h["track"] == "heteronym"
          and not h["salience_relaxed"] for h in _het["hits"]))
check("詞庫雙軌欄位完整",
      all("track" in e and "source" in e for e in _lex.values())
      and all(e.get("zhuyin_target") for e in _lex.values()
              if e["track"] == "heteronym"))

for name, ok in checks:
    print(("✓" if ok else "✗"), name)
sys.exit(0 if all(ok for _, ok in checks) else 1)
