# Entity–relationship diagram

This diagram follows the live SQLite schema after migrations `0001`–`0005`.
The Member entity is the existing unmanaged `library_members` table. Django's
authentication tables are framework-owned and omitted from this library data
diagram.

```mermaid
erDiagram
    MEMBER {
        INTEGER id PK
        VARCHAR name
        VARCHAR email
        VARCHAR phone
        DATE dob
        VARCHAR department
        VARCHAR membership
        VARCHAR category "legacy preference text"
        TEXT comments
        VARCHAR id_card
        VARCHAR profile_photo
    }
    CATEGORY {
        INTEGER category_id PK
        VARCHAR category_name UK
        TEXT description
    }
    MEMBER_INTEREST {
        INTEGER id PK
        INTEGER member_id FK
        INTEGER category_id FK
    }
    BOOK {
        INTEGER book_id PK
        VARCHAR isbn UK
        VARCHAR title
        VARCHAR publisher
        SMALLINT publication_year
        VARCHAR edition
        VARCHAR language
        TEXT description
        INTEGER category_id FK
    }
    AUTHOR {
        INTEGER author_id PK
        VARCHAR author_name
        TEXT biography
        VARCHAR nationality
    }
    BOOK_AUTHOR {
        INTEGER id PK
        INTEGER book_id FK
        INTEGER author_id FK
    }
    BOOK_COPY {
        INTEGER copy_id PK
        INTEGER book_id FK
        VARCHAR accession_number UK
        VARCHAR shelf_location
        VARCHAR condition
        VARCHAR availability_status
        DATE acquisition_date
    }
    LOAN {
        INTEGER loan_id PK
        INTEGER member_id FK
        INTEGER copy_id FK
        DATE issue_date
        DATE due_date
        DATE return_date "nullable"
        VARCHAR loan_status
    }
    RESERVATION {
        INTEGER reservation_id PK
        INTEGER member_id FK
        INTEGER book_id FK
        DATE reservation_date
        VARCHAR reservation_status
        DATE expiry_date "nullable"
    }
    FINE {
        INTEGER fine_id PK
        INTEGER loan_id FK_UK
        DECIMAL amount
        VARCHAR reason
        VARCHAR payment_status
        DATETIME created_at
        DATETIME paid_at "nullable"
    }

    CATEGORY ||--o{ BOOK : classifies
    MEMBER ||--o{ MEMBER_INTEREST : has
    CATEGORY ||--o{ MEMBER_INTEREST : selected_for
    BOOK ||--o{ BOOK_AUTHOR : has_author
    AUTHOR ||--o{ BOOK_AUTHOR : writes
    BOOK ||--o{ BOOK_COPY : has_copy
    MEMBER ||--o{ LOAN : borrows
    BOOK_COPY ||--o{ LOAN : loan_history
    MEMBER ||--o{ RESERVATION : places
    BOOK ||--o{ RESERVATION : reserved
    LOAN ||--o| FINE : may_generate
```

`BOOK_AUTHOR` is the explicit Django through model for `Book.authors`. Its
unique constraint on `(book_id, author_id)` prevents duplicate links.
`MEMBER_INTEREST` similarly enforces uniqueness of `(member_id, category_id)`.
`FINE.loan_id` is a one-to-one foreign key, so a loan has at most one fine.

The `BOOK_COPY` to `LOAN` cardinality represents a copy's history over time.
The partial unique index `uq_copy_one_open_loan` restricts it to at most one
loan whose `return_date` is NULL at any moment.
