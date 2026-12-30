#!/usr/bin/env python3
"""Synth adapter 與 backend profile（BLUEPRINT P2-2 / §2.4 / §2.7）。

定位：adapter 是執行層唯一出口。rewrite / audit / loop 不 import 特定後端；
後端差異全部收斂在 profile（能力表）與 IR 降級函式。

profile 欄位（GENERALIZATION「adapter profile 與新引擎接入」）：
  engine_id / voice_id（profile 別名，絕不寫真聲線代號）/ version / date /
  deterministic / native_taiwan_reading / cog_baseline / delta_scale /
  repeats_needed / prosody_baseline / verified_scope / input_capabilities

input_capabilities 六級（由弱到強，GENERALIZATION 輸入面表）：
  1 text_only            純文字：改用詞避開、同音替換、標點斷句
  2 prosody_params       文字＋語速/音高參數
  3 ssml                 SSML/停頓標記
  4 phoneme_annotation   注音/拼音/音素標註
  5 prompt               自然語言 prompt（效果不穩定，須驗證）
  6 reference_audio      參考音訊/聲音克隆
能力以布林欄位逐項記錄（不是只記最高級）：降級時逐項查，
找不到等價手段就明標 keep（無法轉化），不假裝等價。

IR 降級順序（§2.7）：標註 > 真詞避開 > 同音替換（限異讀軌）> prompt > 保留。
兩個特例（泛化實測，2026-12-30）：
  - native_taiwan_reading 的後端（如 luroufan）異讀已正規化，
    同音替換是 no-op（原字與替換音檔 byte-identical）→ 保留原字。
  - verified 不跨引擎繼承：profile 的 verified_scope 未涵蓋的
    verified 條目，在該後端降級為 keep（待該引擎自己的矩陣+試聽），
    除非呼叫端明確 apply_unverified=True。

用法（程式介面）：
  from adapters import get_profile, degrade_ir, apply_degradation, MetaTTSAdapter
  profile = get_profile("luroufan")
  degraded = degrade_ir(ir_items, profile)      # ir_items 見 rewrite.rewrite()["ir"]
  sent_text = apply_degradation(text, degraded) # 實際送合成的文字
  adapter = MetaTTSAdapter(synth_callable)      # 注入式：callable(text) -> 路徑/bytes/ref
  result = adapter.synth(text, ir=ir_items)     # -> SynthResult dict（§2.6）
CLI：python3 adapters.py "台詞" [meta_tts|luroufan]  → 降級對照 JSON（不合成）
"""
import copy
import hashlib
import inspect
import json
import pathlib
import sys
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).parent

INPUT_CAPABILITY_LEVELS = {
    1: "text_only",
    2: "prosody_params",
    3: "ssml",
    4: "phoneme_annotation",
    5: "prompt",
    6: "reference_audio",
}


def _capabilities(**kw):
    caps = {name: False for name in INPUT_CAPABILITY_LEVELS.values()}
    caps["text_only"] = True
    caps.update(kw)
    caps["max_level"] = max(
        lvl for lvl, name in INPUT_CAPABILITY_LEVELS.items() if caps[name])
    return caps


# --- profiles -------------------------------------------------------------
# 數字只寫實測過的；未測欄位一律 None 並註明，不借用其他引擎的數字。
_PROFILES = {
    "meta_tts": {
        "engine_id": "meta_tts",
        "voice_id": "meta-voice-a",  # profile 別名；真聲線代號不進 repo
        "version": "unversioned-profile-2026-12-30",
        "date": "2026-12-30",
        "deterministic": False,  # 逐次合成不穩定（CoG 範圍中位數 330Hz）
        "native_taiwan_reading": False,  # 異讀替換有聲學效果，須替換/避開
        "cog_baseline": {"overall_cog_hz": 5280,
                         "basis": "O 版校準句整段摩擦幀 CoG 中位數，單一聲線"},
        "delta_scale": 1.0,  # 本 profile 為 delta 基準（其他引擎不繼承）
        "repeats_needed": 5,  # 隨機合成器：多次取中位數
        "prosody_baseline": {"final_syllable_lengthening": "+33%",
                             "basis": "句尾每字時長 vs 句中（泛化矩陣）"},
        "verified_scope": "lexicon verified 條目（單一聽者、meta-voice-a）",
        "applies_lexicon_verified": True,
        "input_capabilities": _capabilities(prosody_params=True),
        "input_note": "純文字＋語速參數；無 SSML/注音標註/prompt/參考音訊",
    },
    "luroufan": {
        "engine_id": "luroufan",
        "voice_id": "luroufan-default",
        "version": "unversioned-profile-2026-12-30",
        "date": "2026-12-30",
        "deterministic": True,  # 確定性合成，逐次 CoG 範圍 0
        "native_taiwan_reading": True,  # 台灣華語訓練，異讀已正規化（no-op 實測）
        "cog_baseline": None,  # 未校準；整段 CoG 在此量的是音色組成，不可借用 meta 數字
        "delta_scale": None,  # 觸發詞在此不觸發，delta 不成立
        "repeats_needed": 1,
        "prosody_baseline": {"final_syllable_lengthening": "+3%",
                             "basis": "句尾每字時長 vs 句中（泛化矩陣）"},
        "verified_scope": "none_inherited（異讀 no-op 已實測；捲舌觸發清單未在此引擎驗證）",
        "applies_lexicon_verified": False,
        "input_capabilities": _capabilities(),
        "input_note": "純文字（其餘輸入面未實測，保守標 False）",
    },
}


