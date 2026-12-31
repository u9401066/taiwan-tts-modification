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
res = run_loop(O, lambda t: "mock://a",
               lambda a, t: {"verdict": "in_gradient", "flags": []})
check("迴圈已知清零可交付", res["stop_reason"] == "delivered")
res2 = run_loop(ORIG, lambda t: "mock://a",
                lambda a, t: {"verdict": "in_gradient", "flags": []})
check("迴圈未解已知問題不交付", res2["stop_reason"] == "needs_llm_rewrite")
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

# P1 check 改讀 lexicon：認真/事情不再誤標，老師/被拒正確標
from check import check_report
check("check O版通過", check_report(O)["ok"])
check("check 認真事情不誤標",
      check_report("他工作很認真，事情處理得很好。")["ok"])
check("check 老師與被拒被標",
      not check_report("老師今天教我們畫畫。")["ok"]
      and not check_report("我資道這四情")["ok"])

# P1 loop 三級停止：分數不參與判定，離群/顯著性擋交付，老師交人工
def _audit_tier(outlier=True, salience=False, score=0):
    return lambda a, t: {"metric_tier": {
        "outlier_block": {"passed": outlier, "ratio": 1.0},
        "ranking": {"score": score}, "verdict": None},
        "flags": [], "salience_triggered": salience}
check("loop 低分三關過仍交付",
      run_loop(O, lambda t: "mock://a", _audit_tier(score=3000))["stop_reason"] == "delivered")
check("loop 高分离群不過不交付",
      run_loop(O, lambda t: "mock://a",
               _audit_tier(outlier=False, score=6000))["stop_reason"] == "needs_human")
check("loop 顯著性觸發不交付",
      run_loop(O, lambda t: "mock://a",
               _audit_tier(salience=True))["stop_reason"] == "needs_human")
_calls = {"n": 0}
def _synth_count(t):
    _calls["n"] += 1
    return "mock://a"
check("loop 老師類交人工不合成",
      run_loop("老師今天教我們畫畫。", _synth_count,
               _audit_tier())["stop_reason"] == "needs_human"
      and _calls["n"] == 0)

# P2 adapter 雙後端降級：meta 異讀同音替換，luroufan no-op 不繼承 verified
from adapters import degrade_text, get_profile, MetaTTSAdapter
_src = "我早上研究垃圾，星期三再處理。"
_meta = degrade_text(_src, "meta_tts")
_luro = degrade_text(_src, "luroufan")
check("adapter meta 降級替換", "言舊" in _meta["sent_text"] and "勒色" in _meta["sent_text"])
check("adapter luroufan 異讀no-op不繼承",
      "研究" in _luro["sent_text"] and "早上" in _luro["sent_text"])
check("adapter profile 能力表完整",
      all("input_capabilities" in get_profile(e)
          and "deterministic" in get_profile(e)
          for e in ("meta_tts", "luroufan")))
_ad = MetaTTSAdapter(lambda t: "mock://audio")
check("adapter 注入合成回 SynthResult",
      _ad.synth(O)["backend"] == "meta_tts")

# P2 rewrite IR 與約束
check("rewrite IR與約束輸出",
      "ir" in r and "constraints_checked" in r
      and rewrite(O)["ir"] == [])

# P2 audit 三級結構（無音檔時只驗介面存在與 verdict 永遠 None 設計）
import audit as _audit_mod
check("audit 逐音節介面存在",
      callable(getattr(_audit_mod, "audit_audio", None))
      and callable(getattr(_audit_mod, "overall_cog", None)))

# 詞庫 source 用 profile 別名、dict 已標 superseded
check("source.voice 為 profile 別名",
      all(e["source"].get("voice") == "meta-voice-a" for e in _lex.values()))
_dict = json.loads((_here/"dict.json").read_text())
check("dict 標 superseded", "superseded" in json.dumps(_dict.get("_meta", {}),
      ensure_ascii=False))

# 逐段 audit/synth：切段、報告結構、局部語速與單段重做（mock 合成）
from segment_audit import split_segments, audit_segments, segment_synth
_segs = split_segments("往三燈港的路，要從長明城外面繞過去。\n\n第三天傍晚，你們走到城外的茶亭。" + "風特別大，火老是點不著。" * 8)
check("逐段切段上限與span",
      all(s["cjk_chars"] <= 40 for s in _segs)
      and all(s["span"][1] > s["span"][0] for s in _segs)
      and _segs[0]["index"] == 0)
import subprocess as _sp, tempfile as _tf, os as _os
_tmp = _tf.mkdtemp()
def _mock_synth(text, speed):
    p = _os.path.join(_tmp, f"seg-{abs(hash((text, speed))) % 10**8}.wav")
    _sp.run(["ffmpeg", "-v", "quiet", "-y", "-f", "lavfi",
             "-i", "sine=frequency=440:duration=0.6", p], check=True)
    return p
_out = _os.path.join(_tmp, "joined.mp3")
_res = segment_synth("今早我去市場買東希。風特別大，火老是點不著。",
                     _mock_synth, _out, speeds={1: 85},
                     redo={1: {"text": "風很大，火老是點不著。", "speed": 90}},
                     workdir=_tmp)
check("逐段synth局部語速與單段重做",
      _os.path.exists(_out) and _res["verdict"] is None
      and _res["segments"][1]["redone"]
      and _res["segments"][1]["speed"] == 90
      and "risk_order" in _res)
_rep = audit_segments(_out, "今早我去市場買東希。風很大，火老是點不著。")
check("逐段audit報告結構",
      _rep["verdict"] is None and len(_rep["segments"]) >= 1
      and all("risk_rank" in s and "flags" in s for s in _rep["segments"]))

# 2026-12-31 pattern：句尾捲舌（事）被抓且舌尖韻加權；句中事不誤報
_cf = analyze("晚上我開始言舊這件事，星奇三要跟學生討論。")
check("句尾事被抓舌尖韻加權",
      any(c["char"] == "事" and c["apical"] and c["risk"] > 0.7
          for c in _cf["clause_final_retroflex"])
      and _cf["risk_factors"]["apical_clause_final"] >= 1
      and _cf["risk_factors"]["nasal_final"] >= 1)  # 晚?上/星? 上為ㄤ韻
_med = analyze("這件事我明天再處理，好嗎？")
check("句中事不誤報句尾",
      not any(c["char"] == "事" for c in _med["clause_final_retroflex"]))

# 2026-12-31 捲舌字表系統化（Unihan）：吹熄句燭/燒/吹被抓，熄/蠟非捲舌不誤抓
_cx = analyze("蠟燭剛好燒到那條線，你就吹熄了。")
check("吹熄句捲舌字被抓",
      all(c in _cx["retroflex_chars"] for c in "燭燒吹")
      and not any(c in _cx["retroflex_chars"] for c in "熄蠟")
      and _cx["density_per_100"] > 0)

for name, ok in checks:
    print(("✓" if ok else "✗"), name)
sys.exit(0 if all(ok for _, ok in checks) else 1)
