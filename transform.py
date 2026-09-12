"""
TRANSFORM STEP - Clean and structure the raw data
===================================================
This script reads RAW data from our data lake (raw_data/),
cleans it with pandas, and saves CLEAN data (clean_data/).

The clean data is what gets LOADED into MySQL (next step).

What we're doing here:
  1. Remove duplicate articles (same PMID)
  2. Fix null/missing values
  3. Standardize formats (dates, casing, whitespace)
  4. Split nested data into separate TABLES (normalization)
  5. Save clean CSVs ready for MySQL import
"""

import pandas as pd
import json
import os
import glob
from datetime import datetime

from config import RAW_DATA_DIR, CLEAN_DATA_DIR


def load_raw_data():
    """Read the most recent raw file from our data lake."""
    
    raw_files = glob.glob(os.path.join(RAW_DATA_DIR, "pubmed_raw_*.json"))
    if not raw_files:
        raise FileNotFoundError("No raw data found! Run extract.py first.")
    
    latest_file = max(raw_files)  # Most recent by filename timestamp
    
    with open(latest_file, "r") as f:
        data = json.load(f)
    
    print(f"[TRANSFORM] Loaded raw data from: {latest_file}")
    print(f"[TRANSFORM] Raw records: {len(data)}")
    return data


def transform_articles(raw_data):
    """
    Clean and transform article data.
    
    This creates our ARTICLES table - the main table.
    Think of this like the "campaigns" table at your job:
    each article has a unique ID (PMID) just like each campaign
    has a unique campaign_id.
    """
    
    print("\n--- Transforming ARTICLES ---")
    
    # Step 1: Pull out article-level fields into a flat list
    articles = []
    for record in raw_data:
        articles.append({
            "pmid": record.get("pmid"),
            "title": record.get("title"),
            "abstract": record.get("abstract"),
            "journal": record.get("journal"),
            "pub_date": record.get("pub_date"),
            "doi": record.get("doi")
        })
    
    # Step 2: Convert to a pandas DataFrame
    # A DataFrame is basically a spreadsheet in Python
    df = pd.DataFrame(articles)
    print(f"  Records before cleaning: {len(df)}")
    
    # Step 3: Check for duplicates on PMID (our unique identifier)
    dupes = df[df.duplicated(subset=["pmid"], keep=False)]
    if len(dupes) > 0:
        print(f"  FOUND {len(dupes)} duplicate PMIDs!")
        print(f"  Duplicate PMIDs: {dupes['pmid'].tolist()}")
    
    # Remove duplicates - keep the FIRST occurrence
    df = df.drop_duplicates(subset=["pmid"], keep="first")
    print(f"  After removing duplicates: {len(df)}")
    
    # Step 4: Handle NULL/missing abstracts
    nulls = df["abstract"].isna().sum()
    if nulls > 0:
        print(f"  FOUND {nulls} missing abstracts - filling with 'No abstract available'")
    df["abstract"] = df["abstract"].fillna("No abstract available")
    
    # Step 5: Fix whitespace issues (extra spaces in titles)
    df["title"] = df["title"].str.strip()
    
    # Step 6: Standardize journal names (title case)
    # "nature medicine" → "Nature Medicine"
    df["journal"] = df["journal"].str.title()
    
    # Step 7: Standardize date format
    # Some dates come as "2024/06/15" instead of "2024-06-15"
    df["pub_date"] = df["pub_date"].str.replace("/", "-")
    # Convert to actual date type for consistency
    df["pub_date"] = pd.to_datetime(df["pub_date"]).dt.strftime("%Y-%m-%d")
    
    # Step 8: Final validation
    print(f"  Null values remaining:")
    print(f"    {df.isna().sum().to_dict()}")
    
    print(f"  CLEAN articles: {len(df)} records")
    return df


def transform_authors(raw_data, clean_pmids):
    """
    Clean and transform author data into a separate table.
    
    This is NORMALIZATION - instead of repeating author info
    inside every article record, we create a separate AUTHORS table
    linked by PMID (foreign key).
    
    Think of this like your "clients" table linked by client_id.
    """
    
    print("\n--- Transforming AUTHORS ---")
    
    authors = []
    author_id = 1  # Auto-incrementing ID
    
    for record in raw_data:
        pmid = record.get("pmid")
        
        # Only include authors for articles that survived cleaning
        if pmid not in clean_pmids:
            continue
            
        for author in record.get("authors", []):
            authors.append({
                "author_id": author_id,
                "pmid": pmid,
                "first_name": author.get("first_name", ""),
                "last_name": author.get("last_name", ""),
                "affiliation": author.get("affiliation", "")
            })
            author_id += 1
    
    df = pd.DataFrame(authors)
    print(f"  Records before cleaning: {len(df)}")
    
    # Fix casing: "carlos" → "Carlos", "university of buenos aires" → "University Of Buenos Aires"
    df["first_name"] = df["first_name"].str.title()
    df["last_name"] = df["last_name"].str.title()
    df["affiliation"] = df["affiliation"].str.title()
    
    # Handle empty affiliations
    empty_affiliations = (df["affiliation"] == "").sum()
    if empty_affiliations > 0:
        print(f"  FOUND {empty_affiliations} empty affiliations - filling with 'Unknown'")
    df["affiliation"] = df["affiliation"].replace("", "Unknown")
    
    # Remove duplicate authors WITHIN the same article
    # (remember PMID 38901237 had James Miller listed twice)
    before = len(df)
    df = df.drop_duplicates(subset=["pmid", "first_name", "last_name"], keep="first")
    dupes_removed = before - len(df)
    if dupes_removed > 0:
        print(f"  Removed {dupes_removed} duplicate author entries")
    
    # Reassign clean sequential IDs after dedup
    df["author_id"] = range(1, len(df) + 1)
    
    print(f"  CLEAN authors: {len(df)} records")
    return df


