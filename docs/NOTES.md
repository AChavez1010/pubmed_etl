/f/

# PubMed ETL - Learning Notes

A running cheat sheet of concepts learned while building and dissecting this pipeline.

---

## Python Syntax (Coming from JavaScript)

### Comments

```python
# this is a single line comment (like // in JS)

"""
this is a multi-line comment (like /* */ in JS)
called a docstring when it's at the top of a file or function
"""
```

### Imports

```python
import os                        # import whole library (like import React from 'react')
from datetime import datetime    # import one specific thing (like import { useState } from 'react')
```

---

## Config & Environment Variables 🔑

### The `.env` File

A plain text file that holds your **secrets** (passwords, API keys, etc.).
It lives in your project folder but is **NEVER committed to GitHub**.

```
# .env
DB_HOST=your-server.mysql.database.azure.com
DB_USER=adminuser
DB_PASSWORD=supersecretpassword123
DB_NAME=pubmed_etl
```

⚠️ **NEVER hardcode secrets in your actual code files.**
If you put `password="supersecretpassword123"` in `config.py` and push to GitHub — it's exposed. Forever. Even if you delete it later, git history keeps it.

🔗 **JS equivalent:** Same exact thing. Your React/Node projects already use `.env` files. Same idea, same rules.

💡 **Simple Version:** `.env` is a locked box that holds your secrets. The code never holds the secrets directly — it just knows how to open the box.

---

### `import os` 🔑

Gives Python access to **environment variables** on your computer.
Environment variables are key-value pairs your operating system stores in memory.

```python
import os   # unlock the door to your computer's environment variables
```

🔗 **JS equivalent:** In Node.js you don't need to import anything — `process.env` is always available. In Python you need `import os` first.

💡 **Simple Version:** `os` is Python's way of talking to your computer's operating system. Import it first, then you can reach for env vars.

---

### `load_dotenv()` 💡

Reads the **`.env` FILE** and loads it into your computer's environment variables.
It must run **BEFORE** you call `os.getenv()` — otherwise there's nothing to grab.

```python
from dotenv import load_dotenv

load_dotenv()   # reads .env file → dumps everything into environment variables
```

🔗 **JS equivalent:** In Node/React projects, tools like Vite or `dotenv` package do this automatically. In Python you have to call it yourself.

⚠️ **Order matters!** `load_dotenv()` first, THEN `os.getenv()`. Always.

💡 **Simple Version:** `load_dotenv()` opens the locked box (`.env`) and puts all the secrets on the table so Python can see them.

---

### `os.getenv("VARIABLE_NAME")` 🔑

**Reaches into environment variables and grabs a value by name.**
This is the move. This is the one.

```python
import os
from dotenv import load_dotenv

load_dotenv()

host = os.getenv("DB_HOST")       # grabs "your-server.mysql.database.azure.com"
password = os.getenv("DB_PASSWORD")  # grabs "supersecretpassword123"
```

🔗 **JS equivalent:** `process.env.DB_HOST` — exact same thing, different syntax.

```javascript
// JavaScript
const host = process.env.DB_HOST;

# Python
host = os.getenv("DB_HOST")
```

💡 **Simple Version:** `os.getenv()` says "go get that from the env". It reaches in and grabs it by name.

---

### The `config.py` Pattern — The Receptionist 🔥

`config.py` is the **single source of truth** for all settings.
Think of it as the receptionist at the front desk — everyone goes THROUGH the receptionist, nobody goes digging through the back office themselves.

```python
# config.py
import os
from dotenv import load_dotenv

load_dotenv()   # open the .env box first

# Now give everything a clear, usable name
DB_HOST = os.getenv("DB_HOST")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")
```

Then every other file imports from `config.py` — **NOT** from `.env` directly:

```python
# extract.py, transform.py, load_to_mysql.py — they all do this:
from config import DB_HOST, DB_USER, DB_PASSWORD, DB_NAME
```

🔗 **JS equivalent:** Not always done in JS, but same concept — a central `config.js` that exports all your env vars with clean names.

⚠️ **Why not just call `os.getenv()` in every file?**

