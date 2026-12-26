# PubMed ETL Pipeline

A Python pipeline that pulls medical research papers from [PubMed](https://pubmed.ncbi.nlm.nih.gov/), cleans them, and loads them into a relational MySQL database that is ready for SQL analysis or a Power BI dashboard.

**Stack:** Python, pandas, Biopython (NCBI Entrez API), MySQL, pytest

```mermaid
flowchart LR
    A[PubMed API] -->|extract.py| B[(raw_data<br/>timestamped JSON)]
    B -->|transform.py| C[(clean_data<br/>CSV)]
    C -->|load_to_mysql.py| D[(MySQL)]
    D --> E[SQL / Power BI]
```

## What it does

1. **Extract.** Searches PubMed for any topic, fetches the records in batches within NCBI's rate limits, and saves an untouched JSON snapshot. Raw data is never edited, so every result can be reproduced.
2. **Transform.** Removes duplicates, fills missing values, standardizes dates and text, then splits the nested records into three linked tables.
3. **Load.** Inserts everything in one transaction. Any error rolls the whole load back, and running it twice never creates duplicates.

The sample data in this repo comes from the search "machine learning cancer detection":

| Articles | Authors | Keywords | Journals |
| --- | --- | --- | --- |
| 100 | 684 | 624 | 72 |

## Data model

```mermaid
erDiagram
    ARTICLES ||--o{ AUTHORS : "written by"
    ARTICLES ||--o{ KEYWORDS : "tagged with"
    ARTICLES {
        varchar pmid PK
        varchar title
        text abstract
        varchar journal
        date pub_date
        varchar doi
    }
    AUTHORS {
        int author_id PK
        varchar pmid FK
        varchar first_name
        varchar last_name
        text affiliation
    }
    KEYWORDS {
        int keyword_id PK
        varchar pmid FK
        varchar keyword
    }
```

## Run it

You need Python 3.11+ and a MySQL server.

```bash
git clone https://github.com/AChavez1010/pubmed_etl.git
cd pubmed_etl
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add your email and MySQL login
```

Create the tables (this drops any existing copies first), then run all three steps:

```bash
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS pubmed_schema CHARACTER SET utf8mb4"
mysql -u root -p pubmed_schema < sql/schema.sql
python run_pipeline.py
```

To try it without calling PubMed, run `python transform.py` and `python load_to_mysql.py`. They use the sample data already in the repo.

Change `PUBMED_QUERY` in `.env` to study a different topic.

## Ask it questions

[`sql/analysis_queries.sql`](sql/analysis_queries.sql) goes from simple lookups to joins, grouping and subqueries. For example, the most common keywords:

```sql
SELECT keyword, COUNT(*) AS frequency
FROM keywords
GROUP BY keyword
ORDER BY frequency DESC
LIMIT 3;
```

| keyword | frequency |
| --- | --- |
| machine learning | 42 |
| artificial intelligence | 19 |
| deep learning | 16 |

## Tests

```bash
pip install pytest
pytest
```

The tests cover date parsing, deduplication, missing values and keeping the three tables linked. They need no network or database.

## Project layout

```
extract.py            Step 1: PubMed to raw JSON
transform.py          Step 2: raw JSON to clean CSVs
load_to_mysql.py      Step 3: clean CSVs to MySQL
run_pipeline.py       All three steps in one go
config.py             Settings, read from .env
sql/                  Schema and analysis queries
tests/                Unit tests
docs/                 Step-by-step guide and learning notes
```

Article records come from PubMed, a service of the U.S. National Library of Medicine. Abstracts belong to their authors and publishers.