def transform_keywords(raw_data, clean_pmids):
    """
    Clean and transform keywords into a separate table.
    
    This is like your "case details" table - linked back to the
    main article by PMID, giving us extra detail we can filter on.
    """
    
    print("\n--- Transforming KEYWORDS ---")
    
    keywords = []
    keyword_id = 1
    
    for record in raw_data:
        pmid = record.get("pmid")
        
        if pmid not in clean_pmids:
            continue
            
        for kw in record.get("keywords", []):
            keywords.append({
                "keyword_id": keyword_id,
                "pmid": pmid,
                "keyword": kw
            })
            keyword_id += 1
    
    df = pd.DataFrame(keywords)
    print(f"  Records before cleaning: {len(df)}")
    
    # Standardize keywords to lowercase
    df["keyword"] = df["keyword"].str.lower().str.strip()
    
    # Remove duplicate keywords for the same article
    before = len(df)
    df = df.drop_duplicates(subset=["pmid", "keyword"], keep="first")
    dupes_removed = before - len(df)
    if dupes_removed > 0:
        print(f"  Removed {dupes_removed} duplicate keywords")
    
    # Reassign clean sequential IDs
    df["keyword_id"] = range(1, len(df) + 1)
    
    print(f"  CLEAN keywords: {len(df)} records")
    return df


def save_clean_data(articles_df, authors_df, keywords_df):
    """
    Save clean data as CSVs.
    
    These CSVs are what get LOADED into MySQL (next step).
    In production, this would write directly to Azure Database for MySQL.
    """
    
    os.makedirs(CLEAN_DATA_DIR, exist_ok=True)
    articles_df.to_csv(os.path.join(CLEAN_DATA_DIR, "articles.csv"), index=False)
    authors_df.to_csv(os.path.join(CLEAN_DATA_DIR, "authors.csv"), index=False)
    keywords_df.to_csv(os.path.join(CLEAN_DATA_DIR, "keywords.csv"), index=False)

    print(f"\n[TRANSFORM] Clean data saved to {CLEAN_DATA_DIR}/")
    print(f"  articles.csv  ({len(articles_df)} rows)")
    print(f"  authors.csv   ({len(authors_df)} rows)")
    print(f"  keywords.csv  ({len(keywords_df)} rows)")


def print_data_quality_report(articles_df, authors_df, keywords_df):
    """Print a summary report of data quality checks."""
    
    print("\n" + "=" * 60)
    print("DATA QUALITY REPORT")
    print("=" * 60)
    
    print(f"\nArticles Table:")
    print(f"  Total records: {len(articles_df)}")
    print(f"  Unique journals: {articles_df['journal'].nunique()}")
    print(f"  Date range: {articles_df['pub_date'].min()} to {articles_df['pub_date'].max()}")
    print(f"  Null values: {articles_df.isna().sum().sum()}")
    
    print(f"\nAuthors Table:")
    print(f"  Total records: {len(authors_df)}")
    print(f"  Unique authors: {authors_df.drop_duplicates(subset=['first_name', 'last_name']).shape[0]}")
    print(f"  Unknown affiliations: {(authors_df['affiliation'] == 'Unknown').sum()}")
    
    print(f"\nKeywords Table:")
    print(f"  Total records: {len(keywords_df)}")
    print(f"  Unique keywords: {keywords_df['keyword'].nunique()}")
    
    print(f"\nRelationships:")
    print(f"  Avg authors per article: {len(authors_df) / len(articles_df):.1f}")
    print(f"  Avg keywords per article: {len(keywords_df) / len(articles_df):.1f}")
    
    print(f"\nAll tables linked by PMID (foreign key)")
    print(f"Ready for MySQL load!")


if __name__ == "__main__":
    print("=" * 60)
    print("PUBMED ETL PIPELINE - STEP 2: TRANSFORM")
    print("=" * 60)
    
    # Load raw data from our "data lake"
    raw_data = load_raw_data()
    
    # Transform each table
    articles_df = transform_articles(raw_data)
    
    # Get list of clean PMIDs (articles that survived dedup)
    clean_pmids = set(articles_df["pmid"].tolist())
    
    authors_df = transform_authors(raw_data, clean_pmids)
    keywords_df = transform_keywords(raw_data, clean_pmids)
    
    # Save clean CSVs
    save_clean_data(articles_df, authors_df, keywords_df)
    
    # Print quality report
    print_data_quality_report(articles_df, authors_df, keywords_df)
    
    print(f"\nNext step: Run load_to_mysql.py to load into database")
