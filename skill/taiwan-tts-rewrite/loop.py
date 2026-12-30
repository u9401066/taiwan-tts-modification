#!/usr/bin/env python3
"""自主迴圈控制器（程式化狀態機；合成與審查由外部注入，BLUEPRINT P1-3）。

注入介面（新，文件化於此；舊 mock 介面相容見下）：
  synth(text) -> audio_ref | bytes | SynthResult dict（adapters 格式）
  audit(audio_ref, text) -> AuditReport dict（audit.audit_audio 格式）：
      {"metric_tier": {"outlier_block": {"passed": bool, "ratio": float},
                       "ranking": {"score": ...}, "verdict": None},
       "flags": [{"char": ..., "flag": "over_retroflex"|...}, ...],
       "salience_triggered": bool（可選，缺省由 flags 推導）}
  llm_rewrite(text, candidates) -> new_text（可選）：已知但需語意判斷的
      改法交 LLM 產新台詞後重入迴圈；未注入則停在 needs_llm_rewrite。

停止條件（三級用途 P0-2，交付判定不讀絕對分數）：
  delivered  <=>  已知問題清零（analyze 無未解 avoid/watch/異讀命中，
                  顯著性放寬者不算）AND outlier_block 通過
                  AND 顯著性未觸發（audit salience_triggered 為 False）。
  ranking.score 只排序、永不參與交付判定——分數再差，三關全過就交付；
  分數再好，離群不過就不交付。
  已知觸發無自動改法（如老師，replacement=None）-> needs_human，
  不自動套用、不平替、不默默交付。
  被拒 pattern -> blocked_rejected；需語意改法 -> needs_llm_rewrite
  （有注入 llm_rewrite 時自動重入，上限 max_iterations）。

舊介面相容：audit 回傳 {"verdict": "in_gradient"|..., "flags": [詞...]}
仍可跑——in_gradient 視為 outlier 通過且顯著性未觸發，其餘視為未通過。
但 stop_reason 已依藍圖改名：in_gradient -> delivered（selftest 需同步）。

回傳 LoopTrace（§2.6）＋舊欄位相容鍵（trace/final_text/audio）：
  {"iterations": [{"n", "text", "edits", "synth": {...},
                   "audit_summary": {"outlier_passed", "flags",
                                     "ranking_score", "salience_triggered"},
                   "action"}],
   "stop_reason": delivered|blocked_rejected|needs_human|
                  needs_llm_rewrite|max_iterations,
   "final": {"text", "audio_sha256"}, "final_text", "audio", "trace", ...}

稽核日誌（P2-4）：audit_log_path 給定時 append-only 寫 JSONL 一行
（原文/改寫/規則/音檔 SHA/引擎/裁決欄位 verdict=None 待人工填）；
預設 None 不寫（台詞可能私人，日誌不進 repo，由呼叫端決定本機路徑）。
"""
import hashlib
import json
import pathlib
from datetime import datetime, timezone

from analyze import analyze
from rewrite import rewrite


def _unresolved_hits(text):
    """已知問題：未被顯著性放寬、非 keep 的命中（異讀軌不放寬，含 pending）。"""
    return [h for h in analyze(text)["hits"]
            if h["strategy"] != "keep" and not h.get("salience_relaxed")]


def _normalize_audit(report):
    """AuditReport 或舊 mock dict -> (outlier_passed, salience_triggered, flags, score)。"""
    if not isinstance(report, dict):
        return False, True, [], None
    tier = report.get("metric_tier")
    if isinstance(tier, dict):
        outlier = tier.get("outlier_block") or {}
        flags = report.get("flags") or []
        salience = report.get("salience_triggered")
        if salience is None:
            salience = any(
                (f.get("flag") == "over_retroflex") if isinstance(f, dict)
                else True for f in flags)
        return (bool(outlier.get("passed")), bool(salience), flags,
                (tier.get("ranking") or {}).get("score"))
    # 舊介面相容
    ok = report.get("verdict") == "in_gradient"
    return ok, not ok, report.get("flags", []), report.get("score")


def _synth_summary(audio, engine, voice_profile):
    sha, ref = None, audio
    if isinstance(audio, dict):
        sha = audio.get("audio_sha256")
        ref = audio.get("audio_path") or audio.get("audio_ref")
        engine = audio.get("backend", engine)
        voice_profile = audio.get("voice", voice_profile)
    if sha is None and isinstance(audio, (bytes, bytearray)):
        sha = hashlib.sha256(bytes(audio)).hexdigest()
        ref = None
    if sha is None and isinstance(ref, str) and pathlib.Path(ref).is_file():
        sha = hashlib.sha256(pathlib.Path(ref).read_bytes()).hexdigest()
    return {"audio_ref": ref, "audio_sha256": sha,
            "backend": engine, "voice": voice_profile}


