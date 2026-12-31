#!/usr/bin/env python3
"""台灣 TTS 台詞快速檢查：合成前必跑（BLUEPRINT P1-1）。

FLAGGED 不再硬編碼：由 lexicon.json（唯一程式權威）產生——
strategy=avoid 且 status=verified 的條目。詞庫裁決一改，check 自動跟上，
不再發生認真/事情已裁決 keep、check 卻仍誤標的漂移（缺陷 D6）。
被拒 pattern 亦讀 lexicon 的 rejected_patterns + rejected_wording。
pending 條目（avoid/reading_substitute）另列 PENDING 提醒，不算已知問題。

顯著性：trigger_contextual 條目（context_condition.type=salience）在
長文本（>= long_text_min_chars）放寬保留，與 analyze.py 分流一致；
異讀軌不放寬。

用法: python3 check.py "台詞" 或 echo 台詞 | python3 check.py
程式介面: check(text) -> (issues, retro_chars, density_per_100)（舊介面保留）
          check_report(text) -> dict（結構化，含 flagged/pending/rejected 明細）
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
LEX = json.loads((HERE / "lexicon.json").read_text(encoding="utf-8"))
from analyze import RETRO, heteronym_hits  # 捲舌字表單一權威（analyze.py，Unihan 系統化產生），不另維護

# FLAGGED: word -> 建議改法（None = 已知觸發但無自動改法，交 LLM/人工，如老師）
FLAGGED = {e["word"]: e.get("replacement") for e in LEX["entries"]
           if e["strategy"] == "avoid" and e["status"] == "verified"}
# PENDING: 未驗證條目，只提醒不擋（新規則只能 pending，試聽後才升 verified）
PENDING = {e["word"]: e.get("replacement") for e in LEX["entries"]
           if e["status"] == "pending"
           and e["strategy"] in ("avoid", "reading_substitute")}
# REJECTED: 已試聽被拒的平替/用詞，保留偵測避免重犯（來源：lexicon.json）
REJECTED = list(LEX["rejected_patterns"]) + list(LEX["rejected_wording"])

_ENTRIES = {e["word"]: e for e in LEX["entries"]}


def _salience_relaxed(entry, text):
    cc = entry.get("context_condition")
    return (isinstance(cc, dict) and cc.get("type") == "salience"
            and entry.get("track") == "retroflex"
            and len(text) >= cc.get("long_text_min_chars", 200))


def _hits(text, table):
    """最長匹配優先、命中區間鎖定（心裡很踏實 不再重複標 踏實）。"""
    occupied = [False] * len(text)
    found = []
    for word in sorted(table, key=len, reverse=True):
        i = 0
        while (j := text.find(word, i)) >= 0:
            if not any(occupied[j:j + len(word)]):
                for k in range(j, j + len(word)):
                    occupied[k] = True
                found.append((j, word))
            i = j + len(word)
    return [w for _, w in sorted(found)]


def check_report(text):
    flagged, relaxed = [], []
    for w in _hits(text, FLAGGED):
        if _salience_relaxed(_ENTRIES[w], text):
            relaxed.append(w)
        else:
            flagged.append({"word": w, "suggestion": FLAGGED[w],
                            "needs_human": FLAGGED[w] is None})
    pending = [{"word": w, "suggestion": PENDING[w]}
               for w in _hits(text, PENDING)]
    # 異讀表警示：verified 且有替換、且詞庫未裁決 keep → 問題；
    # pending 只警示不擋。與 lexicon 對齊（垃圾車依垃圾 verified）。
    heteronym_warnings = []
    for h in heteronym_hits(text):
        entry = _ENTRIES.get(h["word"])
        if entry and entry["strategy"] == "keep" and entry["status"] == "verified":
            continue
        if h["status"] == "verified" and h["homophone_substitute"]:
            flagged.append({"word": h["word"], "suggestion": h["homophone_substitute"],
                            "needs_human": False, "heteronym": True})
        elif h["status"] != "verified":
            heteronym_warnings.append(h)
    seen=set(); flagged=[f for f in flagged if not (f["word"] in seen or seen.add(f["word"]))]
    rejected = [w for w in REJECTED if w in text]
    retro = [c for c in text if c in RETRO]
    density = len(retro) / max(len(text), 1) * 100
    issues = []
    for f in flagged:
        if f["suggestion"]:
            issues.append(f"改用詞: 「{f['word']}」→「{f['suggestion']}」")
        else:
            issues.append(f"已知觸發無自動改法: 「{f['word']}」依語境改用詞，交 LLM/人工")
    for w in rejected:
        issues.append(f"禁用替換: 「{w}」已試聽被拒，不要用")
    _issued={f["word"] for f in flagged if f["suggestion"]}
    for f in flagged:
        if f.get("heteronym") and f["word"] not in _issued:
            issues.append(f"異讀替換: 「{f['word']}」→「{f['suggestion']}」（verified）")
    return {"text": text, "issues": issues, "flagged": flagged,
            "pending": pending, "heteronym_warnings": heteronym_warnings,
            "rejected": rejected,
            "salience_relaxed": relaxed, "retroflex_chars": retro,
            "density_per_100": round(density, 1),
            "ok": not issues}


def check(text):
    """舊介面：(issues, retro_chars, density_per_100)。pending 不計入 issues。"""
    r = check_report(text)
    return r["issues"], r["retroflex_chars"], r["density_per_100"]


if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    report = check_report(text)
    retro = report["retroflex_chars"]
    print(f"捲舌字 {len(retro)} 個 {''.join(retro)}，密度 {report['density_per_100']:.1f}/100字")
    for i in report["issues"]:
        print("⚠", i)
    for p in report["pending"]:
        sug = f"→「{p['suggestion']}」" if p["suggestion"] else ""
        print(f"○ pending（未驗證，試聽後才定案）: 「{p['word']}」{sug}")
    for h in report.get("heteronym_warnings", []):
        print(f"○ 異讀 pending 警示: 「{h['word']}」台{h['reading_tw_zhuyin']}／陸{h['reading_cn_zhuyin']}（只標記不改）")
    for w in report["salience_relaxed"]:
        print(f"○ 長文本顯著性放寬保留: 「{w}」")
    print("✓ 無已知問題" if report["ok"]
          else f"✗ {len(report['issues'])} 個問題，改完再合成")
