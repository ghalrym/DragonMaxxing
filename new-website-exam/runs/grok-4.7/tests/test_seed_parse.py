from pathlib import Path

from app.articles import slugify
from app.seed import parse_article


def test_slugify_strips_punctuation():
    assert slugify("Lantern Walk Returns!") == "lantern-walk-returns"


def test_parse_premium_seed_article():
    path = Path("seed_data/02_mill_creek_water_investigation.md")
    parsed = parse_article(path)
    assert parsed["author"] == "Devon Ortiz"
    assert parsed["category_name"] == "Investigative Report"
    assert parsed["premium"] is True
    assert parsed["image_src"] == "images/mill_creek.jpg"
    assert "Mill Creek" in parsed["body"]
