#!/usr/bin/env python3
"""捲舌審查原型 v0：整段摩擦音頻譜重心。
zh/ch/sh 摩擦能量偏低頻（重心低），z/c/s 偏高頻（重心高）。
實測 2026-12-30：字正腔圓版 4340Hz / K版 4736 / O定案版 5280 / L全平版 5633。
門檻僅以單一 Meta TTS 聲線校準；換 backend/聲線必須重新校準（其他後端低重心可能是音色特性）。
下一步：逐字對齊後逐音節評分，標出哪個字捲。
用法: python3 audit.py file.mp3"""
import subprocess, sys
import numpy as np

def load(p):
    raw = subprocess.check_output(["ffmpeg","-v","quiet","-i",p,"-ac","1","-ar","16000","-f","s16le","-"])
    return np.frombuffer(raw, dtype=np.int16).astype(float)/32768

def audit(p):
    x, sr, win, hop = load(p), 16000, 400, 160
    cents = []
    for i in range(0, len(x)-win, hop):
        seg = x[i:i+win]*np.hanning(win)
        mag = np.abs(np.fft.rfft(seg, 1024)); freqs = np.fft.rfftfreq(1024, 1/sr)
        e = mag.sum() + 1e-9
        if mag[freqs > 3000].sum()/e > 0.35 and seg.std() > 0.02:
            cents.append((freqs*mag).sum()/e)
    cents = np.array(cents)
    if not len(cents):
        print(f"{p}: 無摩擦幀，無法判定（檢查音檔是否為中文語音）")
        return 0
    med = int(np.median(cents))
    verdict = "偏捲" if med < 4700 else ("中間" if med < 5100 else "偏平")
    print(f"{p}: 摩擦幀 {len(cents)} 重心中位數 {med}Hz -> {verdict}")
    return med

if __name__ == "__main__":
    for p in sys.argv[1:]:
        audit(p)
