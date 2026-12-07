# PropIntel

PropIntel is a Python desktop application for residential real-estate operations and analysis. It is a practical B.Tech/portfolio project demonstrating Python, SQLite, Pandas, Tkinter, SQL filtering, embedded visualisation, deterministic matching, PDF reporting, and testing. It does not use machine learning or price prediction.

## Problem statement

Property data can be difficult to inspect when records are spread across large files. PropIntel stores the supplied residential property records in a local SQLite database and lets a user search, analyse a location, compare properties, and see transparent preference matches.

## Objectives

- Import and clean the two supplied training workbooks conservatively.
- Search practical property fields using safe parameterized SQL.
- Produce descriptive city/locality statistics using Pandas.
- Rank matching properties using explainable fixed rules.
- Compare selected properties without declaring a winner.

## Features

- Search & Filter: city, locality, property type, BHK, furnishing, parking, price, and carpet-area filters.
- Property details: a clean table of the selected property’s fields.
- Location analysis: counts, average/median/minimum/maximum price, carpet-area statistics, average price per square foot, and type/BHK distributions.
- Rule-based matching: a ranked score and an explanation for every result.
- Comparison: factual attributes side-by-side, including price and price-per-square-foot differences for the first two selections.
- Dataset management: retain the supplied workbook data and switch between separately stored CSV imports.
- CSV import/export: preview records, map common exact column aliases, validate required price/location data, and report rejected rows.
- Inventory management: add, edit, archive, and status-tag listings.
- Shortlists and PDF reports: keep client-ready property groups and export branded reports.
- Market charts: embedded Matplotlib views for locality prices, affordability, availability, BHK pricing, price distribution, and area/price relationships.

## Technology stack

- Python and Tkinter/ttk for the desktop interface
- SQLite for persistent storage
- Pandas and openpyxl for workbook/CSV input and descriptive analysis
- Matplotlib for embedded desktop charts and ReportLab for PDF reports
- pytest for automated tests

## Dataset and cleaning

Only these source files are used:

- `data/raw/train_part1.xlsx`
- `data/raw/train_part2.xlsx`

The importer checks the expected 24 columns, combines both files, trims text whitespace, and normalizes the case of RERA yes/no values. It preserves genuine missing data rather than inventing locations or IDs. Rows are rejected only when a fundamental rule fails: non-positive price/area/total floors, negative floor/amenities, floor above total floors, or an invalid carpet/built-up/super-built-up area order.

Both files reuse the same source `ListingID` values. Therefore `source_listing_id` is retained as source information, but SQLite creates a separate auto-incremented `property_id` as the primary key. Re-importing the default workbooks refreshes only the Default Dataset and never deletes user-imported CSV datasets.

## Database design

The core `properties` table remains the source of listing truth. A small `datasets` table lets the supplied default data and each imported CSV coexist; properties carry a `dataset_id`. The enhancement also adds listing status, archive/timestamps, plus `shortlists` and `shortlist_properties`. Schema creation and safe compatibility checks run through `database.py`; `sql/001_dataset_enhancement.sql` documents the migration objects.

## Matching methodology

Matching is deterministic, not AI. The weights are defined in `matching.py`:

| Criterion | Weight |
| --- | ---: |
| City or locality | 30% |
| Budget | 25% |
| Property type | 15% |
| Minimum carpet area | 15% |
| BHK | 10% |
| Minimum bathrooms | 5% |

Only entered preferences participate in the score. Exact matches receive full points; a price up to 10% above budget and a BHK differing by one receive half points. A smaller carpet area receives proportional area points. Furnishing is shown in the explanation as a display preference but has no weight because the main six weights already total 100%. Each result uses these same rules to generate its explanation.

## Project structure

```text
PropIntel/
├── main.py                 # starts the Tkinter application
├── config.py               # SQLite database-path configuration
├── database.py             # parameterized SQL access
├── data_import.py          # Default Excel + mapped CSV import/validation
├── analysis.py             # Pandas descriptive statistics
├── matching.py             # explainable scoring rules
├── comparison.py           # comparison helpers
├── reports.py              # branded PDF generation
├── gui.py                  # application screens
├── sql/propintel_schema.sql
├── data/raw/               # supplied train workbooks
└── tests/
```

## Installation and SQLite setup

1. Install Python 3.10+.
2. From the project folder, install packages:

   ```powershell
   pip install -r requirements.txt
   ```

3. Optionally set a custom SQLite database path:

   ```powershell
   $env:PROPINTEL_DB_PATH = "C:\Users\YourName\Documents\propintel.db"
   ```

   The default database file is `data\propintel.db`.

4. Import the supplied data. This creates the schema and refreshes only the separate **Default Dataset**:

   ```powershell
   python data_import.py
   ```

5. Start the desktop application:

   ```powershell
   python main.py
   ```

## Application workflow

Start the application and use **Data Management** to load the default workbooks or import a CSV. The CSV importer supports exact common aliases such as `Cost`/`Amount`/`Price`, `City`/`Locality`/`Location`, `Bedrooms`/`Configuration`/`BHK`, and `Size`/`Area`/`Carpet Area`. It will not fuzzy-match ambiguous headers. Select a dataset there before exploring, analysing, matching, comparing, managing listings, saving shortlists, or exporting reports.

## Tests

Run the non-database unit tests with:

```powershell
python -m pytest -q
```

## Limitations

- Statistics depend entirely on the supplied dataset and may contain missing source values.
- The matching score is a simple preference aid, not professional real-estate advice.
- Source ListingIDs are not globally unique between the two supplied files; PropIntel uses its internal `property_id` as the identifier.
- The application uses a local SQLite database file and has no database-server dependency.

## Future scope

Possible future work includes larger and newer datasets, additional cities, improved identification of repeated source listings, an optional visualization module, more advanced recommendation methods, ML price prediction, and a web or mobile version. These are deliberately not implemented in this academic version.