def _append_audit_log(path, record):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:  # append-only，永不覆寫
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_loop(text, synth, audit, max_iterations=3, llm_rewrite=None,
             audit_log_path=None, engine="meta_tts",
             voice_profile="meta-voice-a", profile=None):
    iterations, current, audio = [], text, None
    result = None
    for n in range(1, max_iterations + 1):
        plan = rewrite(current, profile=profile)
        if plan["rejected_patterns"]:
            iterations.append({"n": n, "text": current, "edits": [],
                               "synth": {}, "audit_summary": None,
                               "action": "blocked_rejected:"
                                         + ",".join(plan["rejected_patterns"])})
            result = {"stop_reason": "blocked_rejected",
                      "rejected": plan["rejected_patterns"]}
            break
        if plan["edits"]:
            current = plan["rewritten"]
        unresolved = _unresolved_hits(current)
        if unresolved:
            no_fix = [h for h in unresolved
                      if h["replacement"] is None and h["status"] == "verified"]
            candidates = [{"word": h["word"], "suggestion": h["replacement"],
                           "risk": h["risk"], "reasons": h["reasons"],
                           "track": h["track"], "status": h["status"]}
                          for h in unresolved]
            if no_fix:
                iterations.append({
                    "n": n, "text": current, "edits": plan["edits"],
                    "synth": {}, "audit_summary": None,
                    "action": "needs_human:" + ",".join(h["word"] for h in no_fix)})
                result = {"stop_reason": "needs_human", "candidates": candidates,
                          "flags": [h["word"] for h in no_fix],
                          "note": "已知觸發無自動改法（如老師）：不自動套用、不平替，"
                                  "提案 pending 或交人工裁決"}
                break
            if llm_rewrite is not None and n < max_iterations:
                new_text = llm_rewrite(current, candidates)
                iterations.append({
                    "n": n, "text": current, "edits": plan["edits"],
                    "synth": {}, "audit_summary": None,
                    "action": "llm_rewrite:" + ",".join(c["word"] for c in candidates)})
                if new_text and new_text != current:
                    current = new_text
                    continue
            iterations.append({
                "n": n, "text": current, "edits": plan["edits"],
                "synth": {}, "audit_summary": None,
                "action": "needs_llm_rewrite:"
                          + ",".join(c["word"] for c in candidates)})
            result = {"stop_reason": "needs_llm_rewrite",
                      "candidates": candidates,
                      "note": "已知改法需語意判斷：交 LLM 產新台詞後重入迴圈"}
            break

        # 已知問題清零 -> 合成 + audit，三關判定（不讀 ranking 分數）
        audio = synth(current)
        report = audit(audio, current)
        outlier_passed, salience_triggered, flags, score = _normalize_audit(report)
        synth_info = _synth_summary(audio, engine, voice_profile)
        delivered = outlier_passed and not salience_triggered
        iterations.append({
            "n": n, "text": current, "edits": plan["edits"],
            "synth": synth_info,
            "audit_summary": {"outlier_passed": outlier_passed, "flags": flags,
                              "ranking_score": score,
                              "salience_triggered": salience_triggered},
            "action": "delivered" if delivered else
                      ("outlier_block_failed" if not outlier_passed
                       else "salience_triggered")})
        if delivered:
            result = {"stop_reason": "delivered"}
        else:
            result = {"stop_reason": "needs_human", "flags": flags,
                      "note": "已知問題已清零但 audit 未過關（離群或顯著性）："
                              "交人工試聽，新規則只能 pending"}
        break
    else:
        result = {"stop_reason": "max_iterations"}

    final_synth = iterations[-1]["synth"] if iterations else {}
    out = {"iterations": iterations, "trace": iterations,
           "final": {"text": current,
                     "audio_sha256": final_synth.get("audio_sha256")},
           "final_text": current, "audio": audio, **result}
    if audit_log_path:
        _append_audit_log(audit_log_path, {
            "ts": datetime.now(timezone.utc).isoformat(),
            "original": text, "final_text": current,
            "edits": [e for it in iterations for e in it["edits"]],
            "rules": sorted({e.get("rule") for it in iterations
                             for e in it["edits"] if e.get("rule")}),
            "audio_sha256": out["final"]["audio_sha256"],
            "engine": final_synth.get("backend", engine),
            "voice_profile": final_synth.get("voice", voice_profile),
            "stop_reason": out["stop_reason"],
            "verdict": None,  # 人工裁決欄位，程式永不填
        })
    return out


if __name__ == "__main__":
    # 內建 mock 演示：已知問題自動修正後三關全過 -> delivered
    def synth(t):
        return f"mock://{abs(hash(t)) % 9999}"

    def audit(a, t):
        return {"metric_tier": {"outlier_block": {"passed": True, "ratio": 1.2},
                                "ranking": {"score": 5280}, "verdict": None},
                "flags": [], "salience_triggered": False}

    demo = "晚上。我知道，今天從早忙到晚。早上吃完早餐，就忙個不停。心裡很踏實。"
    print(json.dumps(run_loop(demo, synth, audit), ensure_ascii=False, indent=1))
