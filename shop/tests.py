from rest_framework.test import APITestCase

from .models import Category, Order, Product, User


class OrderAddressTests(APITestCase):
    def setUp(self):
        self.client.force_authenticate(User.objects.create_user(username="kh01"))
        self.product = Product.objects.create(
            name="Bút chì", price=3000, stock=2,
            category=Category.objects.create(name="Bút viết"),
        )
        self.items = [{"product": self.product.pk, "quantity": 1}]

    def test_address_saved_and_returned(self):
        address = "18 Nguyễn Văn Cừ, Quận 5, TP. Hồ Chí Minh"
        response = self.client.post(
            "/orders/", {"items": self.items, "address": f"  {address}  "}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["address"], address)
        order = Order.objects.get()
        self.assertEqual(order.address, address)
        detail = self.client.get(f"/orders/{order.pk}/")
        self.assertEqual(detail.data["address"], address)

    def test_invalid_address_does_not_reserve_stock(self):
        for fields in ({}, {"address": None}, {"address": "   "}, {"address": "a" * 256}):
            with self.subTest(fields=fields):
                response = self.client.post(
                    "/orders/", {"items": self.items, **fields}, format="json"
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("address", response.data)
        self.assertFalse(Order.objects.exists())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 2)
