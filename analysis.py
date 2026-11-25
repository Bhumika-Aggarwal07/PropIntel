"""Pandas-based descriptive analysis for a selected location."""

import pandas as pd


def calculate_location_analysis(properties):
    """Calculate location statistics from database rows without hardcoded values."""
    frame = pd.DataFrame(properties)
    if frame.empty:
        return None
    price = pd.to_numeric(frame["price_inr"], errors="coerce")
    carpet = pd.to_numeric(frame["carpet_area_sqft"], errors="coerce")
    valid_carpet = carpet.gt(0)
    price_per_sqft = price[valid_carpet] / carpet[valid_carpet]
    return {
        "property_count": int(len(frame)),
        "average_price": float(price.mean()),
        "median_price": float(price.median()),
        "minimum_price": float(price.min()),
        "maximum_price": float(price.max()),
        "average_carpet_area": float(carpet.mean()),
        "median_carpet_area": float(carpet.median()),
        "average_price_per_sqft": float(price_per_sqft.mean()) if not price_per_sqft.empty else None,
        "property_type_distribution": frame["property_type"].fillna("Unknown").value_counts().to_dict(),
        "bhk_distribution": frame["bhk"].fillna("Unknown").value_counts().to_dict(),
    }


def format_currency(value):
    return "Not available" if value is None or pd.isna(value) else f"₹{value:,.0f}"


def calculate_dashboard_metrics(properties):
    """Return resilient dataset-wide metrics for the landing screen."""
    result = calculate_location_analysis(properties)
    if not result:
        return None
    frame = pd.DataFrame(properties)
    price = pd.to_numeric(frame["price_inr"], errors="coerce")
    locality_frame = frame.assign(_price=price).dropna(subset=["_price", "city", "locality"])
    city_locality_prices = locality_frame.groupby(["city", "locality"])["_price"].mean()
    top_by_city = city_locality_prices.groupby(level="city").idxmax() if not city_locality_prices.empty else {}
    top_localities_by_city = {
        city: {"locality": key[1], "average_price": float(city_locality_prices.loc[key])}
        for city, key in (top_by_city.items() if hasattr(top_by_city, "items") else [])
    }
    return {
        **result,
        "most_expensive_locality": city_locality_prices.idxmax()[1] if not city_locality_prices.empty else None,
        "most_expensive_locality_city": city_locality_prices.idxmax()[0] if not city_locality_prices.empty else None,
        "most_expensive_locality_average": float(city_locality_prices.max()) if not city_locality_prices.empty else None,
        "top_localities_by_city": top_localities_by_city,
        "recent_properties": sorted(properties, key=lambda item: str(item.get("created_at") or ""), reverse=True)[:6],
    }


def calculate_market_analytics(properties):
    """Aggregates used by the chart view; invalid/missing values are excluded."""
    frame = pd.DataFrame(properties)
    if frame.empty:
        return None
    frame["price_inr"] = pd.to_numeric(frame.get("price_inr"), errors="coerce")
    frame["carpet_area_sqft"] = pd.to_numeric(frame.get("carpet_area_sqft"), errors="coerce")
    usable = frame.dropna(subset=["price_inr"]).copy()
    usable["price_per_sqft"] = usable["price_inr"] / usable["carpet_area_sqft"].where(usable["carpet_area_sqft"].gt(0))
    by_locality = usable.groupby("locality", dropna=True).agg(
        average_price=("price_inr", "mean"), median_price=("price_inr", "median"),
        availability=("price_inr", "size"), average_ppsf=("price_per_sqft", "mean"),
    ).dropna(how="all")
    return {
        "frame": usable,
        "by_locality": by_locality.sort_values("average_price", ascending=False),
        "affordable_localities": by_locality.sort_values("average_price").head(10),
        "property_type_distribution": usable["property_type"].fillna("Unknown").value_counts(),
        "bhk_prices": usable.groupby("bhk", dropna=True)["price_inr"].median().sort_index(),
    }
