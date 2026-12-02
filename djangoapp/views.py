
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Count, Q, Sum
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .forms import (
    BookCopyForm,
    BookForm,
    FineForm,
    LoanForm,
    MemberForm,
    MemberProfileForm,
    ReservationForm,
    SignupForm,
)

from .models import (
    Book,
    BookCopy,
    Fine,
    Loan,
    Member,
    Reservation,
)

from .services import (
    create_reservation,
    expire_reservations,
    fulfill_reservation,
    issue_book,
    refresh_overdue_loans,
    return_book,
)


# ==========================================================
# SESSION AND ACTIVITY TRACKING
# ==========================================================

def initialize_user_session(request, user):
    request.session['username'] = user.username

    if user.is_superuser or user.groups.filter(name='Admin').exists():
        request.session['role'] = 'Admin'
    else:
        request.session['role'] = 'User'

    request.session['page_visits'] = 0


def track_page_visit(request):
    if request.user.is_authenticated:
        request.session['page_visits'] = (
            request.session.get('page_visits', 0) + 1
        )
        request.session.modified = True


def get_formatted_last_visit(request):
    last_visit = request.COOKIES.get(
        'last_library_visit',
        'First Visit'
    )

    if last_visit != 'First Visit':
        parsed = parse_datetime(last_visit)

        if parsed:
            if timezone.is_naive(parsed):
                parsed = timezone.make_aware(parsed)

            return timezone.localtime(parsed).strftime(
                '%d-%m-%Y %I:%M:%S %p'
            )

    return last_visit


def get_tracking_context(request):
    return {
        'username': request.session.get('username'),
        'role': request.session.get('role'),
        'visits': request.session.get('page_visits', 0),
        'last_visit': get_formatted_last_visit(request),
    }


def track_activity(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if request.user.is_authenticated:
            track_page_visit(request)

        response = view_func(request, *args, **kwargs)

        if request.user.is_authenticated:
            response.set_cookie(
                'last_library_visit',
                timezone.now().isoformat(),
                max_age=30 * 24 * 60 * 60,
                httponly=True,
                samesite='Lax',
            )

        return response

    return wrapper


def role_required(role):
    def decorator(view_func):

        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):

            user = request.user

            if (
                user.is_superuser
                or user.groups.filter(name=role).exists()
            ):
                return view_func(request, *args, **kwargs)

            return render(
                request,
                'djangoapp/access_denied.html',
                status=403,
            )

        return wrapper

    return decorator


def _member_for_user(user):
    return Member.objects.filter(
        email__iexact=user.email
    ).first()


def _book_queryset():
    return Book.objects.prefetch_related('copies').annotate(
        available_copy_count=Count(
            'copies',
            filter=Q(
                copies__status=BookCopy.Status.AVAILABLE
            ),
            distinct=True,
        )
    )


def _render_form(
    request,
    form,
    template,
    context=None,
    status=200
):
    page_context = get_tracking_context(request)

    if context:
        page_context.update(context)

    page_context['form'] = form

    return render(
        request,
        template,
        page_context,
        status=status,
    )


# ==========================================================
# AUTHENTICATION
# ==========================================================

def signup(request):

    if request.method == 'POST':
        form = SignupForm(request.POST)

        if form.is_valid():

            user = form.save()

            user_group, _ = Group.objects.get_or_create(
                name='User'
            )

            user.groups.add(user_group)

            login(request, user)

            initialize_user_session(request, user)

            messages.success(
                request,
                'Account created successfully!'
            )

            return redirect('user_dashboard')

    else:
        form = SignupForm()

    return render(
        request,
        'djangoapp/signup.html',
        {'form': form},
    )


