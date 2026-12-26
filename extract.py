"""
EXTRACT STEP - Pull raw data from the PubMed API
================================================
Fetches real articles from PubMed using Biopython's Entrez module and saves
them to raw_data/ (our "data lake") as a timestamped JSON file.

Raw data is never modified. It is the original copy we can always go back to.

Config via .env file:   
  PUBMED_API_KEY      - Your NCBI API key (higher rate limits: 10 req/s vs 3)
  PUBMED_EMAIL        - Required by NCBI (they contact you if overuse detected)
  PUBMED_QUERY        - Search term (e.g. "machine learning cancer detection")
  PUBMED_MAX_RESULTS  - How many articles to pull (default: 100)
  PUBMED_BATCH_SIZE   - Records per efetch request (default: 200)
  PUBMED_KEYWORD_CAP  - Max keywords to keep per article (default: 15)
  PUBMED_BATCH_SLEEP  - Seconds to sleep between batches (default: 0.15)
  RAW_DATA_DIR        - Where to save raw JSON files (default: raw_data)
"""
import json
import os
import re
import time
from datetime import datetime

from Bio import Entrez

from config import (
    BATCH_SIZE,
    BATCH_SLEEP_SEC,
    KEYWORD_CAP,
    MAX_RESULTS,
    PUBMED_API_KEY,
    PUBMED_EMAIL,
    PUBMED_QUERY,
    RAW_DATA_DIR,
)

# Wire up Entrez
Entrez.email   = PUBMED_EMAIL
Entrez.api_key = PUBMED_API_KEY  # Boosts rate limit from 3 to 10 requests/sec


# ============================================================
# PARSING HELPERS
# ============================================================
def _parse_pub_date(pub_date_obj):
    """
    Convert PubMed's PubDate dict to a YYYY-MM-DD string.
    Returns None when PubMed gives no usable year.
    """
    month_abbr = {
        "Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04",
        "May": "05", "Jun": "06", "Jul": "07", "Aug": "08",
        "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12"
    }

    # Some records only have free text, like "2024 Jan-Feb" or "Winter 2024"
    if "MedlineDate" in pub_date_obj:
        match = re.search(r"\b(1[89]|20)\d{2}\b", str(pub_date_obj["MedlineDate"]))
        return f"{match.group()}-01-01" if match else None

    year  = str(pub_date_obj.get("Year",  ""))
    if not year.isdigit():
        return None
    month = str(pub_date_obj.get("Month", "01"))
    day   = str(pub_date_obj.get("Day",   "01"))

    month = month_abbr.get(month, month.zfill(2) if month.isdigit() else "01")
    day   = day.zfill(2) if day.isdigit() else "01"

    return f"{year}-{month}-{day}"


def _parse_doi(article, pubmed_article):
    """Pull DOI from ELocationID list or ArticleIdList."""
    for eloc in article.get("ELocationID", []):
        if getattr(eloc, "attributes", {}).get("EIdType") == "doi":
            return str(eloc)

    for aid in pubmed_article.get("PubmedData", {}).get("ArticleIdList", []):
        if getattr(aid, "attributes", {}).get("IdType") == "doi":
            return str(aid)

    return None


def _parse_authors(article):
    """Extract author list into simple dicts."""
    authors = []
    for auth in article.get("AuthorList", []):
        if "LastName" not in auth:
            continue  # Skip collective/corporate authors
        affiliation = ""
        if auth.get("AffiliationInfo"):
            affiliation = str(auth["AffiliationInfo"][0].get("Affiliation", ""))
        authors.append({
            "first_name":  str(auth.get("ForeName", "")),
            "last_name":   str(auth.get("LastName",  "")),
            "affiliation": affiliation
        })
    return authors


def _parse_keywords(medline):
    """Extract keywords from KeywordList, fall back to MeSH headings."""
    keywords = []
    for kw_list in medline.get("KeywordList", []):
        for kw in kw_list:
            keywords.append(str(kw).lower().strip())

    if not keywords:
        for mesh in medline.get("MeshHeadingList", []):
            keywords.append(str(mesh["DescriptorName"]).lower().strip())

    return keywords[:KEYWORD_CAP]


