#!/usr/bin/env python3
"""校正機制（程式化）：由人工裁決標籤算出某 backend/voice 的目標區間。

輸入樣本 JSON：[{"cog_hz": 4340, "verdict": "too_retroflex"|"acceptable"|"too_flat"}, ...]
輸出 profile：目標 CoG 區間、樣本數、重疊警告。樣本太少或區間重疊時
明說不可靠，不假裝門檻成立。換 backend/voice/speed 必須重新校正。
用法: python3 calibrate.py samples.json --profile meta_tts/voice/speed95
"""
import json, sys

def calibrate(samples, profile="unknown"):
    groups = {}
    for s in samples:
        groups.setdefault(s["verdict"], []).append(s["cog_hz"])
    acc = groups.get("acceptable", [])
    result = {"profile": profile, "samples": {k: len(v) for k, v in groups.items()}}
    if len(acc) < 3:
        result.update({"reliable": False,
                       "note": f"acceptable 樣本僅 {len(acc)} 個（需 ≥3），區間僅供參考"})
    lo = max(groups.get("too_retroflex", [0])) if groups.get("too_retroflex") else None
    hi = min(groups.get("too_flat", [10**9])) if groups.get("too_flat") else None
    if acc:
        result["target_cog_hz"] = [max(min(acc), lo or 0), min(max(acc), hi or 10**9)]
    overlap = (lo is not None and acc and lo >= min(acc)) or \
              (hi is not None and acc and hi <= max(acc))
    result["overlap_warning"] = bool(overlap)
    if overlap:
        result["note"] = "裁決區間重疊：單一 CoG 分不開，需加入摩擦時長/重音多線索分數"
    result.setdefault("reliable", not overlap and len(acc) >= 3)
    return result

if __name__ == "__main__":
    # 內建演示：2026-12-30 四版實測＋裁決（樣本不足，正確輸出應警告不可靠）
    demo = [{"cog_hz": 4340, "verdict": "too_retroflex"},
            {"cog_hz": 4736, "verdict": "too_retroflex"},
            {"cog_hz": 5280, "verdict": "acceptable"},
            {"cog_hz": 5633, "verdict": "too_flat"}]
    if len(sys.argv) > 1 and not sys.argv[1].startswith("--"):
        demo = json.loads(open(sys.argv[1], encoding="utf-8").read())
    prof = sys.argv[sys.argv.index("--profile")+1] if "--profile" in sys.argv else "demo"
    print(json.dumps(calibrate(demo, prof), ensure_ascii=False, indent=1))