- You'd have to call `load_dotenv()` in EVERY file
- If you rename a variable in `.env`, you'd have to update every file
- `config.py` = one update, everywhere fixed

💡 **Simple Version:** `config.py` is the receptionist. It reads the secrets once, gives them clean names, and hands them out to whoever asks. Nobody else talks to the `.env` directly.

---

### The Full Flow 🔥

```
.env file (holds your secrets)
    ↓
load_dotenv() — opens the file, loads secrets into environment variables
    ↓
os.getenv("VARIABLE_NAME") — grabs each value by name
    ↓
config.py — names them all in one place, single source of truth
    ↓
extract.py / transform.py / load_to_mysql.py — all import from config.py
```

🔗 **JS equivalent full flow:**

```
.env file
    ↓
Vite / dotenv package loads it automatically
    ↓
process.env.VARIABLE_NAME — grabs values
    ↓
(optional config.js that re-exports them with clean names)
    ↓
any other file imports from config.js
```

💡 **Simple Version:** Secrets live in `.env`. `load_dotenv()` opens it. `os.getenv()` grabs from it. `config.py` names everything. Everyone else imports from `config.py`. Clean chain, no secrets exposed.

---

## Key Concepts

### What is a Data Lake?

Raw, untouched data storage. Like the original footage from a camera — you never edit it.
In this project: the `raw_data/` folder holds timestamped JSON files that are NEVER modified.
If something breaks downstream, you always have the original to go back to.

### What is ETL?

- **E**xtract — pull raw data from a source (PubMed API)
- **T**ransform — clean and structure it (pandas)
- **L**oad — insert into a database (Azure MySQL)

### What is a Docstring?

The `"""` block at the top of a Python file or function.
Not code that runs — just documentation explaining what the file/function does.
Every file in this project has one.

### What is config.py?

The single source of truth for all settings.
Instead of hardcoding values like API keys or database passwords in every file,
you store them in `.env` and `config.py` reads them all in one place.
Every other file imports from config.py.

### What is INSERT IGNORE?

When loading data into MySQL, `INSERT IGNORE` skips a row if it already exists.
Together with a unique key on each table, this makes the pipeline safe to re-run without duplicating data.

### What is a Foreign Key?

A column in one table that links to the primary key of another table.
In this project: `authors.pmid` links back to `articles.pmid`
This is how you know which author wrote which article.

### What is Schema Alignment?

The fields you extract in Python MUST match the columns in your MySQL table.
If you extract `pub_date` but your table column is called `publication_date` — it breaks.
You control both sides: the extract code AND the schema.

---

## The Pipeline Flow

```
PubMed API
    ↓  extract.py
raw_data/pubmed_raw_TIMESTAMP.json   ← data lake (never touch this)
    ↓  transform.py
clean_data/articles.csv
clean_data/authors.csv
clean_data/keywords.csv
    ↓  load_to_mysql.py
Azure MySQL (pubmed_etl database)
    ↓
Power BI Desktop (dashboards)
```

---

## The 3 Tables

| Table    | Purpose             | Key Columns                                                   |
| -------- | ------------------- | ------------------------------------------------------------- |
| articles | One row per paper   | pmid (PK), title, abstract, journal, pub_date, doi            |
| authors  | Many rows per paper | author_id (PK), pmid (FK), first_name, last_name, affiliation |
| keywords | Many rows per paper | keyword_id (PK), pmid (FK), keyword                           |

All 3 linked by `pmid` (foreign key). One article → many authors, many keywords.

---

## Real Numbers From Our Run

- Search query: "machine learning cancer detection"
- Total papers on PubMed: 11,812
- Articles extracted: 100
- Authors loaded: 710
- Keywords loaded: 542
- Unique journals: 80

---

## Azure Setup

- Service: Azure Database for MySQL Flexible Server (B1MS free tier)
- Endpoint: `your-server.mysql.database.azure.com`
- SSL: automatically enabled
- Firewall: whitelist your IP — update it when your home IP changes

---

*This file gets updated as we learn new concepts. Add to it as we go.*
