# SOP: PubMed ETL Pipeline

**Series:** SOP #1 of N (SQL, Python, Power BI, and MCP server guides follow this one)
**System:** A local ETL pipeline that pulls research articles from PubMed, cleans them with pandas, loads them into MySQL, and visualizes them in Power BI.
**Owner:** soicychavez@outlook.com
**Location:** `/Users/alexchavez/Desktop/pubmed_etl/`

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Extract Stage](#2-extract-stage)
3. [Transform Stage](#3-transform-stage)
4. [Load Stage](#4-load-stage)
5. [MySQL → Power BI Handoff](#5-mysql--power-bi-handoff)
6. [Local vs. Cloud Scaling Note](#6-local-vs-cloud-scaling-note)
7. [Running / Re-running the Pipeline](#7-running--re-running-the-pipeline)

---

## 1. Architecture Overview

### 🔑 The flow, end to end

```
PubMed API  →  extract.py   →  raw_data/*.json   →  transform.py  →  clean_data/*.csv  →  load_to_mysql.py  →  MySQL (pubmed_schema)  →  Power BI
  (source)      (EXTRACT)      (source of truth)      (TRANSFORM)       (staging)             (LOAD)              (warehouse)         (visualization)
```

| Stage | Script | Input | Output |
|---|---|---|---|
| Extract | `extract.py` | PubMed API (via Biopython `Entrez`) | `raw_data/pubmed_raw_TIMESTAMP.json` |
| Transform | `transform.py` | Latest raw JSON file | `clean_data/articles.csv`, `authors.csv`, `keywords.csv` |
| Load | `load_to_mysql.py` | Clean CSVs | MySQL database `pubmed_schema` (tables: `articles`, `authors`, `keywords`) |
| Visualize | Power BI Desktop | MySQL `pubmed_schema` | Dashboards |

`run_pipeline.py` chains all three Python stages in one call.

### 🔑 Single source of truth for config

Every script imports settings from `config.py` instead of reading `.env` directly. `config.py` calls `load_dotenv()` once and exposes typed constants: `PUBMED_API_KEY`, `PUBMED_EMAIL`, `PUBMED_QUERY`, `MAX_RESULTS`, `BATCH_SIZE`, `KEYWORD_CAP`, `BATCH_SLEEP_SEC`, `RAW_DATA_DIR`, `CLEAN_DATA_DIR`, and `DB_CONFIG` (a dict for `mysql.connector.connect(**DB_CONFIG)`).

💡 **The Simple Version:** Data flows one direction only — API → disk (JSON) → disk (CSV) → database → dashboard. Nothing ever flows backward, and each stage only trusts the file/table the previous stage produced.

---

## 2. Extract Stage

### 🔑 What `extract.py` does

1. `search_pubmed(query, max_results)` calls `Entrez.esearch(db="pubmed", term=query, retmax=max_results)` to get a list of PMIDs matching `PUBMED_QUERY`.
2. `fetch_articles(id_list)` batches those PMIDs (`BATCH_SIZE` per batch, default 200) and calls `Entrez.efetch(db="pubmed", id=batch, rettype="xml", retmode="xml")` for each batch.
3. Each `PubmedArticle` XML record is parsed by `parse_pubmed_record()` into a flat dict: `pmid`, `title`, `abstract`, `journal`, `pub_date`, `doi`, `authors`, `keywords`.
4. All parsed articles are dumped as one JSON array to `raw_data/pubmed_raw_YYYYMMDD_HHMMSS.json`.

```python
Entrez.email   = PUBMED_EMAIL
Entrez.api_key = PUBMED_API_KEY  # Boosts rate limit from 3 to 10 requests/sec
```

### 🔑 Config keys that control extraction (from `.env`)

| Variable | Purpose |
|---|---|
| `PUBMED_EMAIL` | **Required** by NCBI's usage policy — they contact this address if your usage looks abusive. `extract_to_data_lake()` raises `ValueError` if it's missing. |
| `PUBMED_API_KEY` | Optional but strongly recommended. Without it, NCBI rate-limits you to 3 requests/sec; with it, 10 requests/sec. |
| `PUBMED_QUERY` | The search term sent to `esearch` (default: `"machine learning cancer detection"`). |
| `PUBMED_MAX_RESULTS` | Caps how many PMIDs are pulled (default: 100). |
| `PUBMED_BATCH_SIZE` | Records per `efetch` call (default: 200). |
| `PUBMED_KEYWORD_CAP` | Max keywords kept per article, applied in `_parse_keywords()` (default: 15). |
| `PUBMED_BATCH_SLEEP` | Seconds slept between batches to respect rate limits (default: 0.15). |

### 🔑 Why raw JSON is never modified

`raw_data/pubmed_raw_*.json` is treated as **immutable** — a data-lake snapshot. `extract.py` never edits or overwrites an old file; every run writes a brand new timestamped file.

⚠️ **Watch out:** this means `raw_data/` grows forever. Nothing in this pipeline prunes old snapshots — that's a manual/future concern.

**Why keep it immutable?**
- **Audit trail** — you can always see exactly what PubMed returned on a given date, independent of any bug later introduced in `transform.py`.
- **Re-run safety** — if `transform.py` has a bug, you fix the code and re-run the transform against the *same* raw file. You don't need to re-hit the PubMed API (which is rate-limited and slow) to get a clean result.
- **Reproducibility** — the raw snapshot is the ground truth that any transform logic must be reproducible against.

🔥 **Does raw data ever get loaded into MySQL?** **No.** Raw JSON stays on disk in `raw_data/` forever. Only the transformed, cleaned CSVs in `clean_data/` ever reach MySQL. MySQL never sees a PubMed API response directly.

💡 **The Simple Version:** Extract's only job is "get data out of PubMed and freeze it on disk exactly as received" — cleaning happens later, and separately, so mistakes are always recoverable.

---

## 3. Transform Stage

### 🔑 What `transform.py` does

`load_raw_data()` finds the most recent file in `raw_data/` and loads it:

```python
raw_files = glob.glob(os.path.join(RAW_DATA_DIR, "pubmed_raw_*.json"))
latest_file = max(raw_files)  # Most recent by filename timestamp
```

⚠️ **Watch out (documented quirk):** `max()` here is a **lexicographic string max**, not a true "latest modified" check. This only works correctly because every filename is a zero-padded timestamp (`pubmed_raw_YYYYMMDD_HHMMSS.json`) — so string order and chronological order happen to match. It's fragile: if a filename format ever changes (e.g. drops zero-padding, or a file gets renamed), this silently picks the wrong file. Currently safe, but worth knowing before you touch the naming scheme.

### 🔑 `transform_articles(raw_data)` — builds the ARTICLES table

1. Flattens each raw record into `pmid`, `title`, `abstract`, `journal`, `pub_date`, `doi`.
2. Loads into a pandas DataFrame.
3. **Dedup:** `df.drop_duplicates(subset=["pmid"], keep="first")` — PMID is the unique key; if the same PMID appears twice (can happen with PubMed's underlying data), the first occurrence wins.
4. **Null handling:** `df["abstract"].fillna("No abstract available")` — never leaves a null abstract; always a readable fallback string.
5. **String cleaning:** `df["title"].str.strip()` removes stray whitespace; `df["journal"].str.title()` normalizes casing (`"nature medicine"` → `"Nature Medicine"`).
6. **Date normalization:** slashes are converted to dashes, then parsed and reformatted to a consistent `YYYY-MM-DD`:
   ```python
   df["pub_date"] = df["pub_date"].str.replace("/", "-")
   df["pub_date"] = pd.to_datetime(df["pub_date"]).dt.strftime("%Y-%m-%d")
   ```

The set of PMIDs that survive this step becomes `clean_pmids` — a critical variable used to keep the other two tables in sync.

### 🔑 `transform_authors(raw_data, clean_pmids)` and `transform_keywords(raw_data, clean_pmids)` — referential integrity pattern

Both functions loop over **the original raw records** (not the already-cleaned articles DataFrame), and explicitly skip any record whose PMID didn't survive article-level dedup:

```python
if pmid not in clean_pmids:
    continue
```

This is how referential integrity is enforced *before* the data ever reaches MySQL: authors and keywords can never reference a PMID that doesn't exist in the clean `articles` table.

**Authors-specific cleaning:**
- Casing: `.str.title()` on `first_name`, `last_name`, `affiliation`.
- Missing affiliation: empty string → `"Unknown"`.
- Dedup: `drop_duplicates(subset=["pmid", "first_name", "last_name"], keep="first")` — removes the same author listed twice on one article.

**Keywords-specific cleaning:**
- Standardize to lowercase + stripped.
- Dedup: `drop_duplicates(subset=["pmid", "keyword"], keep="first")` — removes repeated keywords on the same article.

### ⚠️ Known, intentional quirk: `author_id` / `keyword_id` in the CSVs

Both `transform_authors()` and `transform_keywords()` generate sequential integer IDs during processing (`author_id = 1, 2, 3...`, reassigned again after dedup via `range(1, len(df) + 1)`). These IDs **are written into the CSV files**, but they are **not used by `load_to_mysql.py`** — the `INSERT` statements for `authors` and `keywords` don't even mention `author_id`/`keyword_id` as columns. MySQL's `AUTO_INCREMENT` generates the real IDs at load time.

💡 **Why keep them then?** They're purely for internal bookkeeping/debugging during the transform step (e.g. to eyeball the CSV and count rows, or trace a dedup issue) — not a bug, just a leftover convenience column that the load step ignores by design.

### 🔑 `save_clean_data()` and directory safety

```python
os.makedirs(CLEAN_DATA_DIR, exist_ok=True)
articles_df.to_csv(os.path.join(CLEAN_DATA_DIR, "articles.csv"), index=False)
```

The `os.makedirs(..., exist_ok=True)` call means a fresh clone of this repo (with no `clean_data/` folder yet) won't crash on first run — the directory is created automatically before the CSVs are written.

💡 **The Simple Version:** Transform's job is "make the data trustworthy and internally consistent" — no dupes, no nulls where they'd break things, consistent formatting, and every author/keyword provably tied to a real article.

---

## 4. Load Stage

### 🔑 Setting up MySQL from scratch (new machine walkthrough)

**Step 1 — Create the database.** In MySQL Workbench or the `mysql` CLI:
```sql
CREATE DATABASE pubmed_schema;
```

**Step 2 — Run the schema.** Open and execute `sql/schema.sql`. This does `USE pubmed_schema;`, drops any old tables, then creates:

```sql
CREATE TABLE articles (
    pmid VARCHAR(20) PRIMARY KEY,
    title VARCHAR(500) NOT NULL,
    abstract TEXT,
    journal VARCHAR(200) NOT NULL,
    pub_date DATE NOT NULL,
    doi VARCHAR(100)
);

CREATE TABLE authors (
    author_id INT PRIMARY KEY AUTO_INCREMENT,
    pmid VARCHAR(20) NOT NULL,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    affiliation VARCHAR(300),
    FOREIGN KEY (pmid) REFERENCES articles(pmid) ON DELETE CASCADE
);

CREATE TABLE keywords (
    keyword_id INT PRIMARY KEY AUTO_INCREMENT,
    pmid VARCHAR(20) NOT NULL,
    keyword VARCHAR(200) NOT NULL,
    FOREIGN KEY (pmid) REFERENCES articles(pmid) ON DELETE CASCADE
);
```

Note `ON DELETE CASCADE`: deleting an article automatically deletes its authors and keywords — you never get orphaned rows.

**Step 3 — Set your `.env`.** These keys drive `DB_CONFIG` in `config.py`:

| Variable | Used for | Default (in `config.py`) |
|---|---|---|
| `MYSQL_HOST` | Host to connect to | `localhost` |
| `MYSQL_USER` | MySQL username | `root` |
| `MYSQL_PASSWORD` | MySQL password | `""` (blank) |
| `MYSQL_DATABASE` | Target database name | `pubmed_schema` |

**Step 4 — Run the loader:**
```bash
pip install mysql-connector-python
python load_to_mysql.py
```

### 🔑 What `load_to_mysql.py` actually does

It imports config from the single source of truth instead of duplicating env reads:
```python
from config import CLEAN_DATA_DIR, DB_CONFIG
```

It builds file paths with `os.path.join(CLEAN_DATA_DIR, "articles.csv")` (and same pattern for `authors.csv`, `keywords.csv`) — not hardcoded relative strings — so the script is **runnable from any working directory**, not just from inside `pubmed_etl/`.

It connects, then loads in FK-safe order — articles (parent) first, then authors, then keywords:
```python
conn   = mysql.connector.connect(**DB_CONFIG)
cursor = conn.cursor()
...
load_articles(cursor)   # Articles first (foreign key parent)
load_authors(cursor)
load_keywords(cursor)
conn.commit()
```

Each row is inserted with `INSERT IGNORE`:
```sql
INSERT IGNORE INTO articles (pmid, title, abstract, journal, pub_date, doi)
VALUES (%s, %s, %s, %s, %s, %s)
```

### 🔥 Why `INSERT IGNORE` matters: idempotency

Because `pmid` is the `PRIMARY KEY` on `articles`, a plain `INSERT` would throw a duplicate-key error on re-run. `INSERT IGNORE` instead **silently skips** any row whose primary key already exists, and MySQL sets `cursor.rowcount` to `0` for skipped rows (which is how `load_articles()` counts only genuinely *new* inserts). This makes **re-running `load_to_mysql.py` completely safe** — run it once, run it ten times, you'll never get duplicate articles.

⚠️ **Watch out:** `authors` and `keywords` don't have a natural unique constraint (their PK is the auto-increment ID, not `pmid` + name/keyword), so `INSERT IGNORE` there is really only protecting against literal duplicate rows across separate `load_to_mysql.py` runs *of the same CSV*. If you re-run `transform.py` and get a differently-ordered but same-content CSV, `INSERT IGNORE` on authors/keywords won't catch semantic dupes the way it does for `articles`. In practice this pipeline is used with one raw file → one transform → one load, so it isn't an issue day to day — just don't assume authors/keywords have the same hard duplicate protection as articles.

### 🔑 Security note

Using `MYSQL_USER=root` with a blank password is fine for a **personal local dev box** — nobody else can reach your machine's MySQL instance. In any real or shared environment (a team server, a cloud VM, Azure Database for MySQL, etc.), that's a real risk: create a **dedicated, least-privilege MySQL user** scoped to just `pubmed_schema` (`GRANT SELECT, INSERT, UPDATE, DELETE ON pubmed_schema.* TO 'pubmed_etl_user'@'%';`) and never use root credentials in an application's `.env`.

💡 **The Simple Version:** Load's job is "get clean CSVs into MySQL without ever creating duplicates," and `INSERT IGNORE` + a PMID primary key is what makes that guarantee hold.

---

## 5. MySQL → Power BI Handoff

### 🔑 Connecting Power BI Desktop to local MySQL

1. Install **MySQL Connector/ODBC** (Power BI's MySQL connector depends on it under the hood).
2. In Power BI Desktop: **Get Data → More… → Database → MySQL database**.
3. Server: `localhost` (or your `MYSQL_HOST`), Database: `pubmed_schema`.
4. Authenticate with your MySQL user/password (see security note above — ideally not root in a shared context).
5. Choose **Import** mode (small dataset, no need for DirectQuery) and select `articles`, `authors`, `keywords`.

### 🔑 Division of labor: SQL vs. Power Query (M) vs. DAX

This is the part people get wrong — each layer has a different job, and getting it right is what separates "someone who can drag fields onto a canvas" from someone who understands the stack.

**SQL — filter/shape at the source, before data ever leaves MySQL.**
Use a SQL statement (in the Get Data "Advanced options" query box, or a view) when you want to reduce what even crosses the wire:
```sql
SELECT a.pmid, a.title, a.journal, a.pub_date, a.doi
FROM articles a
WHERE a.pub_date >= '2023-01-01';
```
This is cheaper than pulling everything and filtering later — the database does the work it's good at.

**Power Query (M) — reshape at import time.**
Once data is in Power BI's query editor, use M for structural transforms that aren't naturally SQL's job in this context — e.g. merging `authors` and `keywords` queries against `articles` on `pmid` (Power BI's "Merge Queries", which is a GUI wrapper generating M), pivoting/unpivoting, splitting columns, or changing data types (e.g. making sure `pub_date` is recognized as a Date type, not text). Power Query transforms run once at refresh time and bake into the model.

**DAX — dynamic measures that react to filters/slicers.**
DAX is for anything that must **recompute** based on what the user has clicked/filtered in the report — it can't be pre-baked because the answer depends on runtime context. Examples using this exact schema:

```dax
Articles Per Year = COUNTROWS(articles)
```
(placed on a visual with `pub_date`'s Year on the axis — DAX recalculates per year bucket automatically)

```dax
Avg Authors Per Article =
DIVIDE(
    COUNTROWS(authors),
    DISTINCTCOUNT(authors[pmid])
)
```
This responds correctly whether the user has filtered to one journal, one year, or nothing at all — because `COUNTROWS`/`DISTINCTCOUNT` re-evaluate inside whatever filter context the report visual currently has.

🔗 **Connection:** SQL narrows what leaves the database. Power Query reshapes what Power BI imports. DAX makes numbers that live-update as the user interacts with the report. Doing a DAX-style calculation in SQL (e.g. hardcoding a "per year" query) would give you a static number that can't respond to a slicer — that's the tell for "this should have been DAX."

💡 **The Simple Version:** Filter early in SQL, reshape once in Power Query, calculate dynamically in DAX.

---

## 6. Local vs. Cloud Scaling Note

### 🔑 This local setup vs. the original cloud aspiration

The README's architecture diagram labels the Load stage "Azure Database for MySQL" and the raw storage as a "Data Lake (simulated)". That's intentional: this local build is a **stand-in** for a cloud target — the ETL *logic* (extract → transform → load) doesn't change, only *where things are hosted* does:

| Local (this repo) | Cloud analog |
|---|---|
| `raw_data/` on local disk | Azure Data Lake Storage / Blob Storage |
| Local MySQL (`pubmed_schema`) | Azure Database for MySQL (managed) |
| Power BI Desktop → local MySQL | Power BI Service → cloud data source |

### 🔗 Enterprise-scale analog: Microsoft Fabric

Microsoft Fabric bundles a **lakehouse** (raw/staged data, like `raw_data/` + `clean_data/`), a **warehouse** (SQL analytics engine, like `pubmed_schema`), and **Power BI** into one SaaS platform with shared governance and no separate infrastructure to manage. The same extract → transform → load → visualize logic in this repo maps directly onto Fabric's pipelines (Extract/Transform), Lakehouse/Warehouse (Load), and native Power BI integration (Visualize) — just at a scale and with tooling meant for teams, not one person's laptop.

💡 **The Simple Version:** This repo is the *pattern*; Azure Database for MySQL and Microsoft Fabric are where that same pattern goes when it needs to run for a real organization instead of one person's machine.

---

## 7. Running / Re-running the Pipeline

### 🔑 Run stages individually

```bash
python extract.py         # Step 1: pull from PubMed → raw_data/
python transform.py       # Step 2: clean → clean_data/
python load_to_mysql.py   # Step 3: load → MySQL pubmed_schema
```

### 🔑 Run the full pipeline in one shot

```bash
python run_pipeline.py
```

This calls, in order: `extract_to_data_lake()` → `load_raw_data()` + `transform_articles()` + `transform_authors()` + `transform_keywords()` + `save_clean_data()` + `print_data_quality_report()` → `load_articles()` + `load_authors()` + `load_keywords()` + `conn.commit()`.

### ⚠️ Troubleshooting

**"Connection failed" / MySQL errors on load:**
- Is MySQL actually running? (`mysqld` process / MySQL service started)
- Check `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE` in `.env` — these feed `DB_CONFIG` in `config.py`.
- Did you run `sql/schema.sql` yet? `load_to_mysql.py` needs the tables to already exist — it doesn't create them.

**`ValueError: PUBMED_EMAIL is required`:**
- Add `PUBMED_EMAIL` to `.env`. This is enforced in `extract_to_data_lake()` — the pipeline refuses to hit NCBI without it.

**`[WARN] No PUBMED_API_KEY set`:**
- Not fatal — extract still runs, just capped at 3 req/sec instead of 10. Add `PUBMED_API_KEY` to speed it up.

**`FileNotFoundError: No raw data found! Run extract.py first.`:**
- `transform.py` found no files matching `raw_data/pubmed_raw_*.json`. Run `extract.py` first.

**Transform picked the wrong/an old raw file:**
- Remember `load_raw_data()` uses `max(raw_files)` — a lexicographic string comparison, not a true file-modified-time check. It only works because filenames are zero-padded timestamps (`pubmed_raw_YYYYMMDD_HHMMSS.json`). If you ever rename a raw file or change the naming convention, this can silently grab the wrong "latest" file. Currently safe as long as the naming convention holds — but don't assume it's using real file metadata.

**CSVs have `author_id`/`keyword_id` columns but MySQL's IDs don't match them:**
- This is expected, not a bug. `transform.py` generates its own sequential IDs for internal bookkeeping during cleaning, but `load_to_mysql.py`'s `INSERT` statements never reference `author_id`/`keyword_id` — MySQL's `AUTO_INCREMENT` assigns the real IDs at insert time. Don't try to cross-reference the CSV's ID column with what ends up in MySQL.

**Re-ran the pipeline and got duplicate rows anyway:**
- `articles` is protected by `INSERT IGNORE` + PMID primary key — true duplicates there are impossible. `authors`/`keywords` only dedup within a single load's CSV content (see Section 4) — if you suspect drift, it's safest to re-run the full pipeline from a fresh `extract.py` snapshot rather than mixing CSVs from different transform runs.

💡 **The Simple Version:** Run each stage on its own while developing/debugging; use `run_pipeline.py` once everything's stable and you just want fresh data end to end.
