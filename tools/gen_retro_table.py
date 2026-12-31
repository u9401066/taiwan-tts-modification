#!/usr/bin/env python3
"""系統化產生捲舌聲母字表（ㄓㄔㄕㄖ），取代手寫字元表。

來源：Unicode Unihan Database，kMandarin（最常用讀音）聲母為
zh/ch/sh/r（對應注音 ㄓㄔㄕㄖ），且具 kBigFive 編碼（繁體常用字
範圍）。Unihan 採 Unicode License（寬鬆授權，
https://www.unicode.org/terms_of_use.html）；本工具只萃取字表
統計，不提交 Unihan 原文資料。

用法：
  1. 下載 https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip
     解出 Unihan_Readings.txt 與 Unihan_OtherMappings.txt
  2. python3 tools/gen_retro_table.py <Unihan_Readings.txt> \
         <Unihan_OtherMappings.txt> [--write]
     無 --write 只印各表字數與字串；--write 直接重寫兩處 analyze.py
     （repo skill 與安裝版，若安裝版存在）。

限制：kMandarin 為單一最常用讀音（中國大陸慣用），多音字次要
捲舌讀音不收（如單 chan、參 shen、似 shi）；兩岸讀音差異字
可能誤判，詞庫試聽裁決優先於字表。
"""
import pathlib
import re
import sys
import unicodedata

HEADER = '''# 捲舌聲母字表（ㄓㄔㄕㄖ）：系統化產生，非手寫（2026-12-31 使用者指示）。
# 來源：Unicode Unihan Database（Unicode License 寬鬆授權，
# https://www.unicode.org/terms_of_use.html）kMandarin 最常用讀音聲母為
# zh/ch/sh/r（對應注音 ㄓㄔㄕㄖ），且具 kBigFive 編碼（繁體常用字範圍）；
# 只萃取字表，不提交 Unihan 原文。產生器：repo tools/gen_retro_table.py。
# 限制：kMandarin 為單一最常用讀音（中國大陸慣用），多音字次要捲舌讀音
# 不收（如單 chan、參 shen、似 shi）；兩岸讀音差異字可能誤判，詞庫裁決優先。
'''

PATTERN_NOTE = '''# 2026-12-31 試聽 pattern（風險因子，不改既有判定邏輯）：
# 句尾捲舌字被引擎邊界拉長加上捲尾音（近而），舌尖韻最甚（事/是/實…）；
# ㄢ/ㄤ 鼻韻尾捲舌字音節拉長放大捲感（長桿子）；ㄖ聲母字本身易重捲（繞/爾）。
# APICAL=舌尖韻（zhi/chi/shi/ri）、R_INITIAL=ㄖ聲母、NASAL_FINAL=捲舌聲母
# 接 (i/u)an/ang 鼻韻尾，皆同上 Unihan 來源系統化產生。
'''


def norm(pinyin):
    return "".join(c for c in unicodedata.normalize("NFD", pinyin)
                   if not unicodedata.combining(c)).replace("ü", "u")


def load_tables(readings_path, mappings_path):
    mand, big5 = {}, set()
    for line in pathlib.Path(readings_path).read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        cp, field, val = line.split("\t")
        if field == "kMandarin":
            mand[chr(int(cp[2:], 16))] = norm(val.split()[0])
    for line in pathlib.Path(mappings_path).read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        cp, field, _ = line.split("\t")
        if field == "kBigFive":
            big5.add(chr(int(cp[2:], 16)))
    items = {c: p for c, p in mand.items()
             if c in big5 and (re.match(r"(zh|ch|sh|r)", p) or p == "er")}  # er=ㄦ韻（二兒耳而爾）
    return {
        "RETRO": "".join(sorted(items)),
        "APICAL": "".join(sorted(c for c, p in items.items()
                                 if re.fullmatch(r"(zh|ch|sh|r)i", p))),
        "R_INITIAL": "".join(sorted(c for c, p in items.items()
                                    if p.startswith("r") or p == "er")),
        "NASAL_FINAL": "".join(sorted(
            c for c, p in items.items()
            if re.fullmatch(r"(zh|ch|sh|r)(i|u)?(an|ang)", p))),
    }


def wrap(name, s):
    chunks = [s[i:i + 60] for i in range(0, len(s), 60)]
    return name + " = set(\n" + "\n".join('    "' + c + '"' for c in chunks) + ")"


def block(tables):
    return (HEADER + wrap("RETRO", tables["RETRO"]) + "\n\n" + PATTERN_NOTE
            + wrap("APICAL", tables["APICAL"]) + "\n"
            + wrap("R_INITIAL", tables["R_INITIAL"]) + "\n"
            + wrap("NASAL_FINAL", tables["NASAL_FINAL"]) + "\n")


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    tables = load_tables(argv[1], argv[2])
    for name, s in tables.items():
        print(name, len(s))
    if "--write" in argv:
        here = pathlib.Path(__file__).resolve().parent.parent
        targets = [here / "skill/taiwan-tts-rewrite/analyze.py",
                   pathlib.Path.home() / "workspace/custom-skills/taiwan-tts-rewrite/analyze.py"]
        for path in targets:
            if not path.exists():
                print("skip (not found):", path)
                continue
            text = path.read_text(encoding="utf-8")
            start = text.index("# 捲舌聲母字表") if "# 捲舌聲母字表" in text \
                else text.index("RETRO = set(")
            end = text.index("CLAUSE_PUNCT")
            path.write_text(text[:start] + block(tables) + text[end:],
                            encoding="utf-8")
            print("wrote", path)
    else:
        print(block(tables))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