def get_profile(engine_id="meta_tts"):
    """回傳 profile 的深拷貝（呼叫端改動不污染全域）。未知引擎 raise KeyError。"""
    if engine_id not in _PROFILES:
        raise KeyError(f"未知 backend profile: {engine_id}（已知: {sorted(_PROFILES)}）")
    return copy.deepcopy(_PROFILES[engine_id])


def list_profiles():
    return sorted(_PROFILES)


def _resolve_profile(profile):
    if profile is None:
        return get_profile("meta_tts")
    if isinstance(profile, str):
        return get_profile(profile)
    return profile


# --- IR 降級 ---------------------------------------------------------------
def degrade_ir(ir_items, profile=None, apply_unverified=False):
    """把 IR 項目依 profile 能力表降級。

    ir_items：[{span:[s,e], word, track, strategy, replacement,
                zhuyin_target, status, ...}]（rewrite.rewrite()["ir"] 格式；
                缺欄位以 None/預設處理）。
    回傳同順序 list，每項加：
      degraded_to: annotation|true_word|homophone|prompt|keep
      output:      實際送合成時該 span 的文字（keep 時為原詞）
      reason:      降級理由（可稽核）
    """
    prof = _resolve_profile(profile)
    caps = prof["input_capabilities"]
    out = []
    for item in ir_items:
        it = dict(item)
        word = it.get("word", "")
        replacement = it.get("replacement")
        track = it.get("track", "retroflex")
        status = it.get("status", "pending")
        degraded_to, output, reason = "keep", word, ""

        if (status == "verified" and not prof.get("applies_lexicon_verified", False)
                and not apply_unverified):
            reason = (f"verified 不跨引擎繼承：{prof['engine_id']} 的 verified_scope "
                      "未涵蓋此條目，保留原字待該引擎矩陣+試聽")
        elif track == "heteronym" and prof.get("native_taiwan_reading"):
            reason = "後端已正規化台灣讀音，異讀替換為 no-op，保留原字（泛化實測）"
        elif caps.get("phoneme_annotation") and it.get("zhuyin_target"):
            degraded_to = "annotation"
            output = f"{word}[{it['zhuyin_target']}]"
            reason = "後端支援注音/音素標註，精確指定目標讀音（標記格式由後端 adapter 轉譯）"
        elif it.get("strategy") == "avoid" and replacement:
            degraded_to, output = "true_word", replacement
            reason = "真詞避開（改用詞），不依賴後端標註能力"
        elif track == "heteronym" and replacement:
            degraded_to, output = "homophone", replacement
            reason = "同音替換（限異讀軌；密度上限與整句試聽見 rewrite constraints）"
        elif caps.get("prompt"):
            degraded_to = "prompt"
            reason = "無標註/真詞/同音手段，退 prompt 輔助（效果不穩定，須試聽驗證）"
        else:
            reason = "無可用降級手段（無 replacement 或能力不足），保留原字交人工/LLM"
        it.update({"degraded_to": degraded_to, "output": output, "reason": reason,
                   "backend": prof["engine_id"]})
        out.append(it)
    return out


def apply_degradation(text, degraded_items):
    """把降級結果套回原文（由後往前套用 span，避免位移），回傳送合成文字。"""
    out = text
    for it in sorted(degraded_items, key=lambda x: -x["span"][0]):
        s, e = it["span"]
        out = out[:s] + it["output"] + out[e:]
    return out


