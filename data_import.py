"""Default workbook import and deliberately simple CSV standardisation."""

import argparse
from pathlib import Path

import pandas as pd

EXPECTED_COLUMNS = [
    "ListingID", "City", "Locality", "PropertyType", "BHK", "Bathrooms", "Balconies",
    "Furnishing", "SuperBuiltUpArea_sqft", "BuiltUpArea_sqft", "CarpetArea_sqft", "Floor",
    "TotalFloors", "Parking", "BuildingType", "YearBuilt", "AgeYears", "Facing",
    "AmenitiesCount", "IsRERARegistered", "RERAID", "Latitude", "Longitude", "Price_INR",
]
DB_COLUMNS = [
    "source_listing_id", "city", "locality", "property_type", "bhk", "bathrooms", "balconies",
    "furnishing", "super_built_up_area_sqft", "built_up_area_sqft", "carpet_area_sqft", "floor",
    "total_floors", "parking", "building_type", "year_built", "age_years", "facing",
    "amenities_count", "is_rera_registered", "rera_id", "latitude", "longitude", "price_inr",
]
RENAME_COLUMNS = dict(zip(EXPECTED_COLUMNS, DB_COLUMNS))
REQUIRED_POSITIVE = ["Price_INR", "SuperBuiltUpArea_sqft", "BuiltUpArea_sqft", "CarpetArea_sqft", "TotalFloors"]

# Exact normalized aliases only: intentionally no fuzzy matching or guessing.
COLUMN_ALIASES = {
    "source_listing_id": {"listingid", "listing_id", "id", "propertyid", "property_id", "listingno"},
    "price_inr": {"price", "cost", "amount", "price_inr", "sellingprice", "saleprice"},
    "city": {"city", "town"},
    "locality": {"locality", "location", "area", "neighborhood", "neighbourhood"},
    "property_type": {"propertytype", "property_type", "type", "category"},
    "bhk": {"bhk", "bedrooms", "configuration", "bedroom"},
    "carpet_area_sqft": {"area", "size", "carpetarea", "carpet_area", "carpetareasqft", "area_sqft", "sqft"},
    "built_up_area_sqft": {"builtuparea", "built_up_area", "builtupareasqft"},
    "super_built_up_area_sqft": {"superbuiltuparea", "super_built_up_area", "superbuiltupareasqft"},
    "bathrooms": {"bathrooms", "bathroom", "baths"},
    "balconies": {"balconies", "balcony"},
    "furnishing": {"furnishing", "furnished", "furnishingstatus"},
    "parking": {"parking", "parkingavailability"},
    "building_type": {"buildingtype", "building_type"},
    "floor": {"floor", "floornumber"},
    "total_floors": {"totalfloors", "total_floors", "floors"},
    "year_built": {"yearbuilt", "year_built"}, "age_years": {"age", "ageyears", "age_years"},
    "facing": {"facing", "direction"}, "amenities_count": {"amenities", "amenitiescount"},
    "is_rera_registered": {"isrera", "isreraregistered", "rera_registered", "rera"},
    "rera_id": {"reraid", "rera_id"}, "latitude": {"latitude", "lat"}, "longitude": {"longitude", "lng", "lon"},
    "listing_status": {"status", "listingstatus", "listing_status"},
}
NUMERIC_COLUMNS = {"price_inr", "bhk", "bathrooms", "balconies", "carpet_area_sqft", "built_up_area_sqft",
                   "super_built_up_area_sqft", "floor", "total_floors", "year_built", "age_years",
                   "amenities_count", "latitude", "longitude"}
VALID_STATUSES = {"Available", "Under Offer", "Sold", "Rented"}


def validate_expected_columns(frame):
    missing = sorted(set(EXPECTED_COLUMNS) - set(frame.columns))
    if missing:
        raise ValueError("Workbook is missing expected columns: " + ", ".join(missing))


def validate_numeric_rows(frame):
    valid = pd.Series(True, index=frame.index)
    for column in REQUIRED_POSITIVE:
        valid &= pd.to_numeric(frame[column], errors="coerce").gt(0)
    valid &= pd.to_numeric(frame["Floor"], errors="coerce").ge(0)
    valid &= pd.to_numeric(frame["AmenitiesCount"], errors="coerce").ge(0)
    valid &= pd.to_numeric(frame["Floor"], errors="coerce").le(pd.to_numeric(frame["TotalFloors"], errors="coerce"))
    valid &= pd.to_numeric(frame["CarpetArea_sqft"], errors="coerce").le(pd.to_numeric(frame["BuiltUpArea_sqft"], errors="coerce"))
    valid &= pd.to_numeric(frame["BuiltUpArea_sqft"], errors="coerce").le(pd.to_numeric(frame["SuperBuiltUpArea_sqft"], errors="coerce"))
    return frame.loc[valid].copy(), frame.loc[~valid].copy()


def clean_properties(frame):
    cleaned = frame.copy()
    for column in cleaned.select_dtypes(include=["object", "string"]).columns:
        cleaned[column] = cleaned[column].map(lambda value: value.strip() if isinstance(value, str) else value)
    cleaned["IsRERARegistered"] = cleaned["IsRERARegistered"].map(lambda value: value.title() if isinstance(value, str) else value)
    return cleaned


