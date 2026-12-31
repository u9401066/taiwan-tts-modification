#!/usr/bin/env python3
"""音訊審查 v1（能量切分過渡版，BLUEPRINT P2-1a / §3.4）：逐音節四指標。

方法（零新依賴：標準庫 + numpy + ffmpeg 解碼）：
  1. ffmpeg 解碼 16kHz mono；25ms 窗 / 10ms hop 逐幀算 RMS、
     頻譜重心（CoG）、高頻（>3kHz）能量比。
  2. VAD 切語音段（停頓 >120ms 分段），與文本子句（標點切）對齊；
     段數與子句數不符時退回整段切分並在 note 標明（對齊不可靠）。
  3. 子句內以 DP 切音節：邊界落在低能量處＋音節時長接近平均
     （70–550ms 硬界），這是粗對齊，不是 MFA 音素級對齊。
  4. 逐音節指標：摩擦幀 CoG 中位數、摩擦時長、時長比、能量、
     輕聲相對時長（輕聲候選字才算）、邊界比（子句末音節才算）。
     r 音 F3 未實作（r_f3_hz=None），不假裝量到。

三級用途（P0-2，不可違反）：
  outlier_block  離群檢查，擋交付（相對倍數，非絕對門檻）；
  ranking        分數只排序（同 backend/同文本相對比較）；
  verdict        永遠 None——verified 升版只有人工試聽。
整段 CoG 保留為同文本相對比較工具，measurement_type 標明不混用：
  有文本 → per_syllable；無文本 → cross_sentence_absolute（僅整段值）。

flag 門檻（over_retroflex 候選）以單一 Meta TTS 聲線校準
（CoG<4700Hz 且摩擦>=50ms），換 backend/聲線必須重新校準；
flag 是排序候選不是裁決。2026-12-30 探針實測（medial 各 5 次）：
  上（早上，已知 avoid）：CoG 3632–4225Hz、摩擦 50–70ms，5/5 觸 flag；
  時（時間，acceptable_slight）：2/5 CoG 3899–4178Hz/摩擦 80–110ms
  觸 flag，3/5 摩擦幀被切到前一音節（有）而量不到——方向一致
  （早上穩定有訊號、時間不穩定）但分離不乾淨，能量切分邊界誤差
  是主因，逐字裁決仍須 MFA 對齊（P2-1b）+人工試聽。
  對照句（今早/空檔）亦有去/吃等候選 flag，證明 flag 只能排序。

用法: python3 audit.py file.mp3 ["台詞"]  → JSON AuditReport
程式介面: audit_audio(path, text=None, calibration_profile=...) -> dict
          audit(path, text=None) 同上（舊版回傳 int 已改為 AuditReport dict）
          overall_cog(path) -> int|None（整段摩擦 CoG 中位數，舊指標）
"""
import json
import re
import subprocess
import sys

import numpy as np

SR, WIN, HOP = 16000, 400, 160  # 16kHz, 25ms 窗, 10ms hop
FRAME_MS = HOP * 1000 // SR
# 輕聲候選字（相對時長才有意義；台灣輕聲是第五調非弱化，預期比值接近 1）
NEUTRAL_CANDIDATES = set("的了嗎呢吧啊們子頭麼著過地得")
_CLAUSE_SPLIT = re.compile(r"[，。！？、；：,.!?;:]")
_CJK = re.compile(r"[一-鿿]")

# flag 門檻：單一聲線校準的暫定值（ranking 候選用，非裁決門檻）
FLAG_COG_MAX_HZ = 4700
FLAG_FRICATION_MIN_MS = 50
# outlier：摩擦時長相對倍數（ai-muninn 離群 pattern），暫定寬鬆值
OUTLIER_RATIO_MAX = 3.0
OUTLIER_FRICATION_ABS_MAX_MS = 300


def load(p):
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "quiet", "-i", str(p), "-ac", "1", "-ar", str(SR),
         "-f", "s16le", "-"])
    return np.frombuffer(raw, dtype=np.int16).astype(float) / 32768


def _frames(x):
    """逐幀 (rms, cog_hz, hf_ratio, seg_std)。摩擦幀定義沿用 v0
    （hf>0.35 且加窗 seg.std()>0.02），整段 CoG 與既有探針紀錄可直接對照。"""
    freqs = np.fft.rfftfreq(1024, 1 / SR)
    rms, cog, hf, seg_std = [], [], [], []
    for i in range(0, max(len(x) - WIN, 0), HOP):
        seg = x[i:i + WIN] * np.hanning(WIN)
        mag = np.abs(np.fft.rfft(seg, 1024))
        e = mag.sum() + 1e-9
        rms.append(np.sqrt(np.mean(x[i:i + WIN] ** 2)))
        cog.append((freqs * mag).sum() / e)
        hf.append(mag[freqs > 3000].sum() / e)
        seg_std.append(seg.std())
    return np.array(rms), np.array(cog), np.array(hf), np.array(seg_std)


