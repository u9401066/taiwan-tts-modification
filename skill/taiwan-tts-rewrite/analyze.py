#!/usr/bin/env python3
"""程式化文本分析（確定性，不做語意判斷）。

做得到：詞庫最長匹配、捲舌字盤點與密度、韻母/語域/位置特徵、
風險評分（每分都有依據）、被拒 pattern 偵測。
做不到（交 LLM）：改用詞是否台灣慣用、語意是否保留、語境是否適合。
用法: python3 analyze.py "台詞"  → JSON
"""
import json, pathlib, sys

HERE = pathlib.Path(__file__).parent
LEX = json.loads((HERE / "lexicon.json").read_text(encoding="utf-8"))
RETRO = set("之知真這中重主住專轉裝張找照朝長常場唱車吃遲持城成承出處春純床窗書說手收受上傷商生聲身深什善山閃曬誰水睡數樹熟刷雙爽日人讓如果然後認熱入弱十是事實時始使世市試室視適釋充踏雖師識")

def risk(entry, text, start):
    """可解釋的風險分數 0-1：每個加分都對應文獻變項或試聽證據。"""
    score, reasons = 0.0, []
    if entry["strategy"] == "avoid" and entry["status"] == "verified":
        score += 0.55; reasons.append("已驗證觸發詞（試聽證據）")
    elif entry["strategy"] == "watch":
        score += 0.45; reasons.append("過度矯正型觸發（文獻：hypercorrection）")
    elif entry["strategy"] == "reading_substitute":
        score += 0.35; reasons.append("兩岸讀音差異詞（待試聽驗證）")
    elif entry["status"] == "pending":
        score += 0.25; reasons.append("pending 條目，未驗證")
    if entry.get("final_class") == "apical":
        score += 0.15; reasons.append("舌尖韻環境較保留對比（Chiu et al. 2020）")
    if entry.get("register") == "formal_compound":
        score += 0.10; reasons.append("正式複合詞，朗讀語域放大對比")
    if start + len(entry["word"]) >= len(text.rstrip("。！？")) - 1:
        score += 0.10; reasons.append("近句尾，易落重音位置")
    return min(round(score, 2), 1.0), reasons

LONG_TEXT_MIN = 200  # 長文本門檻（字元），待 CONVERGENCE 實驗四校準

def salience_context(text):
    """感知顯著性上下文（P0-3）：長度級距決定捲舌軌是否放寬；異讀軌不放寬。"""
    n = len(text)
    return {"char_count": n,
            "length_class": "long" if n >= LONG_TEXT_MIN else "short",
            "retroflex_relaxed": n >= LONG_TEXT_MIN,
            "heteronym_relaxed": False}

def analyze(text):
    hits, occupied = [], [False] * len(text)
    # 最長匹配優先：長詞先佔位，避免「心裡很踏實」與「踏實」重複命中
    for entry in sorted(LEX["entries"], key=lambda e: -len(e["word"])):
        w, i = entry["word"], 0
        while (j := text.find(w, i)) >= 0:
            if not any(occupied[j:j+len(w)]):
                for k in range(j, j+len(w)): occupied[k] = True
                s, reasons = risk(entry, text, j)
                relaxed = False
                cc = entry.get("context_condition")
                if (isinstance(cc, dict) and cc.get("type") == "salience"
                        and entry.get("track") == "retroflex"
                        and len(text) >= cc.get("long_text_min_chars", LONG_TEXT_MIN)):
                    # trigger_contextual：長文本感知顯著性低，保留不改（充實裁決）
                    s = min(s, 0.3); relaxed = True
                    reasons.append("長文本顯著性低，捲舌軌放寬保留（trigger_contextual）")
                hits.append({"word": w, "span": [j, j+len(w)],
                             "strategy": entry["strategy"],
                             "replacement": entry.get("replacement"),
                             "auto_apply": entry.get("auto_apply", False),
                             "status": entry["status"],
                             "risk": s, "reasons": reasons,
                             "track": entry.get("track", "retroflex"),
                             "label": entry.get("label"),
                             "salience_relaxed": relaxed,
                             "needs_llm": not relaxed and not entry.get("auto_apply", False)
                                          and entry["strategy"] != "keep"})
            i = j + len(w)
    hits.sort(key=lambda h: h["span"][0])
    rejected = [p for p in LEX["rejected_patterns"] + LEX["rejected_wording"] if p in text]
    retro = [c for c in text if c in RETRO]
    return {"text": text, "salience_context": salience_context(text), "hits": hits, "rejected_patterns": rejected,
            "retroflex_chars": retro,
            "density_per_100": round(len(retro) / max(len(text), 1) * 100, 1),
            "max_risk": max([h["risk"] for h in hits], default=0.0),
            "verdict": ("blocked_rejected" if rejected else
                        "needs_rewrite" if any(h["risk"] >= 0.5 for h in hits) else
                        "review" if hits else "clean")}

if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    print(json.dumps(analyze(text), ensure_ascii=False, indent=1))