def load_source_data(raw_directory=None):
    raw_directory = Path(raw_directory or Path(__file__).parent / "data" / "raw")
    frames = []
    for file_path in (raw_directory / "train_part1.xlsx", raw_directory / "train_part2.xlsx"):
        if not file_path.exists():
            raise FileNotFoundError(f"Required source file was not found: {file_path}")
        frame = pd.read_excel(file_path)
        validate_expected_columns(frame)
        frames.append(frame)
    valid, rejected = validate_numeric_rows(clean_properties(pd.concat(frames, ignore_index=True)))
    return valid, rejected


def dataframe_to_records(frame):
    database_frame = frame.rename(columns=RENAME_COLUMNS)[DB_COLUMNS].copy().astype(object)
    database_frame["listing_status"] = "Available"
    database_frame = database_frame.where(pd.notna(database_frame), None)
    return [tuple(value.item() if hasattr(value, "item") else value for value in row)
            for row in database_frame.itertuples(index=False, name=None)]


def _normalized_header(header):
    return "".join(char for char in str(header).strip().casefold() if char.isalnum() or char == "_")


def map_csv_columns(columns):
    """Return only unambiguous exact alias matches, plus unknown input columns."""
    mapping, used, unknown = {}, set(), []
    for original in columns:
        normalized = _normalized_header(original)
        matches = [canonical for canonical, aliases in COLUMN_ALIASES.items() if normalized in aliases]
        if len(matches) == 1 and matches[0] not in used:
            mapping[matches[0]] = original
            used.add(matches[0])
        else:
            unknown.append(original)
    return mapping, unknown


def _read_csv(path):
    try:
        return pd.read_csv(path)
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="latin-1")


def prepare_csv_import(path):
    """Map, validate and preview a CSV without writing to the database."""
    raw = _read_csv(path)
    mapping, unknown = map_csv_columns(raw.columns)
    missing = []
    if "price_inr" not in mapping:
        missing.append("price (Price, Cost or Amount)")
    if not ({"city", "locality"} & set(mapping)):
        missing.append("location (City, Locality or Location)")
    if missing:
        raise ValueError("Mandatory column not identified: " + "; ".join(missing) + ".")

    standard = pd.DataFrame(index=raw.index)
    for canonical in DB_COLUMNS + ["listing_status"]:
        if canonical in mapping:
            standard[canonical] = raw[mapping[canonical]]
        else:
            standard[canonical] = None
    for column in standard.select_dtypes(include=["object", "string"]).columns:
        standard[column] = standard[column].map(lambda value: value.strip() if isinstance(value, str) else value)
    for column in NUMERIC_COLUMNS:
        standard[column] = pd.to_numeric(standard[column], errors="coerce")
    standard["source_listing_id"] = standard["source_listing_id"].fillna("").astype(str).str.strip()
    standard.loc[standard["source_listing_id"].eq(""), "source_listing_id"] = [f"CSV-{index + 1}" for index in standard.index[standard["source_listing_id"].eq("")]]
    standard["listing_status"] = standard["listing_status"].fillna("Available").replace("", "Available").astype(str).str.title()
    standard.loc[~standard["listing_status"].isin(VALID_STATUSES), "listing_status"] = "Available"

    reasons = pd.Series("", index=standard.index, dtype="object")
    reasons.loc[standard["price_inr"].isna() | standard["price_inr"].le(0)] = "Price must be a positive number"
    no_location = standard["city"].isna() & standard["locality"].isna()
    reasons.loc[no_location & reasons.eq("")] = "City or locality is required"
    for column in ("carpet_area_sqft", "built_up_area_sqft", "super_built_up_area_sqft"):
        invalid = standard[column].notna() & standard[column].le(0)
        reasons.loc[invalid & reasons.eq("")] = f"{column} must be positive when supplied"
    duplicate = standard.duplicated(subset=["source_listing_id"], keep="first")
    reasons.loc[duplicate & reasons.eq("")] = "Duplicate listing identifier in CSV"
    valid = standard.loc[reasons.eq("")].copy()
    rejected = raw.loc[~reasons.eq("")].copy()
    rejected["rejection_reason"] = reasons.loc[~reasons.eq("")]
    report = {"total": len(raw), "accepted": len(valid), "rejected": len(rejected), "mapping": mapping,
              "unknown_columns": unknown, "missing_values": {key: int(value) for key, value in valid.isna().sum().items() if value}}
    return valid, rejected, report


def records_from_standardized(frame):
    frame = frame[DB_COLUMNS + ["listing_status"]].where(pd.notna(frame), None)
    return [dict(zip(DB_COLUMNS + ["listing_status"], row)) for row in frame.itertuples(index=False, name=None)]


def import_data(raw_directory=None):
    valid, rejected = load_source_data(raw_directory)
    from database import PropertyDatabase
    database = PropertyDatabase()
    database.initialise_schema()
    default = database.get_default_dataset() or {"dataset_id": database.create_dataset("Default Dataset", "default")}
    database.replace_properties(dataframe_to_records(valid), default["dataset_id"])
    return len(valid), len(rejected)


def main():
    parser = argparse.ArgumentParser(description="Import PropIntel's supplied workbooks into SQLite.")
    parser.add_argument("--data-dir", help="Directory containing the two train workbooks")
    args = parser.parse_args()
    imported, rejected = import_data(args.data_dir)
    print(f"Imported {imported} properties. Rejected {rejected} invalid rows.")


if __name__ == "__main__":
    main()
