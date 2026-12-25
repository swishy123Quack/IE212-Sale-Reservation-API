from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Campaign, Category, Coupon, Order, OrderItem, Payment, Product, Review, User

ADDRESS = "18 Nguyễn Văn Cừ, Quận 5, TP. Hồ Chí Minh"


class ShopDataMixin:
    def setUp(self):
        self.now = timezone.now()
        self.admin = User.objects.create_user(username="admin01", is_staff=True)
        self.customer = User.objects.create_user(username="kh01")
        self.category = Category.objects.create(name="Bút viết")
        self.product = Product.objects.create(
            name="Bút chì", price=3000, stock=5, category=self.category
        )

    def coupon_data(self, **changes):
        return {
            "code": "GIAM10",
            "discount_type": "PERCENTAGE",
            "discount_value": "10",
            "max_discount": "5000",
            "start_at": self.now - timedelta(days=1),
            "end_at": self.now + timedelta(days=1),
            "usage_limit": 5,
            **changes,
        }

    def create_order(self, **changes):
        data = {
            "items": [{"product": self.product.pk, "quantity": 1}],
            "address": ADDRESS,
            **changes,
        }
        return self.client.post("/orders/", data, format="json")


class MigrationTests(TestCase):
    def test_models_match_migrations(self):
        call_command("makemigrations", check=True, dry_run=True, verbosity=0)


class DatabaseConstraintTests(ShopDataMixin, TestCase):
    def assert_rejected(self, constraint, action):
        with self.assertRaisesMessage(IntegrityError, constraint), transaction.atomic():
            action()

    def test_invalid_product_is_rejected(self):
        cases = [
            ("product_price_positive", {"price": -1}),
            ("product_stock_not_negative", {"stock": -1}),
            ("product_sale_price_valid", {"sale_price": -1}),
            ("product_sale_price_valid", {"sale_price": 3000}),
        ]
        for constraint, changes in cases:
            with self.subTest(changes=changes):
                products = Product.objects.filter(pk=self.product.pk)
                self.assert_rejected(constraint, lambda: products.update(**changes))

    def test_campaign_must_end_after_start(self):
        self.assert_rejected(
            "campaign_end_after_start",
            lambda: Campaign.objects.create(name="Sai ngày", start_at=self.now, end_at=self.now),
        )

    def test_negative_max_discount_is_rejected(self):
        self.assert_rejected(
            "coupon_max_discount_not_negative",
            lambda: Coupon.objects.create(**self.coupon_data(max_discount=-1)),
        )


class AdminApiValidationTests(ShopDataMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.admin)

    def assert_bad_request(self, response, message):
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn(message, str(response.data))

    def test_invalid_product(self):
        data = {"name": "Thước", "price": "5000", "stock": 1, "category": self.category.pk}
        for changes, message in (
            ({"price": "-1"}, "Price must be greater than 0."),
            ({"stock": -1}, "Stock cannot be negative."),
        ):
            with self.subTest(changes=changes):
                self.assert_bad_request(
                    self.client.post("/products/", {**data, **changes}), message
                )

        response = self.client.patch(f"/products/{self.product.pk}/", {"stock": -1})
        self.assert_bad_request(response, "Stock cannot be negative.")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    def test_campaign_with_reversed_dates(self):
        response = self.client.post("/campaigns/", {
            "name": "Sai ngày",
            "start_at": self.now,
            "end_at": self.now - timedelta(days=1),
        })
        self.assert_bad_request(response, "End time must be after start time.")

    def test_invalid_coupon(self):
        Coupon.objects.create(**self.coupon_data(code="CHUNG"))
        Coupon.objects.create(**self.coupon_data(code="RIENG", user=self.customer))
        for changes, message in (
            ({"end_at": self.now - timedelta(days=2)}, "End time must be after start time."),
            ({"discount_value": "101"}, "Percentage discount cannot exceed 100."),
            ({"max_discount": "-1"}, "Maximum discount cannot be negative."),
            ({"code": "CHUNG"}, "A global coupon with this code already exists."),
            ({"code": "RIENG", "user": self.customer.pk}, "code"),
        ):
            with self.subTest(changes=changes):
                response = self.client.post("/coupons/", self.coupon_data(**changes))
                self.assert_bad_request(response, message)

    def test_coupon_can_be_updated_without_changing_code(self):
        coupon = Coupon.objects.create(**self.coupon_data())
        response = self.client.patch(f"/coupons/{coupon.pk}/", {"usage_limit": 9})
        self.assertEqual(response.status_code, 200, response.data)

    def test_records_in_use_cannot_be_deleted(self):
        coupon = Coupon.objects.create(**self.coupon_data())
        order = Order.objects.create(
            user=self.customer, address=ADDRESS, coupon=coupon,
            original_amount=3000, final_amount=2700,
        )
        OrderItem.objects.create(order=order, product=self.product, quantity=1, unit_price=3000)

        for url in (
            f"/products/{self.product.pk}/",
            f"/categories/{self.category.pk}/",
            f"/coupons/{coupon.pk}/",
        ):
            with self.subTest(url=url):
                self.assert_bad_request(self.client.delete(url), "in use")


