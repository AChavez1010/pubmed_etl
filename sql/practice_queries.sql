-- ============================================================
-- PUBMED ETL - SQL PRACTICE QUERIES
-- ============================================================
-- Run these in MySQL Workbench after loading your data.
-- These cover the TOP SQL concepts for your CTO interview.
--
-- REMEMBER the execution order:
--   FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT
-- ============================================================

USE pubmed_schema;


-- ============================================================
-- LEVEL 1: BASIC SELECT + WHERE (The Fundamentals)
-- ============================================================

-- Q1: Get all articles
SELECT * FROM articles;

-- Q2: Get just titles and journals
SELECT title, journal FROM articles;

-- Q3: Find articles published after March 2024
SELECT title, pub_date
FROM articles
WHERE pub_date > '2024-03-01';

-- Q4: Find articles from a specific journal
SELECT title, pub_date
FROM articles
WHERE journal = 'Nature Medicine';

-- Q5: Find articles with "cancer" in the title (LIKE = pattern matching)
SELECT title, journal
FROM articles
WHERE title LIKE '%Cancer%';

-- Q6: Count total articles
SELECT COUNT(*) AS total_articles FROM articles;


-- ============================================================
-- LEVEL 2: JOINs (The #1 Interview Question)
-- ============================================================

-- Q7: Get articles WITH their authors (INNER JOIN)
-- This is like joining campaigns with clients on campaign_id
SELECT
    a.title,
    a.journal,
    au.first_name,
    au.last_name,
    au.affiliation
FROM articles a
INNER JOIN authors au ON a.pmid = au.pmid;

-- Q8: Get articles with their keywords
SELECT
    a.title,
    k.keyword
FROM articles a
INNER JOIN keywords k ON a.pmid = k.pmid
ORDER BY a.title;

-- Q9: FULL picture - articles + authors + keywords (double JOIN!)
-- This is like: campaign_source + client_info + case_details
SELECT
    a.title,
    a.journal,
    au.first_name,
    au.last_name,
    k.keyword
FROM articles a
INNER JOIN authors au ON a.pmid = au.pmid
INNER JOIN keywords k ON a.pmid = k.pmid
ORDER BY a.title, au.last_name;

-- Q10: Find all articles by a specific author
SELECT
    a.title,
    a.journal,
    a.pub_date
FROM articles a
INNER JOIN authors au ON a.pmid = au.pmid
WHERE au.last_name = 'Chen' AND au.first_name = 'Sarah';


-- ============================================================
-- LEVEL 3: GROUP BY + AGGREGATES (Analysis Power)
-- ============================================================

-- Q11: How many articles per journal?
SELECT
    journal,
    COUNT(*) AS article_count
FROM articles
GROUP BY journal
ORDER BY article_count DESC;

-- Q12: How many authors per article?
SELECT
    a.title,
    COUNT(au.author_id) AS author_count
FROM articles a
INNER JOIN authors au ON a.pmid = au.pmid
GROUP BY a.title
ORDER BY author_count DESC;

-- Q13: Which affiliations produce the most research?
SELECT
    au.affiliation,
    COUNT(DISTINCT au.pmid) AS articles_contributed
FROM authors au
GROUP BY au.affiliation
ORDER BY articles_contributed DESC;

-- Q14: Most common keywords across all articles
SELECT
    keyword,
    COUNT(*) AS frequency
FROM keywords
GROUP BY keyword
ORDER BY frequency DESC
LIMIT 10;


-- ============================================================
-- LEVEL 4: HAVING (Filtering AFTER Grouping)
-- ============================================================

-- Q15: Journals that published MORE than 1 article
-- WHERE filters BEFORE grouping, HAVING filters AFTER
SELECT
    journal,
    COUNT(*) AS article_count
FROM articles
GROUP BY journal
HAVING COUNT(*) > 1;

-- Q16: Authors who contributed to more than 1 article
-- This finds your "power researchers" - like finding your top clients
SELECT
    au.first_name,
    au.last_name,
    COUNT(DISTINCT au.pmid) AS articles_contributed
FROM authors au
GROUP BY au.first_name, au.last_name
HAVING COUNT(DISTINCT au.pmid) > 1
ORDER BY articles_contributed DESC;


-- ============================================================
-- LEVEL 5: SUBQUERIES (Queries Inside Queries)
-- ============================================================

-- Q17: Articles that have MORE authors than average
SELECT title, pmid
FROM articles
WHERE pmid IN (
    SELECT pmid
    FROM authors
    GROUP BY pmid
    HAVING COUNT(*) > (
        SELECT AVG(author_count)
        FROM (
            SELECT COUNT(*) AS author_count
            FROM authors
            GROUP BY pmid
        ) AS avg_table
    )
);

-- Q18: Find the journal with the most recent publication
SELECT title, journal, pub_date
FROM articles
WHERE pub_date = (SELECT MAX(pub_date) FROM articles);


-- ============================================================
-- LEVEL 6: REAL-WORLD INTERVIEW SCENARIOS
-- ============================================================

-- SCENARIO 1: "Find the top 3 most prolific authors"
-- (Like: find top 3 campaign sources by deal count)
SELECT
    au.first_name,
    au.last_name,
    au.affiliation,
    COUNT(DISTINCT au.pmid) AS total_articles
FROM authors au
GROUP BY au.first_name, au.last_name, au.affiliation
ORDER BY total_articles DESC
LIMIT 3;

-- SCENARIO 2: "Which keywords appear in articles from The Lancet?"
-- (Like: what campaign sources are associated with closed deals?)
SELECT DISTINCT
    k.keyword,
    a.journal
FROM keywords k
INNER JOIN articles a ON k.pmid = a.pmid
WHERE a.journal = 'The Lancet'
ORDER BY k.keyword;

-- SCENARIO 3: "Give me a full research report card for Sarah Chen"
-- (Like: give me full client journey from campaign to case status)
SELECT
    au.first_name,
    au.last_name,
    a.title,
    a.journal,
    a.pub_date,
    GROUP_CONCAT(k.keyword SEPARATOR ', ') AS all_keywords
FROM authors au
INNER JOIN articles a ON au.pmid = a.pmid
LEFT JOIN keywords k ON a.pmid = k.pmid
WHERE au.first_name = 'Sarah' AND au.last_name = 'Chen'
GROUP BY au.first_name, au.last_name, a.title, a.journal, a.pub_date
ORDER BY a.pub_date DESC;

-- SCENARIO 4: "Monthly publication breakdown"
-- (Like: monthly lead/deal breakdown by campaign)
SELECT
    DATE_FORMAT(pub_date, '%Y-%m') AS pub_month,
    COUNT(*) AS articles_published,
    GROUP_CONCAT(journal SEPARATOR ', ') AS journals
FROM articles
GROUP BY pub_month
ORDER BY pub_month;


-- ============================================================
-- BONUS: Questions the CTO might ask you to write live
-- ============================================================

-- "Write a query to find articles that have no keywords"
-- (Uses LEFT JOIN - returns ALL articles even without keyword matches)
SELECT a.title, a.journal
FROM articles a
LEFT JOIN keywords k ON a.pmid = k.pmid
WHERE k.keyword_id IS NULL;

-- "What's the difference between INNER JOIN and LEFT JOIN?"
-- INNER JOIN: only returns rows with matches in BOTH tables
-- LEFT JOIN: returns ALL rows from left table + matches from right
--            (NULL where no match exists)
