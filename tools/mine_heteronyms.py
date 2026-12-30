#!/usr/bin/env python3
"""異讀（台灣 vs 大陸讀音差異）挖掘 — 本機萃取工具。

定位（docs/BLUEPRINT.md §3.5、docs/HETERONYM-MINING.md）：
  repo 只放本 script；辭典資料由使用者在本機自行下載、轉成 CSV/JSON 後餵入，
  差異萃取在本機完成。辭典原文與差異表全量**不進 repo**
  （教育部辭典 CC BY-ND、CC-CEDICT CC BY-SA 的授權邊界，保守路線）。
  本 script 不自動下載任何辭典（--download 只印授權警告與手動步驟）。

輸入格式（台灣讀音表 + 大陸讀音表，各一份 CSV 或 JSON）：
  CSV：表頭至少含 word，以及 zhuyin 或 pinyin（或 reading）欄位。
       例：word,zhuyin        例：word,pinyin
           研究,ㄧㄢˊ ㄐㄧㄡˋ     研究,yan2 jiu4   （僅為格式示意）
  JSON：[{"word": "...", "zhuyin": "..."}] 或 {"詞": "讀音", ...} 皆可。
  多音讀音以 / 、 ; 或 | 分隔；音節以空白分隔（注音亦可不加空白，見下）。
  注音聲調符號 ˊ ˇ ˋ ˙ 分別對應 2/3/4/5 聲，無符號為 1 聲。
  拼音支援聲調數字（yan2）與聲調符號（yán）兩種寫法，ü 寫 v 或 u: 皆可。

處理步驟：
  1. 詞級對齊兩表（交集才比對；單邊詞只計數不入候選）。
  2. 讀音正規化成拼音音節序列（注音→拼音轉換表內建）後比對，
     不同才入列，並分類差異型態（僅聲調 / 聲母 / 韻母 / 混合 / 音節數）。
  3. 可選詞頻表（--freq，CSV/JSON：word,count）排序；無詞頻時以
     差異型態顯著性（聲母/韻母差 > 僅聲調差）+ 詞長排序，並明標無詞頻。
  4. 同音替換候選：以台灣表自身建同音索引，找與目標台灣讀音
     **逐音節完全相同**的其他詞，並逐音節跑三吻合檢查
     （聲母 / 韻母核 / 聲調三者皆同，見 AGENTS.md 核心原則 6）。
     找不到乾淨替換就留空——寧缺勿硬替，改走改用詞避開或標註路線。
  5. 輸出 candidates.json：每條 status=pending，附來源/授權標示欄位。
     候選只是「辭典差異」證據，未經試聽不得升 verified
     （跨引擎亦不繼承，見 docs/GENERALIZATION.md）。

用法：
  python3 tools/mine_heteronyms.py --self-check
  python3 tools/mine_heteronyms.py \
      --tw ~/local/tw_readings.csv --cn ~/local/cn_readings.csv \
      --tw-source "教育部《重編國語辭典》本機下載" --tw-license "CC BY-ND 3.0 TW" \
      --cn-source "pypinyin 詞表本機匯出"        --cn-license "MIT" \
      --freq ~/local/freq.csv --lexicon skill/taiwan-tts-rewrite/lexicon.json \
      --out ~/local/candidates.json --top 200

注意：--out 預設寫到目前目錄的 candidates.json；請勿把產出提交進 repo
（全量差異表屬辭典衍生資料）。只有經人工抽查 + XAB 試聽裁決的個別條目，
才以自撰條目形式進 lexicon.json。
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

# ---------------------------------------------------------------- 注音→拼音
# 聲母與韻母對照（標準對照表，屬通用語言知識，非辭典資料）。
_ZHUYIN_INITIAL = {
    "ㄅ": "b", "ㄆ": "p", "ㄇ": "m", "ㄈ": "f", "ㄉ": "d", "ㄊ": "t",
    "ㄋ": "n", "ㄌ": "l", "ㄍ": "g", "ㄎ": "k", "ㄏ": "h", "ㄐ": "j",
    "ㄑ": "q", "ㄒ": "x", "ㄓ": "zh", "ㄔ": "ch", "ㄕ": "sh", "ㄖ": "r",
    "ㄗ": "z", "ㄘ": "c", "ㄙ": "s",
}
_ZHUYIN_FINAL = {
    "ㄚ": "a", "ㄛ": "o", "ㄜ": "e", "ㄝ": "eh", "ㄞ": "ai", "ㄟ": "ei",
    "ㄠ": "ao", "ㄡ": "ou", "ㄢ": "an", "ㄣ": "en", "ㄤ": "ang", "ㄥ": "eng",
    "ㄦ": "er", "ㄧ": "i", "ㄨ": "u", "ㄩ": "v",
    "ㄧㄚ": "ia", "ㄧㄝ": "ie", "ㄧㄞ": "iai", "ㄧㄠ": "iao", "ㄧㄡ": "iu",
    "ㄧㄢ": "ian", "ㄧㄣ": "in", "ㄧㄤ": "iang", "ㄧㄥ": "ing",
    "ㄨㄚ": "ua", "ㄨㄛ": "uo", "ㄨㄞ": "uai", "ㄨㄟ": "ui", "ㄨㄢ": "uan",
    "ㄨㄣ": "un", "ㄨㄤ": "uang", "ㄨㄥ": "ong",
    "ㄩㄝ": "ve", "ㄩㄢ": "van", "ㄩㄣ": "vn", "ㄩㄥ": "iong",
}
_TONE_MARKS_ZHUYIN = {"ˊ": "2", "ˇ": "3", "ˋ": "4", "˙": "5", "ˉ": "1"}
# 拼音聲調符號 → (母音, 聲調)
_PINYIN_TONE_CHARS = {}
for _base, _marked in [
    ("a", "āáǎà"), ("e", "ēéěè"), ("i", "īíǐì"), ("o", "ōóǒò"),
    ("u", "ūúǔù"), ("v", "ǖǘǚǜ"),
]:
    for _i, _ch in enumerate(_marked, start=1):
        _PINYIN_TONE_CHARS[_ch] = (_base, str(_i))
_PINYIN_TONE_CHARS["ü"] = ("v", None)

_PINYIN_INITIALS = [
    "zh", "ch", "sh", "b", "p", "m", "f", "d", "t", "n", "l",
    "g", "k", "h", "j", "q", "x", "r", "z", "c", "s", "y", "w",
]


def zhuyin_syllable_to_pinyin(syl: str) -> str | None:
    """單一注音音節 → 拼音（帶聲調數字）；無法解析回 None。

    處理空韻（ㄓㄔㄕㄖㄗㄘㄙ 無韻母符號 → apical，拼音寫 i）
    與零聲母介音的拼音拼寫慣例（ㄧ→yi、ㄨ→wu、ㄩ→yu、ㄧㄢ→yan 等）。
    """
    tone = "1"
    body = ""
    for ch in syl.strip():
        if ch in _TONE_MARKS_ZHUYIN:
            tone = _TONE_MARKS_ZHUYIN[ch]
        else:
            body += ch
    if not body:
        return None
    initial = ""
    rest = body
    if body[0] in _ZHUYIN_INITIAL:
        initial = _ZHUYIN_INITIAL[body[0]]
        rest = body[1:]
    if rest == "":
        # 空韻：只有捲舌/平舌聲母本身
        if initial in ("zh", "ch", "sh", "r", "z", "c", "s"):
            return f"{initial}i{tone}"
        return None
    final = _ZHUYIN_FINAL.get(rest)
    if final is None:
        return None
    if not initial:
        # 零聲母拼寫慣例
        zero = {
            "i": "yi", "ia": "ya", "ie": "ye", "iao": "yao", "iu": "you",
            "ian": "yan", "in": "yin", "iang": "yang", "ing": "ying",
            "u": "wu", "ua": "wa", "uo": "wo", "uai": "wai", "ui": "wei",
            "uan": "wan", "un": "wen", "uang": "wang", "ong": "weng",
            "v": "yu", "ve": "yue", "van": "yuan", "vn": "yun",
            "iong": "yong", "eh": "e",
        }
        return f"{zero.get(final, final)}{tone}"
    # j/q/x 後的 v 系列在拼音寫 u（ㄐㄩ→ju、ㄑㄩㄢ→quan）
    if initial in ("j", "q", "x") and final.startswith("v"):
        final = "u" + final[1:]
    if final == "eh":
        final = "e"
    return f"{initial}{final}{tone}"


def _split_zhuyin(text: str) -> list[str]:
    """注音字串切音節：優先空白分隔；無空白時以聲調符號/聲母起點貪婪切分。"""
    parts = text.split()
    if len(parts) > 1:
        return parts
    s = parts[0] if parts else ""
    syllables, cur = [], ""
    for ch in s:
        if ch in _TONE_MARKS_ZHUYIN:
            cur += ch
            syllables.append(cur)
            cur = ""
        elif ch in _ZHUYIN_INITIAL and cur and cur[-1] not in _ZHUYIN_INITIAL:
            # 新聲母且前一音節已有韻母 → 切分（無聲調符號的一聲音節）
            syllables.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        syllables.append(cur)
    return syllables


def normalize_reading(text: str) -> tuple[str, ...] | None:
    """任一讀音字串（注音或拼音）→ 正規化拼音音節 tuple；失敗回 None。"""
    text = (text or "").strip()
    if not text:
        return None
    if any("\u3100" <= ch <= "\u312f" for ch in text):  # 注音符號區
        out = []
        for syl in _split_zhuyin(text):
            py = zhuyin_syllable_to_pinyin(syl)
            if py is None:
                return None
            out.append(py)
        return tuple(out)
    # 拼音：去聲調符號轉數字、ü→v、去撇號
    tone = None
    buf = ""
    for ch in text.lower().replace("u:", "v").replace("'", " "):
        if ch in _PINYIN_TONE_CHARS:
            base, t = _PINYIN_TONE_CHARS[ch]
            buf += base
            if t:
                tone = t  # 單音節內最後一個聲調符號（分詞後逐音節處理更準，見下）
        else:
            buf += ch
    syllables = []
    for raw in re.split(r"[\s\-]+", buf.strip()):
        if not raw:
            continue
        m = re.fullmatch(r"([a-z]+)([1-5])?", raw)
        if not m:
            return None
        body, digit = m.group(1), m.group(2)
        syllables.append(body + (digit or "1"))
    # 上面的 tone 變數僅在「整串只有一個音節且用聲調符號」時補正
    if tone and len(syllables) == 1 and not re.search(r"[1-5]$", text.strip()):
        syllables[0] = syllables[0][:-1] + tone
    return tuple(syllables) if syllables else None


def parse_syllable(syl: str) -> dict:
    """拼音音節拆聲母/韻母/聲調，供三吻合檢查與差異分類。"""
    m = re.fullmatch(r"([a-z]+)([1-5])", syl)
    body, tone = (m.group(1), m.group(2)) if m else (syl, "1")
    initial = ""
    for ini in _PINYIN_INITIALS:
        if body.startswith(ini):
            initial = ini
            break
    final = body[len(initial):]
    # 韻母核：去掉介音 i/u/v 前綴後的第一個母音核（簡化版，供檢查標示）
    nucleus = final
    if len(final) > 1 and final[0] in "iuv" and final[1] in "aeo":
        nucleus = final[1:]
    return {"initial": initial, "final": final, "nucleus": nucleus, "tone": tone}


def three_match(target_syl: str, candidate_syl: str) -> dict:
    """三吻合檢查：聲母、韻母核、聲調三者皆同才算乾淨替換音節。

    注意韻母核相同但介音/韻尾不同（如 ian vs an）仍不算完全同音，
    故另回 exact（整音節相同）；同音替換候選要求 exact=True，
    three_match 只作診斷標示（哪一項不吻合）。
    """
    a, b = parse_syllable(target_syl), parse_syllable(candidate_syl)
    checks = {
        "initial": a["initial"] == b["initial"],
        "nucleus": a["nucleus"] == b["nucleus"],
        "tone": a["tone"] == b["tone"],
    }
    return {**checks, "all_three": all(checks.values()),
            "exact": target_syl == candidate_syl}


# ---------------------------------------------------------------- 輸入讀取
def load_table(path: Path) -> dict[str, dict]:
    """讀 CSV/JSON 讀音表 → {word: {"readings": [tuple,...], "raw": [str,...]}}"""
    table: dict[str, dict] = {}
    rows: list[dict] = []
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            rows = [{"word": k, "reading": v} for k, v in data.items()]
        else:
            rows = data
    else:
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    for row in rows:
        word = str(row.get("word") or row.get("詞") or row.get("词") or "").strip()
        raw = str(row.get("zhuyin") or row.get("pinyin") or row.get("reading")
                  or row.get("注音") or row.get("拼音") or "").strip()
        if not word or not raw:
            continue
        entry = table.setdefault(word, {"readings": [], "raw": []})
        for variant in re.split(r"[/;|、]", raw):
            variant = variant.strip()
            if not variant:
                continue
            norm = normalize_reading(variant)
            if norm and norm not in entry["readings"]:
                entry["readings"].append(norm)
                entry["raw"].append(variant)
    return table


def load_freq(path: Path) -> dict[str, float]:
    freq: dict[str, float] = {}
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data.items() if isinstance(data, dict) else (
            (r.get("word"), r.get("count", r.get("freq"))) for r in data)
        for w, c in items:
            if w is not None and c is not None:
                freq[str(w)] = float(c)
    else:
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                w = row.get("word") or row.get("詞")
                c = row.get("count") or row.get("freq") or row.get("詞頻")
                if w and c:
                    freq[str(w).strip()] = float(c)
    return freq


def load_lexicon_words(path: Path) -> tuple[set[str], set[str]]:
    """回 (既有詞庫詞集合, 被拒 pattern 集合)，避免重複候選與重犯被拒替換。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    words = {e["word"] for e in data.get("entries", []) if e.get("word")}
    rejected = set(data.get("rejected_patterns", []))
    return words, rejected


