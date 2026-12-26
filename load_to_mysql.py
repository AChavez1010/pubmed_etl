"""
LOAD STEP - Insert clean data into MySQL
==========================================
Reads clean CSVs from clean_data/ and upserts them into MySQL.
Credentials are loaded from .env - never hardcoded.

Uses INSERT IGNORE plus the unique keys in sql/schema.sql, so re-running is
safe and never duplicates articles, authors or keywords.

BEFORE RUNNING:
  1. MySQL must be running
  2. Run sql/schema.sql first to create the database and tables
  3. Fill in MYSQL_* values in your .env file
"""

import csv
import os
import sys

from config import CLEAN_DATA_DIR, DB_CONFIG

try:
    import mysql.connector
except ImportError:
    print("ERROR: mysql-connector-python not installed!")
    print("Run: pip install mysql-connector-python")
    sys.exit(1)


def load_articles(cursor):
    """Load articles.csv into the articles table. Skips existing PMIDs."""
    with open(os.path.join(CLEAN_DATA_DIR, "articles.csv"), "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        count = 0
        for row in reader:
            cursor.execute("""
                INSERT IGNORE INTO articles (pmid, title, abstract, journal, pub_date, doi)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                row["pmid"],
                row["title"],
                row["abstract"],
                row["journal"],
                row["pub_date"] or None,
                row["doi"] or None
            ))
            count += cursor.rowcount  # rowcount = 0 if IGNORE fired

    print(f"  Inserted {count} new articles")
    return count


def load_authors(cursor):
    """Load authors.csv into the authors table."""
    with open(os.path.join(CLEAN_DATA_DIR, "authors.csv"), "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        count = 0
        for row in reader:
            cursor.execute("""
                INSERT IGNORE INTO authors (pmid, first_name, last_name, affiliation)
                VALUES (%s, %s, %s, %s)
            """, (
                row["pmid"],
                row["first_name"],
                row["last_name"],
                row["affiliation"]
            ))
            count += cursor.rowcount

    print(f"  Inserted {count} new authors")
    return count


def load_keywords(cursor):
    """Load keywords.csv into the keywords table."""
    with open(os.path.join(CLEAN_DATA_DIR, "keywords.csv"), "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        count = 0
        for row in reader:
            cursor.execute("""
                INSERT IGNORE INTO keywords (pmid, keyword)
                VALUES (%s, %s)
            """, (
                row["pmid"],
                row["keyword"]
            ))
            count += cursor.rowcount

    print(f"  Inserted {count} new keywords")
    return count


if __name__ == "__main__":
    print("=" * 60)
    print("PUBMED ETL PIPELINE - STEP 3: LOAD INTO MYSQL")
    print("=" * 60)


    try:
        conn   = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print(f"[LOAD] Connected to MySQL at {DB_CONFIG['host']} → {DB_CONFIG['database']}")
    except mysql.connector.Error as e:
        print(f"[LOAD] Connection failed: {e}")
        print("\nTROUBLESHOOTING:")
        print("  1. Is MySQL running?")
        print("  2. Check MYSQL_* values in your .env file")
        print("  3. Did you run sql/schema.sql first?")
        sys.exit(1)

    try:
        print("\nLoading data into MySQL...")
        load_articles(cursor)   # Articles first (foreign key parent)
        load_authors(cursor)
        load_keywords(cursor)

        conn.commit()
        print("\n[LOAD] All data committed successfully!")
        print("[LOAD] Open MySQL Workbench and run sql/analysis_queries.sql")

    except Exception as e:
        conn.rollback()
        print(f"\n[LOAD] Error: {e}")
        print("All changes rolled back.")
        sys.exit(1)

    finally:
        cursor.close()
        conn.close()
        print("[LOAD] Connection closed")
