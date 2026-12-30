#!/usr/bin/env python3
"""新引擎體檢探針（P3 低成本版）：產生接入矩陣計畫與空白 profile。

新引擎不得直接繼承其他引擎的 verified（見 docs/GENERALIZATION.md）。
本工具輸出：要合成的句子清單（異讀種子＋捲舌探針子集＋錨點句，
每句 repeats 依 deterministic）與待填 profile 模板。合成與量測
由 agent 用該引擎執行後回填，再決定啟用哪些軌與門檻。

用法: python3 tools/engine_probe.py --engine <id> [--deterministic]
      python3 tools/engine_probe.py --self-check
"""
import argparse, json, sys

HETERONYM = [("研究", "言舊"), ("垃圾", "勒色"), ("星期", "星奇"),
             ("比較", None), ("認識", None), ("休息", None)]
RETROFLEX = ["踏實", "老師", "充實", "知道", "時間", "早上"]
ANCHOR = "今天，今晚。我知道，今天從早忙到晚。今早吃完早餐，就忙個不停。"

def build_plan(engine_id, deterministic=False):
    repeats = 1 if deterministic else 5
    items = []
    for word, sub in HETERONYM:
        items.append({"kind": "heteronym", "word": word,
                      "text": f"這件事和{word}有關，我們慢慢說。",
                      "substitute_text": (f"這件事和{sub}有關，我們慢慢說。"
                                          if sub else None),
                      "repeats": repeats,
                      "check": "原字與替換音檔是否相同（已正規化=no-op）"})
    for word in RETROFLEX:
        items.append({"kind": "retroflex", "word": word,
                      "text": f"他說{word}這件事，要慢慢來。",
                      "repeats": repeats,
                      "check": "逐音節 CoG/摩擦時長與 control 方向"})
    items.append({"kind": "anchor", "word": None, "text": ANCHOR,
                  "repeats": repeats, "check": "整段 CoG 基準 cog_baseline"})
    profile = {"engine_id": engine_id, "voice_id": None, "version": None,
               "date": None, "deterministic": deterministic,
               "native_taiwan_reading": None, "cog_baseline": None,
               "delta_scale": None, "repeats_needed": repeats,
               "prosody_baseline": None, "verified_scope": [],
               "input_capabilities": {
                   "plain_text": True, "speed_pitch": None, "ssml": None,
                   "zhuyin_annotation": None, "prompt": None,
                   "reference_audio": None},
               "note": "回填前不得啟用任何 verified 條目"}
    return {"engine_id": engine_id, "total_syntheses":
            sum(i["repeats"] * (2 if i.get("substitute_text") else 1)
                for i in items),
            "items": items, "profile_template": profile}

def self_check():
    plan = build_plan("demo", deterministic=True)
    ok = (plan["profile_template"]["verified_scope"] == []
          and plan["total_syntheses"] > 0
          and build_plan("demo")["total_syntheses"] > plan["total_syntheses"])
    print("self-check:", "passed" if ok else "FAILED")
    return 0 if ok else 1

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--engine", default="new_engine")
    ap.add_argument("--deterministic", action="store_true")
    ap.add_argument("--self-check", action="store_true")
    a = ap.parse_args()
    if a.self_check:
        sys.exit(self_check())
    print(json.dumps(build_plan(a.engine, a.deterministic),
                     ensure_ascii=False, indent=1))
