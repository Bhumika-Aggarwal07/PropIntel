from analysis import calculate_dashboard_metrics, calculate_market_analytics
from comparison import build_comparison_rows
from matching import score_property


def _properties():
    return [
        {"property_id": 1, "locality": "Baner", "city": "Pune", "property_type": "Apartment", "bhk": 2,
         "carpet_area_sqft": 800, "price_inr": 8000000, "created_at": "2026-01-01"},
        {"property_id": 2, "locality": "Kothrud", "city": "Pune", "property_type": "Villa", "bhk": 3,
         "carpet_area_sqft": 1000, "price_inr": 12000000, "created_at": "2026-02-01"},
    ]


def test_dashboard_and_market_aggregates_are_dataset_derived():
    dashboard = calculate_dashboard_metrics(_properties())
    market = calculate_market_analytics(_properties())
    assert dashboard["property_count"] == 2
    assert dashboard["most_expensive_locality"] == "Kothrud"
    assert list(market["by_locality"].index)[0] == "Kothrud"


def test_match_exposes_satisfied_and_unmet_requirements():
    result = score_property(_properties()[0], {"locality": "Baner", "budget": 7500000, "bhk": 2})
    assert "Location" in result["satisfied"]
    assert "Budget (slightly above)" in result["unmet"]


def test_comparison_handles_missing_area_without_crashing():
    first, second = _properties()
    second["carpet_area_sqft"] = None
    rows = build_comparison_rows([first, second])
    assert rows[-1][-1] == "Not available"
