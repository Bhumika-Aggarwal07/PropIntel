CREATE TABLE IF NOT EXISTS datasets (
    dataset_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    source_type TEXT NOT NULL,
    source_file TEXT,
    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    accepted_records INTEGER NOT NULL DEFAULT 0,
    rejected_records INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS properties (
    property_id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_id INTEGER,
    source_listing_id TEXT,
    city TEXT,
    locality TEXT,
    property_type TEXT,
    bhk INTEGER,
    bathrooms REAL,
    balconies REAL,
    furnishing TEXT,
    super_built_up_area_sqft REAL,
    built_up_area_sqft REAL,
    carpet_area_sqft REAL,
    floor INTEGER,
    total_floors INTEGER,
    parking TEXT,
    building_type TEXT,
    year_built INTEGER,
    age_years INTEGER,
    facing TEXT,
    amenities_count INTEGER,
    is_rera_registered TEXT,
    rera_id TEXT,
    latitude REAL,
    longitude REAL,
    price_inr REAL NOT NULL,
    listing_status TEXT NOT NULL DEFAULT 'Available',
    is_archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (dataset_id) REFERENCES datasets(dataset_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_dataset ON properties(dataset_id);
CREATE INDEX IF NOT EXISTS idx_city ON properties(city);
CREATE INDEX IF NOT EXISTS idx_locality ON properties(locality);
CREATE INDEX IF NOT EXISTS idx_property_type ON properties(property_type);
CREATE INDEX IF NOT EXISTS idx_price_inr ON properties(price_inr);
CREATE INDEX IF NOT EXISTS idx_bhk ON properties(bhk);
CREATE INDEX IF NOT EXISTS idx_status ON properties(listing_status);

CREATE TABLE IF NOT EXISTS shortlists (
    shortlist_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS shortlist_properties (
    shortlist_id INTEGER NOT NULL,
    property_id INTEGER NOT NULL,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (shortlist_id, property_id),
    FOREIGN KEY (shortlist_id) REFERENCES shortlists(shortlist_id) ON DELETE CASCADE,
    FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE
);
