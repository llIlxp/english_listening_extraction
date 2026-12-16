"""从 split_sentences 进入。只使用统一片段和词时间，不依赖识别引擎。"""
import re

from .asr.base import Segment, TimeRange


class Sentence(TimeRange):
    text: str
    coarse: bool = False


def split_sentences(segment: Segment) -> list[Sentence]:
    words = segment.words
    # 片段是增量发布的边界。缺词或时间倒退时保留整段，避免丢字或按字数猜时间。
    fallback = [Sentence(start=segment.start, end=segment.end, text=segment.text, coarse=True)]
    if not words or "".join(w.text for w in words).split() != segment.text.split():
        return fallback
    result = []
    first = 0
    for i, word in enumerate(words):
        if i and word.start < words[i - 1].end:
            return fallback
        token = word.text.strip().rstrip('"”’')
        abbreviation = re.fullmatch(r"(?:Mr|Mrs|Ms|Dr|Prof|St|[A-Z]|(?:[A-Za-z]\.)+[A-Za-z])\.", token)
        if i < len(words) - 1 and (abbreviation or not token.endswith((".", "?", "!"))):
            continue
        start = words[first].start
        if word.end <= start:
            return fallback
        text = "".join(w.text for w in words[first:i + 1]).strip()
        result.append(Sentence(start=start, end=word.end, text=text))
        first = i + 1
    return result
