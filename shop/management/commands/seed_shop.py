
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from shop.models import (
    Category,
    Product,
    Campaign,
    CampaignProduct,
    Coupon,
    Order,
    OrderItem,
)


User = get_user_model()


class Command(BaseCommand):
    help = "Seed the shop database with demo data"

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()

        self.stdout.write("Creating users...")
        users = self.seed_users()

        self.stdout.write("Creating categories...")
        categories = self.seed_categories()

        self.stdout.write("Creating products...")
        products = self.seed_products(categories)

        self.stdout.write("Creating campaigns...")
        campaigns = self.seed_campaigns(now)

        self.stdout.write("Creating campaign products...")
        self.seed_campaign_products(campaigns, products)

        self.stdout.write("Creating coupons...")
        self.seed_coupons(users, categories, campaigns, now)

        self.stdout.write("Creating orders...")
        self.seed_orders(users, products, now)

        self.stdout.write(
            self.style.SUCCESS("Shop database seeded successfully!")
        )

    def seed_users(self):
        data = [
            ("alice", "alice@example.com", "FREE"),
            ("bob", "bob@example.com", "SILVER"),
            ("charlie", "charlie@example.com", "GOLD"),
            ("david", "david@example.com", "DIAMOND"),
            ("emma", "emma@example.com", "FREE"),
        ]

        users = {}

        for username, email, membership in data:
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={"email": email},
            )

            user.email = email
            user.membership = membership
            user.set_password("demo12345")
            user.save()

            users[username] = user

        admin, _ = User.objects.get_or_create(
            username="demo_admin",
            defaults={"email": "admin@example.com"},
        )

        admin.email = "admin@example.com"
        admin.membership = "DIAMOND"
        admin.is_staff = True
        admin.is_superuser = True
        admin.set_password("admin12345")
        admin.save()

        users["admin"] = admin

        return users

    def seed_categories(self):
        data = [
            ("Electronics", "Electronic devices and accessories"),
            ("Clothing", "Clothes and fashion accessories"),
            ("Books", "Books and educational materials"),
            ("Home", "Household products and appliances"),
        ]

        categories = {}

        for name, description in data:
            category, _ = Category.objects.update_or_create(
                name=name,
                defaults={"description": description},
            )
            categories[name] = category

        return categories

    def seed_products(self, categories):
        data = [
            ("Laptop Pro", "High-performance laptop", "1500.000", 20, "Electronics"),
            ("Wireless Mouse", "Ergonomic wireless mouse", "25.000", 100, "Electronics"),
            ("Mechanical Keyboard", "RGB mechanical keyboard", "80.000", 50, "Electronics"),
            ("Gaming Monitor", "27-inch gaming monitor", "350.000", 30, "Electronics"),
            ("USB-C Hub", "Multiport USB-C hub", "45.000", 80, "Electronics"),

            ("Basic T-Shirt", "Comfortable cotton T-shirt", "15.000", 100, "Clothing"),
            ("Hoodie", "Warm casual hoodie", "40.000", 60, "Clothing"),
            ("Jeans", "Classic denim jeans", "50.000", 50, "Clothing"),
            ("Sneakers", "Everyday sneakers", "75.000", 40, "Clothing"),

            ("Python Programming", "Learn Python programming", "35.000", 100, "Books"),
            ("Algorithms Handbook", "Algorithms and data structures", "55.000", 50, "Books"),
            ("Database Design", "Introduction to database design", "45.000", 40, "Books"),

            ("Desk Lamp", "Adjustable LED desk lamp", "30.000", 70, "Home"),
            ("Office Chair", "Ergonomic office chair", "180.000", 25, "Home"),
            ("Water Bottle", "Reusable stainless steel bottle", "20.000", 100, "Home"),
        ]

        products = {}

        for name, description, price, stock, category_name in data:
            product, _ = Product.objects.update_or_create(
                name=name,
                defaults={
                    "description": description,
                    "price": Decimal(price),
                    "stock": stock,
                    "category": categories[category_name],
                },
            )
            products[name] = product

        return products

    def seed_campaigns(self, now):
        data = [
            {
                "name": "Summer Sale",
                "description": "An expired summer promotion",
                "start_at": now - timedelta(days=60),
                "end_at": now - timedelta(days=30),
                "min_membership": "FREE",
            },
            {
                "name": "Winter Sale",
                "description": "Currently active promotion",
                "start_at": now - timedelta(days=5),
                "end_at": now + timedelta(days=10),
                "min_membership": "FREE",
            },
            {
                "name": "Diamond Exclusive",
                "description": "Upcoming promotion for Diamond members",
                "start_at": now + timedelta(days=15),
                "end_at": now + timedelta(days=30),
                "min_membership": "DIAMOND",
            },
        ]

        campaigns = {}

        for item in data:
            name = item["name"]
            defaults = {
                key: value
                for key, value in item.items()
                if key != "name"
            }

            # Support the optional publication status field.
            if any(f.name == "status" for f in Campaign._meta.fields):
                defaults["status"] = "PUBLISHED"

            campaign, _ = Campaign.objects.update_or_create(
                name=name,
                defaults=defaults,
            )

            campaigns[name] = campaign

        return campaigns

    def seed_campaign_products(self, campaigns, products):
        data = [
            ("Summer Sale", "Laptop Pro", "1300.000"),
            ("Summer Sale", "Wireless Mouse", "20.000"),
            ("Summer Sale", "Basic T-Shirt", "12.000"),

            ("Winter Sale", "Mechanical Keyboard", "65.000"),
            ("Winter Sale", "Gaming Monitor", "300.000"),
            ("Winter Sale", "Hoodie", "32.000"),
            ("Winter Sale", "Python Programming", "28.000"),

            ("Diamond Exclusive", "Sneakers", "60.000"),
            ("Diamond Exclusive", "Office Chair", "150.000"),
            ("Diamond Exclusive", "Algorithms Handbook", "45.000"),
        ]

        for campaign_name, product_name, sale_price in data:
            CampaignProduct.objects.update_or_create(
                campaign=campaigns[campaign_name],
                product=products[product_name],
                defaults={
                    "sale_price": Decimal(sale_price),
                    "silver_bonus": Decimal("0.00"),
                    "gold_bonus": Decimal("5.00"),
                    "diamond_bonus": Decimal("10.00"),
                },
            )

    def seed_coupons(self, users, categories, campaigns, now):
        data = [
            {
                "code": "GLOBAL10",
                "user": None,
                "category": None,
                "campaign": None,
                "discount_type": "PERCENTAGE",
                "discount_value": "10.000",
            },
            {
                "code": "GLOBAL20",
                "user": None,
                "category": None,
                "campaign": None,
                "discount_type": "PERCENTAGE",
                "discount_value": "20.000",
            },
            {
                "code": "ELEC15",
                "user": None,
                "category": "Electronics",
                "campaign": None,
                "discount_type": "PERCENTAGE",
                "discount_value": "15.000",
            },
            {
                "code": "WINTER50",
                "user": None,
                "category": None,
                "campaign": "Winter Sale",
                "discount_type": "FIXED",
                "discount_value": "50.000",
            },
            {
                "code": "BOOK5",
                "user": None,
                "category": "Books",
                "campaign": None,
                "discount_type": "FIXED",
                "discount_value": "5.000",
            },
            {
                "code": "ALICE10",
                "user": "alice",
                "category": None,
                "campaign": None,
                "discount_type": "PERCENTAGE",
                "discount_value": "10.000",
            },
            {
                "code": "BOB15",
                "user": "bob",
                "category": None,
                "campaign": None,
                "discount_type": "PERCENTAGE",
                "discount_value": "15.000",
            },
            {
                "code": "CHARLIE20",
                "user": "charlie",
                "category": None,
                "campaign": None,
                "discount_type": "PERCENTAGE",
                "discount_value": "20.000",
            },
            {
                "code": "DAVID25",
                "user": "david",
                "category": None,
                "campaign": None,
                "discount_type": "PERCENTAGE",
                "discount_value": "25.000",
            },
            {
                "code": "EMMA5",
                "user": "emma",
                "category": None,
                "campaign": None,
                "discount_type": "FIXED",
                "discount_value": "5.000",
            },
        ]

        for item in data:
            user = users[item["user"]] if item["user"] else None
            category = (
                categories[item["category"]]
                if item["category"] else None
            )
            campaign = (
                campaigns[item["campaign"]]
                if item["campaign"] else None
            )

            defaults = {
                "category": category,
                "campaign": campaign,
                "discount_type": item["discount_type"],
                "discount_value": Decimal(item["discount_value"]),
                "start_at": now - timedelta(days=1),
                "end_at": now + timedelta(days=30),
                "usage_limit": 100,
                "used_count": 0,
            }

            # Support the optional maximum discount field.
            if any(f.name == "max_discount" for f in Coupon._meta.fields):
                defaults["max_discount"] = Decimal("100.000")

            Coupon.objects.update_or_create(
                code=item["code"],
                user=user,
                defaults=defaults,
            )

    def seed_orders(self, users, products, now):
        data = [
            ("alice", "CONFIRMED", [
                ("Wireless Mouse", 2),
                ("Basic T-Shirt", 1),
            ]),
            ("bob", "CONFIRMED", [
                ("Mechanical Keyboard", 1),
                ("Python Programming", 2),
            ]),
            ("charlie", "PENDING", [
                ("Gaming Monitor", 1),
            ]),
            ("david", "CANCELLED", [
                ("Office Chair", 1),
                ("Water Bottle", 2),
            ]),
            ("emma", "EXPIRED", [
                ("Hoodie", 1),
                ("Jeans", 1),
            ]),
        ]

        for index, (username, order_status, items) in enumerate(data, 1):
            marker = f"[SEED ORDER {index}]"
            address = f"{index * 12} Nguyễn Văn Cừ, Quận 5, TP. Hồ Chí Minh"

            original_amount = sum(
                (
                    products[name].price * quantity
                    for name, quantity in items
                ),
                Decimal("0.000"),
            )

            order, _ = Order.objects.get_or_create(
                user=users[username],
                discount_description=marker,
                defaults={
                    "status": order_status,
                    "address": address,
                    "original_amount": original_amount,
                    "final_amount": original_amount,
                    "expires_at": (
                        now + timedelta(minutes=15)
                        if order_status == "PENDING"
                        else None
                    ),
                },
            )

            # Rebuild seeded order items when the command is rerun.
            OrderItem.objects.filter(order=order).delete()

            OrderItem.objects.bulk_create([
                OrderItem(
                    order=order,
                    product=products[name],
                    quantity=quantity,
                    unit_price=products[name].price,
                )
                for name, quantity in items
            ])

            # Keep order totals and status in sync on reruns.
            order.status = order_status
            if not order.address:
                order.address = address
            order.original_amount = original_amount
            order.final_amount = original_amount
            order.expires_at = (
                now + timedelta(minutes=15)
                if order_status == "PENDING"
                else None
            )
            order.save()
