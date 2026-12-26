"""
Central config - single source of truth for all settings.
Every other script imports from here instead of reading .env directly.
"""

import os

from dotenv import load_dotenv

load_dotenv()

# ── PubMed API ────────────────────────────────────────────────
PUBMED_API_KEY  = os.getenv("PUBMED_API_KEY")
PUBMED_EMAIL    = os.getenv("PUBMED_EMAIL")
PUBMED_QUERY    = os.getenv("PUBMED_QUERY", "machine learning cancer detection")
MAX_RESULTS     = int(os.getenv("PUBMED_MAX_RESULTS", "100"))
BATCH_SIZE      = int(os.getenv("PUBMED_BATCH_SIZE", "200"))
KEYWORD_CAP     = int(os.getenv("PUBMED_KEYWORD_CAP", "15"))
BATCH_SLEEP_SEC = float(os.getenv("PUBMED_BATCH_SLEEP", "0.15"))

# ── File paths ────────────────────────────────────────────────
RAW_DATA_DIR    = os.getenv("RAW_DATA_DIR",   "raw_data")
CLEAN_DATA_DIR  = os.getenv("CLEAN_DATA_DIR", "clean_data")

# ── MySQL ─────────────────────────────────────────────────────
DB_CONFIG = {
    "host":     os.getenv("MYSQL_HOST",     "localhost"),
    "user":     os.getenv("MYSQL_USER",     "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "pubmed_schema"),
}
