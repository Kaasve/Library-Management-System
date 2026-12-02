-- Library Management System SQL demonstration
-- Tables and columns verified against db.sqlite3 on 2026-11-27.
-- Run read-only queries directly. Q11 and Q12 use a temporary SAVEPOINT and
-- roll back their clearly marked SQL Demo Category row before finishing.
-- Back up the database before experimenting with any changes of your own.

-- Query 1: SELECT all book records.
-- Purpose: Inspect the catalogue and its stored bibliographic columns.
-- Expected interpretation: One row per book; an empty result means no books
-- have been entered yet.
SELECT book_id, isbn, title, publisher, publication_year, edition,
       language, description, category_id
FROM djangoapp_book
ORDER BY title;

-- Query 2: WHERE filter.
-- Purpose: Find books published from 2015 onward.
-- Expected interpretation: Only titles meeting the year condition appear.
SELECT book_id, title, publication_year, publisher
FROM djangoapp_book
WHERE publication_year >= 2015
ORDER BY publication_year DESC, title;

-- Query 3: DISTINCT and ORDER BY.
-- Purpose: List the distinct languages represented in the catalogue.
-- Expected interpretation: Each language appears once, alphabetically.
SELECT DISTINCT language
FROM djangoapp_book
ORDER BY language COLLATE NOCASE;

-- Query 4: Aggregate functions.
-- Purpose: Summarize fine count and amounts.
-- Expected interpretation: SUM/AVG/MIN/MAX describe recorded fines; NULL
-- amounts mean there are no fine records yet.
SELECT COUNT(*) AS fine_count,
       COALESCE(SUM(amount), 0) AS total_fines,
       AVG(amount) AS average_fine,
       MIN(amount) AS smallest_fine,
       MAX(amount) AS largest_fine
FROM djangoapp_fine;

-- Query 5: GROUP BY.
-- Purpose: Count books and available physical copies by category.
-- Expected interpretation: Categories with no books remain visible with
-- zero counts because this query uses LEFT JOIN.
SELECT c.category_id,
       c.category_name,
       COUNT(DISTINCT b.book_id) AS book_count,
       SUM(CASE WHEN cp.availability_status = 'available' THEN 1 ELSE 0 END)
           AS available_copy_count
FROM djangoapp_category AS c
LEFT JOIN djangoapp_book AS b ON b.category_id = c.category_id
LEFT JOIN djangoapp_bookcopy AS cp ON cp.book_id = b.book_id
GROUP BY c.category_id, c.category_name
ORDER BY c.category_name;

-- Query 6: GROUP BY with HAVING.
-- Purpose: Find categories containing at least two books.
-- Expected interpretation: Only category groups that satisfy the aggregate
-- threshold are returned.
SELECT c.category_name, COUNT(b.book_id) AS book_count
FROM djangoapp_category AS c
INNER JOIN djangoapp_book AS b ON b.category_id = c.category_id
GROUP BY c.category_id, c.category_name
HAVING COUNT(b.book_id) >= 2
ORDER BY book_count DESC, c.category_name;

-- Query 7: INNER JOIN between books and their categories.
-- Purpose: Display each book with its normalized category name.
-- Expected interpretation: Every result has a matching category row.
SELECT b.book_id, b.title, b.isbn, c.category_name
FROM djangoapp_book AS b
INNER JOIN djangoapp_category AS c ON c.category_id = b.category_id
ORDER BY c.category_name, b.title;

-- Query 8: JOIN across three tables.
-- Purpose: List the author or authors linked to each book through the
-- explicit many-to-many junction table.
-- Expected interpretation: A book with multiple authors appears once per
-- author relationship.
SELECT b.title, a.author_name
FROM djangoapp_book AS b
INNER JOIN djangoapp_bookauthor AS ba ON ba.book_id = b.book_id
INNER JOIN djangoapp_author AS a ON a.author_id = ba.author_id
ORDER BY b.title, a.author_name;

-- Query 9: LEFT JOIN.
-- Purpose: Show every book, including books without any physical copies.
-- Expected interpretation: copy_count is zero where no BookCopy row exists.
SELECT b.book_id,
       b.title,
       COUNT(cp.copy_id) AS copy_count,
       SUM(CASE WHEN cp.availability_status = 'available' THEN 1 ELSE 0 END)
           AS available_copy_count
FROM djangoapp_book AS b
LEFT JOIN djangoapp_bookcopy AS cp ON cp.book_id = b.book_id
GROUP BY b.book_id, b.title
ORDER BY b.title;

-- Query 10: Subquery.
-- Purpose: Find members with an overdue, unreturned loan.
-- Expected interpretation: Only existing members with a matching overdue
-- loan appear; the result is empty when none are overdue.
SELECT m.id, m.name, m.email
FROM library_members AS m
WHERE m.id IN (
    SELECT l.member_id
    FROM djangoapp_loan AS l
    WHERE l.loan_status = 'overdue'
      AND l.return_date IS NULL
)
ORDER BY m.name;

-- Query 11: INSERT plus verification, isolated in a rollback-only savepoint.
-- Purpose: Demonstrate a safe Category insert and verify its values.
-- Expected interpretation: The SELECT shows the SQL Demo row during this
-- block. ROLLBACK TO removes the test row, so no project data remains added.
SAVEPOINT sql_demo_insert;
INSERT OR IGNORE INTO djangoapp_category (category_name, description)
VALUES ('SQL Demo Category 2026-11-27', 'Temporary row created by Query 11.');
SELECT category_id, category_name, description
FROM djangoapp_category
WHERE category_name = 'SQL Demo Category 2026-11-27';
ROLLBACK TO sql_demo_insert;
RELEASE sql_demo_insert;

-- Query 12: UPDATE plus verification, isolated in a rollback-only savepoint.
-- Purpose: Demonstrate an UPDATE restricted to the explicitly named SQL Demo
-- category. The INSERT OR IGNORE provides the test fixture if Query 11 was
-- rolled back as intended. Never remove the WHERE condition.
-- Expected interpretation: The SELECT shows the temporary updated text;
-- ROLLBACK TO discards both the update and fixture row.
SAVEPOINT sql_demo_update;
INSERT OR IGNORE INTO djangoapp_category (category_name, description)
VALUES ('SQL Demo Category 2026-11-27', 'Temporary update fixture.');
UPDATE djangoapp_category
SET description = 'Updated by SQL Query 12 for demonstration only.'
WHERE category_name = 'SQL Demo Category 2026-11-27';
SELECT category_id, category_name, description
FROM djangoapp_category
WHERE category_name = 'SQL Demo Category 2026-11-27';
ROLLBACK TO sql_demo_update;
RELEASE sql_demo_update;
