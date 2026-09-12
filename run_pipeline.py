"""
Run the full ETL pipeline in one shot:
  1. Extract  - Pull articles from PubMed API
  2. Transform / Parsing - Clean and normalize the data = 
  3. Load     - Insert into MySQL

Usage:
  python run_pipeline.py
"""

import sys
from extract   import extract_to_data_lake
from transform import (load_raw_data, transform_articles, transform_authors,
                       transform_keywords, save_clean_data, print_data_quality_report)
from load_to_mysql import DB_CONFIG, load_articles, load_authors, load_keywords

try:
    import mysql.connector
    from dotenv import load_dotenv
except ImportError:
    print("Run: pip install -r requirements.txt")
    sys.exit(1)

load_dotenv()


def run():
    print("\n" + "=" * 60)
    print("  PUBMED ETL PIPELINE - FULL RUN")
    print("=" * 60)

    # ── STEP 1: EXTRACT ──────────────────────────────────────
    print("\n[ STEP 1 / 3 ] EXTRACT")
    print("-" * 40)
    raw_file = extract_to_data_lake()

    # ── STEP 2: TRANSFORM ────────────────────────────────────
    print("\n[ STEP 2 / 3 ] TRANSFORM")
    print("-" * 40)
    raw_data    = load_raw_data()
    articles_df = transform_articles(raw_data)
    clean_pmids = set(articles_df["pmid"].tolist())
    authors_df  = transform_authors(raw_data, clean_pmids)
    keywords_df = transform_keywords(raw_data, clean_pmids)
    save_clean_data(articles_df, authors_df, keywords_df)
    print_data_quality_report(articles_df, authors_df, keywords_df)

    # ── STEP 3: LOAD ─────────────────────────────────────────
    print("\n[ STEP 3 / 3 ] LOAD INTO MYSQL")
    print("-" * 40)


    conn   = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    print(f"[LOAD] Connected to {DB_CONFIG['host']} → {DB_CONFIG['database']}")

    try:
        load_articles(cursor)
        load_authors(cursor)
        load_keywords(cursor)
        conn.commit()
        print("\n[LOAD] Data committed to MySQL!")
    except Exception as e:
        conn.rollback()
        print(f"\n[LOAD] Error: {e}")
        raise
    finally:
        cursor.close()
        conn.close()

    print("\n" + "=" * 60)
    print("  PIPELINE COMPLETE")
    print(f"  Articles loaded : {len(articles_df)}")
    print(f"  Authors loaded  : {len(authors_df)}")
    print(f"  Keywords loaded : {len(keywords_df)}")
    print("=" * 60)
    print("\nNow open Power BI and connect to your MySQL database.")


if __name__ == "__main__":
    run()
