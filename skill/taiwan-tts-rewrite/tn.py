#!/usr/bin/env python3
"""TN（text normalization）原型：數字/日期/金額/百分比偵測與唸法候選。

原則：只偵測與標記，不臆測唸法。候選注音僅供試聽比對，
每筆一律 needs_listening=True，裁決靠人工試聽（同專案總原則）。
數字同時給逐位與整數兩候選，語境待選（context_dependent）。
用法: python3 tn.py "台詞"  → JSON（tools/tn.py 為 repo 端 CLI 包裝）
"""
import json
import re
import sys

# 數字字注音（台灣讀音；一/七/八變調與兩/二選用屬語境，標 needs_listening）
_ZHUYIN = {
    "零": "ㄌㄧㄥˊ", "〇": "ㄌㄧㄥˊ", "一": "ㄧ", "二": "ㄦˋ",
    "兩": "ㄌㄧㄤˇ", "三": "ㄙㄢ", "四": "ㄙˋ", "五": "ㄨˇ",
    "六": "ㄌㄧㄡˋ", "七": "ㄑㄧ", "八": "ㄅㄚ", "九": "ㄐㄧㄡˇ",
    "十": "ㄕˊ", "百": "ㄅㄞˇ", "千": "ㄑㄧㄢ", "萬": "ㄨㄢˋ",
    "億": "ㄧˋ", "兆": "ㄓㄠˋ", "點": "ㄉㄧㄢˇ", "年": "ㄋㄧㄢˊ",
    "月": "ㄩㄝˋ", "日": "ㄖˋ", "號": "ㄏㄠˋ", "星": "ㄒㄧㄥ",
    "期": "ㄑㄧˊ", "週": "ㄓㄡ", "周": "ㄓㄡ", "天": "ㄊㄧㄢ",
    "元": "ㄩㄢˊ", "塊": "ㄎㄨㄞˋ", "分": "ㄈㄣ", "之": "ㄓ",
    "新": "ㄒㄧㄣ", "台": "ㄊㄞˊ", "幣": "ㄅㄧˋ", "負": "ㄈㄨˋ",
}
_DIGIT_CHAR = "零一二三四五六七八九"
_DIGIT_VAL = {c: i for i, c in enumerate(_DIGIT_CHAR)}
_CN_NUM = "零〇一二兩三四五六七八九十百千萬億兆"

# 中文數字串：結構化（十一/二十九/一百零五/三萬）或逐位串（二零二六）
_CN_STRUCT = (
    r"(?:[一二兩三四五六七八九]千)?(?:[一二兩三四五六七八九]百)?"
    r"(?:[一二兩三四五六七八九]?十)?[一二兩三四五六七八九]?"
    r"(?:萬(?:[一二兩三四五六七八九]千)?(?:[一二兩三四五六七八九]百)?"
    r"(?:[一二兩三四五六七八九]?十)?[一二兩三四五六七八九]?)?"
    r"(?:億(?:[一二兩三四五六七八九]千)?(?:[一二兩三四五六七八九]百)?"
    r"(?:[一二兩三四五六七八九]?十)?[一二兩三四五六七八九]?)?")
_CN_DIGITS = r"[零〇一二三四五六七八九]{2,}"
_ARABIC = r"(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
_NUM = rf"(?:{_ARABIC}|{_CN_STRUCT}|{_CN_DIGITS})"

# 偵測順序即優先序：長/專門型態先佔位，裸數字最後，避免重疊誤報
_PATTERNS = [
    ("date", re.compile(
        rf"(?:{_NUM}年)?{_NUM}月{_NUM}[日號]"
        rf"|{_ARABIC}年{_NUM}月"
        rf"|\d{{4}}年")),
    ("weekday", re.compile(r"(?:星期|禮拜|週|周)[一二三四五六日天]")),
    ("money", re.compile(
        rf"(?:NT\$|NTD|新台幣|台幣|\$)\s*{_NUM}(?:\s*元)?"
        rf"|{_NUM}\s*(?:元|塊錢|塊)")),
    ("percent", re.compile(
        rf"{_ARABIC}\s*[%％]|百分之{_NUM}")),
    ("number", re.compile(_ARABIC)),
    ("chinese_number", re.compile(rf"(?:{_CN_DIGITS}|{_CN_STRUCT})")),
]


def _zhuyin_of(reading):
    return " ".join(_ZHUYIN.get(c, c) for c in reading)