def user_login(request):

    if request.method == 'POST':

        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():

            user = form.get_user()

            is_admin = (
                user.is_superuser
                or user.groups.filter(name='Admin').exists()
            )

            is_user = user.groups.filter(
                name='User'
            ).exists()

            if is_admin or is_user:

                login(request, user)

                initialize_user_session(request, user)

                messages.success(
                    request,
                    'Login successful!'
                )

                if is_admin:
                    return redirect('admin_dashboard')

                return redirect('user_dashboard')

            messages.error(
                request,
                'You do not have an assigned role.'
            )

    else:
        form = AuthenticationForm()

    return render(
        request,
        'djangoapp/login.html',
        {'form': form},
    )


@login_required
def user_logout(request):

    if request.method == 'POST':

        logout(request)

        response = redirect('login')

        response.delete_cookie('last_library_visit')

        messages.success(
            request,
            'You have logged out successfully.'
        )

        return response

    return redirect('dashboard')


@login_required
def dashboard(request):

    if (
        request.user.is_superuser
        or request.user.groups.filter(name='Admin').exists()
    ):
        return redirect('admin_dashboard')

    if request.user.groups.filter(name='User').exists():
        return redirect('user_dashboard')

    return render(
        request,
        'djangoapp/access_denied.html',
        status=403,
    )


# ==========================================================
# DASHBOARDS
# ==========================================================

@role_required('Admin')
@track_activity
def admin_dashboard(request):

    context = get_tracking_context(request)

    context.update({
        'stats_ready': True,
        'book_count': Book.objects.count(),
        'copy_count': BookCopy.objects.count(),
        'member_count': Member.objects.count(),
        'active_loan_count': Loan.objects.filter(
            return_date__isnull=True
        ).count(),
    })

    return render(
        request,
        'djangoapp/admin_dashboard.html',
        context,
    )


@role_required('User')
@track_activity
def user_dashboard(request):

    member = _member_for_user(request.user)

    active_loans = (
        Loan.objects.filter(
            member=member,
            return_date__isnull=True
        )
        if member
        else Loan.objects.none()
    )

    unpaid_fines = (
        Fine.objects.filter(
            loan__member=member,
            payment_status=Fine.PaymentStatus.UNPAID,
        )
        if member
        else Fine.objects.none()
    )

    context = get_tracking_context(request)

    context.update({
        'stats_ready': True,

        'active_loan_count': active_loans.count(),

        'reservation_count': (
            Reservation.objects.filter(
                member=member,
                reservation_status=Reservation.Status.ACTIVE,
            ).count()
            if member
            else 0
        ),

        'outstanding_fine_total': (
            unpaid_fines.aggregate(
                total=Sum('amount')
            )['total'] or 0
        ),
    })

    return render(
        request,
        'djangoapp/user_dashboard.html',
        context,
    )


@login_required
@track_activity
def home(request):
    return render(
        request,
        'djangoapp/home.html',
        get_tracking_context(request),
    )


def start_page(request):

    if request.user.is_authenticated:
        return redirect('dashboard')

    return render(
        request,
        'djangoapp/start.html',
    )


# ==========================================================
# BOOK MANAGEMENT
# ==========================================================

@login_required
@track_activity
def books(request):

    queryset = _book_queryset()

    query = request.GET.get('q', '').strip()

    if query:
        queryset = queryset.filter(
            Q(title__icontains=query)
            | Q(isbn__icontains=query)
        )

    context = get_tracking_context(request)

    context.update({
        'books': queryset,
        'query': query,
    })

    return render(
        request,
        'djangoapp/books.html',
        context,
    )


@login_required
@track_activity
def book_detail(request, book_id):

    book = get_object_or_404(
        _book_queryset(),
        book_id=book_id,
    )

    context = get_tracking_context(request)

    context.update({
        'book': book,
        'available_copy_count': book.available_copy_count,
        'copies': book.copies.all(),
    })

    return render(
        request,
        'djangoapp/book_detail.html',
        context,
    )


@role_required('Admin')
@track_activity
def book_create(request):

    form = BookForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            'Book added successfully.'
        )

        return redirect('books')

    return _render_form(
        request,
        form,
        'djangoapp/book_form.html',
    )


