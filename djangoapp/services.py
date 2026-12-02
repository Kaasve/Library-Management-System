
"""Transactional rules for lending, returning and reservations."""

from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import BookCopy, Fine, Loan, Reservation


# ==========================================================
# CONFIGURATION HELPERS
# ==========================================================

def _borrowing_days():
    """Return the configured borrowing period."""

    days = int(
        getattr(settings, 'LIBRARY_BORROWING_DAYS', 14)
    )

    if days < 1:
        raise ValidationError(
            'The configured borrowing period must be at least one day.'
        )

    return days


def _daily_fine_rate():
    """Return the configured daily fine rate."""

    rate = Decimal(
        str(
            getattr(
                settings,
                'LIBRARY_FINE_DAILY_RATE',
                '1.00'
            )
        )
    )

    if rate < 0:
        raise ValidationError(
            'The configured daily fine rate cannot be negative.'
        )

    return rate


# ==========================================================
# RESERVATION EXPIRY
# ==========================================================

def expire_reservations(today=None):
    """
    Mark active reservations as expired when their expiry date
    is earlier than today.
    """

    today = today or timezone.localdate()

    return Reservation.objects.filter(
        reservation_status=Reservation.Status.ACTIVE,
        expiry_date__lt=today,
    ).update(
        reservation_status=Reservation.Status.EXPIRED
    )


# ==========================================================
# ISSUE BOOK
# ==========================================================

@transaction.atomic
def issue_book(member, copy, issue_date=None, reservation_id=None):
    """
    Issue one available physical copy to a member.

    Direct borrowing is not allowed when an active reservation
    exists for the book.

    When fulfilling a reservation, only the oldest active
    reservation can receive the copy.
    """

    issue_date = issue_date or timezone.localdate()

    if issue_date > timezone.localdate():
        raise ValidationError(
            'A book cannot be issued with a future issue date.'
        )

    # Remove expired reservations before checking the waiting list.
    expire_reservations()

    locked_copy = BookCopy.objects.select_for_update().get(
        pk=copy.pk
    )

    if locked_copy.status != BookCopy.Status.AVAILABLE:
        raise ValidationError(
            'This book copy is not available.'
        )

    # Check whether this copy already has an open loan.
    if Loan.objects.filter(
        copy=locked_copy,
        return_date__isnull=True,
    ).exists():

        raise ValidationError(
            'This copy already has an open loan.'
        )

    # Find the oldest active reservation for this book.
    oldest_reservation = Reservation.objects.filter(
        book=locked_copy.book,
        reservation_status=Reservation.Status.ACTIVE,
    ).order_by(
        'reservation_date',
        'reservation_id',
    ).first()

    if oldest_reservation is not None:

        # Direct borrowing cannot bypass the reservation queue.
        if (
            reservation_id is None
            or oldest_reservation.reservation_id != reservation_id
        ):

            raise ValidationError(
                'This book has an active reservation. '
                'Process the waiting reservation before issuing it.'
            )

    elif reservation_id is not None:

        raise ValidationError(
            'This reservation is no longer active.'
        )

    # Calculate the due date.
    due_date = issue_date + timedelta(
        days=_borrowing_days()
    )

    # Create the loan.
    loan = Loan.objects.create(
        member=member,
        copy=locked_copy,
        issue_date=issue_date,
        due_date=due_date,
        return_date=None,
        loan_status=Loan.Status.ACTIVE,
    )

    # Update the physical copy status.
    locked_copy.status = BookCopy.Status.BORROWED

    locked_copy.save(
        update_fields=['status']
    )

    return loan


# ==========================================================
# RETURN BOOK
# ==========================================================


@transaction.atomic
def return_book(loan, return_date=None):
    """
    Return a borrowed copy.

    If the book is returned late, create an overdue fine.
    If an active reservation exists, automatically issue
    the returned copy to the oldest waiting member.

    Returns:
        (loan, fine, changed)
    """

    locked_loan = (
        Loan.objects.select_for_update()
        .select_related('copy')
        .get(pk=loan.pk)
    )

    # Avoid processing an already returned loan again.
    if locked_loan.return_date is not None:
        existing_fine = Fine.objects.filter(
            loan=locked_loan
        ).first()

        return locked_loan, existing_fine, False

    return_date = return_date or timezone.localdate()

    if return_date < locked_loan.issue_date:
        raise ValidationError(
            'Return date cannot be before the issue date.'
        )

    if return_date > timezone.localdate():
        raise ValidationError(
            'Return date cannot be in the future.'
        )

    # Update loan information.
    locked_loan.return_date = return_date
    locked_loan.loan_status = Loan.Status.RETURNED

    locked_loan.save(
        update_fields=[
            'return_date',
            'loan_status',
        ]
    )

    # Get the physical copy.
    copy = BookCopy.objects.select_for_update().get(
        pk=locked_loan.copy_id
    )

    # Check whether another open loan exists.
    another_open_loan = Loan.objects.filter(
        copy=copy,
        return_date__isnull=True,
    ).exists()

    # Make the copy available.
    if (
        not another_open_loan
        and copy.status == BookCopy.Status.BORROWED
    ):
        copy.status = BookCopy.Status.AVAILABLE
        copy.save(update_fields=['status'])

    # Calculate overdue days.
    overdue_days = max(
        (return_date - locked_loan.due_date).days,
        0
    )

    fine = None

    # Create a fine if the book is overdue.
    if overdue_days > 0:
        amount = _daily_fine_rate() * overdue_days

        fine, _ = Fine.objects.get_or_create(
            loan=locked_loan,
            defaults={
                'amount': amount,
                'reason': f'{overdue_days} overdue day(s)',
                'payment_status': Fine.PaymentStatus.UNPAID,
            },
        )

    # ==================================================
    # AUTOMATIC RESERVATION FULFILMENT
    # ==================================================

    if copy.status == BookCopy.Status.AVAILABLE:

        # Expire reservations whose expiry dates have passed.
        expire_reservations(return_date)

        # Find the oldest active reservation for this book.
        next_reservation = Reservation.objects.filter(
            book=copy.book,
            reservation_status=Reservation.Status.ACTIVE,
        ).order_by(
            'reservation_date',
            'reservation_id',
        ).first()

        # Automatically issue the returned copy to that member.
        if next_reservation is not None:
            try:
                fulfill_reservation(
                    next_reservation.reservation_id
                )
            except ValidationError:
                # Keep the returned copy available if fulfilment
                # cannot be completed.
                pass

    return locked_loan, fine, True



