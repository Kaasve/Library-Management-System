from django.urls import path

from . import views

urlpatterns = [
    # Existing authentication and dashboard route names are preserved.
    path('', views.start_page, name='start'),
    path('signup/', views.signup, name='signup'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('user-dashboard/', views.user_dashboard, name='user_dashboard'),
    path('home/', views.home, name='home'),

    # Book catalogue and availability.
    path('books/', views.books, name='books'),
    path('books/add/', views.book_create, name='book_create'),
    path('books/<int:book_id>/', views.book_detail, name='book_detail'),
    path('books/<int:book_id>/edit/', views.book_edit, name='book_edit'),
    path('books/<int:book_id>/delete/', views.book_delete, name='book_delete'),
    path('books/<int:book_id>/copies/add/', views.book_copy_create, name='book_copy_create'),
    path('copies/<int:copy_id>/edit/', views.book_copy_edit, name='book_copy_edit'),
    path('copies/<int:copy_id>/delete/', views.book_copy_delete, name='book_copy_delete'),
    path('api/books/<int:book_id>/availability/', views.book_availability, name='book_availability'),
    path('books/<int:book_id>/borrow/',views.user_borrow_book,name='user_borrow_book'),

    # Member routes retain their existing URL names and parameters.
    path('register/', views.register, name='register'),
    path('members/', views.members, name='members'),
    path('edit-member/<int:id>/', views.edit_member, name='edit_member'),
    path('delete-member/<int:id>/', views.delete_member, name='delete_member'),
    path('personal-details/', views.personal_details, name='personal_details'),

    # Circulation.
    path('loans/', views.loans, name='loans'),
    path('my/loans/', views.my_loans, name='my_loans'),
    path('loans/issue/', views.loan_create, name='loan_create'),
    path('loans/<int:loan_id>/return/', views.loan_return, name='loan_return'),
    path('my/loans/<int:loan_id>/return/', views.user_return_book, name='user_return_book'),
    path('reservations/', views.reservations, name='reservations'),
    path('my/reservations/', views.my_reservations, name='my_reservations'),
    path('books/<int:book_id>/reserve/', views.reservation_create, name='reservation_create'),
    path('reservations/add/', views.reservation_create, name='reservation_create_general'),
    path('reservations/<int:reservation_id>/process/', views.reservation_process, name='reservation_process'),
    path('my/reservations/<int:reservation_id>/cancel/', views.reservation_cancel, name='reservation_cancel'),
    path('fines/', views.fines, name='fines'),
    path('my/fines/', views.my_fines, name='my_fines'),
    path('fines/add/', views.fine_create, name='fine_create'),
    path('fines/<int:fine_id>/edit/', views.fine_edit, name='fine_edit'),
    path('fines/<int:fine_id>/delete/', views.fine_delete, name='fine_delete'),
    path('fines/<int:fine_id>/paid/', views.fine_mark_paid, name='fine_mark_paid'),
]