@role_required('Admin')
@track_activity
def book_edit(request, book_id):

    book = get_object_or_404(
        Book,
        book_id=book_id,
    )

    form = BookForm(
        request.POST or None,
        instance=book,
    )

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            'Book updated successfully.'
        )

        return redirect(
            'book_detail',
            book_id=book.book_id,
        )

    return _render_form(
        request,
        form,
        'djangoapp/book_form.html',
        {'book': book},
    )


@role_required('Admin')
def book_delete(request, book_id):

    book = get_object_or_404(
        Book,
        book_id=book_id,
    )

    if request.method == 'POST':

        try:
            book.delete()

            messages.success(
                request,
                'Book deleted successfully.'
            )

        except ProtectedError:

            messages.error(
                request,
                'This book has physical copies and cannot be deleted.'
            )

        return redirect('books')

    return render(
        request,
        'djangoapp/confirm_delete.html',
        {
            'object_label': book.title,
            'cancel_url': reverse(
                'book_detail',
                args=[book.book_id],
            ),
        },
    )


# ==========================================================
# PHYSICAL COPY MANAGEMENT
# ==========================================================

@role_required('Admin')
@track_activity
def book_copy_create(request, book_id=None):

    initial = (
        {'book': get_object_or_404(Book, book_id=book_id)}
        if book_id
        else None
    )

    form = BookCopyForm(
        request.POST or None,
        initial=initial,
    )

    if request.method == 'POST' and form.is_valid():

        copy = form.save()

        messages.success(
            request,
            'Physical copy added successfully.'
        )

        return redirect(
            'book_detail',
            book_id=copy.book_id,
        )

    return _render_form(
        request,
        form,
        'djangoapp/book_copy_form.html',
    )


@role_required('Admin')
@track_activity
def book_copy_edit(request, copy_id):

    copy = get_object_or_404(
        BookCopy,
        copy_id=copy_id,
    )

    form = BookCopyForm(
        request.POST or None,
        instance=copy,
    )

    if request.method == 'POST' and form.is_valid():

        copy = form.save()

        messages.success(
            request,
            'Physical copy updated successfully.'
        )

        return redirect(
            'book_detail',
            book_id=copy.book_id,
        )

    return _render_form(
        request,
        form,
        'djangoapp/book_copy_form.html',
        {'copy': copy},
    )


@role_required('Admin')
def book_copy_delete(request, copy_id):

    copy = get_object_or_404(
        BookCopy,
        copy_id=copy_id,
    )

    book_id = copy.book_id

    if request.method == 'POST':

        try:
            copy.delete()

            messages.success(
                request,
                'Physical copy deleted successfully.'
            )

        except ProtectedError:

            messages.error(
                request,
                'A copy with loan history cannot be deleted.'
            )

    return redirect(
        'book_detail',
        book_id=book_id,
    )


# ==========================================================
# MEMBER MANAGEMENT
# ==========================================================

@role_required('Admin')
@track_activity
def register(request):

    form = MemberForm(
        request.POST or None,
        request.FILES or None,
        require_uploads=True,
    )

    if request.method == 'POST' and form.is_valid():

        try:
            form.save()

            messages.success(
                request,
                'Member registered successfully!'
            )

            return redirect('members')

        except IntegrityError:

            form.add_error(
                'email',
                'A member with this email already exists.'
            )

    return _render_form(
        request,
        form,
        'djangoapp/member_form.html',
    )


@role_required('Admin')
@track_activity
def members(request):

    queryset = Member.objects.all().order_by('name')

    query = request.GET.get('q', '').strip()

    if query:
        queryset = queryset.filter(
            Q(name__icontains=query)
            | Q(email__icontains=query)
            | Q(department__icontains=query)
        )

    context = get_tracking_context(request)

    context.update({
        'members': queryset,
        'query': query,
    })

    return render(
        request,
        'djangoapp/members.html',
        context,
    )


