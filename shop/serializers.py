from copy import copy

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from .models import User

from .models import (
    Product,
    Category,
    Campaign,
    OrderItem,
    Order,
    Coupon,
    Payment,
    Review
)

class ModelConstraintsMixin:
    """Check the model's Meta.constraints so bad input returns 400, not a database error."""

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = copy(self.instance) if self.instance else self.Meta.model()
        for name, value in attrs.items():
            setattr(instance, name, value)

        try:
            instance.validate_constraints()
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)

        return attrs

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = '__all__'

class ProductOrderItemSerializer(serializers.ModelSerializer):
    order_status = serializers.CharField(source="order.status", read_only=True)
    order_created_at = serializers.DateTimeField(source="order.created_at", read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "order",
            "order_status",
            "order_created_at",
            "quantity",
            "unit_price",
        ]
        read_only_fields = fields

class ProductSerializer(ModelConstraintsMixin, serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = '__all__'
        read_only_fields = (
            "id",
            "seller"
        )

    def validate(self, attrs):
        price = attrs.get("price", self.instance.price if self.instance else None)
        campaign = attrs.get("campaign", self.instance.campaign if self.instance else None)
        sale_price = attrs.get("sale_price", self.instance.sale_price if self.instance else None)

        if campaign is None and sale_price is not None:
            raise serializers.ValidationError("A sale price requires a campaign.")

        if campaign is not None:
            if sale_price is None or sale_price <= 0:
                raise serializers.ValidationError("A valid sale price is required.")
            if sale_price >= price:
                raise serializers.ValidationError("Sale price must be lower than the normal price.")

        return super().validate(attrs)

class CampaignSerializer(ModelConstraintsMixin, serializers.ModelSerializer):
    class Meta:
        model = Campaign
        fields = '__all__'

class OrderCreateSerializer(serializers.Serializer):
    class OrderItemInputSerializer(serializers.Serializer):
        product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
        quantity = serializers.IntegerField(min_value=1)

    items = OrderItemInputSerializer(many=True, allow_empty=False)
    address = serializers.CharField(max_length=255)
    coupon = serializers.CharField(required=False, allow_blank=True)

class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = "__all__"

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    class Meta:
        model = Order
        fields = "__all__"

class SellerOrderSerializer(OrderSerializer):
    items = serializers.SerializerMethodField()

    def get_items(self, obj):
        request = self.context["request"]
        return OrderItemSerializer(obj.items.filter(product__seller=request.user), many=True).data


class CouponSerializer(ModelConstraintsMixin, serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = "__all__"  

class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = "__all__"

class ReviewSerializer(ModelConstraintsMixin, serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = "__all__"
        read_only_fields = (
            "id",
            "user",
            "created_at",
        )

    def validate(self, attrs):
        order_item = attrs.get("order_item", self.instance.order_item if self.instance else None)
        product = self.context.get("product")

        request = self.context["request"]
        if order_item is None:
            raise serializers.ValidationError("Order item is required.")
        if order_item.product is None:
            raise serializers.ValidationError("This order item is not associated with a product.")
        if order_item.order.user != request.user:
            raise serializers.ValidationError("You can only review items from your own orders.")
        if order_item.order.status != Order.Status.CONFIRMED:
            raise serializers.ValidationError("You can only review items from confirmed orders.")
        if order_item.product != product:
            raise serializers.ValidationError("The product does not match the order item.")

        return super().validate(attrs)

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only='True', min_length=8)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password']

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        return user