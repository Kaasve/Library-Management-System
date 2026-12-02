# Relational schema and database constraints

The SQLite table names below were read from the live `db.sqlite3`. Django
uses the listed key columns as actual primary and foreign keys.

```text
library_members(
  id PK, name, email, phone, dob, department, membership, category,
  comments, id_card, profile_photo
)

djangoapp_category(
  category_id PK, category_name UNIQUE, description
)

djangoapp_memberinterest(
  id PK, member_id FK -> library_members.id,
  category_id FK -> djangoapp_category.category_id,
  UNIQUE(member_id, category_id)
)

djangoapp_book(
  book_id PK, isbn UNIQUE, title, publisher, publication_year, edition,
  language, description, category_id FK -> djangoapp_category.category_id
)

djangoapp_author(
  author_id PK, author_name, biography, nationality
)

djangoapp_bookauthor(
  id PK, book_id FK -> djangoapp_book.book_id,
  author_id FK -> djangoapp_author.author_id,
  UNIQUE(book_id, author_id)
)

djangoapp_bookcopy(
  copy_id PK, book_id FK -> djangoapp_book.book_id, accession_number UNIQUE,
  shelf_location, condition, availability_status, acquisition_date
)

djangoapp_loan(
  loan_id PK, member_id FK -> library_members.id,
  copy_id FK -> djangoapp_bookcopy.copy_id,
  issue_date, due_date, return_date NULL, loan_status
)

djangoapp_reservation(
  reservation_id PK, member_id FK -> library_members.id,
  book_id FK -> djangoapp_book.book_id,
  reservation_date, reservation_status, expiry_date NULL
)

djangoapp_fine(
  fine_id PK, loan_id UNIQUE FK -> djangoapp_loan.loan_id,
  amount, reason, payment_status, created_at, paid_at NULL
)
```

## Enforced constraints

- `djangoapp_category.category_name`, `djangoapp_book.isbn`, and
  `djangoapp_bookcopy.accession_number` are unique.
- `djangoapp_bookauthor(book_id, author_id)` and
  `djangoapp_memberinterest(member_id, category_id)` are unique pairs.
- `uq_copy_one_open_loan` is a partial unique index on `loan.copy_id` where
  `return_date IS NULL`.
- `uq_active_member_book_reservation` is a partial unique index on
  `(reservation.member_id, reservation.book_id)` where status is `active`.
- `djangoapp_fine.loan_id` is unique.
- `ck_book_publication_year_range` requires publication years from 1400
  through 2100.
- `ck_loan_due_on_or_after_issue` and
  `ck_loan_return_on_or_after_issue` enforce loan date ordering.
- `ck_reservation_expiry_after_created` requires a non-null expiry date to
  fall on or after the reservation date.
- `ck_fine_amount_nonnegative` requires `amount >= 0`.
- Foreign keys connect all managed circulation rows to their parent rows.

`library_members` is unmanaged and pre-existed this application's migrations.
Its live schema has nullable member columns and does not have a physical
unique constraint on email, even though the Django model declares the field
unique. The application checks duplicate member email in its forms. This
legacy table is referenced by foreign keys and must be present before applying
the migration that backfills member interests.

Required model fields are non-null in managed tables; optional strings use an
empty string rather than SQL NULL, while `return_date`, `expiry_date` and
`paid_at` are nullable. ORM defaults populate statuses, language and
acquisition dates. The SQLite constraints shown above were verified in
`db.sqlite3` after migrations `0004` and `0005`.
