from app.quotes import best_passages, quote_is_exact

SOURCE = "The council\u2019s  report said that\nemissions fell by 12.5 percent in 2024 \u2013 a new record low."


def test_exact_quote_passes_despite_whitespace_and_typography():
    assert quote_is_exact(
        "The council's report said that emissions fell by 12.5 percent in 2024 - a new record", SOURCE
    )


def test_altered_quotes_fail():
    assert not quote_is_exact("The council's report said that emissions rose by 12.5 percent in 2024", SOURCE)
    assert not quote_is_exact("The council's report said that emissions fell by 13.5 percent in 2024", SOURCE)


def test_short_or_empty_quotes_fail():
    assert not quote_is_exact("emissions fell by 12.5 percent", SOURCE)
    assert not quote_is_exact("", SOURCE)
    assert not quote_is_exact(". . . . . . . . . .", SOURCE)


def test_quote_must_start_and_end_on_whole_words():
    source = "The new engine is unable to run on any fuel sold in this country today."
    assert not quote_is_exact("able to run on any fuel sold in this country", source)
    assert not quote_is_exact("engine is unable to run on any fuel sold in this count", source)


def test_best_passages_finds_the_relevant_part():
    text = "filler words here. " * 400 + "Penguins huddle to stay warm in winter. " + "more filler. " * 400
    picked = best_passages(text, "How do penguins stay warm?", 1800)
    assert "Penguins huddle" in picked
    assert len(picked) < 2000
