"""The table layout of the database, for SCHEMA_VERSION 1.

Values are stored as text, never as floating point numbers, together with
the name of their Currency. Months are stored as year and month number,
dates as ISO text, e.g. 2026-03-14.
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS geldort_counter (
    first_part TEXT NOT NULL,
    second_part TEXT NOT NULL,
    number INTEGER NOT NULL,
    PRIMARY KEY (first_part, second_part)
);
CREATE TABLE IF NOT EXISTS transaction_counter (
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    number INTEGER NOT NULL,
    PRIMARY KEY (year, month)
);
CREATE TABLE IF NOT EXISTS topf_transfer_counter (
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    topf_name TEXT NOT NULL,
    number INTEGER NOT NULL,
    PRIMARY KEY (year, month, topf_name)
);
CREATE TABLE IF NOT EXISTS topf_name (
    name TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS geldort (
    identifier TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    bank TEXT,
    kontoart TEXT,
    actual_value TEXT NOT NULL,
    currency TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS topf (
    first_name TEXT PRIMARY KEY,
    main_geldort TEXT NOT NULL REFERENCES geldort (identifier),
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS topf_rename (
    topf TEXT NOT NULL REFERENCES topf (first_name),
    valid_from_year INTEGER NOT NULL,
    valid_from_month INTEGER NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (topf, valid_from_year, valid_from_month)
);
CREATE TABLE IF NOT EXISTS topf_geldort_value (
    topf TEXT NOT NULL REFERENCES topf (first_name),
    geldort TEXT NOT NULL REFERENCES geldort (identifier),
    value TEXT NOT NULL,
    currency TEXT NOT NULL,
    PRIMARY KEY (topf, geldort)
);
CREATE TABLE IF NOT EXISTS real_transaction (
    identifier TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    currency TEXT NOT NULL,
    transaction_date TEXT NOT NULL,
    geldort TEXT NOT NULL REFERENCES geldort (identifier),
    statement_text TEXT NOT NULL,
    mark TEXT,
    topf TEXT REFERENCES topf (first_name)
);
CREATE TABLE IF NOT EXISTS topf_transfer (
    identifier TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    currency TEXT NOT NULL,
    transaction_date TEXT NOT NULL,
    source TEXT NOT NULL REFERENCES topf (first_name),
    target TEXT NOT NULL REFERENCES topf (first_name),
    geldort TEXT NOT NULL REFERENCES geldort (identifier),
    split_of TEXT REFERENCES real_transaction (identifier)
);
CREATE TABLE IF NOT EXISTS salary_plan (
    valid_from_year INTEGER NOT NULL,
    valid_from_month INTEGER NOT NULL,
    salary_value TEXT NOT NULL,
    currency TEXT NOT NULL,
    salary_geldort TEXT NOT NULL REFERENCES geldort (identifier),
    salary_topf TEXT NOT NULL REFERENCES topf (first_name),
    remainder_topf TEXT NOT NULL REFERENCES topf (first_name),
    PRIMARY KEY (valid_from_year, valid_from_month)
);
CREATE TABLE IF NOT EXISTS salary_part (
    valid_from_year INTEGER NOT NULL,
    valid_from_month INTEGER NOT NULL,
    position INTEGER NOT NULL,
    topf TEXT NOT NULL REFERENCES topf (first_name),
    geldort TEXT NOT NULL REFERENCES geldort (identifier),
    PRIMARY KEY (valid_from_year, valid_from_month, position),
    FOREIGN KEY (valid_from_year, valid_from_month)
        REFERENCES salary_plan (valid_from_year, valid_from_month)
);
CREATE TABLE IF NOT EXISTS salary_part_item (
    valid_from_year INTEGER NOT NULL,
    valid_from_month INTEGER NOT NULL,
    part_position INTEGER NOT NULL,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    value TEXT NOT NULL,
    currency TEXT NOT NULL,
    PRIMARY KEY (valid_from_year, valid_from_month, part_position, position),
    FOREIGN KEY (valid_from_year, valid_from_month, part_position)
        REFERENCES salary_part (valid_from_year, valid_from_month, position)
);
CREATE TABLE IF NOT EXISTS unconfirmed_auszug (
    geldort TEXT PRIMARY KEY REFERENCES geldort (identifier),
    start_value TEXT NOT NULL,
    end_value TEXT NOT NULL,
    currency TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS unconfirmed_auszug_entry (
    geldort TEXT NOT NULL REFERENCES unconfirmed_auszug (geldort),
    position INTEGER NOT NULL,
    value TEXT NOT NULL,
    currency TEXT NOT NULL,
    transaction_date TEXT NOT NULL,
    statement_text TEXT NOT NULL,
    mark TEXT,
    PRIMARY KEY (geldort, position)
);
CREATE TABLE IF NOT EXISTS unconfirmed_auszug_entry_part (
    geldort TEXT NOT NULL,
    entry_position INTEGER NOT NULL,
    position INTEGER NOT NULL,
    topf TEXT NOT NULL REFERENCES topf (first_name),
    value TEXT NOT NULL,
    currency TEXT NOT NULL,
    PRIMARY KEY (geldort, entry_position, position),
    FOREIGN KEY (geldort, entry_position)
        REFERENCES unconfirmed_auszug_entry (geldort, position)
);
"""

# Child tables come first, so deleting in this order never breaks a reference.
TABLES_IN_DELETE_ORDER = (
    "unconfirmed_auszug_entry_part",
    "unconfirmed_auszug_entry",
    "unconfirmed_auszug",
    "salary_part_item",
    "salary_part",
    "salary_plan",
    "topf_transfer",
    "real_transaction",
    "topf_geldort_value",
    "topf_rename",
    "topf",
    "geldort",
    "topf_name",
    "topf_transfer_counter",
    "transaction_counter",
    "geldort_counter",
)