def degrade_text(text, profile=None, apply_unverified=False):
    """便利函式：analyze 命中 → IR → 降級 → 送合成文字（不經 rewrite，避免循環 import）。"""
    from analyze import analyze
    lex = json.loads((HERE / "lexicon.json").read_text(encoding="utf-8"))
    by_word = {e["word"]: e for e in lex["entries"]}
    ir = []
    for h in analyze(text)["hits"]:
        if h["strategy"] == "keep" or h.get("salience_relaxed"):
            continue
        entry = by_word.get(h["word"], {})
        ir.append({"span": h["span"], "word": h["word"], "track": h["track"],
                   "strategy": h["strategy"], "replacement": h["replacement"],
                   "zhuyin_target": entry.get("zhuyin_target"),
                   "status": h["status"], "label": h.get("label")})
    degraded = degrade_ir(ir, profile, apply_unverified=apply_unverified)
    return {"original": text, "sent_text": apply_degradation(text, degraded),
            "ir": degraded, "backend": _resolve_profile(profile)["engine_id"]}


# --- synth adapters ---------------------------------------------------------
def _sha256_of(ref):
    """ref 為 bytes 或本機檔案路徑時算 SHA-256；其他（mock ref/URL）回 None。"""
    if isinstance(ref, (bytes, bytearray)):
        return hashlib.sha256(bytes(ref)).hexdigest()
    if isinstance(ref, str):
        p = pathlib.Path(ref)
        if p.is_file():
            return hashlib.sha256(p.read_bytes()).hexdigest()
    return None


class InjectedSynthAdapter:
    """注入式 adapter 基底：外部 synth callable 進、SynthResult（§2.6）出。

    synth callable 簽名：synth(text) 或 synth(text, speed=..., language=...)，
    回傳音檔路徑 / bytes / 任意 ref 字串 / dict（dict 時取 audio_path|audio|ref）。
    本模組不 import 任何特定後端 SDK；真後端由 agent 注入。
    """

    engine_id = "unknown"

    def __init__(self, synth_callable=None, profile=None):
        self._synth = synth_callable
        self.profile = _resolve_profile(profile) if profile else get_profile(self.engine_id)

    def synth(self, text, ir=None, speed=95, language="zh", apply_unverified=False):
        if self._synth is None:
            raise RuntimeError(
                f"{self.engine_id} adapter 未注入 synth callable；"
                "本套件不內建合成引擎，請由 agent 注入後端函式")
        degraded = degrade_ir(ir or [], self.profile,
                              apply_unverified=apply_unverified)
        sent = apply_degradation(text, degraded) if degraded else text
        params = inspect.signature(self._synth).parameters
        if "speed" in params or "language" in params:
            ref = self._synth(sent, speed=speed, language=language)
        else:
            ref = self._synth(sent)
        audio_path, sha = None, None
        if isinstance(ref, dict):
            audio_path = ref.get("audio_path") or ref.get("audio") or ref.get("ref")
            sha = ref.get("audio_sha256")
        else:
            audio_path = ref if isinstance(ref, str) else None
            sha = _sha256_of(ref)
        if sha is None and audio_path:
            sha = _sha256_of(audio_path)
        return {"audio_path": audio_path, "audio_ref": ref if not isinstance(ref, dict) else audio_path,
                "audio_sha256": sha, "backend": self.profile["engine_id"],
                "voice": self.profile["voice_id"], "speed": speed,
                "language": language, "text": sent,
                "ir_degradation": degraded,
                "created_at": datetime.now(timezone.utc).isoformat()}


class MetaTTSAdapter(InjectedSynthAdapter):
    """Meta TTS：注入式（agent 自備合成函式），profile=meta-voice-a。"""
    engine_id = "meta_tts"


class LuroufanAdapter(InjectedSynthAdapter):
    """luroufan：台灣華語訓練、確定性、異讀 native；同樣注入式（不內建引擎）。"""
    engine_id = "luroufan"


ADAPTERS = {"meta_tts": MetaTTSAdapter, "luroufan": LuroufanAdapter}


if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    engines = [sys.argv[2]] if len(sys.argv) > 2 else list_profiles()
    print(json.dumps({e: degrade_text(text, e) for e in engines},
                     ensure_ascii=False, indent=1))
