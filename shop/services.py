from decimal import Decimal
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Product, CampaignProduct, Order, OrderItem, Coupon

@transaction.atomic
def create_order(user, items, *, address, coupon=None):
    products = {}
    quantities = {}
    campaigns = {}
    prices = {}

    for item in items:
        product = item["product"]
        quantity = item["quantity"]

        products[product.id] = product
        quantities[product.id] = quantities.get(product.id, 0) + quantity

    original_amount = Decimal("0.000")
    now = timezone.now()

    orders = []
    for product_id, quantity in quantities.items():
        product = products[product_id]
        if product.stock < quantity:
            raise ValidationError(f"Not enough stock for {product.name}")

        product.stock -= quantity
        product.save(update_fields=["stock"])

        campaign_product = (
            CampaignProduct.objects
            .filter(
                product=product,
                campaign__start_at__lte=now,
                campaign__end_at__gt=now,
            )
            .select_related("campaign")
            .first()
        )

        unit_price = product.price
        if campaign_product:
            unit_price = campaign_product.sale_price

        original_amount += unit_price * quantity
        orders.append({
            "product": product,
            "quantity": quantity,
            "unit_price": unit_price,
        })

        campaigns[product.id] = campaign_product.campaign if campaign_product else None
        prices[product.id] = unit_price * quantity

    discount = Decimal("0.000")
    discount_description = ""

    if coupon != None:
        coupon_obj = Coupon.objects.filter(code=coupon, user=user).first()
        if coupon_obj == None:
            coupon_obj = Coupon.objects.filter(code=coupon, user__isnull=True).first()
            if coupon_obj == None:
                raise ValidationError(f"Coupon {coupon} doesn't exist")

        if now < coupon_obj.start_at or now >= coupon_obj.end_at:
            raise ValidationError(f"Coupon {coupon} expired")

        if coupon_obj.usage_limit == coupon_obj.used_count:
            raise ValidationError(f"Coupon {coupon} has no more usage left")

        #todo: should be updated after payment? 
        coupon_obj.used_count += 1
        coupon_obj.save(update_fields=["used_count"])

        total_applied = 0
        for product_id, quantity in quantities.items():
            product = products[product_id]
            apply = True

            if coupon_obj.campaign != None:
                if campaigns[product.id] == None or campaigns[product.id].id != coupon_obj.campaign_id:
                    apply = False

            if coupon_obj.category != None:
                if product.category == None or product.category_id != coupon_obj.category_id:
                    apply = False   

            if apply:
                discount_description += f"- Applied coupon on {product.name}\n"
                total_applied += prices[product.id]

        if coupon_obj.discount_type == Coupon.DiscountType.FIXED:
            discount = min(coupon_obj.discount_value, total_applied)
        else:
            discount = total_applied * coupon_obj.discount_value / 100

        discount = min(discount, coupon_obj.max_discount)
        discount_description += f"- Discount: {discount}"

    final_amount = original_amount - discount
    order = Order.objects.create(
        user=user,
        address=address,
        status=Order.Status.PENDING,
        original_amount=original_amount,
        final_amount=final_amount,
        discount_description=discount_description,
        expires_at=now + timedelta(minutes=15),
    )

    OrderItem.objects.bulk_create([
        OrderItem(
            order=order,
            product=item["product"],
            quantity=item["quantity"],
            unit_price=item["unit_price"],
        )
        for item in orders
    ])

    return order
