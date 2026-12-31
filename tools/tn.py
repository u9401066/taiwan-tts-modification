#!/usr/bin/env python3
"""TN 原型 CLI 包裝：核心在 skill/taiwan-tts-rewrite/tn.py（安裝版亦有），
此檔只負責 repo 端命令列入口，避免兩份核心漂移。
用法: python3 tools/tn.py "台詞"  → JSON 標記清單
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent
                       / "skill" / "taiwan-tts-rewrite"))
from tn import detect_tn  # noqa: E402

if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    print(json.dumps(detect_tn(text), ensure_ascii=False, indent=1))