# ---------------------------------------------------------------- 差異分類
def classify_diff(tw: tuple[str, ...], cn: tuple[str, ...]) -> str:
    if len(tw) != len(cn):
        return "syllable_count_mismatch"
    kinds = set()
    for a, b in zip(tw, cn):
        if a == b:
            continue
        pa, pb = parse_syllable(a), parse_syllable(b)
        if pa["initial"] != pb["initial"]:
            kinds.add("initial")
        if pa["final"] != pb["final"]:
            kinds.add("final")
        if pa["tone"] != pb["tone"]:
            kinds.add("tone")
    if kinds == {"tone"}:
        return "tone_only"
    if kinds == {"initial"}:
        return "initial_only"
    if kinds == {"final"}:
        return "final_only"
    return "mixed"


# 差異顯著性排序權重（無詞頻時的後備排序；異讀感知顯著性高於捲舌程度，
# 聲母/韻母差又高於僅聲調差——僅供排序，不作裁決）
_DIFF_WEIGHT = {"mixed": 4, "initial_only": 3, "final_only": 3,
                "syllable_count_mismatch": 2, "tone_only": 1}


def mine(tw: dict, cn: dict, freq: dict | None = None,
         lexicon_words: set[str] | None = None,
         rejected: set[str] | None = None,
         top: int | None = None) -> tuple[list[dict], dict]:
    lexicon_words = lexicon_words or set()
    rejected = rejected or set()
    # 同音索引：台灣讀音 → 詞（只用台灣表，替換詞讀音以台灣為準）
    homophone_index: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for word, entry in tw.items():
        for reading in entry["readings"]:
            homophone_index[reading].append(word)

    candidates, stats = [], {
        "tw_words": len(tw), "cn_words": len(cn),
        "aligned": 0, "same_reading": 0, "diff_reading": 0,
        "tw_only": 0, "cn_only": 0, "skipped_in_lexicon": 0,
        "with_homophone_candidate": 0,
    }
    stats["tw_only"] = len(set(tw) - set(cn))
    stats["cn_only"] = len(set(cn) - set(tw))

    for word in sorted(set(tw) & set(cn)):
        stats["aligned"] += 1
        tw_readings, cn_readings = tw[word]["readings"], cn[word]["readings"]
        if set(tw_readings) & set(cn_readings):
            stats["same_reading"] += 1
            continue  # 至少一讀相同 → 非異讀候選（多音詞保守處理）
        stats["diff_reading"] += 1
        if word in lexicon_words:
            stats["skipped_in_lexicon"] += 1
            continue
        tw_r, cn_r = tw_readings[0], cn_readings[0]
        substitutes = []
        for other in sorted(homophone_index.get(tw_r, [])):
            if other == word or other in rejected or len(other) != len(word):
                continue
            per_syl = [three_match(t, c) for t, c in zip(tw_r, tw_r)]
            substitutes.append({
                "word": other,
                "reading_tw": " ".join(tw_r),
                "three_match_all": all(s["all_three"] and s["exact"]
                                       for s in per_syl),
                "per_syllable": per_syl,
            })
        if substitutes:
            stats["with_homophone_candidate"] += 1
        candidates.append({
            "word": word,
            "status": "pending",
            "track": "heteronym",
            "reading_tw": " ".join(tw_r),
            "reading_cn": " ".join(cn_r),
            "reading_tw_raw": tw[word]["raw"][0] if tw[word]["raw"] else None,
            "reading_cn_raw": cn[word]["raw"][0] if cn[word]["raw"] else None,
            "all_readings_tw": [" ".join(r) for r in tw_readings],
            "all_readings_cn": [" ".join(r) for r in cn_readings],
            "diff_type": classify_diff(tw_r, cn_r),
            "freq": (freq or {}).get(word),
            "homophone_candidates": substitutes[:5],
            "evidence": "dictionary_diff_only; not listening-verified",
        })

    if freq:
        candidates.sort(key=lambda c: (-(c["freq"] or 0),
                                       -_DIFF_WEIGHT[c["diff_type"]], c["word"]))
    else:
        candidates.sort(key=lambda c: (-_DIFF_WEIGHT[c["diff_type"]],
                                       len(c["word"]), c["word"]))
    for i, c in enumerate(candidates, start=1):
        c["rank"] = i
    if top:
        candidates = candidates[:top]
    return candidates, stats


