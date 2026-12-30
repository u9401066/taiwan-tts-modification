#!/usr/bin/env python3
"""程式化改寫：只自動套用 auto_apply=true 的已驗證固定搭配。

其餘命中（依語境改用詞、讀音替換、pending）一律列入 needs_llm，
由 LLM 做語意判斷（台灣慣用？語意保留？），程式不代改。
用法: python3 rewrite.py "台詞"  → JSON RewritePlan
"""
import json, sys
from analyze import analyze

def rewrite(text):
    plan = analyze(text)
    out, edits, needs_llm = text, [], []
    # 由後往前套用，避免 span 位移
    for h in sorted(plan["hits"], key=lambda x: -x["span"][0]):
        if h["auto_apply"] and h["replacement"]:
            s, e = h["span"]
            out = out[:s] + h["replacement"] + out[e:]
            edits.append({"from": h["word"], "to": h["replacement"],
                          "strategy": h["strategy"], "by": "program"})
        elif h["strategy"] != "keep":
            needs_llm.append((h["span"][0], {"word": h["word"],
                              "suggestion": h["replacement"],
                              "risk": h["risk"], "reasons": h["reasons"]}))
    return {"original": text, "rewritten": out, "edits": edits[::-1],
            "needs_llm": [x for _, x in sorted(needs_llm)], "rejected_patterns": plan["rejected_patterns"],
            "density_before": plan["density_per_100"],
            "density_after": analyze(out)["density_per_100"]}

if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    print(json.dumps(rewrite(text), ensure_ascii=False, indent=1))
