import os

from PIL import Image, UnidentifiedImageError

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.utils import timezone

from .models import (
    Book,
    BookCopy,
    Fine,
    Loan,
    Member,
    Reservation,
)


class SignupForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

    def clean_email(self):
        email = self.cleaned_data['email'].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('This email is already registered.')
        return email


def validate_upload(uploaded_file, allowed_extensions, max_size, check_pdf=False):
    """Validate extension, size and file signature/content for member uploads."""
    extension = os.path.splitext(uploaded_file.name)[1].lower()
    if extension not in allowed_extensions:
        raise ValidationError('Invalid file format.')
    if uploaded_file.size > max_size:
        raise ValidationError('File size exceeds the allowed limit.')

    if extension == '.pdf' and check_pdf:
        if uploaded_file.read(5) != b'%PDF-':
            raise ValidationError('Invalid PDF file.')
        uploaded_file.seek(0)
    elif extension in {'.jpg', '.jpeg', '.png'}:
        try:
            image = Image.open(uploaded_file)
            image.verify()
        except (UnidentifiedImageError, OSError):
            raise ValidationError('Invalid image file.')
        finally:
            uploaded_file.seek(0)




class MemberForm(forms.ModelForm):
    """Form over the legacy member table; it never changes its schema."""

    membership = forms.ChoiceField(
    choices=[
        ('Student', 'Student'),
        ('Faculty', 'Faculty'),
        ('General', 'General'),
    ],
    widget=forms.Select()
)

    class Meta:
        model = Member
        fields = [
            'name', 'email', 'phone', 'dob', 'department', 'membership',
            'id_card', 'profile_photo',
        ]
        widgets = {
            'dob': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, require_uploads=False, **kwargs):
        super().__init__(*args, **kwargs)
        if 'id_card' in self.fields:
            self.fields['id_card'].help_text = 'PDF, JPG, JPEG or PNG; maximum 5 MB.'
            self.fields['id_card'].required = require_uploads
            self.fields['id_card'].widget.attrs['accept'] = '.pdf,.jpg,.jpeg,.png'
        if 'profile_photo' in self.fields:
            self.fields['profile_photo'].help_text = 'JPG, JPEG or PNG; maximum 2 MB.'
            self.fields['profile_photo'].required = require_uploads
            self.fields['profile_photo'].widget.attrs['accept'] = '.jpg,.jpeg,.png'

    def clean_email(self):
        email = self.cleaned_data['email'].strip()
        duplicate = Member.objects.filter(email__iexact=email)
        if self.instance and self.instance.pk:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise ValidationError('A member with this email already exists.')
        return email

    def clean_id_card(self):
        upload = self.cleaned_data.get('id_card')
        if isinstance(upload, UploadedFile):
            validate_upload(
                upload, {'.jpg', '.jpeg', '.png', '.pdf'},
                5 * 1024 * 1024, check_pdf=True,
            )
        return upload

    def clean_profile_photo(self):
        upload = self.cleaned_data.get('profile_photo')
        if isinstance(upload, UploadedFile):
            validate_upload(
                upload, {'.jpg', '.jpeg', '.png'}, 2 * 1024 * 1024
            )
        return upload

    def clean(self):
        cleaned = super().clean()
        return cleaned



class MemberProfileForm(MemberForm):
    class Meta(MemberForm.Meta):
        fields = ['name', 'email', 'phone', 'dob', 'department', 'profile_photo']

    def clean_email(self):
        email = super().clean_email()
        duplicate_user = User.objects.filter(email__iexact=email)
        if self.request_user:
            duplicate_user = duplicate_user.exclude(pk=self.request_user.pk)
        if duplicate_user.exists():
            raise ValidationError('This email is already used by another account.')
        return email

    def __init__(self, *args, request_user=None, **kwargs):
        self.request_user = request_user
        super().__init__(*args, **kwargs)
        self.fields['profile_photo'].required = False


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = [
            'isbn', 'title', 'publisher', 'publication_year', 'edition',
            'language',
        ]
        widgets = {
            'publication_year': forms.NumberInput(attrs={'min': 1400, 'max': 2100}),
        }



class BookCopyForm(forms.ModelForm):
    class Meta:
        model = BookCopy
        fields = ['book', 'copy_number', 'status']

    def clean(self):
        cleaned = super().clean()
        status = cleaned.get('status')

        if self.instance and self.instance.pk:
            open_loan = Loan.objects.filter(
                copy=self.instance,
                return_date__isnull=True
            ).exists()
        else:
            open_loan = False

        if open_loan and status != BookCopy.Status.BORROWED:
            self.add_error(
                'status',
                'Return the open loan before changing this copy status.'
            )

        elif not open_loan and status == BookCopy.Status.BORROWED:
            self.add_error(
                'status',
                'A copy can be marked borrowed only when a loan is issued.'
            )

        return cleaned



class LoanForm(forms.ModelForm):
    class Meta:
        model = Loan
        fields = ['member', 'copy', 'issue_date']
        widgets = {
            'issue_date': forms.DateInput(attrs={'type': 'date'}),
        }

   
def clean(self):
    cleaned = super().clean()
    issue_date = cleaned.get('issue_date')
    copy = cleaned.get('copy')

    if issue_date and issue_date > timezone.localdate():
        self.add_error(
            'issue_date',
            'Issue date cannot be in the future.'
        )

    if copy:
        available = copy.status == BookCopy.Status.AVAILABLE

        if self.instance and self.instance.pk and self.instance.copy_id == copy.pk:
            available = available or self.instance.return_date is None

        other_open_loans = Loan.objects.filter(
            copy=copy,
            return_date__isnull=True
        )

        if self.instance and self.instance.pk:
            other_open_loans = other_open_loans.exclude(
                pk=self.instance.pk
            )

        if not available or other_open_loans.exists():
            self.add_error(
                'copy',
                'This book copy is not available to issue.'
            )

    return cleaned



class ReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = ['member', 'book', 'expiry_date']
        widgets = {'expiry_date': forms.DateInput(attrs={'type': 'date'})}

    def clean(self):
        cleaned = super().clean()
        member = cleaned.get('member')
        book = cleaned.get('book')
        expiry_date = cleaned.get('expiry_date')
        if expiry_date and expiry_date < timezone.localdate():
            self.add_error('expiry_date', 'Expiry date cannot be in the past.')
        if member and book:
            active = Reservation.objects.filter(
                member=member,
                book=book,
                reservation_status=Reservation.Status.ACTIVE,
            )
            if self.instance and self.instance.pk:
                active = active.exclude(pk=self.instance.pk)
            if active.exists():
                self.add_error(
                    'book', 'This member already has an active reservation for this book.'
                )
        return cleaned


class FineForm(forms.ModelForm):
    class Meta:
        model = Fine
        fields = ['loan', 'amount', 'reason', 'payment_status', 'paid_at']
        widgets = {'paid_at': forms.DateTimeInput(attrs={'type': 'datetime-local'})}

    def clean(self):
        cleaned = super().clean()
        amount = cleaned.get('amount')
        payment_status = cleaned.get('payment_status')
        paid_at = cleaned.get('paid_at')
        if amount is not None and amount < 0:
            self.add_error('amount', 'Fine amount cannot be negative.')
        if paid_at and payment_status != Fine.PaymentStatus.PAID:
            self.add_error('paid_at', 'Set a payment date only for a paid fine.')
        if payment_status == Fine.PaymentStatus.PAID and not paid_at:
            cleaned['paid_at'] = timezone.now()
        return cleaned


