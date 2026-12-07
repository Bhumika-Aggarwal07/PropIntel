"""Small, parameterised SQLite data layer for PropIntel.

The application intentionally keeps one data-access class: it is easier to
follow than a repository framework while still keeping SQL out of the UI.
"""

import sqlite3
from pathlib import Path

from config import DB_PATH


PROPERTY_COLUMNS = [
    "source_listing_id", "city", "locality", "property_type", "bhk", "bathrooms",
    "balconies", "furnishing", "super_built_up_area_sqft", "built_up_area_sqft",
    "carpet_area_sqft", "floor", "total_floors", "parking", "building_type",
    "year_built", "age_years", "facing", "amenities_count", "is_rera_registered",
    "rera_id", "latitude", "longitude", "price_inr", "listing_status",
]
EDITABLE_COLUMNS = set(PROPERTY_COLUMNS) - {"source_listing_id"}
VALID_STATUSES = ("Available", "Under Offer", "Sold", "Rented")


def _record_values(record):
    if isinstance(record, dict):
        return [record.get(column) for column in PROPERTY_COLUMNS]
    return list(record)


class DatabaseError(Exception):
    """A user-friendly wrapper around database failures."""


class PropertyDatabase:
    def connect(self, include_database=True):
        del include_database
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        try:
            connection = sqlite3.connect(str(DB_PATH), timeout=10)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            return connection
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not open SQLite database: {exc}") from exc

    def initialise_schema(self):
        """Create a new schema or make an older install compatible."""
        schema_path = Path(__file__).parent / "sql" / "propintel_schema.sql"
        connection = self.connect()
        try:
            cursor = connection.cursor()
            cursor.executescript(schema_path.read_text(encoding="utf-8"))
            self._upgrade_existing_schema(cursor)
            connection.commit()
        except sqlite3.Error as exc:
            connection.rollback()
            raise DatabaseError(f"Could not create or update the database schema: {exc}") from exc
        finally:
            connection.close()

    def _upgrade_existing_schema(self, cursor):
        """Idempotent upgrades for databases created by an earlier version."""
        cursor.execute("PRAGMA table_info(properties)")
        existing = {row["name"] for row in cursor.fetchall()}
        additions = {
            "dataset_id": "INTEGER",
            "listing_status": "TEXT NOT NULL DEFAULT 'Available'",
            "is_archived": "INTEGER NOT NULL DEFAULT 0",
            "created_at": "TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP",
            "updated_at": "TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP",
        }
        for name, definition in additions.items():
            if name not in existing:
                cursor.execute(f"ALTER TABLE properties ADD COLUMN {name} {definition}")
        cursor.execute("SELECT dataset_id FROM datasets WHERE source_type = ? LIMIT 1", ("default",))
        row = cursor.fetchone()
        if row:
            default_id = row[0]
        else:
            cursor.execute(
                "INSERT INTO datasets (name, source_type) VALUES (?, ?)",
                ("Default Dataset", "default"),
            )
            default_id = cursor.lastrowid
        cursor.execute("UPDATE properties SET dataset_id = ? WHERE dataset_id IS NULL", (default_id,))

    def _fetch_all(self, query, values=()):
        connection = self.connect()
        try:
            cursor = connection.cursor()
            cursor.execute(query, values)
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Database query failed: {exc}") from exc
        finally:
            connection.close()

    def _execute(self, query, values=(), many=False):
        connection = self.connect()
        try:
            cursor = connection.cursor()
            if many:
                cursor.executemany(query, values)
            else:
                cursor.execute(query, values)
            connection.commit()
            return cursor.lastrowid
        except sqlite3.Error as exc:
            connection.rollback()
            raise DatabaseError(f"Database update failed: {exc}") from exc
        finally:
            connection.close()

    # Dataset operations -------------------------------------------------
    def list_datasets(self):
        return self._fetch_all(
            "SELECT d.*, COUNT(p.property_id) AS property_count FROM datasets d "
            "LEFT JOIN properties p ON p.dataset_id = d.dataset_id "
            "GROUP BY d.dataset_id ORDER BY d.source_type DESC, d.imported_at DESC"
        )

    def get_default_dataset(self):
        rows = self._fetch_all("SELECT * FROM datasets WHERE source_type = 'default' LIMIT 1")
        return rows[0] if rows else None

    def create_dataset(self, name, source_type, source_file=None, accepted=0, rejected=0):
        if not name or not name.strip():
            raise ValueError("Dataset name is required.")
        return self._execute(
            "INSERT INTO datasets (name, source_type, source_file, accepted_records, rejected_records) "
            "VALUES (?, ?, ?, ?, ?)",
            (name.strip(), source_type, source_file, accepted, rejected),
        )

    # Property operations ------------------------------------------------
    def search_properties(self, filters=None, dataset_id=None, include_archived=False,
                          sort_by="price_asc", limit=None):
        filters = filters or {}
        clauses, values = [], []
        mapping = {"city": "city", "locality": "locality", "property_type": "property_type",
                   "bhk": "bhk", "furnishing": "furnishing", "parking": "parking",
                   "building_type": "building_type", "listing_status": "listing_status"}
        for name, column in mapping.items():
            value = filters.get(name)
            if value not in (None, "", "All"):
                clauses.append(f"{column} = ?")
                values.append(value)
        for name, clause in {
            "min_price": "price_inr >= ?", "max_price": "price_inr <= ?",
            "min_area": "carpet_area_sqft >= ?", "max_area": "carpet_area_sqft <= ?",
            "min_bathrooms": "bathrooms >= ?",
        }.items():
            value = filters.get(name)
            if value not in (None, ""):
                clauses.append(clause)
                values.append(value)
        if dataset_id is not None:
            clauses.append("dataset_id = ?")
            values.append(dataset_id)
        if not include_archived:
            clauses.append("is_archived = FALSE")
        order = {
            "price_asc": "price_inr ASC", "price_desc": "price_inr DESC",
            "area_desc": "carpet_area_sqft DESC", "area_asc": "carpet_area_sqft ASC",
            "newest": "created_at DESC", "location": "city ASC, locality ASC",
        }.get(sort_by, "price_inr ASC")
        query = "SELECT * FROM properties" + (" WHERE " + " AND ".join(clauses) if clauses else "")
        query += " ORDER BY " + order
        if limit:
            query += " LIMIT ?"
            values.append(int(limit))
        return self._fetch_all(query, values)

    def get_property(self, property_id):
        rows = self._fetch_all("SELECT * FROM properties WHERE property_id = ?", (property_id,))
        return rows[0] if rows else None

    def get_properties(self, property_ids):
        if not property_ids:
            return []
        placeholders = ", ".join(["?"] * len(property_ids))
        rows = self._fetch_all(f"SELECT * FROM properties WHERE property_id IN ({placeholders})", property_ids)
        by_id = {str(item["property_id"]): item for item in rows}
        return [by_id[str(property_id)] for property_id in property_ids if str(property_id) in by_id]

    def distinct_values(self, column, city=None, dataset_id=None):
        allowed = {"city", "locality", "property_type", "bhk", "furnishing", "parking", "building_type", "listing_status"}
        if column not in allowed:
            raise ValueError("Unsupported filter column")
        clauses, values = [f"{column} IS NOT NULL", "is_archived = FALSE"], []
        if city and column == "locality":
            clauses.append("city = ?")
            values.append(city)
        if dataset_id is not None:
            clauses.append("dataset_id = ?")
            values.append(dataset_id)
        rows = self._fetch_all(
            f"SELECT DISTINCT {column} FROM properties WHERE {' AND '.join(clauses)} ORDER BY {column}", values
        )
        return [row[column] for row in rows]

    def insert_properties(self, records, dataset_id):
        if not records:
            return
        columns = ["dataset_id"] + PROPERTY_COLUMNS
        placeholders = ", ".join(["?"] * len(columns))
        values = [tuple([dataset_id] + _record_values(record)) for record in records]
        self._execute(f"INSERT INTO properties ({', '.join(columns)}) VALUES ({placeholders})", values, many=True)

    def replace_properties(self, records, dataset_id=None):
        """Replace only a dataset, never all datasets."""
        if dataset_id is None:
            default = self.get_default_dataset()
            dataset_id = default["dataset_id"] if default else self.create_dataset("Default Dataset", "default")
        connection = self.connect()
        try:
            cursor = connection.cursor()
            cursor.execute("DELETE FROM properties WHERE dataset_id = ?", (dataset_id,))
            columns = ["dataset_id"] + PROPERTY_COLUMNS
            placeholders = ", ".join(["?"] * len(columns))
            values = [tuple([dataset_id] + _record_values(record)) for record in records]
            cursor.executemany(f"INSERT INTO properties ({', '.join(columns)}) VALUES ({placeholders})", values)
            cursor.execute("UPDATE datasets SET accepted_records = ? WHERE dataset_id = ?", (len(records), dataset_id))
            connection.commit()
        except sqlite3.Error as exc:
            connection.rollback()
            raise DatabaseError(f"Could not import properties: {exc}") from exc
        finally:
            connection.close()

    def add_property(self, values, dataset_id):
        record = self._validate_property_values(values)
        columns = ["dataset_id"] + PROPERTY_COLUMNS
        return self._execute(
            f"INSERT INTO properties ({', '.join(columns)}) VALUES ({', '.join(['?'] * len(columns))})",
            [dataset_id] + [record.get(column) for column in PROPERTY_COLUMNS],
        )

    def update_property(self, property_id, values):
        record = self._validate_property_values(values, partial=True)
        if not record:
            return
        assignments = ", ".join(f"{column} = ?" for column in record)
        self._execute(f"UPDATE properties SET {assignments} WHERE property_id = ?", list(record.values()) + [property_id])

    def archive_property(self, property_id, archived=True):
        self._execute("UPDATE properties SET is_archived = ? WHERE property_id = ?", (archived, property_id))

    def _validate_property_values(self, values, partial=False):
        record = {key: value for key, value in values.items() if key in EDITABLE_COLUMNS}
        if not partial and record.get("price_inr") in (None, ""):
            raise ValueError("Price is required.")
        if "price_inr" in record:
            try:
                if float(record["price_inr"]) <= 0:
                    raise ValueError
                record["price_inr"] = float(record["price_inr"])
            except (TypeError, ValueError) as exc:
                raise ValueError("Price must be a positive number.") from exc
        if record.get("listing_status") and record["listing_status"] not in VALID_STATUSES:
            raise ValueError("Select a valid listing status.")
        return record

    # Shortlists ---------------------------------------------------------
    def list_shortlists(self):
        return self._fetch_all(
            "SELECT s.*, COUNT(sp.property_id) AS property_count FROM shortlists s "
            "LEFT JOIN shortlist_properties sp ON sp.shortlist_id = s.shortlist_id "
            "GROUP BY s.shortlist_id ORDER BY s.created_at DESC"
        )

    def create_shortlist(self, name, notes=""):
        if not name or not name.strip():
            raise ValueError("Shortlist name is required.")
        return self._execute("INSERT INTO shortlists (name, notes) VALUES (?, ?)", (name.strip(), notes.strip() or None))

    def add_to_shortlist(self, shortlist_id, property_id):
        self._execute("INSERT OR IGNORE INTO shortlist_properties (shortlist_id, property_id) VALUES (?, ?)", (shortlist_id, property_id))

    def remove_from_shortlist(self, shortlist_id, property_id):
        self._execute("DELETE FROM shortlist_properties WHERE shortlist_id = ? AND property_id = ?", (shortlist_id, property_id))

    def get_shortlist_properties(self, shortlist_id):
        return self._fetch_all(
            "SELECT p.* FROM properties p INNER JOIN shortlist_properties sp ON sp.property_id = p.property_id "
            "WHERE sp.shortlist_id = ? ORDER BY sp.added_at DESC", (shortlist_id,)
        )
