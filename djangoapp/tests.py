from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .forms import BookCopyForm, FineForm, MemberForm
from .models import (
    Book,
    BookCopy,
    Fine,
    Loan,
    Member,
    Reservation,
)


class LibraryWorkflowTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.media_directory = TemporaryDirectory(prefix='djangoapp-test-media-')
        cls.media_override = override_settings(MEDIA_ROOT=cls.media_directory.name)
        cls.media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.media_override.disable()
        cls.media_directory.cleanup()

    @classmethod
    def setUpTestData(cls):
        cls.admin_group, _ = Group.objects.get_or_create(name='Admin')
        cls.user_group, _ = Group.objects.get_or_create(name='User')
        cls.admin = User.objects.create_user(
            username='test-admin', email='admin-test@example.edu', password='TestPass123!'
        )
        cls.admin.groups.add(cls.admin_group)
        cls.reader = User.objects.create_user(
            username='test-reader', email='reader-test@example.edu', password='TestPass123!'
        )
        cls.reader.groups.add(cls.user_group)
        cls.member = Member.objects.create(
            name='Test Reader',
            email=cls.reader.email,
            phone='5550100',
            dob='2000-01-01',
            department='Library Testing',
            membership='Student',
            comments='',
        )
        cls.book = Book.objects.create(
            isbn='TEST-ISBN-0001',
            title='A Test Book',
            publisher='Test Press',
            publication_year=2020,
            language='English',
        )
        cls.copy = BookCopy.objects.create(
            book=cls.book,
            accession_number='TEST-COPY-0001',
            shelf_location='T-1',
        )

    def png_upload(self, name='profile.png'):
        image = Image.new('RGB', (2, 2), color=(90, 30, 45))
        stream = BytesIO()
        image.save(stream, format='PNG')
        return SimpleUploadedFile(name, stream.getvalue(), content_type='image/png')

    def pdf_upload(self, name='id-card.pdf'):
        return SimpleUploadedFile(
            name,
            b'%PDF-1.4\nTest ID card\n%%EOF',
            content_type='application/pdf',
        )

    def login_admin(self):
        self.client.force_login(self.admin)

    def login_reader(self):
        self.client.force_login(self.reader)

    def test_signup_login_logout_and_role_gates(self):
        response = self.client.post(reverse('signup'), {
            'username': 'new-reader',
            'email': 'new-reader@example.edu',
            'password1': 'StrongPassword!239',
            'password2': 'StrongPassword!239',
        })
        self.assertRedirects(response, reverse('user_dashboard'))
        new_user = User.objects.get(username='new-reader')
        self.assertTrue(new_user.groups.filter(name='User').exists())
        response = self.client.post(reverse('logout'))
        self.assertRedirects(response, reverse('login'))

        response = self.client.post(reverse('login'), {
            'username': self.admin.username,
            'password': 'TestPass123!',
        })
        self.assertRedirects(response, reverse('admin_dashboard'))
        self.assertEqual(self.client.get(reverse('members')).status_code, 200)
        self.client.logout()
        self.login_reader()
        self.assertEqual(self.client.get(reverse('members')).status_code, 403)
        self.assertEqual(self.client.get(reverse('personal_details')).status_code, 200)
        self.assertEqual(Client().get(reverse('members')).status_code, 302)

    def test_book_crud_and_copy_validation(self):
        self.login_admin()
        response = self.client.post(reverse('book_create'), {
            'isbn': 'TEST-ISBN-0002', 'title': 'History Test',
            'publisher': 'Test Press', 'publication_year': '2018',
            'edition': '', 'language': 'English', 'description': '',
        })
        book = Book.objects.get(isbn='TEST-ISBN-0002')
        self.assertRedirects(response, reverse('books'))

        today = timezone.localdate().isoformat()
        response = self.client.post(
            reverse('book_copy_create', args=[book.pk]),
            {
                'book': str(book.pk), 'accession_number': 'TEST-COPY-0002',
                'shelf_location': 'H-1', 'condition': 'good',
                'availability_status': 'available', 'acquisition_date': today,
            },
        )
        self.assertRedirects(response, reverse('book_detail', args=[book.pk]))
        copy = BookCopy.objects.get(accession_number='TEST-COPY-0002')
        invalid_copy = BookCopyForm(data={
            'book': str(book.pk), 'accession_number': copy.accession_number,
            'shelf_location': 'H-2', 'condition': 'good',
            'availability_status': 'available', 'acquisition_date': today,
        })
        self.assertFalse(invalid_copy.is_valid())
        self.assertIn('accession_number', invalid_copy.errors)

        response = self.client.post(reverse('book_edit', args=[book.pk]), {
            'isbn': book.isbn, 'title': 'Updated History Test',
            'publisher': book.publisher, 'publication_year': book.publication_year,
            'edition': '', 'language': 'English', 'description': '',
        })
        self.assertRedirects(response, reverse('book_detail', args=[book.pk]))
        book.refresh_from_db()
        self.assertEqual(book.title, 'Updated History Test')
        self.assertEqual(self.client.get(reverse('book_detail', args=[book.pk])).status_code, 200)

    def test_member_upload_validation_crud_and_file_preservation(self):
        self.login_admin()
        payload = {
            'name': 'New Member', 'email': 'new-member@example.edu',
            'phone': '5550101', 'dob': '2001-02-03',
            'department': 'Engineering', 'membership': 'Student',
            'comments': 'Testing uploads.',
        }
        duplicate_email_form = MemberForm(data={
            **payload,
            'email': self.member.email,
        })
        self.assertFalse(duplicate_email_form.is_valid())
        self.assertIn('email', duplicate_email_form.errors)
        response = self.client.post(reverse('register'), {
            **payload,
            'id_card': self.pdf_upload(),
            'profile_photo': self.png_upload(),
        })
        self.assertRedirects(response, reverse('members'))
        member = Member.objects.get(email=payload['email'])
        id_path = Path(member.id_card.path)
        photo_path = Path(member.profile_photo.path)
        self.assertTrue(id_path.exists())
        self.assertTrue(photo_path.exists())

        response = self.client.post(reverse('edit_member', args=[member.pk]), {
            **payload, 'name': 'Updated Member', 'phone': '5550111',
        })
        self.assertRedirects(response, reverse('members'))
        member.refresh_from_db()
        self.assertEqual(member.name, 'Updated Member')
        self.assertEqual(member.id_card.name, 'id_cards/id-card.pdf')
        self.assertEqual(member.profile_photo.name, 'profile_photos/profile.png')
        self.assertTrue(id_path.exists())
        self.assertTrue(photo_path.exists())

        invalid = self.client.post(reverse('register'), {
            **payload,
            'email': 'invalid-upload@example.edu',
            'id_card': SimpleUploadedFile('bad.txt', b'bad', content_type='text/plain'),
            'profile_photo': self.png_upload('valid.png'),
        })
        self.assertEqual(invalid.status_code, 200)
        self.assertFalse(Member.objects.filter(email='invalid-upload@example.edu').exists())

        response = self.client.post(reverse('delete_member', args=[member.pk]))
        self.assertRedirects(response, reverse('members'))
        self.assertFalse(Member.objects.filter(pk=member.pk).exists())

    def test_issue_return_fine_and_repeated_return(self):
        self.login_admin()
        today = timezone.localdate()
        issue_date = today - timedelta(days=settings.LIBRARY_BORROWING_DAYS + 2)
        response = self.client.post(reverse('loan_create'), {
            'member': str(self.member.pk), 'copy': str(self.copy.pk),
            'issue_date': issue_date.isoformat(),
        })
        self.assertRedirects(response, reverse('loans'))
        loan = Loan.objects.get(member=self.member, copy=self.copy)
        self.assertEqual(loan.due_date, issue_date + timedelta(days=settings.LIBRARY_BORROWING_DAYS))
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, BookCopy.Status.ON_LOAN)

        duplicate = self.client.post(reverse('loan_create'), {
            'member': str(self.member.pk), 'copy': str(self.copy.pk),
            'issue_date': today.isoformat(),
        })
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(Loan.objects.filter(copy=self.copy, return_date__isnull=True).count(), 1)

        response = self.client.post(reverse('loan_return', args=[loan.pk]))
        self.assertRedirects(response, reverse('loans'))
        loan.refresh_from_db()
        self.assertEqual(loan.loan_status, Loan.Status.RETURNED)
        fine = Fine.objects.get(loan=loan)
        self.assertEqual(fine.amount, settings.LIBRARY_FINE_DAILY_RATE * 2)
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, BookCopy.Status.AVAILABLE)

        self.client.post(reverse('loan_return', args=[loan.pk]))
        self.assertEqual(Fine.objects.filter(loan=loan).count(), 1)

        response = self.client.post(reverse('fine_mark_paid', args=[fine.pk]))
        self.assertRedirects(response, reverse('fines'))
        fine.refresh_from_db()
        self.assertEqual(fine.payment_status, Fine.PaymentStatus.PAID)
        self.assertIsNotNone(fine.paid_at)

        negative = FineForm(data={
            'loan': str(loan.pk), 'amount': '-1.00', 'reason': 'Invalid',
            'payment_status': 'unpaid', 'paid_at': '',
        })
        self.assertFalse(negative.is_valid())
        self.assertIn('amount', negative.errors)

    def test_reservation_duplicate_fulfillment_and_status(self):
        self.login_reader()
        expiry = (timezone.localdate() + timedelta(days=5)).isoformat()
        data = {'book': str(self.book.pk), 'expiry_date': expiry}
        response = self.client.post(
            reverse('reservation_create', args=[self.book.pk]), data
        )
        self.assertRedirects(response, reverse('my_reservations'))
        reservation = Reservation.objects.get(member=self.member, book=self.book)

        duplicate = self.client.post(
            reverse('reservation_create', args=[self.book.pk]), data
        )
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(
            Reservation.objects.filter(
                member=self.member, book=self.book,
                reservation_status=Reservation.Status.ACTIVE,
            ).count(),
            1,
        )

        self.login_admin()
        response = self.client.post(
            reverse('reservation_process', args=[reservation.pk]),
            {'action': 'fulfilled'},
        )
        self.assertRedirects(response, reverse('reservations'))
        reservation.refresh_from_db()
        self.assertEqual(reservation.reservation_status, Reservation.Status.FULFILLED)
        self.assertTrue(Loan.objects.filter(member=self.member, copy=self.copy, return_date__isnull=True).exists())
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, BookCopy.Status.ON_LOAN)

    def test_availability_json_and_csrf(self):
        url = reverse('book_availability', args=[self.book.pk])
        self.assertEqual(self.client.get(url).status_code, 401)
        self.login_reader()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['available_copies'], 1)
        self.assertEqual(response.json()['status'], 'available')
        self.assertEqual(self.client.get(reverse('book_availability', args=[999999])).status_code, 404)
        method_response = self.client.post(url, {})
        self.assertEqual(method_response.status_code, 405)
        self.assertEqual(method_response['Allow'], 'GET')

        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)
        self.assertEqual(csrf_client.post(reverse('logout')).status_code, 403)

    def test_self_service_profile_and_responsive_assets(self):
        self.login_reader()
        response = self.client.post(reverse('personal_details'), {
            'name': self.member.name,
            'email': self.member.email,
            'phone': '5550199',
            'dob': '2000-01-01',
            'department': self.member.department,
            'comments': 'Updated by reader.',
        })
        self.assertRedirects(response, reverse('personal_details'))
        self.member.refresh_from_db()
        self.assertEqual(self.member.phone, '5550199')

        css = Path(settings.BASE_DIR, 'djangoapp/static/djangoapp/style.css').read_text(encoding='utf-8')
        js = Path(settings.BASE_DIR, 'djangoapp/static/djangoapp/main.js').read_text(encoding='utf-8')
        self.assertIn('@media (max-width: 780px)', css)
        self.assertIn('fetch(url', js)

