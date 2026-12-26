from app.articles import excerpt_from_body


def test_excerpt_keeps_hyphenated_words():
    text = "The full **4.6-mile Maple Hollow Loop** is officially clear of winter windfall."
    excerpt = excerpt_from_body(text)
    assert "4.6-mile" in excerpt
    assert "Maple Hollow Loop" in excerpt
