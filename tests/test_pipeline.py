import pytest

from extract import _parse_pub_date
from transform import transform_articles, transform_authors, transform_keywords


def record(pmid="1", **overrides):
    base = {
        "pmid": pmid,
        "title": "  A title ",
        "abstract": "Text",
        "journal": "nature medicine",
        "pub_date": "2024-06-15",
        "doi": None,
        "authors": [],
        "keywords": [],
    }
    return {**base, **overrides}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ({"Year": "2024", "Month": "Jun", "Day": "5"}, "2024-06-05"),
        ({"Year": "2024", "Month": "6"}, "2024-06-01"),
        ({"Year": "2024"}, "2024-01-01"),
        ({"MedlineDate": "2024 Jan-Feb"}, "2024-01-01"),
        ({"MedlineDate": "Winter 2024"}, "2024-01-01"),
        ({"MedlineDate": "Winter"}, None),
        ({}, None),
    ],
)
def test_parse_pub_date(raw, expected):
    assert _parse_pub_date(raw) == expected


def test_articles_are_deduplicated_and_cleaned():
    df = transform_articles([record(), record(), record("2", abstract=None)])
    assert df["pmid"].tolist() == ["1", "2"]
    assert df["title"].iloc[0] == "A title"
    assert df["journal"].iloc[0] == "Nature Medicine"
    assert df["abstract"].iloc[1] == "No abstract available"


def test_unreadable_date_becomes_null():
    df = transform_articles([record(pub_date="not a date"), record("2")])
    assert df["pub_date"].isna().tolist() == [True, False]


def test_authors_are_deduplicated_per_article():
    author = {"first_name": "ana", "last_name": "lopez", "affiliation": ""}
    raw = [record(authors=[author, author]), record("2", authors=[author])]
    df = transform_authors(raw, {"1", "2"})
    assert df["pmid"].tolist() == ["1", "2"]
    assert df["last_name"].iloc[0] == "Lopez"
    assert df["affiliation"].iloc[0] == "Unknown"


def test_children_of_dropped_articles_are_skipped():
    raw = [record(keywords=["AI", " ai "]), record("2", keywords=["mri"])]
    df = transform_keywords(raw, {"1"})
    assert df["keyword"].tolist() == ["ai"]


def test_no_authors_or_keywords_is_not_an_error():
    assert transform_authors([record()], {"1"}).empty
    assert transform_keywords([record()], {"1"}).empty
