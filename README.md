# PubMed ETL Pipeline

A complete ETL (Extract, Transform, Load) pipeline that pulls medical research data from PubMed, cleans it, and loads it into MySQL for analysis.

## Architecture

```
DATA SOURCE          EXTRACT           DATA LAKE          TRANSFORM         DATABASE           VISUALIZATION
┌──────────┐      ┌───────────┐      ┌────────────┐     ┌───────────┐     ┌────────────┐     ┌───────────┐
│ PubMed   │ ──→  │  Python   │ ──→  │ raw_data/  │ ──→ │  Python   │ ──→ │   MySQL    │ ──→ │ Power BI  │
│ API      │      │  scripts  │      │ (JSON)     │     │  + pandas │     │  (clean    │     │ dashboards│
└──────────┘      └───────────┘      └────────────┘     └───────────┘     │   tables)  │     └───────────┘
                                                                          └────────────┘
                  extract.py          Azure Data Lake    transform.py      Azure DB       Connect MySQL
                                      (simulated)                          for MySQL      as data source
```

## Project Structure

```
pubmed_etl/
├── extract.py           # Step 1: Pull raw data from PubMed
├── transform.py         # Step 2: Clean data with pandas
├── load_to_mysql.py     # Step 3: Load into MySQL
├── raw_data/            # "Data Lake" - raw untouched data
├── clean_data/          # Transformed CSVs ready for MySQL
└── sql/
    ├── schema.sql           # Database + table creation
    └── practice_queries.sql # SQL practice for interview prep
```

## How to Run

```bash
# Step 1: Extract raw data
python extract.py

# Step 2: Transform and clean
python transform.py

# Step 3: Create MySQL tables (run in MySQL Workbench)
# Open sql/schema.sql and execute

# Step 4: Load data into MySQL
# First update DB_CONFIG in load_to_mysql.py with your password
pip install mysql-connector-python
python load_to_mysql.py

# Step 5: Practice SQL queries
# Open sql/practice_queries.sql in MySQL Workbench and run
```

## Tables

| Table    | Description                    | Key Field                      |
| -------- | ------------------------------ | ------------------------------ |
| articles | Main table - research articles | pmid (PRIMARY KEY)             |
| authors  | Author details per article     | pmid (FOREIGN KEY → articles) |
| keywords | Keywords per article           | pmid (FOREIGN KEY → articles) |

## Data Quality Checks (Transform Step)

- Duplicate PMID removal
- Null/missing value handling
- Date format standardization
- Text casing normalization
- Whitespace cleanup
- Author deduplication within articles
