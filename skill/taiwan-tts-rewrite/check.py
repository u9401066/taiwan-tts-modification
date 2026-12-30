#!/usr/bin/env python3
"""台灣 TTS 台詞檢查：合成前必跑。用法: python3 check.py "台詞" 或 echo 台詞 | python3 check.py"""
import json, pathlib, sys

HERE = pathlib.Path(__file__).parent
RETRO = set("之知真這中重主住專轉裝張找照朝長常場唱車吃遲持城成承出處春純床窗書說手收受上傷商生聲身深什善山閃曬誰水睡數樹熟刷雙爽日人讓如果然後認熱入弱十是事實時始使世市試室視適釋充踏雖師識")
FLAGGED = {  # trigger -> 建議 (rules.json，O 版定案)
    "早上": "今早", "晚上": "今晚", "充實": "從早忙到晚", "認真": "用心", "事情": "依語境改用詞（如忙個不停）", "可是": "不過", "雖然": "不過／但",
    "忙東忙西": "忙個不停", "忙起來了": "忙個不停", "一路忙下去": "忙個不停", "忙下去": "忙個不停", "心裡很穩": "心裡很安穩", "心裡很踏實": "心裡很安穩", "過得很滿": "從早忙到晚", "滿滿的": "從早忙到晚",
}
REJECTED = ["利記", "早桑", "晚桑", "聰辭", "四情", "可四", "這四", "資道", "開死", "字記", "雖藍", "踏辭", "愣增"]

def check(text):
    issues = []
    for w, sug in FLAGGED.items():
        if w in text:
            issues.append(f"改用詞: 「{w}」→「{sug}」")
    for w in REJECTED:
        if w in text:
            issues.append(f"禁用替換: 「{w}」已試聽被拒，不要用")
    retro = [c for c in text if c in RETRO]
    density = len(retro) / max(len(text), 1) * 100
    return issues, retro, density

if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    issues, retro, density = check(text)
    print(f"捲舌字 {len(retro)} 個 {''.join(retro)}，密度 {density:.1f}/100字")
    for i in issues:
        print("⚠", i)
    print("✓ 無已知問題" if not issues else f"✗ {len(issues)} 個問題，改完再合成")