class OrderApiTests(ShopDataMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.customer)

    def assert_no_order_created(self):
        self.assertFalse(Order.objects.exists())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    def test_address_is_saved_and_returned(self):
        response = self.create_order(address=f"  {ADDRESS}  ")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["address"], ADDRESS)
        order = Order.objects.get()
        self.assertEqual(order.address, ADDRESS)
        self.assertEqual(self.client.get(f"/orders/{order.pk}/").data["address"], ADDRESS)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 4)

    def test_invalid_address_does_not_reserve_stock(self):
        items = [{"product": self.product.pk, "quantity": 1}]
        for fields in ({}, {"address": None}, {"address": "   "}, {"address": "a" * 256}):
            with self.subTest(fields=fields):
                response = self.client.post("/orders/", {"items": items, **fields}, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn("address", response.data)
        self.assert_no_order_created()

    def test_order_needs_items(self):
        response = self.create_order(items=[])
        self.assertEqual(response.status_code, 400)
        self.assertIn("items", response.data)
        self.assert_no_order_created()

    def test_zero_amount_order_cannot_be_paid(self):
        Coupon.objects.create(**self.coupon_data(code="FREE", discount_value="100"))
        order_id = self.create_order(coupon="FREE").data["id"]
        response = self.client.post(f"/orders/{order_id}/pay/", {"result": "SUCCESS"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Payment.objects.exists())

    def test_rating_must_be_between_0_and_10(self):
        order = self.create_order().data
        self.client.post(f"/orders/{order['id']}/pay/", {"result": "SUCCESS"})
        url = f"/products/{self.product.pk}/reviews/post/"
        data = {"order_item": order["items"][0]["id"]}

        response = self.client.post(url, {**data, "rating": "11"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Review.objects.exists())
        self.assertEqual(self.client.post(url, {**data, "rating": "9"}).status_code, 201)


class SeedShopTests(APITestCase):
    def setUp(self):
        # Run twice: the command must be repeatable.
        for _ in range(2):
            call_command("seed_shop", stdout=StringIO())

    def login(self, username, password):
        return self.client.post("/users/login", {"username": username, "password": password})

    def test_qlbh_data_is_complete_and_consistent(self):
        for model, count in (
            (Category, 4), (Product, 24), (Campaign, 5), (Coupon, 11),
            (Order, 31), (OrderItem, 60), (Payment, 28), (Review, 5),
        ):
            with self.subTest(model=model.__name__):
                self.assertEqual(model.objects.count(), count)

        for order in Order.objects.prefetch_related("items"):
            with self.subTest(order=order.pk):
                total = sum(item.unit_price * item.quantity for item in order.items.all())
                self.assertEqual(order.original_amount, total)
                self.assertTrue(order.address)
                paid = order.payments.filter(status=Payment.Status.SUCCEEDED).exists()
                self.assertEqual(paid, order.status == Order.Status.CONFIRMED)

    def test_accounts_can_log_in(self):
        for username, password in (
            ("demo_admin", "admin12345"),
            ("thuhashop", "admin12345"),
            ("seller_alex", "demo12345"),
            ("kh01", "demo12345"),
            ("alice", "demo12345"),
        ):
            with self.subTest(username=username):
                response = self.login(username, password)
                self.assertEqual(response.status_code, 200, response.data)

    def test_customer_can_order_with_current_campaign_and_coupon(self):
        token = self.login("kh01", "demo12345").data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        response = self.client.post("/orders/", {
            "items": [{"product": 1, "quantity": 2}],
            "address": ADDRESS,
            "coupon": "CAMON",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Decimal(response.data["original_amount"]), 4800)
        self.assertEqual(Decimal(response.data["final_amount"]), 2800)