@role_required('Admin')
@track_activity
def edit_member(request, id):

    member = get_object_or_404(
        Member,
        id=id,
    )

    form = MemberForm(
        request.POST or None,
        request.FILES or None,
        instance=member,
    )

    if request.method == 'POST' and form.is_valid():

        try:
            form.save()

            messages.success(
                request,
                'Member updated successfully!'
            )

            return redirect('members')

        except IntegrityError:

            form.add_error(
                'email',
                'A member with this email already exists.'
            )

    return _render_form(
        request,
        form,
        'djangoapp/member_form.html',
        {'member': member},
    )


@role_required('Admin')
@track_activity
def delete_member(request, id):

    if request.method != 'POST':
        return redirect('members')

    member = get_object_or_404(
        Member,
        id=id,
    )

    try:
        member.delete()

        messages.success(
            request,
            'Member deleted successfully!'
        )

    except ProtectedError:

        messages.error(
            request,
            'This member has loan history and cannot be deleted.'
        )

    return redirect('members')


@role_required('User')
@track_activity
def personal_details(request):

    member = _member_for_user(request.user)

    if member is None:

        return render(
            request,
            'djangoapp/personal_details.html',
            {
                **get_tracking_context(request),
                'member': None,
            },
        )

    if request.method == 'POST':

        form = MemberProfileForm(
            request.POST,
            request.FILES,
            instance=member,
            request_user=request.user,
        )

        if form.is_valid():

            form.save()

            request.user.email = form.cleaned_data['email']

            request.user.save(
                update_fields=['email']
            )

            messages.success(
                request,
                'Your details were updated.'
            )

            return redirect('personal_details')

    else:

        form = MemberProfileForm(
            instance=member,
            request_user=request.user,
        )

    context = get_tracking_context(request)

    context.update({
        'member': member,
        'form': form,
    })

    return render(
        request,
        'djangoapp/personal_details.html',
        context,
    )


# ==========================================================
# LOAN MANAGEMENT
# ==========================================================

@role_required('Admin')
@track_activity
def loans(request):

    refresh_overdue_loans()

    loan_list = Loan.objects.select_related(
        'member',
        'copy__book',
    ).all()

    return render(
        request,
        'djangoapp/loans.html',
        {
            **get_tracking_context(request),
            'loans': loan_list,
        },
    )


@role_required('User')
@track_activity
def my_loans(request):

    refresh_overdue_loans()

    member = _member_for_user(request.user)

    loan_list = (
        Loan.objects.select_related(
            'member',
            'copy__book',
        ).filter(member=member)
        if member
        else Loan.objects.none()
    )

    return render(
        request,
        'djangoapp/loans.html',
        {
            **get_tracking_context(request),
            'loans': loan_list,
            'mine': True,
        },
    )


@role_required('Admin')
@track_activity
def loan_create(request):

    form = LoanForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():

        try:

            issue_book(
                member=form.cleaned_data['member'],
                copy=form.cleaned_data['copy'],
                issue_date=(
                    form.cleaned_data.get('issue_date')
                    or timezone.localdate()
                ),
            )

            messages.success(
                request,
                'Book issued successfully.'
            )

            return redirect('loans')

        except (BookCopy.DoesNotExist, Member.DoesNotExist):

            form.add_error(
                None,
                'The selected member or copy no longer exists.'
            )

        except ValidationError as exc:

            form.add_error(
                'copy',
                exc.messages,
            )

        except IntegrityError:

            form.add_error(
                None,
                'The loan could not be saved. Please review the details.'
            )

    return _render_form(
        request,
        form,
        'djangoapp/loan_form.html',
        {
            'borrowing_days': getattr(
                settings,
                'LIBRARY_BORROWING_DAYS',
                14,
            )
        },
    )


