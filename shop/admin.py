from django.contrib import admin
from .models import Product, Category, Campaign, Order, OrderItem, Coupon, User, Payment, Review

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ["product", "quantity", "unit_price"]
    can_delete = False

admin.site.register(Product)
admin.site.register(Category)
admin.site.register(Campaign)
admin.site.register(OrderItem)
admin.site.register(Coupon)
admin.site.register(User)
admin.site.register(Payment)
admin.site.register(Review)

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "user",
        "address",
        "status",
        "original_amount",
        "final_amount",
        "created_at",
    ]

    inlines = [OrderItemInline]