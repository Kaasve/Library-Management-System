# Library management database design

## Design decisions

The live database has one canonical member table, `library_members`. It has
one row (ID 1) and stores the existing ID card and profile photo paths. The
table is outside Django's migration state (`Member.Meta.managed = False`), so
the circulation schema will reference it without recreating or renaming it.
The current member model will be aligned to the existing `comments` column
before member forms are extended.

`db_backup_before_removing_member.sqlite3` is an older backup, not another
live member table. It contains a `djangoapp_member` table with two rows (IDs 3
and 4); those rows are not in the live database and will not be imported
implicitly. The backup will be left untouched. Before schema changes, a new,
separately named backup of the live database will be made and checked.

The design keeps the eight requested circulation entities and adds
`MemberInterest` to represent the member's existing category selections as
relations. A member can be interested in multiple categories, and a category
can be associated with multiple members. This lets the application preserve
the legacy `category` value while moving new preference writes to a normalized
join table.

## Relational schema

Names below are Django's default SQLite table names unless marked as the
existing legacy table. Django-generated integer primary keys are abbreviated
as `id`.

```text
Member (library_members; existing, unmanaged)
  PK id, name, email, phone, dob, department, membership, category,
  comments, id_card, profile_photo

Category (djangoapp_category)
  PK category_id, UQ category_name, description

MemberInterest (djangoapp_memberinterest)
  PK id, FK member_id -> library_members.id,
  FK category_id -> djangoapp_category.category_id,
  UQ (member_id, category_id)

Book (djangoapp_book)
  PK book_id, UQ isbn, title, publisher, publication_year, edition, language,
  description, FK category_id -> djangoapp_category.category_id

Author (djangoapp_author)
  PK author_id, author_name, biography, nationality

BookAuthor (djangoapp_bookauthor; explicit many-to-many through table)
  PK id, FK book_id -> djangoapp_book.book_id,
  FK author_id -> djangoapp_author.author_id, UQ (book_id, author_id)

BookCopy (djangoapp_bookcopy)
  PK copy_id, FK book_id -> djangoapp_book.book_id, UQ accession_number,
  shelf_location, condition, availability_status, acquisition_date

Loan (djangoapp_loan)
  PK loan_id, FK member_id -> library_members.id,
  FK copy_id -> djangoapp_bookcopy.copy_id,
  issue_date, due_date, return_date (nullable), loan_status

Reservation (djangoapp_reservation)
  PK reservation_id, FK member_id -> library_members.id,
  FK book_id -> djangoapp_book.book_id,
  reservation_date, reservation_status, expiry_date (nullable)

Fine (djangoapp_fine)
  PK fine_id, UQ FK loan_id -> djangoapp_loan.loan_id,
  amount, reason, payment_status, created_at, paid_at (nullable)
```

`Book.authors` is a Django `ManyToManyField` using `BookAuthor` as its
explicit `through` model. The unique pair constraints prevent duplicate
author links and duplicate member interest links.

## Relationships and cardinalities

- Category has a one-to-many relationship with Book; each book has one
  required category.
- Category has a one-to-many relationship with MemberInterest, as does
  Member. Together these implement many-to-many Member category preferences.
- Book and Author have a many-to-many relationship through BookAuthor.
- Book has a one-to-many relationship with BookCopy; each copy belongs to
  exactly one book.
- Member has a one-to-many relationship with Loan; each loan belongs to one
  member.
- BookCopy has a one-to-many relationship with Loan over time; each loan
  belongs to one copy.
- Member and Book each have a one-to-many relationship with Reservation.
- Loan has a one-to-zero-or-one relationship with Fine, enforced by a unique
  foreign key.

## Constraints and validation

The managed tables will use non-null required fields, unique ISBN, category
name and accession number, and database uniqueness on relationship pairs.
Database checks enforce the publication-year range, nonnegative fine amounts,
and loan and reservation date ordering. Partial unique indexes ensure one
open loan per copy and one active reservation per member/book pair. Status
fields use choices and defaults. Circulation availability is also checked in
services because a database check cannot express all cross-row rules.

The legacy `library_members` table has nullable columns and no physical UNIQUE
constraint on `email`, despite the current Django model declaring it unique.
It is unmanaged and contains real data and file paths, so the first schema
upgrade will not rebuild it. Duplicate member emails will be checked in
server-side forms. Any later database-level change to this legacy table needs
a separately reviewed, data-preserving migration plan.

The live member table has an integer `id` primary key suitable for foreign
keys. New FK tables will point to that table. SQLite foreign key enforcement
will be checked during migration and verified against the live schema.

## Normalization (1NF, 2NF and 3NF)

The legacy member table's `category` value was collected from checkboxes and
can contain a comma-separated list. That is a repeating group and violates
1NF. `MemberInterest` stores one member/category pair per row; the legacy text
is retained during rollout so the existing record remains readable. Books
store one category FK rather than repeating a category description. Multiple
authors are stored in `BookAuthor`, not as a comma-separated author string.

The relation `BookAuthor(book_id, author_id)` has a composite business key.
It has no descriptive non-key attributes, so there are no partial
dependencies (2NF). Other relations use a single surrogate primary key, while
pair uniqueness is enforced for junction rows. Each non-key attribute in
those tables describes that row's key.

Category descriptions belong to Category, author biographies belong to
Author, copy details belong to BookCopy, and loan/fine details belong to their
own relations. Storing these details only at their owning key avoids
transitive dependencies such as copying category names into every book or
author names into every copy. This supports 3NF and reduces insertion,
update and deletion anomalies: categories/authors can exist before a book,
their descriptions are updated once, and removing a book relation does not
erase an independently maintained author or category.

## Migration safety plan

1. Keep all existing migration files and history.
2. Create and verify a new backup of the live `db.sqlite3`; do not overwrite
   `db_backup_before_removing_member.sqlite3`.
3. Add only new managed tables and their FKs. Do not issue a delete, rename or
   create operation against `library_members`.
4. Preserve the existing member row and the `id_cards/4.jpg` and
   `profile_photos/4.jpg` files. Backfill `MemberInterest` from the legacy
   category string without clearing that string.
5. Inspect the generated migration and its SQL before applying it. If SQLite
   proposes a rebuild of `library_members` or cannot create a safe FK to it,
   stop and revise the migration plan before applying.
6. Verify the live member row, file paths, FK targets and all new table names
   after migration.

The legacy backup's two `djangoapp_member` rows are preserved in that backup
and are not copied into the live library. They may be reconciled only after
an explicit review of duplicate emails and the user's decision about those
older records.