# ==========================================================
# USER BORROWING
# ==========================================================

@role_required('User')
@track_activity
def user_borrow_book(request, book_id):

    if request.method != 'POST':
        return redirect(
            'book_detail',
            book_id=book_id,
        )

    member = _member_for_user(request.user)

    if member is None:

        messages.error(
            request,
            'Please complete your library membership details before borrowing.'
        )

        return redirect('personal_details')

    book = get_object_or_404(
        Book,
        book_id=book_id,
    )

    # Expire old reservations before checking availability.
    expire_reservations()

    copy = BookCopy.objects.filter(
        book=book,
        status=BookCopy.Status.AVAILABLE,
    ).order_by('copy_id').first()

    if copy is None:

        messages.error(
            request,
            'No copies of this book are currently available. '
            'You can reserve this book instead.'
        )

        return redirect(
            'book_detail',
            book_id=book_id,
        )

    try:

        issue_book(
            member=member,
            copy=copy,
        )

        messages.success(
            request,
            f'{book.title} borrowed successfully!'
        )

        return redirect('my_loans')

    except ValidationError as exc:

        messages.error(
            request,
            ' '.join(exc.messages)
        )

    except IntegrityError:

        messages.error(
            request,
            'Unable to borrow this book. Please try again.'
        )

    return redirect(
        'book_detail',
        book_id=book_id,
    )


# ==========================================================
# USER RETURNING
# ==========================================================

@role_required('User')
@track_activity
def user_return_book(request, loan_id):

    if request.method != 'POST':
        return redirect('my_loans')

    member = _member_for_user(request.user)

    if member is None:

        messages.error(
            request,
            'Library membership not found.'
        )

        return redirect('personal_details')

    loan = get_object_or_404(
        Loan,
        loan_id=loan_id,
        member=member,
    )

    try:

        _, fine, changed = return_book(loan)

        if changed:

            if fine:

                messages.success(
                    request,
                    f'Book returned successfully. '
                    f'Your overdue fine is ₹{fine.amount}.'
                )

            else:

                messages.success(
                    request,
                    'Book returned successfully!'
                )

        else:

            messages.info(
                request,
                'This book has already been returned.'
            )

    except ValidationError as exc:

        messages.error(
            request,
            ' '.join(exc.messages)
        )

    return redirect('my_loans')


# ==========================================================
# ADMIN RETURNING
# ==========================================================

@role_required('Admin')
@track_activity
def loan_return(request, loan_id):

    if request.method != 'POST':
        return redirect('loans')

    loan = get_object_or_404(
        Loan,
        loan_id=loan_id,
    )

    try:

        _, fine, changed = return_book(loan)

    except ValidationError as exc:

        messages.error(
            request,
            ' '.join(exc.messages)
        )

        return redirect('loans')

    if changed:

        if fine:

            messages.success(
                request,
                f'Book returned. An overdue fine of '
                f'{fine.amount} was recorded.'
            )

        else:

            messages.success(
                request,
                'Book return processed successfully.'
            )

    else:

        messages.info(
            request,
            'This loan has already been returned.'
        )

    return redirect('loans')


# ==========================================================
# RESERVATION MANAGEMENT - ADMIN
# ==========================================================

@role_required('Admin')
@track_activity
def reservations(request):

    expire_reservations()

    reservation_list = Reservation.objects.select_related(
        'member',
        'book',
    ).all()

    return render(
        request,
        'djangoapp/reservations.html',
        {
            **get_tracking_context(request),
            'reservations': reservation_list,
        },
    )


# ==========================================================
# RESERVATION MANAGEMENT - USER
# ==========================================================

@role_required('User')
@track_activity
def my_reservations(request):

    expire_reservations()

    member = _member_for_user(request.user)

    reservation_list = (
        Reservation.objects.select_related(
            'member',
            'book',
        ).filter(member=member)
        if member
        else Reservation.objects.none()
    )

    return render(
        request,
        'djangoapp/reservations.html',
        {
            **get_tracking_context(request),
            'reservations': reservation_list,
            'mine': True,
        },
    )


