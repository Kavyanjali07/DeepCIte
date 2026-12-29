"""Deterministic quote checking. No model decides whether a quote is real."""

import re

MIN_QUOTE_WORDS = 8

_TYPOGRAPHY = str.maketrans(
    {
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
        "\u00a0": " ", "\u200b": None, "\u00ad": None,
    }
)  # fmt: skip


def normalise(text: str) -> str:
    """Flatten whitespace and typographic marks only. Words, case and numbers stay as they are."""
    return re.sub(r"\s+", " ", text.translate(_TYPOGRAPHY)).strip()


def quote_is_exact(quote: str, source_text: str) -> bool:
    """True if the quote is long enough and appears word for word in the source."""
    needle = normalise(quote)
    if len(re.findall(r"\w+(?:['.,-]\w+)*", needle)) < MIN_QUOTE_WORDS:
        return False
    # Word boundaries stop "is able to" from matching inside "is unable to".
    return re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", normalise(source_text)) is not None


_STOPWORDS = set(
    "a an and are as at be by can do does for from has have how in is it its of on or that the "
    "this to was were what when where which who why will with".split()
)


def best_passages(text: str, question: str, max_chars: int) -> str:
    """Pick the passages that share most words with the question, in their original order."""
    text = text.strip()
    if len(text) <= max_chars:
        return text
    terms = set(re.findall(r"\w+", question.lower())) - _STOPWORDS
    passages = [text[i : i + 600] for i in range(0, len(text), 600)]

    def relevance(index: int) -> tuple[int, int]:
        words = set(re.findall(r"\w+", passages[index].lower()))
        return (-len(terms & words), index)

    keep = sorted(sorted(range(len(passages)), key=relevance)[: max(1, max_chars // 600)])
    chunks: list[str] = []
    for position, index in enumerate(keep):
        joined = position > 0 and keep[position - 1] == index - 1
        chunks.append(passages[index] if position == 0 or joined else f"\n[...]\n{passages[index]}")
    return "".join(chunks)