def parse_pubmed_record(pubmed_article):
    """
    Parse one PubmedArticle record into our standard flat dict.
    Returns None if the record is missing critical fields.
    """
    try:
        medline = pubmed_article["MedlineCitation"]
        article = medline["Article"]

        pmid    = str(medline["PMID"])
        title   = str(article.get("ArticleTitle", "")).strip()
        journal = str(article["Journal"]["Title"])

        # Abstract (may be structured/list for certain article types)
        abstract = None
        if "Abstract" in article:
            text = article["Abstract"].get("AbstractText", "")
            if isinstance(text, list):
                abstract = " ".join(str(t) for t in text)
            else:
                abstract = str(text)

        # Publication date
        pub_date_obj = article["Journal"]["JournalIssue"].get("PubDate", {})
        pub_date     = _parse_pub_date(pub_date_obj)

        doi     = _parse_doi(article, pubmed_article)
        authors  = _parse_authors(article)
        keywords = _parse_keywords(medline)

        return {
            "pmid":     pmid,
            "title":    title,
            "abstract": abstract,
            "journal":  journal,
            "pub_date": pub_date,
            "doi":      doi,
            "authors":  authors,
            "keywords": keywords
        }

    except (KeyError, IndexError) as e:
        print(f"  [WARN] Skipped malformed record: {e}")
        return None


# ============================================================
# MAIN EXTRACT FUNCTION
# ============================================================

def search_pubmed(query, max_results):
    """Run an esearch and return list of PMIDs."""
    print(f"[EXTRACT] Searching PubMed for: '{query}'")
    print(f"[EXTRACT] Max results: {max_results}")

    handle = Entrez.esearch(db="pubmed", term=query, retmax=max_results)
    results = Entrez.read(handle)
    handle.close()

    id_list = results["IdList"]
    total   = results["Count"]
    print(f"[EXTRACT] Total matches on PubMed: {total}")
    print(f"[EXTRACT] Fetching {len(id_list)} records...")
    return id_list


def fetch_articles(id_list):
    """Fetch full article records in batches and parse into standard dicts."""
    parsed_articles = []

    for start in range(0, len(id_list), BATCH_SIZE):
        batch     = id_list[start : start + BATCH_SIZE]
        batch_num = (start // BATCH_SIZE) + 1
        print(f"  Fetching batch {batch_num} ({len(batch)} records)...")

        handle  = Entrez.efetch(
            db      = "pubmed",
            id      = batch,
            rettype = "xml",
            retmode = "xml"
        )
        records = Entrez.read(handle)
        handle.close()

        for pubmed_article in records.get("PubmedArticle", []):
            parsed = parse_pubmed_record(pubmed_article)
            if parsed:
                parsed_articles.append(parsed)

        # Respect NCBI rate limits between batches
        if len(id_list) > BATCH_SIZE:
            time.sleep(BATCH_SLEEP_SEC)

    return parsed_articles


def extract_to_data_lake():
    """
    Full extract pipeline:
      1. Search PubMed for matching PMIDs
      2. Fetch full article details in batches
      3. Save raw parsed data to raw_data/ as timestamped JSON
    """
    if not PUBMED_EMAIL:
        raise ValueError("PUBMED_EMAIL is required. Add it to your .env file.")
    if not PUBMED_API_KEY:
        print("[WARN] No PUBMED_API_KEY set. Rate limit is 3 req/s (may be slow).")

    id_list  = search_pubmed(PUBMED_QUERY, MAX_RESULTS)
    articles = fetch_articles(id_list)

    os.makedirs(RAW_DATA_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = os.path.join(RAW_DATA_DIR, f"pubmed_raw_{timestamp}.json")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(articles, f, indent=2)

    print(f"\n[EXTRACT] Saved {len(articles)} articles to: {json_path}")
    print(f"[EXTRACT] Query: '{PUBMED_QUERY}'")
    print("[EXTRACT] Raw data preserved as-is (no modifications)")

    return json_path


if __name__ == "__main__":
    print("=" * 60)
    print("PUBMED ETL PIPELINE - STEP 1: EXTRACT")
    print("=" * 60)
    raw_file = extract_to_data_lake()
    print("\nNext step: Run transform.py")
