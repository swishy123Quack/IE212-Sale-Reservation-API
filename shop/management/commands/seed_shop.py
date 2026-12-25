from datetime import datetime, timezone as dt_timezone

from django.contrib.auth.hashers import make_password
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from shop.models import Campaign, Category, Coupon, Order, OrderItem, Payment, Product, Review, User

ADMIN_PASSWORD = "admin12345"
USER_PASSWORD = "demo12345"

# "Now" as recorded in the fixture. Orders from 2006-2007 keep their original dates.
FIXTURE_TIME = datetime(2026, 12, 22, 9, 17, 49, tzinfo=dt_timezone.utc)
FIXTURE_YEAR_START = datetime(2026, 1, 1, tzinfo=dt_timezone.utc)

DATE_FIELDS = {
    Campaign: ["start_at", "end_at", "created_at"],
    Coupon: ["start_at", "end_at", "created_at"],
    Order: ["created_at", "expires_at"],
    Payment: ["created_at", "completed_at"],
    Review: ["created_at"],
}


class Command(BaseCommand):
    help = "Replace ALL shop data and accounts with the QLBH demo dataset."

    @transaction.atomic
    def handle(self, *args, **options):
        self.clear_data()
        call_command("loaddata", "qlbh", verbosity=0)
        self.shift_dates(timezone.now() - FIXTURE_TIME)
        self.set_passwords()

        self.stdout.write(self.style.SUCCESS(
            "QLBH demo data loaded.\n"
            f"Admins: demo_admin, demo_admin2, thuhashop / {ADMIN_PASSWORD}\n"
            f"Sellers: seller_alex, seller_bella, seller_chris / {USER_PASSWORD}\n"
            f"Customers: kh01 to kh10, alice, bob, charlie, david, emma / {USER_PASSWORD}"
        ))

    def clear_data(self):
        # Dependent records go first to respect protected foreign keys.
        for model in (Review, Payment, OrderItem, Order, Coupon, Product, Campaign, Category, User):
            model.objects.all().delete()

    def shift_dates(self, offset):
        """Move recent records so campaigns and coupons are current when the command runs."""
        for model, fields in DATE_FIELDS.items():
            model.objects.filter(created_at__gte=FIXTURE_YEAR_START).update(
                **{field: F(field) + offset for field in fields}
            )

    def set_passwords(self):
        users = User.objects.filter(is_active=True)
        users.filter(is_staff=True).update(password=make_password(ADMIN_PASSWORD))
        users.filter(is_staff=False).update(password=make_password(USER_PASSWORD))
