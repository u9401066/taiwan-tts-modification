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
RETRO = set("之知真這中重主住專轉裝張找照朝長常場唱車吃遲持城成承出處春純床窗書說手收受上傷商生聲身深什善山閃曬誰水睡數樹熟刷雙爽日人讓如然認熱入弱十是事實時始使世市試室視適釋充踏雖師識")

# 2026-12-31 試聽 pattern（風險因子，不改既有判定邏輯）：
# 句尾捲舌字被引擎邊界拉長加上捲尾音（近而），舌尖韻最甚（事/是/實…）；
# ㄢ/ㄤ 鼻韻尾捲舌字音節拉長放大捲感（長桿子）；ㄖ聲母字本身易重捲（繞/爾）。
APICAL = set("事是實十日師始吃知遲之只紙指志至治質直值織職執止持池齒斥赤試式世市視室適釋識食石拾時詩濕獅施失使史駛")
R_INITIAL = set("日人讓如然認熱入弱繞爾耳二而兒忍任刃紉扔仍戎絨茸冗容蓉溶熔榮")
NASAL_FINAL = set("張長常場唱上傷商山善閃曬專轉裝戰展站沾斬綻佔顫產鏟懺讒禪纏蟬饞陝杉珊刪扇煽擅膳贍然燃染冉讓壤嚷嚷攘穰")
CLAUSE_PUNCT = set("。！？；，、：…—\n.!?;,:")

def clause_final_retroflex(text):
    """子句末字（標點前）為捲舌聲母字清單：邊界拉長＋捲尾音風險。

    risk = base 0.5 + 句尾加權 0.2（封頂 1.0）；舌尖韻再 +0.15。
    只作風險因子輸出，不參與 verdict 判定（裁決仍靠試聽）。
    """
    out, start = [], 0
    for i, c in enumerate(text):
        if c not in CLAUSE_PUNCT:
            continue
        clause = text[start:i]
        # 子句末字：往回找最後一個中文字（略過引號/括號等）
        j = i - 1
        while j >= start and not ('\u4e00' <= text[j] <= '\u9fff'):
            j -= 1
        if j >= start and (text[j] in RETRO or text[j] in APICAL
                           or text[j] in R_INITIAL or text[j] in NASAL_FINAL):
            apical = text[j] in APICAL
            factors = ["clause_final"]
            if apical: factors.append("apical")
            if text[j] in NASAL_FINAL: factors.append("nasal_final")
            if text[j] in R_INITIAL: factors.append("r_initial")
            out.append({"char": text[j], "position": j,
                        "clause": clause.strip(),
                        "apical": apical,
                        "risk_factors": factors,
                        "risk_bonus": 0.2,
                        "risk": min(round(0.5 + 0.2 + (0.15 if apical else 0.0), 2), 1.0),
                        "reason": "句尾捲舌字邊界拉長加捲尾音（近而）"
                                  + ("，舌尖韻最甚" if apical else "")})
        start = i + 1
    return out

def risk_factors(text, clause_final):
    """全文明確風險因子彙總計數（2026-12-31 pattern）。"""
    return {"clause_final_retroflex": len(clause_final),
            "apical_clause_final": sum(1 for c in clause_final if c["apical"]),
            "nasal_final": sum(1 for c in text if c in NASAL_FINAL),
            "r_initial": sum(1 for c in text if c in R_INITIAL)}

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
    clause_final = clause_final_retroflex(text)
    return {"text": text, "salience_context": salience_context(text), "hits": hits, "rejected_patterns": rejected,
            "clause_final_retroflex": clause_final,
            "risk_factors": risk_factors(text, clause_final),
            "retroflex_chars": retro,
            "density_per_100": round(len(retro) / max(len(text), 1) * 100, 1),
            "max_risk": max([h["risk"] for h in hits], default=0.0),
            "verdict": ("blocked_rejected" if rejected else
                        "needs_rewrite" if any(h["risk"] >= 0.5 for h in hits) else
                        "review" if hits else "clean")}

if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    print(json.dumps(analyze(text), ensure_ascii=False, indent=1))
