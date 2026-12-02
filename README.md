# Library Management System

A web-based **Library Management System** developed using Django and SQLite to simplify and automate library operations. The application provides separate interfaces for administrators and users, making it easier to manage books, members, borrowing activities, reservations, and fines.

## Project Overview

The Library Management System is designed to manage the day-to-day activities of a university library through a centralized web application.

Administrators can manage library resources and monitor transactions, while registered users can browse books, reserve books, and view their borrowing information.

The system uses Django for backend development, SQLite for database management, and HTML, CSS, and JavaScript for the user interface.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Django | Web application framework |
| SQLite | Database management |
| HTML5 | Page structure |
| CSS3 | Styling and layout |
| JavaScript | Client-side functionality |
| AJAX / Fetch API | Asynchronous data retrieval |
| Git and GitHub | Version control and project hosting |

## Key Features

### 1. User Authentication and Role Management
- User registration and login.
- Secure authentication using Django.
- Separate Admin and User roles.
- Role-based access control.

### 2. Book Management
- Add, view, edit, and delete book records.
- Manage authors and book categories.
- Maintain individual physical book copies.
- View book availability.

### 3. Member Management
- Register and manage library members.
- Store member details.
- Upload profile photographs and ID card documents.
- View member information.

### 4. Loan and Return Management
- Issue books to registered members.
- Record book borrowing and return details.
- Track loan due dates.
- Manage active and completed loans.

### 5. Reservation Management
- Allow users to reserve books.
- Track reservation status.
- Process reservations in FIFO order (First In, First Out).

### 6. Fine Management
- Identify overdue book returns.
- Calculate fines based on overdue days and the configured daily fine rate.
- Track unpaid and paid fines.
- Update fine payment status.


## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Django | Web application framework |
| SQLite | Database management |
| HTML5 | Page structure |
| CSS3 | Styling and layout |
| JavaScript | Client-side functionality |
| AJAX / Fetch API | Asynchronous data retrieval |
| Git and GitHub | Version control and project hosting |

## Database Design

The project uses a relational database structure to organize library information and maintain relationships between records.

The main database entities include:

- **Library Members:** Stores member information.
- **Book:** Stores book details.
- **BookCopy:** Maintains individual physical copies of books.
- **Loan:** Stores book issue and return transactions.
- **Reservation:** Maintains book reservation records.
- **Fine:** Stores overdue fine and payment information.





