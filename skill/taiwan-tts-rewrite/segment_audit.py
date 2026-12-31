#!/usr/bin/env python3
"""逐段 audit / synth 管線（2026-12-31 使用者指示）。

原則：不管段落大小，逐段聽、逐段量，不整段聽寫。
  1. split_segments：依段落/標點切子句段（保留標點），長段再切，
     每段上限約 40 字，附 index 與 char span（原文偏移）。
  2. audit_segments(audio, text)：對既有整段音檔逐段彙總。
     對齊方式：VAD 語音範圍內依各段中文字數比例分配時間，
     邊界吸附到附近低能量幀；每段只在自己的幀切片內跑
     audit.py 逐音節能量切分（DP 音節數 ≤40，避免全長 DP 爆炸）。
     對齊是粗對齊（非 MFA），段界誤差在報告中標明。
  3. segment_synth(text, synth_fn, ...)：注入式逐段合成，
     每段可指定 speed（局部語速），逐段 audit 後 ffmpeg concat；
     flag 段可用 redo 只重合成該段（改寫文字或調速），其餘不動。

三級用途不變：段風險只是段間相對排序（ranking），
不讀絕對門檻裁決；verdict 永遠 None，裁決只有人工試聽。
語速關卡（v0.5.0）：每段輸出 duration_s / sec_per_char，
偏離全段中位數 >40% 或超出絕對範圍 flag speed_anomaly
（報告 speed_gate.anomaly_indices），只標記不擋管線。

用法:
  python3 segment_audit.py audio.mp3 "台詞"     # 逐段 audit 報告 JSON
  python3 segment_audit.py --split "台詞"        # 只看切段
程式介面:
  split_segments(text, max_chars=40) -> list[dict]
  audit_segments(audio_path, text) -> dict
  segment_synth(text, synth_fn, out_path, speeds=None, redo=None,
                workdir=None) -> dict
    synth_fn(text, speed) -> 音檔路徑（注入，後端無關）
    speeds: None（全段 95）/ 單一數字 / list（逐段）/ dict{index: speed}
    redo:   {index: {"text": 新文字(可省略), "speed": 新語速(可省略)}}
            先逐段合成 audit，再只重做指定段並重新 concat。
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import time

import numpy as np

import audit as _audit

MAX_SEG_CHARS = 40
_CJK = re.compile(r"[一-鿿]")
# 子句邊界：句末與子句標點（保留在段尾）；引號跟隨前段
_BOUNDARY = re.compile(r"[^，。！？、；：,.!?;:\n]+[，。！？、；：,.!?;:]*[」』”]?")


def _cjk_len(s):
    return len(_CJK.findall(s))


def split_segments(text, max_chars=MAX_SEG_CHARS):
    """切段：段落→子句→超長再切。回傳 [{index,text,span,cjk_chars}]，
    span 為原文 [start,end) 字元偏移，段文字為原文子串（保留標點）。"""
    pieces = []  # (start, end)
    pos = 0
    for para in re.split(r"(\n+)", text):
        if para.strip() and not para.startswith("\n"):
            for m in _BOUNDARY.finditer(para):
                s, e = pos + m.start(), pos + m.end()
                if text[s:e].strip():
                    pieces.append((s, e))
        pos += len(para)
    # 合併過短段（<6 中文字）到前段，避免碎段；但不超過上限
    merged = []
    for s, e in pieces:
        if (merged and _cjk_len(text[s:e]) < 6
                and _cjk_len(text[merged[-1][0]:e]) <= max_chars):
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    # 超長段硬切（在上限內找最後一個弱邊界，找不到就硬切）
    final = []
    for s, e in merged:
        while _cjk_len(text[s:e]) > max_chars:
            cut, count = s, 0
            for i in range(s, e):
                if _CJK.match(text[i]):
                    count += 1
                if count >= max_chars:
                    cut = i + 1
                    break
            final.append((s, cut))
            s = cut
        if text[s:e].strip():
            final.append((s, e))
    return [{"index": i, "text": text[s:e], "span": [s, e],
             "cjk_chars": _cjk_len(text[s:e])}
            for i, (s, e) in enumerate(final)]


def _segment_metrics(seg, syllables, cog_median):
    flags = [{"char": s["char"], "flag": s["flag"], "cog_hz": s["cog_hz"],
              "frication_ms": s["frication_ms"],
              "duration_ms": s["duration_ms"]}
             for s in syllables if s["flag"] != "none"]
    fric_total = sum(s["frication_ms"] for s in syllables)
    return {
        "index": seg["index"], "text": seg["text"], "span": seg["span"],
        "cjk_chars": seg["cjk_chars"],
        "cog_median_hz": cog_median,
        "frication_total_ms": fric_total,
        "frication_per_char_ms": (round(fric_total / seg["cjk_chars"], 1)
                                  if seg["cjk_chars"] else None),
        "flags": flags,
        "syllables": syllables,
    }


# 語速關卡（v0.5.0）：段時長/中文字數（秒/字）。偏離全段中位數 >40%
# 或落在絕對範圍外 → speed_anomaly。絕對範圍取寬鬆值（正常 TTS 約
# 0.15–0.35 秒/字），只擋明顯異常（截斷/拖長/合成失敗），不裁決品質。
SPEED_DEVIATION_MAX = 0.40
SPEED_SEC_PER_CHAR_RANGE = (0.05, 0.65)


def _audio_duration_s(path):
    """音檔總時長（秒）；讀不到回 None（不讓語速關卡擋管線）。"""
    try:
        return round(len(_audit.load(path)) / _audit.SR, 3)
    except Exception:
        return None


def _apply_speed_gate(entries):
    """就地為每段補 sec_per_char / speed_anomaly，回傳 speed_gate 摘要。

    entries 需已有 duration_s 與 cjk_chars。相對偏離只在 ≥3 段時判定
    （2 段中位數即平均，偏離恆對稱、無鑑別力）；絕對範圍恆判定。
    """
    for e in entries:
        dur, cjk = e.get("duration_s"), e.get("cjk_chars") or 0
        e["sec_per_char"] = round(dur / cjk, 3) if dur and cjk else None
        e["speed_anomaly"] = False
        e["speed_anomaly_reasons"] = []
    vals = [e["sec_per_char"] for e in entries if e["sec_per_char"]]
    median = float(np.median(vals)) if vals else None
    lo, hi = SPEED_SEC_PER_CHAR_RANGE
    for e in entries:
        v = e["sec_per_char"]
        if v is None:
            continue
        if v < lo or v > hi:
            e["speed_anomaly"] = True
            e["speed_anomaly_reasons"].append(
                f"秒/字 {v} 超出絕對範圍 [{lo}, {hi}]")
        if median and len(vals) >= 3 and abs(v - median) / median > SPEED_DEVIATION_MAX:
            e["speed_anomaly"] = True
            e["speed_anomaly_reasons"].append(
                f"秒/字 {v} 偏離全段中位數 {round(median, 3)} 超過 40%")
    return {
        "median_sec_per_char": round(median, 3) if median else None,
        "deviation_max": SPEED_DEVIATION_MAX,
        "abs_range_sec_per_char": list(SPEED_SEC_PER_CHAR_RANGE),
        "anomaly_indices": [e["index"] for e in entries
                            if e["speed_anomaly"]],
    }


def _rank_segments(segments):
    """段間相對排序（ranking only）：flag 數、摩擦/字、CoG 相對低。
    分數是三個百分位（0–1）的加權和，只用來排試聽優先序。"""
    def pct(values, v, invert=False):
        vals = sorted(x for x in values if x is not None)
        if v is None or len(vals) < 2:
            return 0.0
        p = sum(1 for x in vals if x < v) / (len(vals) - 1)
        return 1 - p if invert else p
    cogs = [s["cog_median_hz"] for s in segments]
    frics = [s["frication_per_char_ms"] for s in segments]
    for s in segments:
        s["risk_score"] = round(
            0.5 * min(len(s["flags"]) / 3, 1.0)
            + 0.3 * pct(frics, s["frication_per_char_ms"])
            + 0.2 * pct(cogs, s["cog_median_hz"], invert=True), 3)
    order = sorted(segments, key=lambda s: -s["risk_score"])
    for rank, s in enumerate(order, 1):
        s["risk_rank"] = rank
    return [s["index"] for s in order]


def audit_segments(audio_path, text, max_chars=MAX_SEG_CHARS):
    """既有整段音檔逐段 audit。回傳 SegmentAuditReport dict。"""
    t0 = time.time()
    segs = split_segments(text, max_chars)
    rms, cog, hf, seg_std = _audit._frames(_audit.load(audio_path))
    speech = _audit._speech_segments(rms)
    if not speech or not segs:
        return {"segments": [], "risk_order": [], "verdict": None,
                "note": "無語音段或文本無可切段內容"}
    start, end = speech[0][0], speech[-1][1]
    total_cjk = sum(s["cjk_chars"] for s in segs) or 1
    # 比例分配邊界，吸附到 ±1.5s 內最低能量幀（段界粗對齊）
    bounds, snap_err = [start], []
    acc = 0
    for s in segs[:-1]:
        acc += s["cjk_chars"]
        expect = int(start + (end - start) * acc / total_cjk)
        lo = max(bounds[-1] + 10, expect - 150)
        hi = min(end - 10, expect + 150)
        snapped = lo + int(np.argmin(rms[lo:hi])) if hi > lo else expect
        snap_err.append(abs(snapped - expect) * _audit.FRAME_MS)
        bounds.append(snapped)
    bounds.append(end)
    cog_mask = _audit._cog_mask(seg_std, hf)
    out = []
    for i, seg in enumerate(segs):
        fs, fe = bounds[i], bounds[i + 1]
        syllables, _ = _audit._syllables(
            rms[fs:fe], cog[fs:fe], hf[fs:fe], seg_std[fs:fe], seg["text"])
        m = cog_mask[fs:fe]
        cog_med = int(np.median(cog[fs:fe][m])) if m.sum() else None
        entry = _segment_metrics(seg, syllables, cog_med)
        entry["audio_span_ms"] = [int(fs * _audit.FRAME_MS),
                                  int(fe * _audit.FRAME_MS)]
        # 粗對齊下段時長由字數比例分配，秒/字近乎恆定；仍輸出供
        # 邊界吸附異常偵測，語速判讀以 segment_synth 精確值為準
        entry["duration_s"] = round((fe - fs) * _audit.FRAME_MS / 1000, 3)
        out.append(entry)
    speed_gate = _apply_speed_gate(out)
    order = _rank_segments(out)
    return {
        "measurement_type": "per_segment",
        "segments": out,
        "speed_gate": speed_gate,
        "risk_order": order,
        "verdict": None,
        "alignment": {
            "method": "VAD 範圍內依中文字數比例分配＋邊界低能量吸附"
                      "（粗對齊，非 MFA 音素級）",
            "speech_segments": len(speech),
            "text_segments": len(segs),
            "boundary_snap_error_ms_median": (
                int(np.median(snap_err)) if snap_err else 0),
        },
        "elapsed_s": round(time.time() - t0, 2),
        "note": "段風險為段間相對排序（ranking），不讀絕對門檻裁決；"
                "verdict 永遠 null，裁決只有人工試聽",
    }


def _concat(paths, out_path):
    """ffmpeg concat（重編碼統一格式，避免各段編碼參數不一致）。"""
    with tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False) as f:
        for p in paths:
            f.write(f"file '{pathlib.Path(p).resolve()}'\n")
        list_path = f.name
    subprocess.run(
        ["ffmpeg", "-v", "quiet", "-y", "-f", "concat", "-safe", "0",
         "-i", list_path, "-ac", "1", "-ar", "24000", str(out_path)],
        check=True)
    pathlib.Path(list_path).unlink(missing_ok=True)
    return str(out_path)


def _speed_for(speeds, index, default=95):
    if speeds is None:
        return default
    if isinstance(speeds, (int, float)):
        return speeds
    if isinstance(speeds, dict):
        return speeds.get(index, speeds.get(str(index), default))
    return speeds[index] if index < len(speeds) else default


def segment_synth(text, synth_fn, out_path, speeds=None, redo=None,
                  workdir=None, max_chars=MAX_SEG_CHARS):
    """逐段合成＋逐段 audit＋concat。局部語速與單段重做見模組說明。"""
    t0 = time.time()
    segs = split_segments(text, max_chars)
    work = pathlib.Path(workdir) if workdir else pathlib.Path(
        tempfile.mkdtemp(prefix="segment-synth-"))
    work.mkdir(parents=True, exist_ok=True)
    redo = {int(k): v for k, v in (redo or {}).items()}
    entries, paths = [], []
    for seg in segs:
        speed = _speed_for(speeds, seg["index"])
        path = synth_fn(seg["text"], speed)
        report = _audit.audit_audio(path, text=seg["text"])
        entry = _segment_metrics(seg, report["syllables"],
                                 report["overall_cog_hz"])
        entry.update({"speed": speed, "audio_path": str(path),
                      "duration_s": _audio_duration_s(path),
                      "redone": False})
        entries.append(entry)
        paths.append(path)
    # 只重做指定段（改寫或調速），其餘段音檔與 audit 不動
    for idx, spec in redo.items():
        seg = segs[idx]
        new_text = spec.get("text", seg["text"])
        new_speed = spec.get("speed", entries[idx]["speed"])
        path = synth_fn(new_text, new_speed)
        report = _audit.audit_audio(path, text=new_text)
        entry = _segment_metrics({**seg, "text": new_text},
                                 report["syllables"],
                                 report["overall_cog_hz"])
        entry.update({"speed": new_speed, "audio_path": str(path),
                      "duration_s": _audio_duration_s(path),
                      "cjk_chars": _cjk_len(new_text),
                      "redone": True, "original_text": seg["text"]})
        entries[idx] = entry
        paths[idx] = path
    speed_gate = _apply_speed_gate(entries)
    order = _rank_segments(entries)
    _concat(paths, out_path)
    return {
        "measurement_type": "per_segment_synth",
        "output_path": str(out_path),
        "segments": entries,
        "speed_gate": speed_gate,
        "risk_order": order,
        "verdict": None,
        "elapsed_s": round(time.time() - t0, 2),
        "note": "逐段合成對齊精確（每段獨立音檔）；段風險為相對排序，"
                "flag 段可用 redo 只重做該段；verdict 永遠 null",
    }


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--split":
        print(json.dumps(split_segments(sys.argv[2]),
                         ensure_ascii=False, indent=1))
    elif len(sys.argv) >= 3:
        print(json.dumps(audit_segments(sys.argv[1], sys.argv[2]),
                         ensure_ascii=False, indent=1))
    else:
        print(__doc__)
        sys.exit(2)
