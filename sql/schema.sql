-- ============================================================
-- PUBMED ETL - STEP 3: LOAD (Database Schema)
-- ============================================================
-- Run this in MySQL Workbench to create your database and tables.
-- After creating the tables, use load_to_mysql.py to insert data.
--
-- These 3 tables are LINKED by PMID (foreign key):
--   articles.pmid  ←→  authors.pmid
--   articles.pmid  ←→  keywords.pmid
-- ============================================================

-- Use the locally created pubmed_schema database
USE pubmed_schema;

-- ============================================================
-- TABLE 1: ARTICLES (main table)
-- Each article has a unique PMID
-- ============================================================
DROP TABLE IF EXISTS keywords;
DROP TABLE IF EXISTS authors;
DROP TABLE IF EXISTS articles;

CREATE TABLE articles (
    pmid VARCHAR(20) PRIMARY KEY,          -- Unique article ID
    title VARCHAR(500) NOT NULL,           -- Article title
    abstract TEXT,                          -- Article abstract (can be long)
    journal VARCHAR(200) NOT NULL,         -- Journal name
    pub_date DATE,                         -- Publication date (null if PubMed gives none)
    doi VARCHAR(100)                       -- Digital Object Identifier
);

-- ============================================================
-- TABLE 2: AUTHORS (linked table)
-- Multiple authors per article, linked by PMID (foreign key)
-- ============================================================
CREATE TABLE authors (
    author_id INT PRIMARY KEY AUTO_INCREMENT,  -- Unique author entry ID
    pmid VARCHAR(20) NOT NULL,                 -- Links to articles table
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    affiliation TEXT,                          -- University/institution (some run past 800 characters)
    UNIQUE KEY uq_author (pmid, first_name, last_name),  -- Makes re-runs safe
    FOREIGN KEY (pmid) REFERENCES articles(pmid)
        ON DELETE CASCADE
);

-- ============================================================
-- TABLE 3: KEYWORDS (detail table)
-- Multiple keywords per article, linked by PMID
-- ============================================================
CREATE TABLE keywords (
    keyword_id INT PRIMARY KEY AUTO_INCREMENT,  -- Unique keyword entry ID
    pmid VARCHAR(20) NOT NULL,                  -- Links to articles table
    keyword VARCHAR(200) NOT NULL,              -- The keyword itself
    UNIQUE KEY uq_keyword (pmid, keyword),      -- Makes re-runs safe
    FOREIGN KEY (pmid) REFERENCES articles(pmid)
        ON DELETE CASCADE
);

-- ============================================================
-- VERIFY: Show the tables we just created
-- ============================================================
SHOW TABLES;
DESCRIBE articles;
DESCRIBE authors;
DESCRIBE keywords;
