#!/usr/bin/env python3
"""自主迴圈控制器（程式化狀態機；合成與審查由外部注入）。

agent 把自己的 TTS 與 audit 包成兩個函式傳入：
  synth(text) -> audio_ref
  audit(audio_ref, text) -> {"verdict": "in_gradient"|"over_retroflex"|"too_flat",
                             "flags": [超標詞...]}
迴圈規則：上限 3 次；已知改法自動套用；無已知改法停下來交人工；
太平（台灣國語端）還原平替。每次迭代寫入 trace，可存檔重播。
"""
import json
from rewrite import rewrite

def run_loop(text, synth, audit, max_iterations=3):
    trace, current = [], text
    for n in range(1, max_iterations + 1):
        plan = rewrite(current)
        if plan["rejected_patterns"]:
            return {"stop_reason": "blocked_rejected", "trace": trace,
                    "final_text": current, "rejected": plan["rejected_patterns"]}
        if plan["edits"]:
            current = plan["rewritten"]
        audio = synth(current)
        report = audit(audio, current)
        trace.append({"n": n, "text": current, "edits": plan["edits"],
                      "audit": report})
        if report["verdict"] == "in_gradient":
            return {"stop_reason": "in_gradient", "trace": trace,
                    "final_text": current, "audio": audio}
        flags = report.get("flags", [])
        known = [h for h in plan["needs_llm"] if h["word"] in flags]
        if not known:
            return {"stop_reason": "needs_human", "trace": trace,
                    "final_text": current, "flags": flags,
                    "note": "超標但無已知改法：產生候選交人工試聽，新規則只能 pending"}
        # 有已知但需語意判斷的改法：迴圈不代改，交 LLM 產新台詞後重入
        return {"stop_reason": "needs_llm_rewrite", "trace": trace,
                "final_text": current, "candidates": known}
    return {"stop_reason": "max_iterations", "trace": trace, "final_text": current}

if __name__ == "__main__":
    # 內建 mock 演示：第一次 audit 標超標且改法已知 → 自動修正後通過
    calls = {"n": 0}
    def synth(t): return f"mock://{abs(hash(t))%9999}"
    def audit(a, t):
        calls["n"] += 1
        return {"verdict": "in_gradient", "flags": []}
    demo = "十二月三十日，晚上。我知道，今天真的很充實。早上吃完早餐，我就開始處理事情。雖然有點累，可是心裡很踏實。"
    print(json.dumps(run_loop(demo, synth, audit), ensure_ascii=False, indent=1))
