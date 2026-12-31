#!/usr/bin/env python3
"""一鍵安裝 taiwan-tts-rewrite skill 到 agent 的 skills 目錄。

用法:
  python3 install.py                # 自動偵測 skills 目錄
  python3 install.py --target ~/workspace/custom-skills
  python3 install.py --dry-run      # 只看會裝什麼，不寫入
  python3 install.py --force        # 已存在時先備份再覆蓋

安裝內容只有 skill 目錄（SKILL.md + 詞庫/規則 + 程式），不含音檔與個人資料。
安裝後自動跑 selftest.py；失敗會明說，不假裝裝好。
"""
import argparse, importlib.util, json, pathlib, shutil, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parent
SRC = ROOT / "skill" / "taiwan-tts-rewrite"

def detect_target():
    for cand in [pathlib.Path.home() / "workspace/custom-skills",
                 pathlib.Path.home() / ".claude/skills",
                 pathlib.Path.home() / ".muse/skills"]:
        if cand.parent.exists():
            return cand
    return pathlib.Path.cwd() / "skills"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=pathlib.Path, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    target_root = (args.target or detect_target()).expanduser()
    dest = target_root / "taiwan-tts-rewrite"
    files = sorted(p.relative_to(SRC) for p in SRC.rglob("*") if p.is_file()
                   and "__pycache__" not in p.parts)
    print(f"來源: {SRC}\n目標: {dest}\n檔案: {len(files)} 個")
    # 依賴檢查（警告不擋安裝：文字層不需，audit/拼接需要）
    if not shutil.which("ffmpeg"):
        print("⚠ 缺 ffmpeg：audit 與逐段拼接不可用（文字層仍可用）")
    if importlib.util.find_spec("numpy") is None:
        print("⚠ 缺 numpy：audit.py 不可用（文字層仍可用）")
    for f in files: print(" ", f)
    if args.dry_run:
        print("dry-run：未寫入任何檔案"); return 0
    if dest.exists():
        if not args.force:
            print("目標已存在；加 --force 會先備份再覆蓋。未做任何變更。")
            return 1
        backup = dest.with_name(f"taiwan-tts-rewrite.bak-{int(time.time())}")
        shutil.move(dest, backup); print(f"舊版已備份: {backup}")
    dest.mkdir(parents=True)
    for f in files:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC / f, dest / f)
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    (dest / "installed.json").write_text(json.dumps(
        {"name": manifest["name"], "version": manifest["version"],
         "installed_at": int(time.time()), "files": [str(f) for f in files]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("跑自我驗證 selftest.py …")
    r = subprocess.run([sys.executable, str(dest / "selftest.py")],
                       capture_output=True, text=True)
    print(r.stdout, end="")
    if r.returncode != 0:
        print("自我驗證失敗，安裝不算完成：", r.stderr); return 1
    print("安裝完成。agent 之後合成中文台詞前，先讀 SKILL.md 並跑 check.py / analyze.py。")
    return 0

if __name__ == "__main__":
    sys.exit(main())
