"""parse_exam 从标准句子提取 CET-4 导航。结构只用来校验证据，不能提供时间。"""
from copy import deepcopy
from collections import defaultdict
from dataclasses import dataclass
import re

from .transcript import Sentence

VERSION = "cet4-2"
SECTIONS = (
    ("A · 新闻", [(1, 2), (3, 4), (5, 7)]),
    ("B · 长对话", [(8, 11), (12, 15)]),
    ("C · 短文", [(16, 18), (19, 21), (22, 25)]),
)
NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty twenty-one twenty-two twenty-three twenty-four twenty-five".split()
NUMBER = r"(\d{1,2}|" + "|".join(reversed(NUMBERS[1:])) + r")\b"
PREVIEW = re.compile(r"^questions?\s+" + NUMBER + r"\s*(?:to|through|and|[-–])\s*" + NUMBER)
QUESTION = re.compile(r"^question\s+(?:number\s+)?" + NUMBER)


def number(value: str) -> int:
    return int(value) if value.isdigit() else NUMBERS.index(value)


@dataclass
class Cue:
    row: Sentence
    evidence: str
    warning: str = ""


def location(label: str, cues: list[Cue]):
    if not cues:
        return dict(label=label, status="未定位", source="auto", ranges=[], evidence="缺少独立播报")
    reasons = [cue.warning for cue in cues if cue.warning]
    if len(cues) > 1:
        reasons.append("重复播报")
    if any(cue.row.coarse for cue in cues):
        reasons.append("仅片段时间")
    ranges = [dict(start=c.row.start, end=c.row.end) for c in cues if c.row.end > c.row.start]
    return dict(label=label, source="auto", ranges=ranges,
                status=("低可信" if reasons else "可靠") if ranges else "未定位",
                evidence=" · ".join(reasons + [c.evidence for c in cues]))


def entries(exam):
    for section in exam["sections"]:
        for material in section["materials"]:
            yield material
            yield from material["questions"]


def corrected_exam(automatic, corrections):
    # 只知道人工指定的起点，保留为点区间，不推断结束时间或改写自动证据。
    result = deepcopy(automatic)
    for entry in entries(result):
        start = corrections.get(entry["label"])
        if start is not None:
            entry.update(source="manual", status="手动", evidence="手动指定的播放位置",
                         ranges=[dict(start=start, end=start)])
    return result


def cue_text(row: Sentence):
    return re.sub(r"\btwenty (one|two|three|four|five)\b", r"twenty-\1", row.text.lower().strip())


def detect_exam(rows: list[Sentence]):
    groups = {pair for _, pairs in SECTIONS for pair in pairs}
    for row in rows:
        preview = PREVIEW.match(cue_text(row))
        if preview and tuple(map(number, preview.groups())) in groups:
            return "CET-4"
    return None


def parse_exam(rows: list[Sentence], kind: str | None = "CET-4"):
    if (kind or detect_exam(rows)) != "CET-4":
        return None
    materials = defaultdict(list)
    questions = defaultdict(list)
    previous = 0
    for i, row in enumerate(rows):
        text = cue_text(row)
        preview = PREVIEW.match(text)
        if preview:
            # 预告和正文粘在一行时没有独立正文起点，不把下一句冒充开头。
            group = tuple(map(number, preview.groups()))
            # “you have just heard” 是正文之后的提问提示，即便下一行漏掉题号也不能当正文。
            if re.search(r"\bheard\b", text):
                continue
            if i + 1 < len(rows) and re.search(r"\b(?:hear|follows?|conversation|passage|report|news|news item)[.!?:]?$", text):
                body = rows[i + 1]
                if not re.match(r"^(?:questions?|section|directions|now (?:you will hear|listen)|listen to)\b", body.text, re.I):
                    materials[group].append(Cue(body, row.text, "预告时间粗略" if row.coarse else ""))
            continue
        match = QUESTION.match(text)
        if match and re.match(r"\s*(?:to|through|and|[-–])\b", text[match.end():]):
            continue
        if not match or not 1 <= (n := number(match[1])) <= 25:
            continue
        cue = Cue(row, row.text)
        if previous and n < previous:
            cue.warning = "题号逆序"
            questions[previous][-1].warning = "题号逆序"
        elif n > previous + 1:
            cue.warning = "前序缺号"
        previous = n
        questions[n].append(cue)

    sections = []
    for title, groups in SECTIONS:
        items = []
        for first, last in groups:
            item = location(f"材料 {first}–{last}", materials[first, last])
            item["questions"] = [location(f"Q{n}", questions[n]) for n in range(first, last + 1)]
            items.append(item)
        sections.append(dict(title=title, materials=items))
    return dict(kind="CET-4", sections=sections)
