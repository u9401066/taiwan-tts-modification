#!/usr/bin/env python3
"""小說語料挖掘 — 公開 repo src/content 詞頻與候選排序（本機執行）。

定位（docs/BLUEPRINT.md §3.6、docs/NOVEL-MINING.md）：
  來源為公開 repo u9401066/muse-dragon-pet-adventure-saga 的 src/content/
  （story/roads/quests/narration 等）。使用者先自行 clone 到本機（/tmp 即可），
  本 script 只讀本機目錄、只輸出**統計**（次數、檔案/章節分布、類型標記）。
  紀律：原文段落與語境句子**不輸出、不進 repo**；進 repo 的只有統計與候選詞。
  候選全 pending：詞頻只決定試聽優先序，不宣稱觸發/異讀已驗證
  （試聽才是權威；verified 不跨引擎繼承，見 docs/GENERALIZATION.md）。

候選三來源：
  1. lexicon 既有條目（交叉標記 in_lexicon，含 status/strategy/label）
  2. 已知異讀種子詞表（內建，台灣/大陸讀音不同之常見詞，讀音未在本工具驗證，
     僅作計數 watchlist；正式異讀候選走 tools/mine_heteronyms.py 辭典差異）
  3. 捲舌 n-gram 發現：中文連續片段的 2–4 字 n-gram 中，含 zh/ch/sh/r
     聲母字者，依真實出現次數排序，經延伸剪枝（被更長 n-gram 幾乎全覆蓋者剔除）
     與功能字邊界過濾。n-gram 不是分詞結果，可能含跨詞片段，須人工審視。

用法：
  git clone --depth 1 https://github.com/u9401066/muse-dragon-pet-adventure-saga /tmp/dragon
  python3 tools/mine_novel.py --content-dir /tmp/dragon/src/content \
      --lexicon skill/taiwan-tts-rewrite/lexicon.json \
      --out /tmp/novel-mining-stats.json --top 50
  python3 tools/mine_novel.py --self-check
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

CJK_RE = re.compile(r"[\u4e00-\u9fff]+")

# zh/ch/sh/r 聲母常見字（通用語言知識整理，非辭典資料；多音字以常見讀音計，
# 如「長」chang/zhang 皆捲舌、「行」xing/hang 皆非捲舌故不列）。
# 此表只作候選初篩，漏列只影響召回、不影響已列候選的次數正確性。
RETROFLEX_CHARS = set(
    # zh
    "之知直值植執職織枝支汁芝脂蜘只旨指止址紙趾至志治致置制質智滯窒擲"
    "這著者折哲遮蔗柘真針珍偵斟枕診疹振震鎮陣正爭征睜蒸拯整政證鄭症"
    "中忠終鐘鍾腫種重仲眾州洲舟周粥軸肘咒宙晝驟主煮拄住注柱駐鑄助"
    "抓專磚轉賺撰傳裝莊樁妝壯狀撞追錐墜贅準桌捉拙濁鐲酌灼茁"
    "張章彰樟漲掌丈仗帳脹障招昭朝找沼照趙罩兆召浙站戰佔棧綻沾粘氈瞻"
    "斬盞展輾渣扎札閘炸詐榨窄債寨摘宅翟長脹賬脹"
    # ch
    "吃痴池遲持匙恥齒尺斥赤翅充沖衝蟲寵抽仇愁籌稠綢酬丑醜臭出初除廚櫥"
    "鋤處礎楚儲觸畜船喘串窗床創闖吹炊垂捶錘春椿唇純醇蠢戳綽場腸嘗常償"
    "廠敞暢唱倡超抄鈔巢潮吵炒車扯徹撤掣臣塵沉陳晨辰襯趁稱撐瞠成呈承誠"
    "城乘程懲澄橙逞秤差插叉查茶搽察岔詫拆柴豺纏禪蟬饞產鏟闡顫昌猖"
    # sh
    "師詩獅施濕失十石拾時識實食蝕史使始駛矢士氏世市式事侍勢是適室釋飾"
    "試視誓逝嗜收手守首壽受授售瘦獸書舒輸蔬樞殊淑贖熟暑署鼠數樹述束術"
    "豎恕刷耍衰摔甩帥栓拴涮雙霜爽誰水稅睡吮順瞬說碩爍朔沙紗砂莎煞傻殺"
    "剎山杉刪珊衫閃陝扇善膳繕傷商賞上尚勺少紹哨燒稍捎舌蛇設社射涉攝赦"
    "申伸身深神沈審嬸腎慎滲甚升生聲牲繩省聖盛剩勝什拾"
    # r
    "日然燃染冉壤攘讓饒擾繞惹熱人仁忍刃認任妊扔仍榮容熔融蓉冗柔揉肉如"
    "儒蠕乳辱入褥軟銳瑞潤若弱"
)

# 已知異讀種子詞（台灣/大陸讀音不同之常見詞；僅作計數 watchlist，
# 讀音主張未在本工具驗證，正式清單以 mine_heteronyms.py 辭典差異為準）。
HETERONYM_SEED_WORDS = [
    "研究", "垃圾", "星期", "角色", "主角", "品質", "質量", "企業", "企圖",
    "期待", "危險", "微笑", "稍微", "比較", "暫時", "暫停", "曝光", "暴露",
    "薄荷", "薄弱", "削弱", "血壓", "血液", "暈車", "暈倒", "儘管", "盡量",
    "法國", "俄羅斯", "荷蘭", "幽默", "滑稽", "骰子", "酵母", "凹凸", "休息",
    "消息", "熟悉", "祈禱", "宿舍", "數據", "牛仔褲", "芭樂", "番茄",
    "維他命", "卡路里", "認識", "知識", "意識", "模式", "模糊", "便宜",
    "方便", "目的", "差不多", "企劃", "企畫",
]

# n-gram 邊界功能字：出現在首/尾多為跨詞片段，過濾（詞本身含功能字者
# 如「什麼」由種子/詞庫路徑計數，不受此過濾影響）。
_START_STOP = set("的了是在和與就都也還把被讓給對從到而之於以為不沒很太更最又再才只著子他她它我你")
_END_STOP = set("的了是在和與就都也還把被讓給對從到而之於以為不沒很太更最又再才只一著")


def extract_texts(content_dir: Path) -> list[tuple[str, str, str]]:
    """回 [(相對路徑, 區段, 中文文本)]；JSON 遞迴取字串值，其他取原文。

    只保留中文連續片段以空白連接，避免跨欄位/跨標點誤連 n-gram。
    """
    docs = []
    for path in sorted(p for p in content_dir.rglob("*") if p.is_file()):
        if path.suffix.lower() not in (".json", ".md", ".txt", ".ts", ".js"):
            continue
        raw = path.read_text(encoding="utf-8", errors="ignore")
        strings: list[str] = []
        if path.suffix.lower() == ".json":
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                data = None
            stack = [data] if data is not None else []
            while stack:
                node = stack.pop()
                if isinstance(node, str):
                    strings.append(node)
                elif isinstance(node, dict):
                    stack.extend(node.values())
                elif isinstance(node, list):
                    stack.extend(node)
            if data is None:
                strings = [raw]
        else:
            strings = [raw]
        segments: list[str] = []
        for s in strings:
            segments.extend(CJK_RE.findall(s))
        rel = str(path.relative_to(content_dir))
        section = rel.split("/")[0] if "/" in rel else "(root)"
        docs.append((rel, section, " ".join(segments)))
    return docs


def count_word(docs, word: str) -> tuple[int, int, dict]:
    """詞次數、出現檔案數、區段分布（只回統計，不回原文）。"""
    total, files, sections = 0, 0, Counter()
    for _rel, section, text in docs:
        n = text.count(word)
        if n:
            total += n
            files += 1
            sections[section] += n
    return total, files, dict(sections.most_common())


def mine(docs, lexicon_entries: list[dict], top: int = 50,
         min_count: int = 5) -> tuple[list[dict], dict]:
    total_cjk = sum(len(text.replace(" ", "")) for _r, _s, text in docs)
    stats = {
        "files": len(docs),
        "cjk_chars": total_cjk,
        "sections": dict(Counter(s for _r, s, _t in docs).most_common()),
        "section_cjk_chars": {},
    }
    sec_chars: Counter = Counter()
    for _r, s, text in docs:
        sec_chars[s] += len(text.replace(" ", ""))
    stats["section_cjk_chars"] = dict(sec_chars.most_common())

    lex_by_word = {e["word"]: e for e in lexicon_entries if e.get("word")}
    candidates: dict[str, dict] = {}

    def add(word, ctype, count, files, sections):
        if count <= 0:
            return
        cur = candidates.get(word)
        if cur is None:
            lex = lex_by_word.get(word)
            candidates[word] = {
                "word": word, "count": count, "files_present": files,
                "sections": sections, "types": [ctype],
                "in_lexicon": lex is not None,
                "lexicon_status": lex.get("status") if lex else None,
                "lexicon_strategy": lex.get("strategy") if lex else None,
                "lexicon_label": lex.get("label") if lex else None,
                "status": "pending",
            }
        elif ctype not in cur["types"]:
            cur["types"].append(ctype)

    # 1) lexicon 既有條目 + 2) 異讀種子詞：精確計數
    for word in lex_by_word:
        add(word, "lexicon", *count_word(docs, word))
    for word in HETERONYM_SEED_WORDS:
        add(word, "heteronym_seed", *count_word(docs, word))

    # 3) 捲舌 n-gram 發現（2–4 字）：只枚舉涵蓋捲舌字的位置，避免全掃描
    ngram_counts: Counter = Counter()
    for _rel, _sec, text in docs:
        for seg in text.split():
            seen: set[tuple[int, int]] = set()
            for i, ch in enumerate(seg):
                if ch not in RETROFLEX_CHARS:
                    continue
                for n in (2, 3, 4):
                    for start in range(max(0, i - n + 1),
                                       min(i, len(seg) - n) + 1):
                        if (start, n) in seen:
                            continue
                        seen.add((start, n))
                        gram = seg[start:start + n]
                        if gram[0] in _START_STOP or gram[-1] in _END_STOP:
                            continue
                        ngram_counts[gram] += 1
    # 延伸剪枝：若更長 n-gram 包含它且次數 >= 90%，短者多為長詞片段，剔除。
    # 以「長詞標記其子串」實作，避免兩兩比對。
    grams = {g: c for g, c in ngram_counts.items() if c >= min_count}
    covered: set[str] = set()
    for gram, count in grams.items():
        if len(gram) < 3:
            continue
        for sub_len in (2, 3):
            if sub_len >= len(gram):
                continue
            for i in range(len(gram) - sub_len + 1):
                sub = gram[i:i + sub_len]
                if sub in grams and count >= 0.9 * grams[sub]:
                    covered.add(sub)
    pruned = {g: c for g, c in grams.items() if g not in covered}
    stats["retroflex_ngrams_raw"] = len(ngram_counts)
    stats["retroflex_ngrams_after_prune"] = len(pruned)
    for gram, count in pruned.items():
        if gram in candidates:
            if "retroflex_ngram" not in candidates[gram]["types"]:
                candidates[gram]["types"].append("retroflex_ngram")
            continue
        add(gram, "retroflex_ngram", count, 0, {})  # 分布待入榜後補算

    # 排序：真實出現次數為主；優先序 tier 另計（異讀感知顯著性最高）
    ranked = sorted(candidates.values(),
                    key=lambda c: (-c["count"], c["word"]))
    for i, c in enumerate(ranked, start=1):
        c["rank"] = i
        c["per_10k_chars"] = round(c["count"] * 10000 / total_cjk, 2) \
            if total_cjk else 0
        c["dispersion_files_ratio"] = round(
            c["files_present"] / len(docs), 3) if docs else 0
        heteronym = "heteronym_seed" in c["types"] or (
            c["in_lexicon"] and lex_by_word.get(c["word"], {}).get(
                "track") == "heteronym")
        if heteronym and not c["in_lexicon"]:
            c["priority"] = "P1_heteronym_new"
        elif c["in_lexicon"] and c["lexicon_status"] == "pending":
            c["priority"] = "P1_lexicon_pending"
        elif not c["in_lexicon"]:
            c["priority"] = "P2_retroflex_new"
        else:
            c["priority"] = "P3_already_adjudicated"
        # 優先分數僅供排序參考：log 次數 + 異讀加權（顯著性文獻依據）
        c["priority_score"] = round(
            math.log10(c["count"] + 1) + (1.0 if heteronym else 0.0), 3)
    stats["candidates_total"] = len(ranked)
    result = ranked[:top]
    for c in result:
        if not c["files_present"]:
            _t, c["files_present"], c["sections"] = count_word(docs, c["word"])
            c["dispersion_files_ratio"] = round(
                c["files_present"] / len(docs), 3) if docs else 0
    return result, stats


def self_check() -> int:
    """合成假語料驗證：計數、交叉標記、剪枝、無原文輸出。"""
    docs = [
        ("story/a.json", "story", "老師說事情很重要 老師研究了很久 事情結束"),
        ("story/b.json", "story", "老師和學生研究事情 學生說知道"),
        ("roads/c.json", "roads", "知道知道知道 垃圾分類"),
    ]
    lexicon = [
        {"word": "老師", "status": "verified", "strategy": "avoid",
         "label": "trigger", "track": "retroflex"},
        {"word": "研究", "status": "pending", "strategy": "reading_substitute",
         "track": "heteronym"},
    ]
    ranked, stats = mine(docs, lexicon, top=50, min_count=2)
    by_word = {c["word"]: c for c in ranked}
    checks = [
        ("檔案數=3", stats["files"] == 3),
        ("老師次數=3 且 in_lexicon",
         by_word["老師"]["count"] == 3 and by_word["老師"]["in_lexicon"]),
        ("研究異讀種子+詞庫 pending 優先",
         "heteronym_seed" in by_word["研究"]["types"]
         and by_word["研究"]["priority"] == "P1_lexicon_pending"),
        ("垃圾異讀新候選 P1",
         by_word["垃圾"]["priority"] == "P1_heteronym_new"),
        ("知道 n-gram 發現", "retroflex_ngram" in by_word["知道"]["types"]
         and by_word["知道"]["count"] == 4),
        ("全候選 pending", all(c["status"] == "pending" for c in ranked)),
        ("輸出無原文句子欄位",
         all("context" not in c and "sentence" not in c for c in ranked)),
        ("依次數降序", [c["count"] for c in ranked]
         == sorted((c["count"] for c in ranked), reverse=True)),
    ]
    failed = [n for n, ok in checks if not ok]
    for name, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    print(f"self-check: {len(checks) - len(failed)}/{len(checks)} passed; "
          f"stats={stats}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="小說語料挖掘：詞頻統計與捲舌/異讀候選排序（只輸出統計）")
    ap.add_argument("--content-dir",
                    help="本機 clone 的 src/content 目錄")
    ap.add_argument("--lexicon", help="lexicon.json（交叉標記既有條目）")
    ap.add_argument("--out", help="統計 JSON 輸出路徑（不含原文）")
    ap.add_argument("--top", type=int, default=50, help="輸出前 N 名（預設 50）")
    ap.add_argument("--min-count", type=int, default=5,
                    help="n-gram 發現最低次數（預設 5）")
    ap.add_argument("--self-check", action="store_true",
                    help="以合成假語料驗證邏輯後結束")
    args = ap.parse_args(argv)
    if args.self_check:
        return self_check()
    if not args.content_dir:
        ap.error("需要 --content-dir（或用 --self-check）")
    docs = extract_texts(Path(args.content_dir))
    lexicon_entries = []
    if args.lexicon:
        lexicon_entries = json.loads(
            Path(args.lexicon).read_text(encoding="utf-8")).get("entries", [])
    ranked, stats = mine(docs, lexicon_entries, top=args.top,
                         min_count=args.min_count)
    output = {
        "description": "小說語料挖掘統計（pending 候選）；無原文句子，"
                       "見 docs/NOVEL-MINING.md",
        "stats": stats,
        "candidates": ranked,
    }
    if args.out:
        Path(args.out).write_text(
            json.dumps(output, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"files={stats['files']} cjk_chars={stats['cjk_chars']} "
          f"candidates_total={stats['candidates_total']} top={len(ranked)}")
    for c in ranked[:20]:
        print(f"  {c['rank']:>3} {c['word']}  x{c['count']}  "
              f"{','.join(c['types'])}  lexicon={c['in_lexicon']}  "
              f"{c['priority']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