# ==========================================================
# CREATE RESERVATION
# ==========================================================

@role_required('User')
@track_activity
def reservation_create(request, book_id=None):

    member = _member_for_user(request.user)

    if member is None:

        messages.error(
            request,
            'A registered library membership is required to reserve books.'
        )

        return redirect('personal_details')

    initial = {
        'member': member
    }

    if book_id:

        initial['book'] = get_object_or_404(
            Book,
            book_id=book_id,
        )

    form = ReservationForm(
        request.POST or None,
        initial=initial,
    )

    form.fields['member'].queryset = Member.objects.filter(
        pk=member.pk
    )

    form.fields['member'].disabled = True

    if request.method == 'POST' and form.is_valid():

        if form.cleaned_data['member'].pk != member.pk:

            form.add_error(
                'member',
                'You can only reserve books for your own account.'
            )

        else:

            try:

                create_reservation(
                    member=member,
                    book=form.cleaned_data['book'],
                    expiry_date=form.cleaned_data.get('expiry_date'),
                )

                messages.success(
                    request,
                    'Book reserved successfully.'
                )

                return redirect('my_reservations')

            except ValidationError as exc:

                form.add_error(
                    'book',
                    exc.messages,
                )

    return _render_form(
        request,
        form,
        'djangoapp/reservation_form.html',
    )


# ==========================================================
# PROCESS RESERVATION - ADMIN
# ==========================================================

@role_required('Admin')
@track_activity
def reservation_process(request, reservation_id):

    if request.method != 'POST':
        return redirect('reservations')

    reservation = get_object_or_404(
        Reservation,
        reservation_id=reservation_id,
    )

    action = request.POST.get(
        'action',
        'cancelled',
    )

    # Fulfill reservation and automatically create a loan.
    if action == Reservation.Status.FULFILLED:

        try:

            loan = fulfill_reservation(
                reservation.reservation_id
            )

            if loan:

                messages.success(
                    request,
                    f'Reservation fulfilled successfully. '
                    f'Loan {loan.loan_id} issued to '
                    f'{loan.member.name}.'
                )

            else:

                messages.info(
                    request,
                    'Reservation had expired and was closed.'
                )

        except ValidationError as exc:

            messages.error(
                request,
                ' '.join(exc.messages)
            )

        return redirect('reservations')

    # Validate other actions.
    if action not in {
        Reservation.Status.CANCELLED,
        Reservation.Status.EXPIRED,
    }:

        messages.error(
            request,
            'Choose a valid reservation action.'
        )

        return redirect('reservations')

    # Only actually expired reservations can be marked expired.
    if action == Reservation.Status.EXPIRED:

        if (
            reservation.expiry_date is None
            or reservation.expiry_date >= timezone.localdate()
        ):

            messages.error(
                request,
                'Only reservations past their expiry date can be marked expired.'
            )

            return redirect('reservations')

    # Only active reservations can be changed.
    if reservation.reservation_status != Reservation.Status.ACTIVE:

        messages.error(
            request,
            'Only active reservations can be updated.'
        )

        return redirect('reservations')

    reservation.reservation_status = action

    reservation.save(
        update_fields=['reservation_status']
    )

    messages.success(
        request,
        'Reservation status updated successfully.'
    )

    return redirect('reservations')


# ==========================================================
# CANCEL RESERVATION - USER
# ==========================================================

@role_required('User')
@track_activity
def reservation_cancel(request, reservation_id):

    if request.method != 'POST':
        return redirect('my_reservations')

    member = _member_for_user(request.user)

    if member is None:

        messages.error(
            request,
            'Library membership not found.'
        )

        return redirect('personal_details')

    reservation = get_object_or_404(
        Reservation,
        reservation_id=reservation_id,
        member=member,
    )

    if (
        reservation.reservation_status
        == Reservation.Status.ACTIVE
    ):

        reservation.reservation_status = (
            Reservation.Status.CANCELLED
        )

        reservation.save(
            update_fields=['reservation_status']
        )

        messages.success(
            request,
            'Reservation cancelled.'
        )

    return redirect('my_reservations')


