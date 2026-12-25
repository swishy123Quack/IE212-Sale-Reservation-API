from django.db import models
from django.db.models import F, Q
from django.contrib.auth.models import AbstractUser
from django.conf import settings

class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        SELLER = "SELLER", "Seller"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.CUSTOMER)

class Category(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Category"
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name

class Campaign(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default="")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")),
                name="campaign_end_after_start",
                violation_error_message="End time must be after start time."
            )
        ]


class Product(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default="")
    seller = models.ForeignKey(User, on_delete=models.PROTECT, related_name="products", null=True, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=3)
    stock = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')

    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL, related_name='campaign', null=True, blank=True)
    sale_price = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gt=0),
                name="product_price_positive",
                violation_error_message="Price must be greater than 0.",
            ),
            models.CheckConstraint(
                condition=Q(stock__gte=0),
                name="product_stock_not_negative",
                violation_error_message="Stock cannot be negative.",
            ),
            models.CheckConstraint(
                condition=(
                    Q(sale_price__isnull=True)
                    | Q(sale_price__gt=0, sale_price__lt=F("price"))
                ),
                name="product_sale_price_valid",
                violation_error_message="Sale price must be greater than 0 and lower than the normal price.",
            ),
        ]

    def __str__(self):
        return self.name

class Coupon(models.Model):
    class DiscountType(models.TextChoices):
        PERCENTAGE = "PERCENTAGE", "Percentage"
        FIXED = "FIXED", "Fixed amount"

    code = models.CharField(max_length=50)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coupons", null=True, blank=True)

    category = models.ForeignKey(Category, on_delete=models.CASCADE, null=True, blank=True, related_name="coupons")
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, null=True, blank=True, related_name="coupons")

    discount_type = models.CharField(max_length=10, choices=DiscountType.choices)
    discount_value = models.DecimalField(max_digits=12, decimal_places=3)
    max_discount = models.DecimalField(max_digits=12, decimal_places=3)

    start_at = models.DateTimeField()
    end_at = models.DateTimeField()

    usage_limit = models.PositiveIntegerField()
    used_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.code

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(discount_value__gt=0),
                name="coupon_discount_positive",
                violation_error_message="Discount value must be greater than 0.",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(discount_type="PERCENTAGE")
                    | Q(discount_value__lte=100)
                ),
                name="coupon_percentage_max_100",
                violation_error_message="Percentage discount cannot exceed 100.",
            ),
            models.CheckConstraint(
                condition=Q(max_discount__gte=0),
                name="coupon_max_discount_not_negative",
                violation_error_message="Maximum discount cannot be negative.",
            ),
            models.CheckConstraint(
                condition=Q(start_at__lt=F("end_at")),
                name="coupon_valid_date_range",
                violation_error_message="End time must be after start time.",
            ),
            models.CheckConstraint(
                condition=Q(used_count__lte=F("usage_limit")),
                name="coupon_usage_within_limit",
                violation_error_message="Used count cannot exceed the usage limit.",
            ),
            models.UniqueConstraint(
                fields=["code"],
                condition=Q(user__isnull=True),
                name="unique_global_coupon_code",
                violation_error_message="A global coupon with this code already exists.",
            ),
            models.UniqueConstraint(
                fields=["user", "code"],
                condition=Q(user__isnull=False),
                name="unique_user_coupon_code",
                violation_error_message="This user already has a coupon with this code.",
            ),
        ]


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="orders")
    address = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)

    coupon = models.ForeignKey(Coupon, on_delete=models.PROTECT, related_name="coupon", null=True, blank=True)
    discount_description = models.TextField(blank=True, default="")

    original_amount = models.DecimalField(max_digits=12, decimal_places=3)
    final_amount = models.DecimalField(max_digits=12, decimal_places=3)

    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, null=True, blank=True)

    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=3)

class Payment(models.Model):
    class Status(models.TextChoices):
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='payments')
    provider = models.CharField(max_length=50)
    amount = models.DecimalField(max_digits=12, decimal_places=3)
    status = models.CharField(max_length=10, choices=Status.choices)
    provider_transaction_id = models.CharField(max_length=255, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="payment_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["provider", "provider_transaction_id"],
                condition=models.Q(provider_transaction_id__isnull=False),
                name="unique_provider_transaction",
            ),
            models.UniqueConstraint(
                fields=["order"],
                condition=models.Q(status="SUCCEEDED"),
                name="one_successful_payment_per_order",
            )
        ]

    def __str__(self):
        return f"Payment #{self.id} - {self.status}"

class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews")
    order_item = models.OneToOneField(OrderItem, on_delete=models.CASCADE, related_name="review")
    rating = models.DecimalField(max_digits=3, decimal_places=1)
    comment = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(rating__gte=0) & Q(rating__lte=10),
                name="review_rating_between_0_and_10",
                violation_error_message="Rating must be between 0 and 10.",
            ),
        ]