def _cog_mask(seg_std, hf):
    """CoG 幀（v0 定義，嚴格）：只取強摩擦幀算重心，與探針紀錄連續。"""
    return (hf > 0.35) & (seg_std > 0.02)


def _frication_mask(rms, hf):
    """摩擦時長幀（寬鬆）：v0 定義全句僅 15–22 幀，量不了逐音節時長；
    時長改用 hf>0.35 且 rms>0.02。兩定義分開命名，不混用。"""
    return (hf > 0.35) & (rms > 0.02)


def overall_cog(path):
    """整段摩擦幀 CoG 中位數（Hz）；無摩擦幀回 None。同文本相對比較用。"""
    rms, cog, hf, seg_std = _frames(load(path))
    mask = _cog_mask(seg_std, hf)
    return int(np.median(cog[mask])) if mask.sum() else None


def _speech_segments(rms):
    """VAD：能量 > 峰值-34dB，停頓 >120ms 切段。回傳 [(start_frame, end_frame)]。"""
    if not len(rms):
        return []
    db = 20 * np.log10(rms + 1e-9)
    act = db > db.max() - 34
    segs, i = [], 0
    while i < len(act):
        if act[i]:
            j, gap = i, 0
            while j < len(act):
                if act[j]:
                    gap = 0
                else:
                    gap += 1
                    if gap > 12:
                        break
                j += 1
            segs.append((i, j - gap))
            i = j
        else:
            i += 1
    return [s for s in segs if s[1] - s[0] >= 5]


def _dp_bounds(rms, start, end, n):
    """DP 音節切分：邊界低能量＋時長接近平均。失敗回 None（呼叫端退等分）。"""
    if n <= 0 or end - start < n * 7:
        return None
    sm = np.convolve(rms, np.ones(5) / 5, mode="same")
    peak = sm[start:end].max() + 1e-9
    expected = (end - start) / n
    cur, parents = {start: 0.0}, []
    for k in range(n):
        nxt, par, remaining = {}, {}, n - k - 1
        for prev, cost in cur.items():
            for dur in range(7, 56):  # 70–550ms
                i = prev + dur
                if i > end:
                    break
                if remaining == 0 and i != end:
                    continue
                if remaining and not (remaining * 7 <= end - i <= remaining * 55):
                    continue
                c = (cost + ((dur - expected) / max(expected, 1)) ** 2 * 2.0
                     + (0 if k == n - 1 else sm[min(i, len(sm) - 1)] / peak * 1.5))
                if c < nxt.get(i, 1e18):
                    nxt[i], par[i] = c, prev
        if not nxt:
            return None
        # beam 剪枝：只保留期望位置 ±60 幀內的狀態，避免長文本全段
        # fallback 時狀態數隨音節數線性膨脹（O(n^2)）；逐段 audit 的
        # 段長 ≤40 字本來就不受影響，此為整段呼叫的效能保護。
        center = start + expected * (k + 1)
        nxt = {i: c for i, c in nxt.items() if abs(i - center) <= 60} or nxt
        parents.append(par)
        cur = nxt
    bounds, i = [end], end
    for k in range(n - 1, -1, -1):
        i = parents[k][i]
        bounds.append(i)
    return bounds[::-1]


