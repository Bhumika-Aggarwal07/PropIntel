import pandas as pd
import pytest

from data_import import map_csv_columns, prepare_csv_import


def test_exact_alias_mapping_recognises_common_real_estate_headers():
    mapping, unknown = map_csv_columns(["Cost", "Location", "Bedrooms", "Size", "Property Type"])
    assert mapping == {
        "price_inr": "Cost", "locality": "Location", "bhk": "Bedrooms",
        "carpet_area_sqft": "Size", "property_type": "Property Type",
    }
    assert unknown == []


def test_csv_preview_rejects_invalid_price_and_duplicate_identifier(tmp_path):
    path = tmp_path / "listings.csv"
    pd.DataFrame([
        {"Listing ID": "A1", "Cost": 5000000, "City": "Pune", "Size": 700},
        {"Listing ID": "A1", "Cost": 7000000, "City": "Pune", "Size": 900},
        {"Listing ID": "A3", "Cost": 0, "City": "Pune", "Size": 500},
    ]).to_csv(path, index=False)
    valid, rejected, report = prepare_csv_import(path)
    assert len(valid) == 1
    assert len(rejected) == 2
    assert report["accepted"] == 1
    assert set(rejected["rejection_reason"]) == {"Duplicate listing identifier in CSV", "Price must be a positive number"}


def test_csv_requires_price_and_location_columns(tmp_path):
    path = tmp_path / "bad.csv"
    pd.DataFrame([{"Bedrooms": 2}]).to_csv(path, index=False)
    with pytest.raises(ValueError, match="Mandatory column"):
        prepare_csv_import(path)
