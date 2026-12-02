
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


# 1. MEMBER TABLE

class Member(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(max_length=100)
    phone = models.CharField(max_length=10)
    dob = models.DateField()
    department = models.CharField(max_length=100)
    membership = models.CharField(max_length=50)
    id_card = models.FileField(
        upload_to='id_cards/',
        blank=True,
        null=True
    )
    profile_photo = models.ImageField(
        upload_to='profile_photos/',
        blank=True,
        null=True
    )

    class Meta:
        db_table = 'library_members'
        managed = False

    def __str__(self):
        return self.name


# 2. BOOK TABLE

class Book(models.Model):
    book_id = models.BigAutoField(primary_key=True)
    isbn = models.CharField(max_length=20)
    title = models.CharField(max_length=200)
    publisher = models.CharField(max_length=150)
    publication_year = models.PositiveSmallIntegerField()
    edition = models.CharField(max_length=50, blank=True)
    language = models.CharField(max_length=50, default='English')

    class Meta:
        db_table = 'book'
        managed = False
        ordering = ['title']
        constraints = [
            models.CheckConstraint(
                condition=Q(publication_year__gte=1400)
                & Q(publication_year__lte=2100),
                name='ck_book_publication_year_range',
            ),
        ]

    def __str__(self):
        return self.title


# 3. BOOK COPY TABLE

class BookCopy(models.Model):

    class Status(models.TextChoices):
        AVAILABLE = 'available', 'Available'
        BORROWED = 'borrowed', 'Borrowed'

    copy_id = models.BigAutoField(primary_key=True)

    book = models.ForeignKey(
        Book,
        on_delete=models.PROTECT,
        related_name='copies'
    )

    copy_number = models.PositiveIntegerField()

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.AVAILABLE
    )

    class Meta:
        db_table = 'bookcopy'
        managed = False
        ordering = ['copy_number']

    def __str__(self):
        return f'{self.book} - Copy {self.copy_number}'


# 4. LOAN TABLE

class Loan(models.Model):

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        RETURNED = 'returned', 'Returned'
        OVERDUE = 'overdue', 'Overdue'

    loan_id = models.BigAutoField(primary_key=True)

    member = models.ForeignKey(
        Member,
        on_delete=models.PROTECT,
        related_name='loans'
    )

    copy = models.ForeignKey(
        BookCopy,
        on_delete=models.PROTECT,
        related_name='loans'
    )

    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)

    loan_status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE
    )

    class Meta:
        db_table = 'loan'
        managed = False
        ordering = ['-issue_date', '-loan_id']
        constraints = [
            models.CheckConstraint(
                condition=Q(due_date__gte=F('issue_date')),
                name='ck_loan_due_on_or_after_issue',
            ),
            models.CheckConstraint(
                condition=Q(return_date__isnull=True)
                | Q(return_date__gte=F('issue_date')),
                name='ck_loan_return_on_or_after_issue',
            ),
        ]

    def __str__(self):
        return f'Loan {self.loan_id}: {self.copy}'


# 5. RESERVATION TABLE

class Reservation(models.Model):

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        FULFILLED = 'fulfilled', 'Fulfilled'
        CANCELLED = 'cancelled', 'Cancelled'
        EXPIRED = 'expired', 'Expired'

    reservation_id = models.BigAutoField(primary_key=True)

    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name='reservations'
    )

    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='reservations'
    )

    reservation_date = models.DateField(
        default=timezone.localdate
    )

    expiry_date = models.DateField(null=True, blank=True)

    reservation_status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.ACTIVE
    )

    class Meta:
        db_table = 'reservation'
        managed = False
        ordering = ['-reservation_date', '-reservation_id']
        constraints = [
            models.CheckConstraint(
                condition=Q(expiry_date__isnull=True)
                | Q(expiry_date__gte=F('reservation_date')),
                name='ck_reservation_expiry_after_created',
            ),
        ]

    def __str__(self):
        return f'Reservation {self.reservation_id}: {self.book}'


# 6. FINE TABLE

class Fine(models.Model):

    class PaymentStatus(models.TextChoices):
        UNPAID = 'unpaid', 'Unpaid'
        PAID = 'paid', 'Paid'

    fine_id = models.BigAutoField(primary_key=True)

    loan = models.OneToOneField(
        Loan,
        on_delete=models.CASCADE,
        related_name='fine'
    )

    amount = models.DecimalField(
        max_digits=8,
        decimal_places=2
    )

    reason = models.CharField(max_length=200)

    payment_status = models.CharField(
        max_length=10,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID
    )

    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'fine'
        managed = False
        ordering = ['-created_at', '-fine_id']
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gte=0),
                name='ck_fine_amount_nonnegative',
            ),
        ]

    def __str__(self):
        return f'Fine {self.fine_id}: {self.amount}'