# ---------------------------------------------------------------- self-check
def self_check() -> int:
    """內建合成假資料驗證邏輯（不含任何真辭典資料）。"""
    def tbl(rows):
        t = {}
        for word, raw in rows:
            norm = normalize_reading(raw)
            assert norm, f"normalize failed: {word} {raw}"
            t[word] = {"readings": [norm], "raw": [raw]}
        return t

    tw = tbl([
        ("甲詞", "jia3 ci2"),        # 與大陸相同 → 排除
        ("乙詞", "yi3 ci2"),         # 僅聲調差
        ("以詞", "yi3 ci2"),         # 乙詞的同音替換候選（僅台灣表）
        ("丙詞", "ㄅㄧㄥˇ ㄘˊ"),      # 注音 vs 拼音同讀 → 排除（正規化等價）
        ("丁詞", "ding1 ci2"),       # 聲母+韻母+聲調混合差
        ("戊詞", "wu4 ci2"),         # 僅聲調差、詞頻最高
        ("己詞", "ji3 ci2"),         # 已在詞庫 → 跳過
    ])
    cn = tbl([
        ("甲詞", "jia3 ci2"),
        ("乙詞", "yi4 ci2"),
        ("丙詞", "bing3 ci2"),
        ("丁詞", "teng2 ci2"),
        ("戊詞", "wu4 ci1"),
        ("己詞", "ji3 ci1"),
        ("庚詞", "geng1 ci2"),       # 僅大陸表
    ])
    freq = {"戊詞": 100, "乙詞": 50, "丁詞": 10}
    cands, stats = mine(tw, cn, freq=freq, lexicon_words={"己詞"})
    words = [c["word"] for c in cands]
    checks = [
        ("對齊交集=6", stats["aligned"] == 6),
        ("同讀排除甲/丙", stats["same_reading"] == 2),
        ("異讀=4（含己）", stats["diff_reading"] == 4),
        ("詞庫跳過己", stats["skipped_in_lexicon"] == 1),
        ("候選依詞頻排序 戊>乙>丁", words == ["戊詞", "乙詞", "丁詞"]),
        ("乙詞 tone_only", cands[1]["diff_type"] == "tone_only"),
        ("丁詞 mixed", cands[2]["diff_type"] == "mixed"),
        ("乙詞同音候選含以詞",
         [s["word"] for s in cands[1]["homophone_candidates"]] == ["以詞"]),
        ("同音候選三吻合+exact",
         cands[1]["homophone_candidates"][0]["three_match_all"] is True),
        ("全候選 pending", all(c["status"] == "pending" for c in cands)),
        ("注音正規化 ㄧㄢˊ=yan2",
         normalize_reading("ㄧㄢˊ") == ("yan2",)),
        ("注音空韻 ㄕˋ=shi4", normalize_reading("ㄕˋ") == ("shi4",)),
        ("拼音聲調符號 yán=yan2", normalize_reading("yán") == ("yan2",)),
        ("三吻合抓聲調不合",
         three_match("yi3", "yi4") == {"initial": True, "nucleus": True,
                                        "tone": False, "all_three": False,
                                        "exact": False}),
        ("三吻合抓韻母核不合",
         three_match("ding1", "deng1")["nucleus"] is False),
    ]
    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    print(f"self-check: {len(checks) - len(failed)}/{len(checks)} passed; "
          f"stats={stats}")
    return 1 if failed else 0