# ==========================================================
# CREATE RESERVATION
# ==========================================================


@transaction.atomic
def create_reservation(member, book, expiry_date=None):
    """
    Create an active reservation for a member.

    Reservations are allowed only when no physical copies
    of the requested book are available.
    """

    today = timezone.localdate()

    # Expire old reservations first.
    expire_reservations(today)

    # Automatically calculate expiry date (7 days).
    expiry_date = today + timedelta(
        days=getattr(settings, 'LIBRARY_RESERVATION_DAYS', 7)
    )

    # Check whether a physical copy is available.
    available_copy = BookCopy.objects.filter(
        book=book,
        status=BookCopy.Status.AVAILABLE,
    ).exists()

    if available_copy:
        raise ValidationError(
            'Copies of this book are currently available. '
            'Please borrow the book instead.'
        )

    # Prevent duplicate active reservations.
    existing_reservation = Reservation.objects.filter(
        member=member,
        book=book,
        reservation_status=Reservation.Status.ACTIVE,
    ).exists()

    if existing_reservation:
        raise ValidationError(
            'This member already has an active reservation for this book.'
        )

    # Create the reservation.
    reservation = Reservation.objects.create(
        member=member,
        book=book,
        reservation_date=today,
        expiry_date=expiry_date,
        reservation_status=Reservation.Status.ACTIVE,
    )

    return reservation



# ==========================================================
# FULFILL RESERVATION
# ==========================================================

@transaction.atomic
def fulfill_reservation(reservation_id):
    """
    Fulfill the oldest active reservation.

    Automatically creates a loan for the member who made
    the reservation.
    """

    reservation = (
        Reservation.objects.select_for_update()
        .select_related(
            'member',
            'book',
        )
        .get(
            reservation_id=reservation_id
        )
    )

    today = timezone.localdate()

    # Expire old reservations.
    expire_reservations(today)

    # Reload because the expiry operation may have changed status.
    reservation.refresh_from_db()

    if (
        reservation.reservation_status
        != Reservation.Status.ACTIVE
    ):

        raise ValidationError(
            'Only active reservations can be fulfilled.'
        )

    if (
        reservation.expiry_date
        and reservation.expiry_date < today
    ):

        reservation.reservation_status = (
            Reservation.Status.EXPIRED
        )

        reservation.save(
            update_fields=['reservation_status']
        )

        return None

    # Check whether an earlier active reservation exists.
    earlier = Reservation.objects.filter(
        book=reservation.book,
        reservation_status=Reservation.Status.ACTIVE,
    ).filter(
        Q(
            reservation_date__lt=reservation.reservation_date
        )
        |
        Q(
            reservation_date=reservation.reservation_date,
            reservation_id__lt=reservation.reservation_id,
        )
    ).exists()

    if earlier:

        raise ValidationError(
            'Process earlier active reservations for this book first.'
        )

    # Find available physical copies.
    copies = (
        BookCopy.objects.select_for_update()
        .filter(
            book=reservation.book,
            status=BookCopy.Status.AVAILABLE,
        )
        .order_by('copy_id')
    )

    for copy in copies:

        # Skip copies that still have an open loan.
        if Loan.objects.filter(
            copy=copy,
            return_date__isnull=True,
        ).exists():

            continue

        # Issue the copy to the member who made the reservation.
        loan = issue_book(
            member=reservation.member,
            copy=copy,
            issue_date=today,
            reservation_id=reservation.reservation_id,
        )

        # Mark the reservation as fulfilled.
        reservation.reservation_status = (
            Reservation.Status.FULFILLED
        )

        reservation.save(
            update_fields=['reservation_status']
        )

        return loan

    raise ValidationError(
        'There is no available copy to fulfill this reservation.'
    )


# ==========================================================
# REFRESH OVERDUE LOANS
# ==========================================================

def refresh_overdue_loans(today=None):
    """
    Update loan statuses based on their due dates.

    Active loans past their due date become overdue.
    Overdue loans whose due dates are no longer past
    become active again.
    """

    today = today or timezone.localdate()

    # Mark overdue loans.
    newly_overdue = Loan.objects.filter(
        return_date__isnull=True,
        due_date__lt=today,
        loan_status=Loan.Status.ACTIVE,
    ).update(
        loan_status=Loan.Status.OVERDUE
    )

    # Restore active status if a loan is no longer overdue.
    back_in_time = Loan.objects.filter(
        return_date__isnull=True,
        due_date__gte=today,
        loan_status=Loan.Status.OVERDUE,
    ).update(
        loan_status=Loan.Status.ACTIVE
    )

    return newly_overdue + back_in_time