# ==========================================================
# FINE MANAGEMENT
# ==========================================================

@role_required('Admin')
@track_activity
def fines(request):

    fine_list = Fine.objects.select_related(
        'loan__member',
        'loan__copy__book',
    ).all()

    return render(
        request,
        'djangoapp/fines.html',
        {
            **get_tracking_context(request),
            'fines': fine_list,
        },
    )


@role_required('User')
@track_activity
def my_fines(request):

    member = _member_for_user(request.user)

    fine_list = (
        Fine.objects.select_related(
            'loan__member',
            'loan__copy__book',
        ).filter(loan__member=member)
        if member
        else Fine.objects.none()
    )

    return render(
        request,
        'djangoapp/fines.html',
        {
            **get_tracking_context(request),
            'fines': fine_list,
            'mine': True,
        },
    )


@role_required('Admin')
@track_activity
def fine_create(request):

    form = FineForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            'Fine saved successfully.'
        )

        return redirect('fines')

    return _render_form(
        request,
        form,
        'djangoapp/fine_form.html',
    )


@role_required('Admin')
@track_activity
def fine_edit(request, fine_id):

    fine = get_object_or_404(
        Fine,
        fine_id=fine_id,
    )

    form = FineForm(
        request.POST or None,
        instance=fine,
    )

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            'Fine updated successfully.'
        )

        return redirect('fines')

    return _render_form(
        request,
        form,
        'djangoapp/fine_form.html',
        {'fine': fine},
    )


@role_required('Admin')
def fine_delete(request, fine_id):

    if request.method != 'POST':
        return redirect('fines')

    fine = get_object_or_404(
        Fine,
        fine_id=fine_id,
    )

    if fine.payment_status == Fine.PaymentStatus.PAID:

        messages.error(
            request,
            'Paid fines are retained as payment history.'
        )

    else:

        fine.delete()

        messages.success(
            request,
            'Fine deleted successfully.'
        )

    return redirect('fines')



@role_required('Admin')
@track_activity
def fine_mark_paid(request, fine_id):

    if request.method != 'POST':
        return redirect('fines')

    fine = get_object_or_404(
        Fine,
        fine_id=fine_id,
    )

    if fine.payment_status == Fine.PaymentStatus.PAID:
        messages.info(
            request,
            'This fine has already been paid.'
        )
        return redirect('fines')

    fine.payment_status = Fine.PaymentStatus.PAID
    fine.paid_at = timezone.now()

    fine.save(
        update_fields=['payment_status', 'paid_at']
    )

    messages.success(
        request,
        'Fine marked as paid successfully.'
    )

    return redirect('fines')


# ==========================================================
# BOOK AVAILABILITY API
# ==========================================================

def book_availability(request, book_id):

    if request.method != 'GET':

        response = JsonResponse(
            {
                'error': 'Only GET requests are supported.'
            },
            status=405,
        )

        response['Allow'] = 'GET'

        return response

    if not request.user.is_authenticated:

        return JsonResponse(
            {
                'error': 'Authentication is required.'
            },
            status=401,
        )

    book = Book.objects.filter(
        book_id=book_id
    ).first()

    if book is None:

        return JsonResponse(
            {
                'error': 'Book not found.'
            },
            status=404,
        )

    count = book.copies.filter(
        status=BookCopy.Status.AVAILABLE
    ).count()

    return JsonResponse({
        'book_id': book.book_id,
        'title': book.title,
        'available_copies': count,
        'status': (
            'available'
            if count
            else 'unavailable'
        ),
    })