def _int_reading(n):
    """整數唸法（中文數字串）：2026→兩千零二十六、29→二十九、10→十。"""
    if n == 0:
        return "零"
    units = ["", "十", "百", "千"]
    big = ["", "萬", "億", "兆"]
    groups = []
    while n:
        groups.append(n % 10000)
        n //= 10000
    out = ""
    for gi in range(len(groups) - 1, -1, -1):
        g = groups[gi]
        if g == 0:
            if out and not out.endswith("零"):
                out += "零"
            continue
        s, zero_pending = "", False
        for pos in range(3, -1, -1):
            d = (g // 10 ** pos) % 10
            if d == 0:
                zero_pending = bool(s)
                continue
            if zero_pending:
                s += "零"
                zero_pending = False
            if pos == 1 and d == 1 and not s:
                s += "十"  # 10–19 開頭唸十/十一，不唸一十
            elif pos >= 2 and d == 2:
                s += "兩" + units[pos]  # 兩百/兩千（語境候選，待試聽）
            else:
                s += _DIGIT_CHAR[d] + units[pos]
        if gi > 0 and g == 2:
            s = "兩"
        out += s + big[gi]
    return out.rstrip("零") or "零"


def _parse_cn(s):
    """中文數字串→整數值；解析不了回 None。"""
    if re.fullmatch(_CN_DIGITS, s):
        return int("".join(str(_DIGIT_VAL[c]) for c in s))
    val = {"十": 10, "百": 100, "千": 1000}
    total, section, digit = 0, 0, None
    for c in s:
        if c in _DIGIT_VAL or c == "兩":
            digit = 2 if c == "兩" else _DIGIT_VAL[c]
        elif c in val:
            section += (digit if digit is not None else 1) * val[c]
            digit = None
        elif c in "萬億兆":
            section = (section + (digit or 0)) * {"萬": 10**4, "億": 10**8,
                                                   "兆": 10**12}[c]
            total += section
            section, digit = 0, None
        else:
            return None
    return total + section + (digit or 0)


def _candidates(kind, text):
    """唸法候選 [{reading, zhuyin, style}]；不裁決，全部待試聽。"""
    cands = []
    if kind == "number":
        raw = text.replace(",", "")
        if "." in raw:
            ip, fp = raw.split(".")
            reading = (_int_reading(int(ip)) + "點"
                       + "".join(_DIGIT_CHAR[int(d)] for d in fp))
            cands.append({"reading": reading, "style": "decimal"})
        else:
            n = int(raw)
            cands.append({"reading": "".join(_DIGIT_CHAR[int(d)]
                                             for d in raw),
                          "style": "digit_by_digit"})
            if n >= 10:
                cands.append({"reading": _int_reading(n),
                              "style": "integer"})
    elif kind == "chinese_number":
        cands.append({"reading": text, "style": "as_written"})
        v = _parse_cn(text)
        if v is not None and len(text) >= 2:
            alt = _int_reading(v)
            if alt != text:
                cands.append({"reading": alt, "style": "integer"})
    else:
        # date/weekday/money/percent：把內嵌數字換成整數唸法組候選；
        # 逐位唸法（如年份）另列一候選，語境待選
        def sub(style):
            def repl(m):
                t = m.group(0)
                if t[0].isdigit():
                    raw = t.replace(",", "")
                    if "." in raw:
                        ip, fp = raw.split(".")
                        return (_int_reading(int(ip)) + "點"
                                + "".join(_DIGIT_CHAR[int(d)] for d in fp))
                    if style == "digit_by_digit" and len(raw) >= 4:
                        return "".join(_DIGIT_CHAR[int(d)] for d in raw)
                    return _int_reading(int(raw))
                return t
            return re.sub(_ARABIC, repl, text)
        base = sub("integer").replace("NT$", "").replace("$", "").strip()
        base = base.replace("%", "趴").replace("％", "趴")
        cands.append({"reading": base, "style": "integer"})
        alt = sub("digit_by_digit").replace("NT$", "").replace("$", "").strip()
        alt = alt.replace("%", "趴").replace("％", "趴")
        if alt != base:
            cands.append({"reading": alt, "style": "digit_by_digit"})
        if kind == "percent" and ("%" in text or "％" in text):
            cands.append({"reading": "百分之" + base.replace("趴", ""),
                          "style": "percent_formal"})
    for c in cands:
        c["zhuyin"] = _zhuyin_of(c["reading"].replace("趴", ""))
        if "趴" in c["reading"]:
            c["zhuyin"] = (c["zhuyin"] + " ㄆㄚ").strip()
    return cands


_RISK = {
    "date": "日期唸法（年逐位/整數、日/號、星期期字聲調）引擎未必照台灣習慣，待試聽",
    "weekday": "星期「期」台灣二聲（異讀），引擎可能唸一聲，待試聽",
    "money": "金額整數唸法與兩/二、單位（元/塊）選用待試聽；NT$ 符號引擎處理未知",
    "percent": "百分比唸法（趴/百分之）與數字唸法待試聽",
    "number": "逐位或整數唸法依語境（年份/編號多逐位，數量多整數），待試聽選定",
    "chinese_number": "中文數字串變調（一/七/八）與兩/二選用待試聽",
}


def detect_tn(text):
    """回傳 TN 標記清單（依位置排序、互不重疊）。

    每筆: {type, span, text, candidates[{reading,zhuyin,style}],
           zhuyin_candidates, needs_listening, context_dependent, risk_note}
    """
    occupied = [False] * len(text)
    hits = []
    for kind, pat in _PATTERNS:
        for m in pat.finditer(text):
            s, e = m.span()
            frag = m.group(0)
            if not any(c.isdigit() or c in _CN_NUM for c in frag):
                continue  # 結構式可匹配空串，防「月日」之類無數字誤報
            if kind == "chinese_number":
                # 結構式可能只匹配到單字或空泛片段：至少兩字且含
                # 十百千萬億或為逐位串，才算數字串（避免一/十單字誤報）
                if len(frag) < 2:
                    continue
                if not (re.fullmatch(_CN_DIGITS, frag)
                        or any(c in frag for c in "十百千萬億")):
                    continue
                if frag[0] in "百千萬億" or frag == "萬一":
                    continue  # 裸單位開頭/慣用語（萬一）非數字串
            if any(occupied[s:e]):
                continue
            for k in range(s, e):
                occupied[k] = True
            cands = _candidates(kind, frag)
            hits.append({
                "type": kind, "span": [s, e], "text": frag,
                "candidates": cands,
                "zhuyin_candidates": [c["zhuyin"] for c in cands],
                "needs_listening": True,
                "context_dependent": len(cands) > 1,
                "risk_note": _RISK[kind],
            })
    hits.sort(key=lambda h: h["span"][0])
    return hits


if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    print(json.dumps(detect_tn(text), ensure_ascii=False, indent=1))
