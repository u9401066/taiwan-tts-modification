#!/usr/bin/env python3
"""程式化改寫：只自動套用 auto_apply=true 的已驗證固定搭配（BLUEPRINT P2-3）。

其餘命中（依語境改用詞、讀音替換、pending）一律列入 needs_llm，
由 LLM 做語意判斷（台灣慣用？語意保留？），程式不代改。

RewritePlan（§2.6）在舊欄位外新增：
  ir: 目標讀音中間表示（詞級注音目標形＋策略標記，backend 無關），
      每項含 degraded_to（依 profile 能力表降級：annotation|true_word|
      homophone|prompt|keep，見 adapters.degrade_ir）與 applied
      （是否已由程式套進 rewritten）。
  constraints_checked: 已檢查的約束名稱清單（§2.6 schema）；
  constraint_results: 逐項 {name, passed(True|False|None), detail}。
      passed=None 表示程式無法判定、交 LLM（如台灣慣用/語意保留），
      不假裝通過。約束含：密度不上升、平替每句<=1、標註每句<=3、
      異讀清零、無被拒 pattern。
  backend: 本次降級所依 profile 的 engine_id（預設 meta_tts）。

介面相容：rewrite(text) 舊呼叫不變；rewrite(text, profile="luroufan")
或 profile=dict 時，ir 降級形隨後端改變，且 verified 不跨引擎繼承的
後端不自動套用固定搭配（apply_unverified=True 可強制）。
用法: python3 rewrite.py "台詞" [meta_tts|luroufan]  → JSON RewritePlan
"""
import json
import pathlib
import re
import sys

from adapters import degrade_ir, get_profile
from analyze import analyze

HERE = pathlib.Path(__file__).parent
_LEX = json.loads((HERE / "lexicon.json").read_text(encoding="utf-8"))
_ENTRIES = {e["word"]: e for e in _LEX["entries"]}
_SENTENCE_SPLIT = re.compile(r"[。！？!?；;]")


def _resolve(profile):
    if profile is None:
        return get_profile("meta_tts")
    if isinstance(profile, str):
        return get_profile(profile)
    return profile


def _per_sentence_max(text, spans):
    """spans（字元區間）落在同一句的最大數量；句界以標點切。"""
    bounds, pos = [], 0
    for part in _SENTENCE_SPLIT.split(text):
        bounds.append((pos, pos + len(part)))
        pos += len(part) + 1
    counts = [sum(1 for s, _ in spans if lo <= s < hi) for lo, hi in bounds]
    return max(counts, default=0)


def rewrite(text, profile=None, apply_unverified=False):
    prof = _resolve(profile)
    plan = analyze(text)
    out, edits, needs_llm = text, [], []
    applied_spans = set()
    # 由後往前套用，避免 span 位移
    for h in sorted(plan["hits"], key=lambda x: -x["span"][0]):
        entry = _ENTRIES.get(h["word"], {})
        may_apply = (h["auto_apply"] and h["replacement"]
                     and (prof.get("applies_lexicon_verified", False)
                          or apply_unverified
                          or h["status"] != "verified"))
        if may_apply:
            s, e = h["span"]
            out = out[:s] + h["replacement"] + out[e:]
            applied_spans.add(tuple(h["span"]))
            edits.append({"from": h["word"], "to": h["replacement"],
                          "strategy": h["strategy"], "by": "program",
                          "rule": entry.get("rule"), "track": h["track"]})
        elif h["strategy"] != "keep" and not h.get("salience_relaxed"):
            needs_llm.append((h["span"][0], {"word": h["word"],
                              "suggestion": h["replacement"],
                              "risk": h["risk"], "reasons": h["reasons"],
                              "track": h["track"], "status": h["status"],
                              "needs_human": h["replacement"] is None
                              and h["status"] == "verified"}))

    # IR：非 keep、未被顯著性放寬的命中（keep/放寬者目標讀音即原字，不入 IR）
    ir_raw = []
    for h in plan["hits"]:
        if h["strategy"] == "keep" or h.get("salience_relaxed"):
            continue
        entry = _ENTRIES.get(h["word"], {})
        ir_raw.append({"span": h["span"], "word": h["word"],
                       "zhuyin_target": entry.get("zhuyin_target"),
                       "track": h["track"], "strategy": h["strategy"],
                       "replacement": h["replacement"], "status": h["status"],
                       "label": h.get("label"), "rule": entry.get("rule"),
                       "applied": tuple(h["span"]) in applied_spans})
    ir = degrade_ir(ir_raw, prof, apply_unverified=apply_unverified)

    after = analyze(out)
    density_before, density_after = plan["density_per_100"], after["density_per_100"]
    flat_spans = [tuple(i["span"]) for i in ir
                  if i["degraded_to"] == "homophone" and i["applied"]]
    annot_spans = [tuple(i["span"]) for i in ir if i["degraded_to"] == "annotation"]
    heteronym_left = [h["word"] for h in after["hits"]
                      if h["track"] == "heteronym" and h["strategy"] != "keep"]
    constraint_results = [
        {"name": "taiwan_idiomatic", "passed": None,
         "detail": "程式無法判定，交 LLM（避開用詞須台灣慣用講法）"},
        {"name": "semantic_preserved", "passed": None,
         "detail": "程式無法判定，交 LLM"},
        {"name": "retroflex_density_not_increased",
         "passed": density_after <= density_before,
         "detail": f"密度 {density_before} -> {density_after}/100字"
                   "（無絕對門檻，只驗不上升；觸發字與重音比密度重要）"},
        {"name": "flat_substitutes_max_1",
         "passed": _per_sentence_max(text, flat_spans) <= 1,
         "detail": f"已套用平替（同音替換）每句最多 "
                   f"{_per_sentence_max(text, flat_spans)} 個（上限 1，禁止疊用）；"
                   f"未套用同音替換候選 {sum(1 for i in ir if i['degraded_to'] == 'homophone')} 個，"
                   "LLM 套用時同受每句上限約束"},
        {"name": "annotation_density_max_3",
         "passed": _per_sentence_max(text, annot_spans) <= 3,
         "detail": f"注音標註每句最多 {_per_sentence_max(text, annot_spans)} 個（上限 3）"},
        {"name": "no_rejected_patterns",
         "passed": not after["rejected_patterns"],
         "detail": f"改寫後被拒 pattern: {after['rejected_patterns'] or '無'}"},
        {"name": "heteronym_cleared",
         "passed": not heteronym_left,
         "detail": ("異讀軌已清零" if not heteronym_left
                    else f"異讀軌未清（不放寬，待 LLM/人工處理）: {heteronym_left}")},
    ]
    return {"original": text, "rewritten": out, "edits": edits[::-1],
            "needs_llm": [x for _, x in sorted(needs_llm)],
            "rejected_patterns": plan["rejected_patterns"],
            "ir": ir, "backend": prof["engine_id"],
            "constraints_checked": [c["name"] for c in constraint_results],
            "constraint_results": constraint_results,
            "density_before": density_before, "density_after": density_after}


if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    profile = sys.argv[2] if len(sys.argv) > 2 else None
    print(json.dumps(rewrite(text, profile=profile), ensure_ascii=False, indent=1))
