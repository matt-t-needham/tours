"""The local city index behind the trip form's autocomplete and check."""
import pytest

import cities


def test_suggest_ranks_exact_names_then_population():
    got = cities.suggest("portland")
    assert got[:2] == ["Portland, OR", "Portland, ME"]
    assert all(c.startswith("Portland") for c in got)


def test_suggest_matches_prefixes_and_narrows_by_qualifier():
    assert "Boston, MA" in cities.suggest("bost")
    assert cities.suggest("portland, m")[0] == "Portland, ME"
    assert all(c.endswith(", TX") for c in cities.suggest("portland, tx"))
    assert cities.suggest("perth, wa, a")[0] == "Perth, WA, Australia"
    assert all(c.endswith("WA, Australia") for c in cities.suggest("perth, wa, a"))


def test_suggest_covers_canada_and_australia():
    assert cities.suggest("toronto")[0] == "Toronto, ON, Canada"
    assert cities.suggest("sydney")[:2] == ["Sydney, NSW, Australia", "Sydney, NS, Canada"]
    assert "Montreal, QC, Canada" in cities.suggest("montréal")


def test_suggest_reads_abbreviations():
    assert "Saint Paul, MN" in cities.suggest("St. Paul")
    assert "Saint Paul, MN" in cities.suggest("st paul")


def test_suggest_is_empty_for_nothing_or_nonsense():
    assert cities.suggest("") == []
    assert cities.suggest("   ") == []
    assert cities.suggest("qzxv") == []


def test_lookup_takes_a_label_or_a_region_code():
    assert cities.lookup("  boston ,  ma ").label == "Boston, MA"
    assert cities.lookup("new york, ny").state_iso == "US-NY"
    assert cities.lookup("Perth, WA, Australia").state_iso == "AU-WA"
    assert cities.lookup("toronto, on").state_iso == "CA-ON"
    assert cities.lookup("Cambridge, MA").label == "Cambridge, MA"


def test_lookup_refuses_ambiguous_places():
    with pytest.raises(cities.UnknownCity, match=r"places are called Portland — pick one"):
        cities.lookup("Portland")


def test_lookup_refuses_unknown_cities_and_wrong_regions():
    with pytest.raises(cities.UnknownCity, match="no city called 'Bostonn'"):
        cities.lookup("Bostonn, MA")
    with pytest.raises(cities.UnknownCity, match=r"no Boston there — try Boston, MA"):
        cities.lookup("Boston, ZZ")
    with pytest.raises(cities.UnknownCity, match="enter a city"):
        cities.lookup(" , ")