DOWNLOAD_NOTICE = """\
[授權警告] 本工具不自動下載辭典資料。
  - 教育部《重編國語辭典修訂本》/《國語辭典簡編本》：CC BY-ND 3.0 TW
    （可分享、須標示、不得改作）→ 全量差異表屬衍生資料，不進 repo。
  - CC-CEDICT：CC BY-SA 4.0（相同方式分享）→ 與本 repo 授權混用有風險，
    隔離本機存放、只取統計與自撰條目。
  - pypinyin（MIT）：程式與其內建詞表授權以其 repo 為準，本機匯出使用。
手動步驟：至各來源官網下載 → 本機轉 CSV/JSON（word,zhuyin 或 word,pinyin）
→ 以 --tw/--cn 餵入本 script → candidates.json 留本機，勿提交 repo。
詳見 docs/HETERONYM-MINING.md。
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="異讀挖掘：台灣/大陸讀音表本機差異萃取 → pending 候選清單")
    ap.add_argument("--tw", help="台灣讀音表 CSV/JSON（word + zhuyin/pinyin）")
    ap.add_argument("--cn", help="大陸讀音表 CSV/JSON（word + pinyin/zhuyin）")
    ap.add_argument("--freq", help="可選詞頻表 CSV/JSON（word,count）")
    ap.add_argument("--lexicon", help="既有 lexicon.json（排除已收錄詞與被拒 pattern）")
    ap.add_argument("--out", default="candidates.json",
                    help="輸出路徑（預設 ./candidates.json；勿提交 repo）")
    ap.add_argument("--top", type=int, help="只輸出前 N 名候選")
    ap.add_argument("--tw-source", default="unspecified",
                    help="台灣表來源標示（寫入輸出 metadata）")
    ap.add_argument("--tw-license", default="unspecified - confirm before use",
                    help="台灣表授權標示")
    ap.add_argument("--cn-source", default="unspecified",
                    help="大陸表來源標示")
    ap.add_argument("--cn-license", default="unspecified - confirm before use",
                    help="大陸表授權標示")
    ap.add_argument("--self-check", action="store_true",
                    help="以內建合成假資料驗證邏輯後結束")
    ap.add_argument("--download", action="store_true",
                    help="只印授權警告與手動下載步驟（不自動抓資料）")
    args = ap.parse_args(argv)

    if args.self_check:
        return self_check()
    if args.download:
        print(DOWNLOAD_NOTICE)
        return 0
    if not args.tw or not args.cn:
        ap.error("需要 --tw 與 --cn（或用 --self-check / --download）")

    tw, cn = load_table(Path(args.tw)), load_table(Path(args.cn))
    freq = load_freq(Path(args.freq)) if args.freq else None
    lex_words, rejected = (load_lexicon_words(Path(args.lexicon))
                           if args.lexicon else (set(), set()))
    candidates, stats = mine(tw, cn, freq=freq, lexicon_words=lex_words,
                             rejected=rejected, top=args.top)
    for c in candidates:
        c["source"] = {"tw": args.tw_source, "cn": args.cn_source}
        c["license"] = {"tw": args.tw_license, "cn": args.cn_license}
    output = {
        "description": "異讀候選（pending）：辭典差異萃取，未經試聽驗證；"
                       "全量差異表不進 repo，見 docs/HETERONYM-MINING.md",
        "metadata": {
            "tw_source": args.tw_source, "tw_license": args.tw_license,
            "cn_source": args.cn_source, "cn_license": args.cn_license,
            "freq_source": args.freq or None,
            "sorted_by": "freq" if freq else "diff_type_weight (no freq table)",
        },
        "stats": stats,
        "candidates": candidates,
    }
    Path(args.out).write_text(
        json.dumps(output, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"aligned={stats['aligned']} diff={stats['diff_reading']} "
          f"candidates={len(candidates)} "
          f"with_homophone={stats['with_homophone_candidate']} -> {args.out}")
    print("提醒：candidates.json 留本機、勿提交 repo；候選全 pending，"
          "經 XAB 試聽裁決後才以自撰條目進 lexicon。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