def _syllables(rms, cog, hf, seg_std, text):
    """回傳 (syllable dict list, alignment_note)。"""
    clauses = [c for c in _CLAUSE_SPLIT.split(text) if _CJK.search(c)]
    clause_chars = [_CJK.findall(c) for c in clauses]
    segs = _speech_segments(rms)
    if not segs or not clause_chars:
        return [], "無語音段或文本無中文，無法逐音節切分"
    if len(segs) == len(clause_chars):
        assignments = list(zip(segs, clause_chars))
        note = "子句與語音段一對一對齊（能量切分，非 MFA 音素級）"
    else:
        assignments = [((segs[0][0], segs[-1][1]),
                        [c for cl in clause_chars for c in cl])]
        note = (f"語音段 {len(segs)} 與子句 {len(clause_chars)} 數不符，"
                "退回整段切分，對齊不可靠，逐音節值僅供排序參考")
    cog_mask = _cog_mask(seg_std, hf)
    fric_mask = _frication_mask(rms, hf)
    raw = []
    for idx, ((s, e), chars) in enumerate(assignments):
        bounds = _dp_bounds(rms, s, e, len(chars))
        if bounds is None:
            bounds = [int(s + (e - s) * i / len(chars))
                      for i in range(len(chars) + 1)]
        for i, ch in enumerate(chars):
            ss, ee = bounds[i], bounds[i + 1]
            fric = fric_mask[ss:ee]
            cog_frames = cog_mask[ss:ee]
            raw.append({
                "char": ch,
                "span_ms": [int(ss * FRAME_MS), int(ee * FRAME_MS)],
                "duration_ms": int((ee - ss) * FRAME_MS),
                "cog_hz": int(np.median(cog[ss:ee][cog_frames])) if cog_frames.sum() else None,
                "frication_ms": int(fric.sum() * FRAME_MS),
                "energy_db": round(float(20 * np.log10(
                    np.sqrt(np.mean(rms[ss:ee] ** 2)) + 1e-9)), 1),
                "clause_final": i == len(chars) - 1,
                "pause_after_ms": None,
            })
        # 子句間停頓（下一段起點 - 本段終點）
        if idx + 1 < len(assignments) and raw:
            raw[-1]["pause_after_ms"] = int(
                (assignments[idx + 1][0][0] - e) * FRAME_MS)
    durations = [r["duration_ms"] for r in raw]
    median_dur = float(np.median(durations)) if durations else 1.0
    non_final = [r["duration_ms"] for r in raw if not r["clause_final"]]
    median_non_final = float(np.median(non_final)) if non_final else median_dur
    for i, r in enumerate(raw):
        r["duration_ratio"] = round(r["duration_ms"] / median_dur, 2)
        r["neutral_tone_ratio"] = (
            round(r["duration_ms"] / raw[i - 1]["duration_ms"], 2)
            if r["char"] in NEUTRAL_CANDIDATES and i > 0 else None)
        r["boundary_ratio"] = (
            round(r["duration_ms"] / median_non_final, 2)
            if r["clause_final"] else None)
        r["r_f3_hz"] = None  # 未實作，不假裝量到
        flags = []
        if (r["cog_hz"] is not None and r["cog_hz"] < FLAG_COG_MAX_HZ
                and r["frication_ms"] >= FLAG_FRICATION_MIN_MS):
            flags.append("over_retroflex")
        if r["neutral_tone_ratio"] is not None and r["neutral_tone_ratio"] < 0.55:
            flags.append("neutral_weakened")
        if r["boundary_ratio"] is not None and r["boundary_ratio"] > 1.6:
            flags.append("boundary")
        r["flags"] = flags
        r["flag"] = flags[0] if flags else "none"
    return raw, note


def audit_audio(path, text=None, calibration_profile="meta_tts/meta-voice-a"):
    """AuditReport（§2.6）：三級 metric_tier、逐音節指標、整段 CoG。"""
    rms, cog, hf, seg_std = _frames(load(path))
    mask = _cog_mask(seg_std, hf)
    overall = int(np.median(cog[mask])) if mask.sum() else None
    syllables, note = ([], "無文本：僅整段 CoG（cross_sentence_absolute）")
    if text:
        syllables, note = _syllables(rms, cog, hf, seg_std, text)
    # 離群倍數：max 摩擦時長 / 摩擦>=30ms 音節的中位數（全音節中位數被
    # 無摩擦音節拉低而不穩；探針 16 句正常範圍 1.25–2.4，上限暫定 3.0）
    fric = [s["frication_ms"] for s in syllables if s["frication_ms"] >= 30]
    if fric:
        ratio = round(max(fric) / float(np.median(fric)), 2)
        outlier_passed = ratio <= OUTLIER_RATIO_MAX and max(fric) <= OUTLIER_FRICATION_ABS_MAX_MS
    else:
        ratio, outlier_passed = None, overall is not None
    flags = [{"char": s["char"], "flag": s["flag"], "cog_hz": s["cog_hz"],
              "frication_ms": s["frication_ms"]}
             for s in syllables if s["flag"] != "none"]
    return {
        "measurement_type": "per_syllable" if text else "cross_sentence_absolute",
        "metric_tier": {
            "outlier_block": {"passed": bool(outlier_passed), "ratio": ratio,
                              "basis": "max/(摩擦>=30ms音節中位數) 相對倍數（暫定上限 "
                                       f"{OUTLIER_RATIO_MAX}，擋交付用）"},
            "ranking": {"score": overall,
                        "rank_basis": "overall_frication_cog_median_hz"
                                      "（低=較捲；僅同 backend/同文本排序）"},
            "verdict": None,
        },
        "overall_cog_hz": overall,
        "friction_frames": int(mask.sum()),
        "syllables": syllables,
        "flags": flags,
        # 顯著性觸發：短文本出現 over_retroflex 候選（長文本感知顯著性低，
        # 與 analyze 分流一致；異讀不在此判定）
        "salience_triggered": bool(
            text and len(text) < 200
            and any(f["flag"] == "over_retroflex" for f in flags)),
        "calibration_profile": calibration_profile,
        "note": note + "；裁決欄位永遠 null：verified 升版只有人工試聽",
    }


def audit(path, text=None, calibration_profile="meta_tts/meta-voice-a"):
    """舊介面相容入口：回傳 AuditReport dict（舊版回 int CoG，改用 overall_cog）。"""
    return audit_audio(path, text=text, calibration_profile=calibration_profile)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    report = audit_audio(sys.argv[1], text=sys.argv[2] if len(sys.argv) > 2 else None)
    print(json.dumps(report, ensure_ascii=False, indent=1))
